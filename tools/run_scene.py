#!/usr/bin/env python3
"""Run scripted policies in real SC2; preserve raw observations, reset evidence and replays.

This is an engineering scenario check, not RL training or LLM inference.
Plan phases in the trace are estimates from the existing adapter, not game-internal marking.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np
from smac.env.sc2_tactics.stratagem import StratagemTacticsEnv

ROOT = Path(__file__).resolve().parents[1]


def json_value(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=json_value) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(env, episode: int, step: int, actions=None, reward=None) -> dict:
    units = []
    for unit in env._obs.observation.raw_data.units:
        if unit.owner not in (env.spec.ally_player, env.spec.enemy_player):
            continue
        orders = []
        for order in unit.orders:
            item = {"ability_id": int(order.ability_id), "target_tag": str(order.target_unit_tag)}
            if order.HasField("target_world_space_pos"):
                item["target_xy"] = [order.target_world_space_pos.x, order.target_world_space_pos.y]
            orders.append(item)
        units.append({"tag": str(unit.tag), "owner": int(unit.owner), "type": int(unit.unit_type),
                      "x": float(unit.pos.x), "y": float(unit.pos.y), "health": float(unit.health),
                      "shield": float(unit.shield), "health_max": float(unit.health_max),
                      "shield_max": float(unit.shield_max), "orders": orders})
    slots = {group: [{"index": s.index, "force": s.force, "tag": str(s.tag) if s.tag is not None else None,
                      "alive": s.alive, "filled": s.filled} for s in env.tracker.slots(group)]
             for group in ("agent", "ally_asset", "enemy")}
    return {"episode": episode, "step": step, "game_loop": int(env._obs.observation.game_loop),
            "episode_seconds": env.tracker.seconds(), "actions": actions, "reward": reward,
            "forces": env.tracker.summary(), "slots": slots, "raw_units": units,
            "events": [] if step == 0 else env.last_detail.get("events", []),
            "estimated_plan_phases": env.plan.active_phases() if env.plan else [],
            "estimated_marking": env.plan.pt.game.marking_dict(env.plan.pt.state) if env.plan else {},
            "estimated_plan_fired": [] if step == 0 else env.last_detail.get("plan_fired", []),
            "outcome": None if step == 0 else env.last_detail.get("outcome")}


def position_image(env, frame: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    fig, ax = plt.subplots(figsize=(7, 6))
    for region in env.spec.regions:
        ax.add_patch(Circle(region.center, region.radius, fill=False, linestyle="--", color="0.5"))
        ax.text(*region.center, region.name, fontsize=8)
    force_by_tag = {s["tag"]: s["force"] for slots in frame["slots"].values() for s in slots if s["tag"]}
    for unit in frame["raw_units"]:
        color = "tab:blue" if unit["owner"] == env.spec.ally_player else "tab:red"
        ax.scatter(unit["x"], unit["y"], color=color, s=30)
        ax.text(unit["x"] + 0.5, unit["y"] + 0.5, force_by_tag.get(unit["tag"], "extra"), fontsize=7)
    ax.set(xlim=(0, env.map_x), ylim=(0, env.map_y), xlabel="SC2 world x", ylabel="SC2 world y",
           title=f"Raw SC2 observation: episode {frame['episode']}, step {frame['step']}")
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--policy", choices=("plan", "direct", "idle"), default="plan")
    parser.add_argument("--target", help="Required enemy force/asset for the direct policy")
    parser.add_argument("--direct-force", help="Only this allied force attacks; all other allies stop")
    parser.add_argument("--episodes", type=int, default=3)
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("episodes must be positive")
    if args.policy == "direct" and not args.target:
        parser.error("direct policy requires --target")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    replay_dir = out / "replays"
    replay_dir.mkdir()
    protocol = json.loads((ROOT / "env/validation-protocol.json").read_text(encoding="utf-8"))
    report = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "engine": "sc2", "policy": args.policy,
              "evaluation_kind": "scripted engineering validation", "formal_rl_training": False,
              "model_inference": False, "plan_marking_is_estimated": True,
              "scenario": str(args.scenario.resolve()), "seed": args.seed, "episodes": [],
              "runner_sha256": sha256(Path(__file__)),
              "source_manifest": json.loads((ROOT / "env/upstreams.json").read_text(encoding="utf-8")),
              "replay_scope": "Whole SC2 game up to saving; respawn episodes are separated by recorded game-loop ranges"}
    save_json(out / "summary.json", report)
    env = None
    started = time.perf_counter()
    code = 0
    try:
        env = StratagemTacticsEnv(str(args.scenario.resolve()), engine="sc2", seed=args.seed,
                                 game_version=protocol["intended_game_version"], difficulty=protocol["difficulty"],
                                 step_mul=protocol["step_mul"], reward_tuple=False, info_detail=False,
                                 plan_tracking="on", reward_phase=0.0, obs_plan_phase=False,
                                 replay_dir=str(replay_dir))
        if env.spec.raw["map"].get("oracle", False):
            raise ValueError("This runner requires non-oracle maps; scripted map control is a separate condition")
        report.update({"map_path": str(env.spec.map_path), "map_sha256": sha256(env.spec.map_path),
                       "spec_sha256": sha256(env.spec.path), "gameover": env.spec.gameover,
                       "oracle": False, "protocol": protocol, "env_info": env.get_env_info()})
        names = env.get_action_names()
        direct_index = names.index(f"attack_force:{args.target}") if args.policy == "direct" else None
        if args.direct_force and args.direct_force not in [f.name for f in env.spec.controlled_forces]:
            raise ValueError(f"unknown controlled force: {args.direct_force}")
        follower = None
        if args.policy == "plan":
            source = ROOT / "work/repos/StratagemDSL-MARL/examples/plan_follower.py"
            spec = importlib.util.spec_from_file_location("course_upstream_plan_follower", source)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            follower = module.PlanFollower(env)
            report["policy_source"] = {"path": str(source.relative_to(ROOT)), "sha256": sha256(source)}
        previous_tags = set()
        with (out / "steps.jsonl").open("w", encoding="utf-8") as trace, (out / "episodes.jsonl").open("w", encoding="utf-8") as episodes:
            for episode in range(args.episodes):
                obs, state = env.reset()
                initial = snapshot(env, episode, 0)
                trace.write(json.dumps(initial, ensure_ascii=False, default=json_value) + "\n")
                trace.flush()
                info = env.get_env_info()
                assert len(obs) == env.n_agents
                assert all(np.asarray(o).size == info["obs_shape"] for o in obs)
                assert np.asarray(state).size == info["state_shape"]
                for force in env.spec.forces:
                    if force.initial:
                        assert initial["forces"][force.name]["alive"] == force.count, (force.name, initial["forces"])
                tags = {unit["tag"] for unit in initial["raw_units"]}
                if episode == 0:
                    ping = env._controller.ping()
                    report["actual_game_version"] = ping.game_version
                    report["actual_base_build"] = ping.base_build
                    position_image(env, initial, out / "raw-start.png")
                total_reward = 0.0
                events = Counter()
                fired = []
                for step in range(1, env.episode_limit + 1):
                    available = env.get_avail_actions()
                    if follower is not None:
                        actions = follower.act()
                    else:
                        actions = []
                        for slot, choices in zip(env.tracker.slots("agent"), available):
                            eligible = args.direct_force is None or slot.force == args.direct_force
                            action = 0 if choices[0] else 1
                            if args.policy == "direct" and eligible and choices[direct_index]:
                                action = direct_index
                            actions.append(action)
                    assert all(available[index][action] for index, action in enumerate(actions))
                    reward, terminated, step_info = env.step(actions)
                    if step_info.get("restart"):
                        raise RuntimeError("SC2 restarted during step; do not count protocol failure as a valid episode")
                    total_reward += float(reward)
                    frame = snapshot(env, episode, step, actions, float(reward))
                    trace.write(json.dumps(frame, ensure_ascii=False, default=json_value) + "\n")
                    for event in frame["events"]:
                        events[f"{event.get('event')}:{event.get('force')}:{event.get('region')}"] += 1
                    fired.extend(frame["estimated_plan_fired"])
                    if step % 50 == 0:
                        trace.flush()
                        print(json.dumps({"episode": episode, "step": step, "forces": frame["forces"]}), flush=True)
                    if terminated:
                        break
                else:
                    raise RuntimeError("Environment did not terminate within its episode limit")
                replay_path = env._run_config.save_replay(env._controller.save_replay(), replay_dir=str(replay_dir),
                                                         prefix=f"{env.spec.stem}_{args.policy}_ep{episode}")
                result = {"episode": episode, "outcome": env.last_detail.get("outcome"), "steps": step,
                          "reward": total_reward, "initial_tags": sorted(tags),
                          "overlap_with_previous_initial_tags": sorted(tags & previous_tags),
                          "initial_game_loop": initial["game_loop"], "final_game_loop": frame["game_loop"],
                          "reset_mode": "game_restart" if env.spec.gameover else "respawn",
                          "initial_forces": initial["forces"], "final_forces": frame["forces"],
                          "event_counts": dict(events), "estimated_plan_fired": fired,
                          "player_results": [{"player_id": p.player_id, "result": p.result} for p in env._obs.player_result],
                          "replay": str(replay_path), "replay_sha256": sha256(Path(replay_path)),
                          "env_stats": env.get_stats()}
                episodes.write(json.dumps(result, ensure_ascii=False, default=json_value) + "\n")
                episodes.flush()
                report["episodes"].append(result)
                save_json(out / "summary.json", report)
                print(json.dumps(result, ensure_ascii=False, default=json_value), flush=True)
                previous_tags = tags
            position_image(env, frame, out / "raw-end.png")
        report["outcomes"] = dict(Counter(item["outcome"] for item in report["episodes"]))
        report["env_stats"] = env.get_stats()
        report["status"] = "completed"
    except Exception as exc:
        code = 1
        report.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()})
        print(report["traceback"], file=sys.stderr)
    finally:
        if env is not None:
            try:
                env.close()
            except Exception as exc:
                code = 1
                report["cleanup_error"] = repr(exc)
                report["status"] = "failed"
        report["wall_seconds"] = time.perf_counter() - started
        save_json(out / "summary.json", report)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
