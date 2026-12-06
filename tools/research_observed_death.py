#!/usr/bin/env python3
"""Stage-five paired observer inputs; no map generation or policy telemetry."""
from __future__ import annotations

import argparse
import base64
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def package(version, source_root=None):
    base = Path(source_root).resolve() if source_root is not None else (ROOT if version == "original" else ROOT / "work/repos")
    sys.path.insert(0, str(base / "StratagemDSL-RL/src"))
    path = base / "StratagemDSL-MARL/sc2_tactics/stratagem"
    name = "observed_death_marl"
    spec = importlib.util.spec_from_file_location(name, path / "__init__.py", submodule_search_locations=[str(path)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    importlib.import_module(name + ".plan")
    observer = importlib.import_module("stratagemdsl.play.observe")
    if not Path(observer.__file__).resolve().is_relative_to(base / "StratagemDSL-RL"):
        raise RuntimeError(f"Observer import escaped selected source root: {observer.__file__}")
    return module


def sources(pkg):
    names = [pkg.__name__ + "." + n for n in ("plan", "env", "tracker", "spec")]
    names += ["stratagemdsl.play." + n for n in ("game", "observe", "plantracker")]
    result = {}
    for name in names:
        mod = importlib.import_module(name)
        path = Path(mod.__file__).resolve()
        result[name] = {"path": str(path), "sha256": digest(path)}
    return result


def view(env):
    return {"consumer_outcome": env._outcome(), "plan_outcome": env.plan.outcome,
            "active": env.plan.active_phases(), "state": asdict(env.plan.pt.state)}


def replay(args, out):
    """A separate process selects the actual original or revised source trees."""
    from s2clientprotocol import sc2api_pb2
    pkg = package(args.version, args.source_root)
    spec = pkg.load_spec(args.spec)
    plan_type = importlib.import_module(pkg.__name__ + ".plan").PlanProgress
    tracker_type = importlib.import_module(pkg.__name__ + ".tracker").UnitTracker
    env = object.__new__(pkg.StratagemTacticsEnv)
    env.spec, env.plan = spec, plan_type(spec)
    env.tracker = tracker_type(spec)
    env.termination, env.defeat_on_army_loss = "plan", True
    current = None
    rows = []
    for line in args.input.read_text().splitlines():
        row = json.loads(line)
        obs = sc2api_pb2.ResponseObservation.FromString(base64.b64decode(row["response_pb_base64"]))
        env._obs = obs
        loop = obs.observation.game_loop
        if row["episode"] != current:
            current = row["episode"]
            env.plan.reset(loop)
            env.tracker.reset(loop)
        raw = obs.observation.raw_data
        env.tracker.observe(raw.units, loop)
        if args.version == "original":
            env.plan.update(raw.units, loop)
        else:
            env.plan.update(raw.units, loop, raw.event.dead_units)
        rows.append({"episode": current, "step": row["step"], "input_sha256": row["input_sha256"], **view(env)})
    save(out / "consumer.json", rows)
    return {"status": "completed", "version": args.version, "sources": sources(pkg), "samples": len(rows),
            "input_path": str(args.input.resolve()), "input_sha256": digest(args.input), "spec_sha256": digest(args.spec)}


def real_run(args, out):
    pkg = package("modified")
    follower_path = ROOT / "work/repos/StratagemDSL-MARL/examples/plan_follower.py"
    ms = importlib.util.spec_from_file_location("observer_follower", follower_path)
    follower = importlib.util.module_from_spec(ms)
    ms.loader.exec_module(follower)
    build = json.loads((args.build / "build.json").read_text())
    spec_path = ROOT / build["spec"]
    spec = pkg.load_spec(spec_path)
    assert digest(spec.map_path) == build["map_sha256"]
    encoding = build["encoding"]
    replay_dir = out / "replays"
    replay_dir.mkdir()
    episodes = []
    env = pkg.StratagemTacticsEnv(str(spec_path), engine="sc2", seed=406, game_version="4.10", difficulty="1",
        step_mul=8, episode_limit=600, reward_tuple=False, plan_tracking="on", reward_phase=0.0,
        obs_plan_phase=False, state_plan_phase=False, replay_dir=str(replay_dir), termination="plan")
    start = time.monotonic()
    try:
        policy = follower.PlanFollower(env)
        with (out / "frames.jsonl").open("w") as stream:
            for episode in range(2):
                env.reset()
                assert not any(s.dead_tags for s in env.plan.tracker.states.values()), "reset leaked death evidence"
                for step in range(601):
                    if time.monotonic() - start > 180:
                        raise TimeoutError("per-map wall budget exhausted")
                    actions, reward, terminal, info = None, None, False, {}
                    if step:
                        actions = policy.act()
                        reward, terminal, info = env.step(actions)
                        if info.get("restart"):
                            raise RuntimeError("unexpected restart is not valid evidence")
                    obs = env._obs
                    payload = obs.SerializeToString()
                    common = obs.observation.player_common
                    flags = int(common.vespene)
                    internal = {"marking": [(int(common.minerals) // p["weight"]) % p["radix"] for p in encoding["places"]],
                                "seen": flags % encoding["outcome_weight"], "outcome": flags // encoding["outcome_weight"]}
                    row = {"episode": episode, "step": step, "game_loop": int(obs.observation.game_loop),
                           "response_pb_base64": base64.b64encode(payload).decode(), "input_sha256": hashlib.sha256(payload).hexdigest(),
                           "dead_tags": list(obs.observation.raw_data.event.dead_units), "actions": actions,
                           "reward": reward, "step_terminal": terminal, "info": info, **view(env),
                           "internal_diagnostic_only": internal,
                           "telemetry_raw": {"minerals": int(common.minerals), "vespene": int(common.vespene)}}
                    stream.write(json.dumps(row) + "\n")
                    stream.flush()
                    if terminal:
                        replay_path = env._run_config.save_replay(env._controller.save_replay(), replay_dir=str(replay_dir), prefix=f"death_ep{episode}")
                        episodes.append({"episode": episode, "steps": step, "outcome": env.last_detail.get("outcome"),
                                         "consumer_outcome": row["consumer_outcome"], "replay": str(replay_path), "replay_sha256": digest(replay_path)})
                        save(out / "episodes.json", episodes)
                        if row["consumer_outcome"] != 1 or not info.get("battle_won"):
                            raise AssertionError("plan consumer did not confirm objective success")
                        break
                else:
                    raise AssertionError("plan consumer failed to terminate within 600 steps")
        ping = env._controller.ping()
        return {"status": "completed", "engine": "sc2", "game_version": ping.game_version, "base_build": ping.base_build,
                "sources": sources(pkg), "policy_path": str(follower_path), "policy_sha256": digest(follower_path),
                "controller": "modified PlanFollower; original observer receives identical archived frames in separate process",
                "episodes": episodes, "spec_path": str(spec_path), "spec_sha256": digest(spec_path), "map_sha256": digest(spec.map_path),
                "input_sha256": digest(out / "frames.jsonl")}
    finally:
        env.close()


def compare(args, out):
    run = args.input
    original = json.loads((run / "original/consumer.json").read_text())
    modified = json.loads((run / "modified/consumer.json").read_text())
    raw = [json.loads(line) for line in (run / "frames.jsonl").read_text().splitlines()]
    assert len(original) == len(modified) == len(raw)
    different, internal_differences = [], []
    for old, new, frame in zip(original, modified, raw):
        assert old["input_sha256"] == new["input_sha256"] == frame["input_sha256"]
        assert new["state"] == frame["state"] and new["consumer_outcome"] == frame["consumer_outcome"]
        if old["consumer_outcome"] != new["consumer_outcome"]:
            different.append({"episode": frame["episode"], "step": frame["step"], "dead_tags": frame["dead_tags"],
                              "original": old, "modified": new})
        if frame["internal_diagnostic_only"] != new["state"]:
            internal_differences.append({"episode": frame["episode"], "step": frame["step"],
                                         "internal": frame["internal_diagnostic_only"], "modified": new["state"]})
    assert len(different) == 2 and all(r["original"]["consumer_outcome"] is None and r["modified"]["consumer_outcome"] == 1 for r in different)
    return {"status": "completed", "samples": len(raw), "terminal_consumer_differences": different,
            "all_remaining_internal_state_differences": internal_differences,
            "limit": "New fixed trajectories only; historical 503 frames and their other nine poll disagreements remain unchanged."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["run", "replay", "compare", "tests"])
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--input", type=Path)
    p.add_argument("--build", type=Path)
    p.add_argument("--spec", type=Path)
    p.add_argument("--version", choices=["original", "modified"])
    p.add_argument("--source-root", type=Path, help="Replay-only root containing the selected R1/R2 checkouts")
    args = p.parse_args()
    if args.source_root is not None and args.mode != "replay":
        p.error("--source-root is supported only for replay")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    save(out / "protocol.json", {"parent": "results/stage5/observer/protocol.json", "command": [sys.executable, *sys.argv],
         "created_at": datetime.now(timezone.utc).isoformat(), "cwd": str(Path.cwd()), "tool_sha256": digest(__file__),
         "mode": args.mode, "version": args.version, "build": str(args.build), "input": str(args.input),
         "selected_source_root": str(args.source_root.resolve()) if args.source_root is not None else None,
         "hypothesis": "Explicit observed deaths of a complete declared roster resolve plan termination, absence alone cannot.",
         "budget": "two episodes, 600 steps each, 180 seconds per real map; offline 300 seconds total"})
    started = time.perf_counter()
    code = 0
    with (out / "stdout.log").open("w") as stdout, (out / "stderr.log").open("w") as stderr:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                if args.mode == "tests":
                    command = [sys.executable, "-B", "-m", "pytest", "-q", str(ROOT / "work/repos/StratagemDSL-MARL/tests/test_observed_death.py")]
                    result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=120)
                    code = result.returncode
                    report = {"status": "passed" if code == 0 else "failed", "command": command,
                              "test_sha256": digest(command[-1]), "sources": sources(package("modified"))}
                else:
                    report = {"run": real_run, "replay": replay, "compare": compare}[args.mode](args, out)
            except Exception:
                code, report = 1, {"status": "failed", "traceback": traceback.format_exc()}
                print(report["traceback"], file=sys.stderr)
    report.update(exit_code=code, wall_seconds=time.perf_counter() - started, ended_at=datetime.now(timezone.utc).isoformat())
    save(out / "summary.json", report)
    print(json.dumps({"output": str(out), "status": report["status"], "exit_code": code}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
