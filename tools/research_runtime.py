#!/usr/bin/env python3
"""Instrument a *new* map, then compare SC2's token state with the observer.

The channel uses unused player-one minerals/vespene; no orders, units, guards,
transitions or timers change. This is diagnostic instrumentation, never RL input.
Only maps with finite place capacities and small encodings are supported.
"""
from __future__ import annotations
import argparse
from collections import deque
from dataclasses import asdict
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback

from stratagemdsl import pipeline
from stratagemdsl.frontend import parse_file
from stratagemdsl.net import build_net
from stratagemdsl.net.semantics import State, TokenGame
from research_chain import digest, save, ROOT, relative


def entry(map_id):
    return next(m for m in json.loads((ROOT / "maps/manifest.json").read_text())["map_entries"] if m["id"] == map_id)


def schema(lowerer):
    places, multiplier = [], 1
    for pid, place in lowerer.net.places.items():
        if place.capacity is None:
            raise ValueError(f"Telemetry requires finite capacity: {pid}")
        places.append({"id": pid, "radix": place.capacity + 1, "weight": multiplier,
            "global": lowerer.net_name("m", pid), "once": place.once,
            "seen_global": lowerer.net_name("seen", pid) if place.once else None})
        multiplier *= place.capacity + 1
    flags_limit = 3 * (1 << len(places))
    assert multiplier < 1_000_000 and flags_limit < 1_000_000
    return {"places": places, "marking_radix_product": multiplier, "outcome_weight": 1 << len(places),
            "channel": "player_common.minerals=marking mixed-radix; vespene=once flags + outcome*2^n"}


def instrument(text, encoding, outcome):
    # Locate the complete generated function and insert only a diagnostic suffix.
    header = "void gf_net_settle () {"
    start = text.index(header) + len(header)
    depth, end = 1, start
    while depth:
        if text[end] == "{":
            depth += 1
        elif text[end] == "}":
            depth -= 1
        end += 1
    body = text[start:end - 1]
    code = [f"    lv_course_flags = {outcome} * {encoding['outcome_weight']};"]
    for i, place in enumerate(encoding["places"]):
        if place["once"]:
            code.append(f"    if ({place['seen_global']}) {{ lv_course_flags += {1 << i}; }}")
    expr = " + ".join(f"{p['global']} * {p['weight']}" for p in encoding["places"])
    code += [f"    PlayerModifyPropertyInt(1, c_playerPropMinerals, c_playerPropOperSetTo, {expr});",
             "    PlayerModifyPropertyInt(1, c_playerPropVespene, c_playerPropOperSetTo, lv_course_flags);"]
    return text[:start] + "\n    int lv_course_flags;" + body + "\n".join(code) + "\n" + text[end - 1:]


