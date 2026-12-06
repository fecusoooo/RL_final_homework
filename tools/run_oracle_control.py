#!/usr/bin/env python3
"""Build an independent oracle map or observe it without issuing unit commands.

This is a Galaxy mechanism control, never a learned policy. Each run starts one
fresh game. Reward is a labelled diagnostic reconstruction of dense, no-phase
reward, not a value returned by Env.step (which is deliberately not called).
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import inspect
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

from analyze_scene import analyze_run
from run_scene import StratagemTacticsEnv, json_value, save_json, sha256, snapshot
from stage6_release import authorize_held_out

ROOT = Path(__file__).resolve().parents[1]


def map_entry(map_id: str, release: Path | None, *, seed: int | None = None) -> dict:
    if map_id == "M05":
        authorization = authorize_held_out(release)
        if seed is not None:
            frozen = json.loads((ROOT / authorization["frozen_configuration"]).read_text())
            if seed not in frozen["held_out"]["oracle"]["engine_seeds"]:
                raise ValueError("Held-out oracle seed differs from the frozen schedule")
    manifest = json.loads((ROOT / "maps/manifest.json").read_text())
    entry = next(row for row in manifest["map_entries"] if row["id"] == map_id)
    for key in ("source", "base_map"):
        if sha256(ROOT / entry[key]) != entry[f"{key}_sha256"]:
            raise ValueError(f"Frozen {key} changed for {map_id}")
    return entry


def build(args) -> None:
    from stratagemdsl import pipeline

    entry = map_entry(args.map, args.held_out_release)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    # A unique filename also prevents overwriting another process's installed
    # non-oracle map. Source bytes, strategy and all coordinates stay frozen.
    source = out / f"{Path(entry['source']).stem}_oracle.strat"
    shutil.copyfile(ROOT / entry["source"], source)
    base = ROOT / entry["base_map"]
    report = {"status": "running", "command": [sys.executable, *sys.argv],
              "cwd": str(Path.cwd()), "map_id": args.map, "oracle": True,
              "gameover": False, "source_sha256": sha256(source),
              "base_map_sha256": sha256(base), "source_manifest_entry": entry}
    started = time.perf_counter()
    try:
        product = pipeline.run(source, until="pack", strict=True, base_map=base,
                               out_dir=out / "marl", oracle=True, gameover=False)
        report["pipeline"] = product.summary()
        if not report["pipeline"]["ok"]:
            raise RuntimeError(f"Oracle pipeline failed: {product.error}")
        exporter_path = ROOT / "work/repos/StratagemDSL-MARL/tools/strat2sc2te.py"
        module_spec = importlib.util.spec_from_file_location("oracle_exporter", exporter_path)
        exporter = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(exporter)
        packed = out / "marl" / f"{source.stem}.SC2Map"
        scene = exporter.build_spec(source, packed, base, gameover=False,
                                    oracle=True, limit=600, step_mul=8)
        spec_path = packed.with_suffix(".sc2te.json")
        save_json(spec_path, scene)
        report.update(status="completed", scenario=str(spec_path),
                      map_sha256=sha256(packed), spec_sha256=sha256(spec_path),
                      runner_sha256=sha256(Path(__file__)),
                      exporter_sha256=sha256(exporter_path))
    except Exception:
        report.update(status="failed", traceback=traceback.format_exc())
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        save_json(out / "build.json", report)


def run(args) -> None:
    from pysc2.lib import remote_controller

    entry = map_entry(args.map, args.held_out_release, seed=args.seed)
    built = json.loads((args.build / "build.json").read_text())
    if built["status"] != "completed" or built["map_id"] != args.map or not built["oracle"]:
        raise ValueError("An accepted oracle build for this map is required")
    scenario = Path(built["scenario"])
    if sha256(scenario) != built["spec_sha256"]:
        raise ValueError("Oracle scenario changed after building")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "replays").mkdir()
    report = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "cwd": str(Path.cwd()),
              "engine": "sc2", "policy": "oracle_galaxy", "map_id": args.map,
              "seed": args.seed, "oracle": True, "formal_rl_training": False,
              "scenario": str(scenario), "spec_sha256": sha256(scenario),
              "runner_sha256": sha256(Path(__file__)), "episodes": [], "outcomes": {},
              "reset_mode": "fresh_game_single_episode",
              "control": "Galaxy controls allies; driver only steps and observes, no Env.step or unit action requests",
              "reward_source": "diagnostic reconstruction: real reward_battle + intent terminal bonus, no phase shaping; NOT Env.step return",
              "comparison_boundary": "Separate mechanism control; fresh-game reset differs from respawn RL; never rank as a learned or equally informed policy",
              "frozen_source_sha256": entry["source_sha256"],
              "source_manifest": json.loads((ROOT / "env/upstreams.json").read_text()),
              "config": {"step_mul": 8, "episode_limit": 600, "difficulty": "1",
                         "game_version": "4.10", "termination": "intent",
                         "failure_first": True, "reward_phase": 0.0,
                         "reward_tuple": False, "plan_tracking": "on"}}
    save_json(out / "summary.json", report)
    remote_file = remote_controller.__file__
    calls = Counter()
    previous_profile = sys.getprofile()

    def count_controller_calls(frame, event, arg):
        if event == "call" and frame.f_code.co_filename == remote_file:
            name = frame.f_code.co_name
            if name in ("actions", "act", "debug", "step", "observe"):
                calls[name] += 1

    env = None
    started = time.perf_counter()
    try:
        sys.setprofile(count_controller_calls)
        env = StratagemTacticsEnv(str(scenario), engine="sc2", seed=args.seed,
                                 game_version="4.10", difficulty="1", step_mul=8,
                                 episode_limit=600, reward_tuple=False, info_detail=False,
                                 termination="intent", failure_first=True,
                                 plan_tracking="on", reward_phase=0.0,
                                 obs_plan_phase=False, state_plan_phase=False,
                                 replay_dir=str(out / "replays"))
        if not env.spec.raw["map"]["oracle"] or env.spec.gameover:
            raise ValueError("Observer requires this non-gameover oracle scenario")
        if sha256(env.spec.map_path) != built["map_sha256"]:
            raise ValueError("Oracle map bytes changed")
        env.reset()
        if env.force_restarts:
            raise RuntimeError("Technical restart during initial reset")
        ping = env._controller.ping()
        report.update(map_sha256=sha256(env.spec.map_path), actual_game_version=ping.game_version,
                      actual_base_build=ping.base_build, env_info=env.get_env_info(),
                      environment_source=str(Path(inspect.getfile(StratagemTacticsEnv)).resolve()),
                      environment_sha256=sha256(Path(inspect.getfile(StratagemTacticsEnv))))
        initial = snapshot(env, 0, 0)
        for force in env.spec.forces:
            if force.initial and initial["forces"][force.name]["alive"] != force.count:
                raise RuntimeError(f"Initial roster mismatch: {force.name}")
        total = 0.0
        with (out / "steps.jsonl").open("w") as trace:
            trace.write(json.dumps(initial, default=json_value) + "\n")
            for step in range(1, 601):
                if time.perf_counter() - started > 120:
                    raise TimeoutError("Oracle single-game wall budget exhausted")
                # Crucially no controller.actions, live-agent noop, or stop.
                env._controller.step(8)
                env._obs = env._controller.observe()
                raw = env._obs.observation
                events = env.tracker.observe(raw.raw_data.units, raw.game_loop)
                plan_info = env.plan.update(raw.raw_data.units, raw.game_loop,
                                            raw.raw_data.event.dead_units)
                env._sync_units()
                code = env._outcome()
                outcome = {1: "success", -1: "failure", 0: "draw"}.get(code)
                if outcome is None and step == 600:
                    outcome = "timeout"
                battle = env.reward_battle()
                terminal = env.reward_win if code == 1 else env.reward_defeat if code == -1 else 0.0
                divisor = env.max_reward / env.reward_scale_rate
                reward = (battle + terminal) / divisor
                total += reward
                frame = snapshot(env, 0, step, actions=None, reward=reward)
                frame.update(events=events, estimated_plan_fired=plan_info["fired"],
                             plan_entered=plan_info["entered"], outcome=outcome,
                             observation_dead_tags=[str(tag) for tag in raw.raw_data.event.dead_units],
                             reward_components={"battle_unscaled": battle, "phase_unscaled": 0.0,
                                                "terminal_unscaled": terminal, "scale_divisor": divisor,
                                                "total": reward},
                             reward_source="diagnostic_reconstruction_without_env_step")
                trace.write(json.dumps(frame, default=json_value) + "\n")
                if outcome is not None:
                    break
        if calls["step"] < step or calls["observe"] < step + 1:
            raise RuntimeError("Controller-call profiling did not cover actual stepping/observation")
        report["controller_calls"] = dict(calls)
        if calls["actions"] or calls["act"] or calls["debug"]:
            raise RuntimeError(f"Observer issued forbidden commands: {dict(calls)}")
        replay = env._run_config.save_replay(env._controller.save_replay(),
                                             replay_dir=str(out / "replays"), prefix=f"{args.map}_oracle")
        episode = {"episode": 0, "outcome": outcome, "steps": step, "reward": total,
                   "initial_game_loop": initial["game_loop"], "final_game_loop": frame["game_loop"],
                   "reset_mode": "fresh_game_single_episode", "initial_forces": initial["forces"],
                   "final_forces": frame["forces"], "replay": str(replay),
                   "replay_sha256": sha256(Path(replay)),
                   "player_results": [{"player_id": p.player_id, "result": p.result} for p in env._obs.player_result]}
        (out / "episodes.jsonl").write_text(json.dumps(episode, default=json_value) + "\n")
        report.update(status="completed", episodes=[episode], outcomes={outcome: 1})
    except Exception:
        report.update(status="failed", traceback=traceback.format_exc())
        raise
    finally:
        sys.setprofile(previous_profile)
        try:
            if env is not None:
                env.close()
        except Exception:
            report.update(status="failed", cleanup_error=traceback.format_exc())
            raise
        finally:
            report["controller_calls"] = dict(calls)
            report["wall_seconds"] = time.perf_counter() - started
            save_json(out / "summary.json", report)
    save_json(out / "physical-metrics.json", analyze_run(out))
    artifacts = [{"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size,
                  "sha256": sha256(path)} for path in sorted(out.rglob("*")) if path.is_file()]
    save_json(out / "artifacts.json", {"files": artifacts})
    print(json.dumps({"status": report["status"], "map": args.map, "seed": args.seed,
                      "outcome": outcome, "steps": step, "controller_calls": dict(calls)}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "run"):
        command = commands.add_parser(name)
        command.add_argument("--map", choices=("M01", "M02", "M03", "M04", "M05"), required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--held-out-release", type=Path)
        if name == "run":
            command.add_argument("--build", type=Path, required=True)
            command.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    (build if args.command == "build" else run)(args)


if __name__ == "__main__":
    main()
