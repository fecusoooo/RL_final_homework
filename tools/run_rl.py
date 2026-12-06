#!/usr/bin/env python3
"""Bounded real-SC2 PyMARL2 training or fresh-process checkpoint evaluation.

No Sacred defaults, worker pool, diagnostic policy inputs, or resume claims.
See research/stage6/pilot.md for CLI, padding/bootstrap and archive contracts.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import inspect
import json
import logging
import math
import os
from pathlib import Path
import random
import shlex
import sys
import time
import traceback
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "work/repos/pymarl2/src"))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _training_sample(buffer, batch_size, include_latest):
    if include_latest:
        start = buffer.buffer_index - batch_size
        if start >= 0:
            sample = buffer[start:buffer.buffer_index]
        else:
            # Upstream sample_latest falls back to uniform sampling here.
            indices = [(start + offset) % buffer.buffer_size for offset in range(batch_size)]
            sample = buffer[indices]
    else:
        sample = buffer.sample(batch_size)
    lengths = sample["filled"].sum(dim=1).flatten()
    horizon = int(lengths.max().item())
    nonterminal = sample["terminated"].sum(dim=1).flatten() == 0
    if nonterminal.any():
        horizon = min(horizon, int(lengths[nonterminal].min().item()))
    # TD-lambda bootstraps at the final tensor position, never a padded state.
    return sample[:, :horizon], lengths, horizon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("train", "eval"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New raw run directory")
    parser.add_argument("--results", required=True, type=Path, help="New curated result directory")
    parser.add_argument("--checkpoint", type=Path, help="Required for evaluation; no train resume")
    parser.add_argument("--held-out-release", type=Path, help="Verified complete frozen M01 model set")
    parser.add_argument("--timing-perturbation", action="store_true", help="Predeclared M01 12-loop/400-step evaluation only")
    cli = parser.parse_args()
    if (cli.mode == "eval") != (cli.checkpoint is not None):
        parser.error("eval requires --checkpoint; train does not support checkpoint resume")
    if cli.mode == "train" and (cli.held_out_release is not None or cli.timing_perturbation):
        parser.error("Held-out releases and timing perturbations are evaluation-only")
    config = json.loads(cli.config.read_text())
    timing_changes = {"step_mul": 12, "episode_limit": 400} if cli.timing_perturbation else {}
    if timing_changes:
        if config["map_id"] != "M01":
            parser.error("The predeclared timing perturbation applies only to M01")
        config["environment"].update(timing_changes)
    elif cli.held_out_release is not None and config["map_id"] != "M05":
        parser.error("A release is used only for M05 or the explicit timing perturbation")
    threads = config["cpu_threads"]
    if not isinstance(threads, int) or not 1 <= threads <= 4:
        parser.error("cpu_threads must be an integer in [1,4]")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = str(threads)
    import numpy as np
    import torch
    from components.episode_buffer import EpisodeBatch, ReplayBuffer
    from components.transforms import OneHot
    from controllers.n_controller import NMAC
    from learners.nq_learner import NQLearner
    from smac.env.sc2_tactics.stratagem import StratagemTacticsEnv
    from run_scene import snapshot, save_json, json_value
    from analyze_scene import analyze_run
    from stage6_release import authorize_evaluation, resolve_job_configuration

    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    seed = config["seed"] if cli.mode == "train" else config["evaluation_seed"]
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    out, curated = cli.output.resolve(), cli.results.resolve()
    out.mkdir(parents=True, exist_ok=False)
    curated.mkdir(parents=True, exist_ok=False)
    (out / "replays").mkdir()
    started = time.perf_counter()
    report = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
              "pid": os.getpid(), "cwd": str(Path.cwd()), "command": [sys.executable, *sys.argv],
              "command_shell": shlex.join([sys.executable, *sys.argv]), "engine": "sc2",
              "mode": cli.mode, "policy": config["learner"]["mixer"], "seed": seed,
              "map_id": config["map_id"], "episodes": [], "environment_steps": 0,
              "optimizer_steps": 0, "reward_component_checks": 0, "interface_checks": 0,
              "illegal_actions": 0, "restart_failures": 0, "torch_version": torch.__version__,
              "python": sys.version, "cpu_threads": torch.get_num_threads(),
              "config": config, "config_sha256": digest(cli.config),
              "checkpoint_contract": "evaluation restoration only; target networks/RNG/replay are not saved for bitwise train resume",
              "replay_scope": "One cumulative game replay with recorded episode game-loop intervals; respawn rounds share an engine random stream",
              "boundary": "Bounded real-SC2 optimization and independent evaluation; not by itself convergence or strategic understanding",
              "evaluation_environment_overrides": timing_changes}
    save_json(out / "resolved-config.json", config)
    save_json(curated / "resolved-config.json", config)
    report["resolved_config_sha256"] = digest(out / "resolved-config.json")
    # Preserve exactly the orchestration source used by this attempt, including failed attempts.
    (out / "runner-source.py").write_bytes(Path(__file__).read_bytes())
    env = learner = mac = None
    code = 0
    checkpoint_hashes = None
    curve = (out / "learning.jsonl").open("w")

    def emit(stream, data):
        stream.write(json.dumps(data, ensure_ascii=False, default=json_value) + "\n")
        stream.flush()

    def actor_hash():
        h = hashlib.sha256()
        for name, tensor in sorted(mac.agent.state_dict().items()):
            h.update(name.encode())
            h.update(str(tuple(tensor.shape)).encode())
            h.update(str(tensor.dtype).encode())
            h.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        return h.hexdigest()

    class Logger:
        console_logger = logging.getLogger("run_rl")

        def __init__(self):
            self.values = {}

        def log_stat(self, name, value, t_env):
            value = float(value)
            self.values[name] = value
            emit(curve, {"kind": "learner_stat", "name": name, "value": value,
                         "environment_steps": t_env, "optimizer_steps": report["optimizer_steps"]})
            if not math.isfinite(value):
                raise FloatingPointError(f"Nonfinite learner metric {name}={value}")

    def interface():
        obs = np.asarray(env.get_obs(), dtype=np.float32)
        state = np.asarray(env.get_state(), dtype=np.float32)
        avail = np.asarray(env.get_avail_actions(), dtype=np.int64)
        if obs.shape != (env.n_agents, info["obs_shape"]) or state.shape != (info["state_shape"],):
            raise ValueError(f"Observation/state interface changed: {obs.shape}, {state.shape}")
        if avail.shape != (env.n_agents, env.n_actions) or not np.all(avail.sum(axis=1) > 0):
            raise ValueError("Invalid action mask interface")
        if not np.isfinite(obs).all() or not np.isfinite(state).all() or not np.isin(avail, [0, 1]).all():
            raise ValueError("Nonfinite input or nonbinary action mask")
        report["interface_checks"] += 1
        return {"obs": obs, "state": state, "avail_actions": avail}

    def insert_inputs(batch, inputs, t):
        batch.update({key: value[None] for key, value in inputs.items()}, ts=t)

    def check_restarts(previous):
        if env.force_restarts != previous:
            report["restart_failures"] += 1
            raise RuntimeError("Technical full_restart occurred; not a normal task outcome")

    try:
        if cli.mode == "train" and "experiment" in config:
            scope = config["experiment"]
            frozen_path = ROOT / scope["protocol"]
            if digest(frozen_path) != scope["protocol_sha256"]:
                raise ValueError("Training protocol hash differs from the assigned job")
            frozen = json.loads(frozen_path.read_text())
            job = next(row for row in frozen["jobs"] if row["id"] == scope["job_id"])
            if frozen["status"] != "frozen" or config != resolve_job_configuration(frozen, job, frozen_path):
                raise ValueError("Training configuration differs from its complete frozen job")
        if config["map_id"] == "M05" and cli.mode != "eval":
            raise ValueError("M05 is strictly held out: training is forbidden")
        if config["map_id"] == "M05" or timing_changes:
            release = authorize_evaluation(cli.held_out_release, cli.checkpoint, config, timing_changes)
            report["held_out_release"] = {"path": str(cli.held_out_release.resolve()),
                                         "sha256": digest(cli.held_out_release)}
        if config["map_id"] not in ("M01", "M02", "M03", "M04", "M05"):
            raise ValueError("Unknown frozen map ID")
        if config["environment_steps"] <= 0 or config["wall_seconds_max"] <= 0:
            raise ValueError("Training budgets must be positive")
        if config["evaluation_episodes"] <= 0:
            raise ValueError("evaluation_episodes must be positive")
        ec, lc = config["environment"], config["learner"]
        if (ec["engine"] != "sc2" or ec["reward_tuple"] or ec["info_detail"] or ec["state_plan_phase"]
                or ec["heuristic_ai"] or ec["heuristic_rest"]):
            raise ValueError("Real scalar-reward learning, fixed phase-free state and no heuristic control required")
        if lc["mixer"] not in ("qmix", "vdn") or (lc["mac"], lc["agent"], lc["learner"]) != ("n_mac", "n_rnn", "nq_learner"):
            raise ValueError("Only pinned NMAC/NRNNAgent/NQLearner QMIX or VDN are supported")
        if lc["batch_size_run"] != 1 or lc["use_cuda"] or lc["use_per"] or lc["q_lambda"] or lc["test_noise"] != 0:
            raise ValueError("Single CPU environment, uniform replay, TD lambda and greedy evaluation required")
        if lc["t_max"] != config["environment_steps"] or lc["batch_size"] > lc["buffer_size"]:
            raise ValueError("Inconsistent bounded learner configuration")
        manifest_path = ROOT / config["manifest"]
        manifest = json.loads(manifest_path.read_text())
        entry = next(item for item in manifest["map_entries"] if item["id"] == config["map_id"])
        for field in ("source", "map", "marl_spec"):
            if digest(ROOT / entry[field]) != entry[field + "_sha256"]:
                raise ValueError(f"Frozen {field} hash mismatch")
        report.update({"manifest_sha256": digest(manifest_path), "map_entry": entry,
                       "scenario": str(ROOT / entry["marl_spec"]), "map_sha256": entry["map_sha256"],
                       "spec_sha256": entry["marl_spec_sha256"]})
        env = StratagemTacticsEnv(report["scenario"], seed=seed, replay_dir=str(out / "replays"), **ec)
        if env.spec.raw["map"].get("oracle", False) or env.spec.gameover:
            raise ValueError("Only frozen non-oracle respawn maps are supported")
        if digest(env.spec.map_path) != entry["map_sha256"]:
            raise ValueError("Runtime map differs from frozen manifest")
        info = env.get_env_info()
        names = env.get_action_names()
        report.update({"env_info": info, "action_names": names, "oracle": False, "gameover": False})
        args = SimpleNamespace(**{**lc, "n_agents": env.n_agents, "n_actions": env.n_actions,
                                  "state_shape": info["state_shape"], "obs_shape": info["obs_shape"]})
        save_json(out / "resolved-learner-args.json", vars(args))
        scheme = {"state": {"vshape": info["state_shape"]},
                  "obs": {"vshape": info["obs_shape"], "group": "agents"},
                  "actions": {"vshape": (1,), "group": "agents", "dtype": torch.long},
                  "avail_actions": {"vshape": (env.n_actions,), "group": "agents", "dtype": torch.int},
                  "reward": {"vshape": (1,)}, "terminated": {"vshape": (1,), "dtype": torch.uint8}}
        groups, preprocess = {"agents": env.n_agents}, {"actions": ("actions_onehot", [OneHot(env.n_actions)])}
        buffer = ReplayBuffer(scheme, groups, args.buffer_size if cli.mode == "train" else 1,
                              env.episode_limit + 1, preprocess=preprocess, device="cpu")
        mac = NMAC(buffer.scheme, groups, args)
        logger = Logger()
        if cli.mode == "train":
            learner = NQLearner(mac, buffer.scheme, logger, args)

            def before_optimizer(optimizer, positional, keyword):
                if not all(p.grad is None or torch.isfinite(p.grad).all() for p in learner.params):
                    raise FloatingPointError("Nonfinite gradient before optimizer.step")

            def after_optimizer(optimizer, positional, keyword):
                report["optimizer_steps"] += 1

            learner.optimiser.register_step_pre_hook(before_optimizer)
            learner.optimiser.register_step_post_hook(after_optimizer)
        else:
            checkpoint = cli.checkpoint.resolve()
            metadata = json.loads((checkpoint / "metadata.json").read_text())
            checkpoint_hashes = {p.name: digest(p) for p in checkpoint.iterdir() if p.is_file()}
            for name, expected in metadata["file_sha256"].items():
                if checkpoint_hashes[name] != expected:
                    raise ValueError(f"Checkpoint hash mismatch: {name}")
            expected_environment = {**metadata["environment_config"], **timing_changes}
            if metadata["learner_config"] != lc or expected_environment != ec:
                raise ValueError("Evaluation configuration differs from saved training contract")
            # Environment component shapes contain tuples; JSON checkpoints encode those as arrays.
            actual_interface = json.loads(json.dumps({"env_info": info, "action_names": names}, default=json_value))
            expected_interface = metadata["interface"]
            if timing_changes:
                expected_interface = {**expected_interface, "env_info": {
                    **expected_interface["env_info"], "episode_limit": timing_changes["episode_limit"]}}
            if expected_interface != actual_interface:
                raise ValueError("Checkpoint action/state/observation/phase-identity interface mismatch")
            if metadata["pid"] == os.getpid():
                raise ValueError("Evaluation must run in a new process")
            mac.load_models(str(checkpoint))
            mac.agent.eval()
            if actor_hash() != metadata["actor_sha256"]:
                raise ValueError("Restored actor parameters differ from saved actor")
            report["restore"] = {"checkpoint": str(checkpoint), "training_pid": metadata["pid"],
                                 "evaluation_pid": os.getpid(), "actor_sha256": actor_hash(),
                                 "checkpoint_hashes_before": checkpoint_hashes,
                                 "interface_equal": metadata["interface"] == actual_interface,
                                 "feature_interface_equal": True, "evaluation_overrides": timing_changes,
                                 "model_eval": not mac.agent.training, "test_noise": args.test_noise}
        report["actor_sha256_before"] = actor_hash()
        report["actor_parameters"] = sum(p.numel() for p in mac.parameters())
        # Loaded source files, not merely desired repository paths; no environment dumps.
        roots = [ROOT / "work/repos/pymarl2", ROOT / "work/repos/StratagemDSL-RL", ROOT / "work/repos/StratagemDSL-MARL"]
        sources = {}
        for module in list(sys.modules.values()):
            path = getattr(module, "__file__", None)
            if path and Path(path).suffix == ".py" and Path(path).is_file():
                resolved = Path(path).resolve()
                if any(resolved.is_relative_to(root) for root in roots):
                    sources[str(resolved)] = digest(resolved)
        for obj in (EpisodeBatch, ReplayBuffer, NMAC, type(mac.agent), NQLearner, StratagemTacticsEnv, snapshot, analyze_run):
            path = Path(inspect.getfile(obj)).resolve()
            sources[str(path)] = digest(path)
        report["loaded_source_sha256"] = sources
        save_json(out / "summary.json", report)
        previous_tags = set()
        loop_started = time.perf_counter()
        deadline = started + config["wall_seconds_max"]
        with (out / "steps.jsonl").open("w") as trace, (out / "episodes.jsonl").open("w") as episodes:
            while (report["environment_steps"] < config["environment_steps"] if cli.mode == "train"
                   else len(report["episodes"]) < config["evaluation_episodes"]):
                if cli.mode == "train" and time.perf_counter() >= deadline:
                    raise TimeoutError("Training wall budget reached before exact step budget")
                episode = len(report["episodes"])
                restarts = env.force_restarts
                reset_started = time.perf_counter()
                obs, state = env.reset()
                check_restarts(restarts)
                current = interface()
                if not np.array_equal(current["obs"], np.asarray(obs, dtype=np.float32)) or not np.array_equal(current["state"], np.asarray(state, dtype=np.float32)):
                    raise ValueError("reset returned observations/state differ from getter outputs")
                initial = snapshot(env, episode, 0)
                initial.update({"frame_kind": "initial", "inputs": current, "plan_entered": [],
                                "reward_components": None, "env_terminated": False, "env_timeout": False,
                                "budget_truncated": False, "learner_terminated": None})
                emit(trace, initial)
                tags = {u["tag"] for u in initial["raw_units"]}
                for force in env.spec.forces:
                    if force.initial and initial["forces"][force.name]["alive"] != force.count:
                        raise RuntimeError(f"Reset did not restore force {force.name}")
                if tags & previous_tags:
                    raise RuntimeError("Respawn reused previous initial unit tags")
                reset_seconds = time.perf_counter() - reset_started
                if episode == 0:
                    ping = env._controller.ping()
                    report.update({"actual_game_version": ping.game_version, "actual_base_build": ping.base_build})
                batch = EpisodeBatch(scheme, groups, 1, env.episode_limit + 1, preprocess=preprocess, device="cpu")
                mac.init_hidden(1)
                total_reward, step = 0.0, 0
                truncated = wall_truncated = done = False
                while not done and not truncated:
                    insert_inputs(batch, current, step)
                    with torch.no_grad():
                        chosen = mac.select_actions(batch, step, report["environment_steps"], test_mode=cli.mode == "eval")
                    actions = chosen[0].tolist()
                    if any(not current["avail_actions"][i, action] for i, action in enumerate(actions)):
                        report["illegal_actions"] += 1
                        raise RuntimeError(f"Illegal masked action: {actions}")
                    reward, done, step_info = env.step(actions)
                    if step_info.get("restart"):
                        report["restart_failures"] += 1
                        raise RuntimeError("Environment returned technical restart, not a valid transition")
                    check_restarts(restarts)
                    report["environment_steps"] += 1
                    step += 1
                    wall_truncated = cli.mode == "train" and time.perf_counter() >= deadline
                    truncated = cli.mode == "train" and not done and (report["environment_steps"] == config["environment_steps"] or wall_truncated)
                    components = env.last_detail["reward_components"]
                    recombined = sum(components[k] for k in ("battle_unscaled", "phase_unscaled", "terminal_unscaled")) / components["scale_divisor"]
                    if not math.isfinite(float(reward)) or not math.isclose(recombined, float(reward), rel_tol=1e-10, abs_tol=1e-10) or components["total"] != reward:
                        raise ValueError(f"Reward decomposition mismatch: {components}, returned={reward}")
                    report["reward_component_checks"] += 1
                    timeout = env.last_detail.get("outcome") == "timeout"
                    # Environment limit is a task timeout (continuing_episode=False); external budget is not.
                    terminal = bool(done and not (timeout and ec["continuing_episode"]))
                    batch.update({"actions": np.asarray(actions)[None, :, None], "reward": [(float(reward),)],
                                  "terminated": [(terminal,)]}, ts=step - 1)
                    following = interface()
                    frame = snapshot(env, episode, step, actions, float(reward))
                    frame.update({"frame_kind": "transition", "inputs_before": current, "inputs": following,
                                  "plan_entered": env.last_detail.get("plan_entered", []), "reward_components": components,
                                  "env_info": step_info, "env_terminated": bool(done), "env_timeout": timeout,
                                  "budget_truncated": truncated, "wall_budget_truncated": wall_truncated and truncated,
                                  "learner_terminated": terminal, "epsilon": mac.action_selector.epsilon})
                    emit(trace, frame)
                    total_reward += float(reward)
                    current = following
                    if step >= env.episode_limit and not done:
                        raise RuntimeError("Environment failed to terminate at its episode limit")
                insert_inputs(batch, current, step)  # actual final next state, obs and masks for bootstrap
                result = {"episode": episode, "steps": step, "reward": total_reward,
                          "outcome": env.last_detail.get("outcome") if done else "budget_truncated",
                          "env_terminated": bool(done), "env_timeout": bool(frame["env_timeout"]),
                          "budget_truncated": truncated, "learner_terminated": bool(frame["learner_terminated"]),
                          "initial_game_loop": initial["game_loop"], "final_game_loop": frame["game_loop"],
                          "reset_mode": "respawn", "reset_seconds": reset_seconds,
                          "initial_tags": sorted(tags), "overlap_with_previous_initial_tags": sorted(tags & previous_tags),
                          "initial_forces": initial["forces"], "final_forces": frame["forces"],
                          "environment_steps": report["environment_steps"], "elapsed_seconds": time.perf_counter() - started,
                          "epsilon": mac.action_selector.epsilon, "env_stats": env.get_stats()}
                report["episodes"].append(result)
                emit(episodes, result)
                emit(curve, {"kind": "episode", **result})
                if cli.mode == "train":
                    buffer.insert_episode_batch(batch)
                    if buffer.can_sample(args.batch_size):
                        sample, lengths, horizon = _training_sample(buffer, args.batch_size, truncated)
                        logger.values = {}
                        learner.train(sample, report["environment_steps"], episode + 1)
                        if "loss_td" not in logger.values:
                            raise RuntimeError("Missing actual per-update learner loss")
                        emit(curve, {"kind": "optimizer", "optimizer_steps": report["optimizer_steps"],
                                     "environment_steps": report["environment_steps"], "batch_size": sample.batch_size,
                                     "sample_original_lengths": lengths.tolist(), "training_horizon": horizon,
                                     "sample_contains_budget_truncation": truncated,
                                     "metrics": logger.values})
                print(json.dumps({"episode": episode, "steps": report["environment_steps"],
                                  "optimizer_steps": report["optimizer_steps"], "outcome": result["outcome"],
                                  "elapsed": time.perf_counter() - started}), flush=True)
                previous_tags = tags
                save_json(out / "summary.json", report)
                if wall_truncated:
                    raise TimeoutError("Training wall budget reached; retained partial trajectory without task-failure label")
        report["rollout_and_optimization_seconds"] = time.perf_counter() - loop_started
        report["environment_steps_per_second"] = report["environment_steps"] / report["rollout_and_optimization_seconds"]
        report["actor_sha256_after"] = actor_hash()
        if cli.mode == "train":
            if report["environment_steps"] != config["environment_steps"] or not report["optimizer_steps"]:
                raise RuntimeError("Exact step/actual optimization proof not satisfied")
            if report["actor_sha256_before"] == report["actor_sha256_after"]:
                raise RuntimeError("Actor parameters did not change")
            checkpoint = out / "checkpoint"
            checkpoint.mkdir()
            learner.save_models(str(checkpoint))
            metadata = {"pid": os.getpid(), "seed": seed, "environment_steps": report["environment_steps"],
                        "optimizer_steps": report["optimizer_steps"], "actor_sha256": actor_hash(),
                        "learner_config": lc, "environment_config": ec,
                        "interface": {"env_info": info, "action_names": names},
                        "training_provenance": {
                            "map_id": config["map_id"], "source_sha256": entry["source_sha256"],
                            "map_sha256": report["map_sha256"], "spec_sha256": report["spec_sha256"],
                            "manifest_sha256": report["manifest_sha256"], "configuration": config,
                            "configuration_sha256": report["resolved_config_sha256"]},
                        "file_sha256": {p.name: digest(p) for p in checkpoint.iterdir()},
                        "contract": report["checkpoint_contract"]}
            save_json(checkpoint / "metadata.json", metadata)
            report["checkpoint"] = {"path": str(checkpoint), **metadata}
        else:
            after = {p.name: digest(p) for p in checkpoint.iterdir() if p.is_file()}
            report["restore"].update({"checkpoint_hashes_after": after, "files_unchanged": after == checkpoint_hashes,
                                       "actor_unchanged": actor_hash() == report["actor_sha256_before"],
                                       "model_eval_at_end": not mac.agent.training})
            if after != checkpoint_hashes or actor_hash() != report["actor_sha256_before"] or report["optimizer_steps"]:
                raise RuntimeError("Evaluation modified checkpoint/actor or performed an optimizer step")
        report["status"] = "completed"
    except (Exception, KeyboardInterrupt) as exc:
        code = 130 if isinstance(exc, KeyboardInterrupt) else 1
        report.update({"status": "interrupted" if code == 130 else "failed",
                       "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()})
        print(report["traceback"], file=sys.stderr, flush=True)
    finally:
        try:
            if env is not None:
                report["env_stats"] = env.get_stats()
                try:
                    if env._controller is not None and env._obs is not None:
                        replay = env._run_config.save_replay(env._controller.save_replay(), replay_dir=str(out / "replays"), prefix=f"{config['map_id']}_{cli.mode}")
                        report["replay"] = {"path": str(replay), "sha256": digest(replay)}
                except Exception as exc:
                    report["replay_error"] = repr(exc)
                    report["status"], code = "failed", 1
                finally:
                    try:
                        env.close()
                    except Exception as exc:
                        report["cleanup_error"] = repr(exc)
                        report["status"], code = "failed", 1
            curve.close()
            report["wall_seconds"] = time.perf_counter() - started
            report["exit_code"] = code
            report["outcomes"] = dict(Counter(item["outcome"] for item in report["episodes"]))
            save_json(out / "summary.json", report)
            if report["status"] == "completed":
                try:
                    save_json(curated / "analysis.json", analyze_run(out))
                except Exception as exc:
                    report["analysis_error"] = repr(exc)
                    report["status"], code = "failed", 1
                    report["exit_code"] = code
                    save_json(out / "summary.json", report)
            save_json(curated / "summary.json", report)
            for name in ("learning.jsonl", "episodes.jsonl", "resolved-learner-args.json"):
                if (out / name).exists():
                    (curated / name).write_bytes((out / name).read_bytes())
            print(json.dumps({"stage": "artifact_index", "environment_steps": report["environment_steps"]}), flush=True)
            save_json(curated / "artifacts.json", {"raw_directory": str(out), "complete": True, "files": [
                {"path": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
                 "bytes": p.stat().st_size, "sha256": digest(p)}
                for p in sorted(out.rglob("*")) if p.is_file()],
                "external_stdout_stderr": "The invocation log is outside this directory and separately indexed."})
            print(json.dumps({"status": report["status"], "exit_code": code, "environment_steps": report["environment_steps"],
                              "optimizer_steps": report["optimizer_steps"], "wall_seconds": report["wall_seconds"]}), flush=True)
        except (Exception, KeyboardInterrupt) as exc:
            code = 130 if isinstance(exc, KeyboardInterrupt) else 1
            failure_traceback = traceback.format_exc()
            report.update(status="interrupted" if code == 130 else "failed", exit_code=code,
                          finalization_error=f"{type(exc).__name__}: {exc}", finalization_traceback=failure_traceback)
            snapshots = {}
            for label, source in (("raw_summary", out / "summary.json"),
                                  ("curated_summary", curated / "summary.json"),
                                  ("artifact_index", curated / "artifacts.json")):
                if source.is_file():
                    retained = source.with_name(source.stem + "-before-finalization-failure.json")
                    retained.write_bytes(source.read_bytes())
                    snapshots[label] = {"path": str(retained), "sha256": digest(retained)}
            report["finalization_failure_snapshots"] = snapshots
            report["wall_seconds"] = time.perf_counter() - started
            report["outcomes"] = dict(Counter(item["outcome"] for item in report["episodes"]))
            curve.close()
            # Record non-success before a potentially failing second close attempt.
            save_json(out / "summary.json", report)
            save_json(curated / "summary.json", report)
            try:
                if env is not None:
                    env.close()
            except (Exception, KeyboardInterrupt) as cleanup_exc:
                report["cleanup_after_finalization_error"] = repr(cleanup_exc)
                save_json(out / "summary.json", report)
                save_json(curated / "summary.json", report)
            save_json(curated / "artifacts.json", {"raw_directory": str(out), "complete": False,
                      "files": [], "reason": report["finalization_error"],
                      "retained_paths_not_fully_hashed": [str(p) for p in sorted(out.rglob("*")) if p.is_file()],
                      "prior_index_snapshot": snapshots.get("artifact_index")})
            print(failure_traceback, file=sys.stderr, flush=True)
            print(json.dumps({"status": report["status"], "exit_code": code,
                              "environment_steps": report["environment_steps"],
                              "optimizer_steps": report["optimizer_steps"], "finalization_interrupted": code == 130}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