def build(map_id, out):
    m = entry(map_id)
    strategy = parse_file(ROOT / m["source"])
    validator = pipeline.validate(strategy, strict=True)
    assert not validator.diagnostics.has_errors
    lowerer = pipeline.lower(strategy, oracle=False, gameover=False)
    original = lowerer.galaxy
    archived = Path(m["map"]).with_suffix(".galaxy")
    assert original == archived.read_text(), "Do not silently instrument a different compiler revision"
    encoding = schema(lowerer)
    text = instrument(original, encoding, lowerer.outcome_global)
    stem = Path(m["source"]).stem + "_telemetry"
    galaxy_path = out / (stem + ".galaxy")
    galaxy_path.write_text(text)
    compiled = pipeline.compile_galaxy(text)
    (out / (stem + ".Triggers.xml")).write_text(compiled.trigger_xml)
    map_path = out / (stem + ".SC2Map")
    packed = pipeline.pack(text, compiled, map_path, base_map=ROOT / m["base_map"])
    spec = json.loads((ROOT / m["marl_spec"]).read_text())
    spec["stem"] = stem
    spec["map"].update(path=str(map_path), file=map_path.name, sha256=digest(map_path))
    spec_path = out / (stem + ".sc2te.json")
    save(spec_path, spec)
    game = TokenGame(lowerer.net)
    visited, queue = {game.initial()}, deque([game.initial()])
    while queue:
        state = queue.popleft()
        successors, truncated = game.successors(state)
        assert not truncated
        for _, _, successor, _, _ in successors:
            if successor not in visited:
                visited.add(successor)
                queue.append(successor)
        assert len(visited) < 50000
    save(out / "formal_states.json", [asdict(s) for s in sorted(visited, key=lambda s: (s.marking, s.seen, s.outcome))])
    save(out / "encoding.json", encoding)
    save(out / "build.json", {"status": "passed", "source": m, "spec": relative(spec_path), "encoding": encoding,
        "formal_complete_states": len(visited), "pack": packed, "map_sha256": digest(map_path),
        "galaxy_sha256": digest(galaxy_path), "strict_diagnostics": [str(d) for d in validator.diagnostics.items],
        "instrumentation_boundary": "Separate derivative; two resource counters overwritten after settle. No telemetry consumed by policy/reward/termination. This does not establish equivalence for arbitrary resource-dependent agents."})
    print(json.dumps({"build": "passed", "map": map_id, "formal_states": len(visited)}), flush=True)


def decoded(common, encoding):
    value, flags = int(common.minerals), int(common.vespene)
    marking = tuple((value // p["weight"]) % p["radix"] for p in encoding["places"])
    return State(marking, flags % encoding["outcome_weight"], flags // encoding["outcome_weight"])


def run(build_path, out, episodes, seed):
    from smac.env.sc2_tactics.stratagem import StratagemTacticsEnv
    from run_scene import snapshot, json_value
    build_info = json.loads((build_path / "build.json").read_text())
    encoding = build_info["encoding"]
    reachable = {State(tuple(s["marking"]), s["seen"], s["outcome"]) for s in json.loads((build_path / "formal_states.json").read_text())}
    spec_path = ROOT / build_info["spec"]
    assert digest(json.loads(spec_path.read_text())["map"]["path"]) == build_info["map_sha256"]
    follower_path = ROOT / "work/repos/StratagemDSL-MARL/examples/plan_follower.py"
    module_spec = importlib.util.spec_from_file_location("course_telemetry_follower", follower_path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    replay_dir = out / "replays"
    replay_dir.mkdir()
    env = None
    episodes_info = []
    try:
        env = StratagemTacticsEnv(str(spec_path), engine="sc2", seed=seed, game_version="4.10", difficulty="1", step_mul=8,
            reward_tuple=False, plan_tracking="on", reward_phase=0.0, obs_plan_phase=False, state_plan_phase=False,
            replay_dir=str(replay_dir), termination="intent")
        follower = module.PlanFollower(env)
        with (out / "steps.jsonl").open("w") as stream:
            for episode in range(episodes):
                env.reset()
                stats = {"episode": episode, "samples": 0, "equal": 0, "mismatch_steps": [], "unreachable_steps": []}
                def record(step, actions=None, reward=None):
                    frame = snapshot(env, episode, step, actions, reward)
                    internal = decoded(env._obs.observation.player_common, encoding)
                    estimated = env.plan.pt.state
                    exact = internal == estimated
                    frame.update(internal_state=asdict(internal), estimated_state=asdict(estimated),
                        telemetry_raw={"minerals": int(env._obs.observation.player_common.minerals), "vespene": int(env._obs.observation.player_common.vespene)},
                        internal_marking={p["id"]: n for p, n in zip(encoding["places"], internal.marking)},
                        exact_state_equal=exact, internal_in_formal_reachability=internal in reachable)
                    stream.write(json.dumps(frame, ensure_ascii=False, default=json_value) + "\n")
                    stats["samples"] += 1
                    stats["equal"] += int(exact)
                    if not exact:
                        stats["mismatch_steps"].append(step)
                    if internal not in reachable:
                        stats["unreachable_steps"].append(step)
                    return frame
                first = record(0)
                for step in range(1, env.episode_limit + 1):
                    actions = follower.act()
                    reward, terminal, info = env.step(actions)
                    if info.get("restart"):
                        raise RuntimeError("SC2 restart is not a valid episode")
                    last = record(step, actions, float(reward))
                    if terminal:
                        break
                else:
                    raise RuntimeError("Environment failed to terminate within limit")
                # Intent can terminate before the map's next one-second poll. Observe
                # a bounded tail without changing the stopped observer or sending orders.
                tail = []
                for _ in range(4):
                    if decoded(env._obs.observation.player_common, encoding).outcome:
                        break
                    env._controller.step(8)
                    env._obs = env._controller.observe()
                    state = decoded(env._obs.observation.player_common, encoding)
                    tail.append({"game_loop": int(env._obs.observation.game_loop), "internal_state": asdict(state),
                        "internal_in_formal_reachability": state in reachable, "observer_not_updated_after_termination": True})
                replay = env._run_config.save_replay(env._controller.save_replay(), replay_dir=str(replay_dir), prefix=f"telemetry_ep{episode}")
                stats.update(outcome=env.last_detail.get("outcome"), steps=step, first_loop=first["game_loop"], final_loop=last["game_loop"],
                    terminal_tail=tail, replay=str(replay), replay_sha256=digest(replay))
                episodes_info.append(stats)
                save(out / "episodes.json", episodes_info)
                stream.flush()
                print(json.dumps(stats), flush=True)
        ping = env._controller.ping()
        return {"status": "completed", "engine": "sc2", "game_version": ping.game_version, "base_build": ping.base_build,
            "episodes": episodes_info, "spec_sha256": digest(spec_path), "telemetry_build": relative(build_path),
            "limits": ["Sparse state sampling, not every intermediate firing.", "Formal reachability over-approximates world guards, not physical behavior.",
                       "Observer runs once per agent step; Galaxy uses events and a periodic poll.", "Diagnostic resource channel not part of any learned-policy experiment."]}
    finally:
        if env is not None:
            env.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build", "run"))
    p.add_argument("--map", choices=("M01", "M03", "M04"))
    p.add_argument("--build", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--episodes", type=int, default=2)
    p.add_argument("--seed", type=int, default=406)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    save(out / "protocol.json", {"id": "S4-INTERNAL-STATE", "mode": args.mode, "map": args.map, "seed": args.seed,
        "created_at": datetime.now(timezone.utc).isoformat(), "command": [sys.executable, *sys.argv], "cwd": str(ROOT),
        "episodes": args.episodes, "budget": "600 env steps/episode; 32 tail game loops; <=2 episodes per map",
        "hypothesis": "Observer state may differ due to periodic poll cadence and sampled event reconstruction; SC2 tokens should belong to formal reachable states",
        "criterion": "Preserve every comparison and all mismatches; no equality required to call the diagnostic experiment completed",
        "engine": "sc2" if args.mode == "run" else "offline compiler", "frozen_maps_modified": False})
    start = time.perf_counter()
    code, report = 0, {"status": "running"}
    try:
        if args.mode == "build":
            if not args.map:
                p.error("build requires --map")
            build(args.map, out)
            report = {"status": "built"}
        else:
            if not args.build:
                p.error("run requires --build")
            if not 1 <= args.episodes <= 2:
                raise ValueError("Diagnostic budget is 1-2 episodes")
            report = run(args.build.resolve(), out, args.episodes, args.seed)
    except Exception:
        code = 1
        report = {"status": "failed", "traceback": traceback.format_exc()}
        print(report["traceback"], file=sys.stderr)
    finally:
        report.update(exit_code=code, wall_seconds=time.perf_counter() - start)
        save(out / "summary.json", report)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
