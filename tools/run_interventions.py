#!/usr/bin/env python3
"""Bounded real-SC2 scripted interventions; never an RL or oracle substitute."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import importlib.util
import math
from pathlib import Path
import shutil
import struct
import sys
import time
import traceback
import json

import numpy as np
from run_scene import ROOT, StratagemTacticsEnv, json_value, save_json, sha256, snapshot
from analyze_scene import analyze_run
from stage6_release import authorize_held_out


def emit(stream, value):
    stream.write(json.dumps(value, default=json_value, ensure_ascii=False) + "\n")
    stream.flush()


def physical(frame, regions, initial_guard_tags):
    units = {u["tag"]: u for u in frame["raw_units"]}
    guards = [units[tag] for tag in initial_guard_tags if tag in units and units[tag]["health"] > 0]
    region = regions["defense_zone"]
    def inside(unit, area):
        return (unit["x"] - area["center"][0]) ** 2 + (unit["y"] - area["center"][1]) ** 2 <= area["radius"] ** 2
    return {
        "intact_clear": len(guards) == len(initial_guard_tags) and not any(inside(u, region) for u in guards),
        "guard_alive": len(guards), "guard_inside": sum(inside(u, region) for u in guards),
        "inside": {f"{force}:{name}": any(s["force"] == force and s["alive"] and s["tag"] in units and inside(units[s["tag"]], area)
                    for s in frame["slots"]["agent"]) for force in ("decoy", "relay") for name, area in regions.items()},
    }


class Intervention:
    def __init__(self, env, name, follower_class, seed, wait):
        self.env, self.name = env, name
        self.index = {name: i for i, name in enumerate(env.get_action_names())}
        self.rng = np.random.default_rng(seed)
        self.follower = follower_class(env) if name in ("plan", "early_main", "physical_clear_control", "single_feint") else None
        self.stage = "rally" if name == "single_signal_assault" else "feint"
        self.stimulated_step = None
        self.release_step = None
        self.release_reason = None
        self.wait = wait

    def act(self, available, facts, observed_step):
        # Random deliberately never accesses facts, roles, plan or any phase.
        if self.name == "random":
            return [int(self.rng.choice(np.flatnonzero(mask))) for mask in available], {"uniform_each_step": True}
        base = self.follower.act() if self.follower else [0 if mask[0] else 1 for mask in available]
        if self.name == "single_signal_assault":
            if self.stage == "rally" and facts["inside"]["decoy:rally_zone"]:
                self.stage = "feint"
            if self.stage == "feint" and facts["inside"]["decoy:feint_zone"]:
                self.stage, self.stimulated_step = "escape", observed_step
        if self.name == "single_feint":
            if self.stage == "feint" and facts["inside"]["decoy:feint_zone"]:
                self.stage, self.stimulated_step = "return", observed_step
            if self.stage == "return" and facts["inside"]["decoy:rally_zone"]:
                self.stage = "stop"
        if self.name in ("single_signal_assault", "physical_clear_control", "single_feint") and self.release_step is None:
            timed = self.name == "single_signal_assault" and self.stimulated_step is not None and observed_step - self.stimulated_step >= self.wait
            if facts["intact_clear"] or timed:
                self.release_step = observed_step + 1
                self.release_reason = "intact_physical_clear" if facts["intact_clear"] else "32_steps_after_actual_feint_entry"
        requested = []
        for i, (slot, mask) in enumerate(zip(self.env.tracker.slots("agent"), available)):
            wanted = None
            if self.name in ("direct", "false_target"):
                wanted = "attack_force:" + ("fake" if self.name == "false_target" else "real") if slot.force == "main" else "stop"
            elif self.name == "early_main" and slot.force == "main":
                wanted = "attack_force:real"
            elif self.name in ("single_signal_assault", "physical_clear_control", "single_feint"):
                if slot.force == "main":
                    wanted = "attack_force:real" if self.release_step is not None else "stop"
                elif self.name == "single_signal_assault":
                    wanted = "stop" if slot.force == "relay" else "move_to:" + {"rally": "rally_zone", "feint": "feint_zone", "escape": "escape_zone"}[self.stage]
                elif self.name == "single_feint" and slot.force == "decoy":
                    wanted = {"feint": "move_to:feint_zone", "return": "move_to:rally_zone", "stop": "stop"}[self.stage]
            requested.append(wanted)
            if wanted is not None:
                candidate = self.index[wanted]
                base[i] = candidate if mask[candidate] else (0 if mask[0] else 1)
        return base, {"requested_overrides": requested, "decoy_stage": self.stage,
                      "actual_stimulation_step": self.stimulated_step, "main_release_step": self.release_step,
                      "main_release_reason": self.release_reason, "physical_pre_action": facts}


def snapshot_sources(out):
    sources = {}
    paths = {Path(__file__).resolve(), ROOT / "tools/run_scene.py", ROOT / "tools/analyze_scene.py"}
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if file:
            path = Path(file).resolve()
            if path.suffix == ".py" and (str(ROOT / "work/repos") in str(path) or getattr(module, "__name__", "") in ("pysc2", "numpy")):
                paths.add(path)
    for path in sorted(paths):
        digest = sha256(path)
        destination = out / "sources" / (digest + ".py")
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(path, destination)
        sources[str(path)] = {"sha256": digest, "snapshot": str(destination)}
    return sources


def run_stream(entry, policy, count, seed, policy_index, cfg, raw, curated, deadline, follower_class):
    ident = f"{entry['id']}-{policy}-{seed}"
    out, small = raw / ident, curated / ident
    out.mkdir(parents=True, exist_ok=False)
    small.mkdir(parents=True, exist_ok=False)
    replay_dir = out / "replays"
    replay_dir.mkdir()
    report = {"id": ident, "status": "running", "engine": "sc2", "policy": policy,
              "map_id": entry["id"], "scenario": str((ROOT / entry["marl_spec"]).resolve()),
              "map_sha256": sha256(ROOT / entry["map"]), "spec_sha256": sha256(ROOT / entry["marl_spec"]),
              "seed": seed, "requested_episodes": count, "episodes": [], "attempts": [], "outcomes": {},
              "replays": [], "failures": [], "env_flags": cfg["env"], "reset_mode": "respawn",
              "formal_rl_training": False, "oracle": False, "fog": False,
              "reward_recombination_checks": 0, "maximum_recombination_error": 0.0}
    save_json(out / "summary.json", report)
    env = None
    started = time.monotonic()
    stream_id, saved_streams = 0, set()
    def save_replay(reason):
        if stream_id in saved_streams:
            return
        saved_streams.add(stream_id)
        record = {"stream": stream_id, "reason": reason}
        try:
            replay = Path(env._run_config.save_replay(env._controller.save_replay(), replay_dir=str(replay_dir), prefix=f"{ident}-stream{stream_id}"))
            record.update(path=str(replay), sha256=sha256(replay))
        except Exception:
            record["error"] = traceback.format_exc()
        report["replays"].append(record)
    try:
        assert report["map_sha256"] == entry["map_sha256"]
        assert report["spec_sha256"] == entry["marl_spec_sha256"]
        env = StratagemTacticsEnv(report["scenario"], seed=seed, episode_limit=cfg["episode_limit"], replay_dir=str(replay_dir), **cfg["env"])
        if env.spec.gameover or env.spec.raw["map"].get("oracle", False):
            raise ValueError("Requires original respawn non-oracle map")
        original_restart = env.full_restart
        def recorded_restart():
            nonlocal stream_id
            save_replay("before_technical_restart")
            report["failures"].append({"kind": "technical_restart", "stream": stream_id})
            stream_id += 1
            original_restart()
        env.full_restart = recorded_restart
        regions = {r["name"]: r for r in env.spec.raw["regions"]}
        previous_tags = set()
        with (out / "steps.jsonl").open("w") as trace, (out / "episodes.jsonl").open("w") as episodes, gzip.open(out / "observations.pb.gz", "wb") as protobuf:
            def record(frame):
                emit(trace, frame)
                data = env._obs.SerializeToString()
                protobuf.write(struct.pack("<I", len(data)))
                protobuf.write(data)
            for episode in range(count):
                if time.monotonic() >= deadline:
                    report["status"] = "budget_exhausted"
                    break
                attempt = {"episode": episode, "status": "resetting", "stream": stream_id}
                report["attempts"].append(attempt)
                restarts = env.get_stats()["restarts"]
                obs, state = env.reset()
                if env.get_stats()["restarts"] != restarts:
                    raise RuntimeError("Technical restart during reset; no normal outcome recorded")
                ping = env._controller.ping()
                report.update(actual_game_version=ping.game_version, actual_base_build=ping.base_build, env_info=env.get_env_info(), action_names=env.get_action_names())
                if episode == 0:
                    report["runtime_sources"] = snapshot_sources(raw)
                    report["module_paths"] = {name: str(Path(mod.__file__).resolve()) for name, mod in list(sys.modules.items())
                                              if getattr(mod, "__file__", None) and (name.startswith(("smac", "pysc2", "stratagemdsl")))}
                frame = snapshot(env, episode, 0)
                initial = frame
                initial_guard_tags = {s["tag"] for s in frame["slots"]["enemy"] if s["force"] == "defenders"}
                tags = {u["tag"] for u in frame["raw_units"]}
                for force in env.spec.forces:
                    if force.initial and frame["forces"][force.name]["alive"] != force.count:
                        raise RuntimeError(f"Incomplete initial force {force.name}")
                frame.update(initial=True, obs=obs, state=state, avail_actions=env.get_avail_actions(), reward_components=None, plan_entered=[])
                record(frame)
                rng_seed = seed * 100000 + int(entry["id"][1:]) * 1000 + policy_index * 100 + episode
                intervention = Intervention(env, policy, follower_class, rng_seed, cfg["stimulation_wait_steps"])
                attempt.update(status="running", policy_rng_seed=rng_seed, initial_game_loop=frame["game_loop"])
                total, event_counts = 0.0, Counter()
                terminated = False
                for step in range(1, cfg["episode_limit"] + 1):
                    if time.monotonic() >= deadline:
                        attempt["status"] = "budget_truncated"
                        break
                    available = env.get_avail_actions()
                    pre_obs, pre_state = env.get_obs(), env.get_state()
                    facts = physical(frame, regions, initial_guard_tags)
                    actions, decision = intervention.act(available, facts, step - 1)
                    if not all(available[i][a] for i, a in enumerate(actions)):
                        raise RuntimeError("Policy produced illegal action")
                    reward, terminated, info = env.step(actions)
                    if info.get("restart"):
                        attempt.update(status="technical_restart", returned_info=info)
                        raise RuntimeError("Technical full_restart is not a task outcome")
                    parts = dict(env.last_detail["reward_components"])
                    reconstructed = sum(parts[k] for k in ("battle_unscaled", "phase_unscaled", "terminal_unscaled")) / parts["scale_divisor"]
                    error = max(abs(reconstructed - float(reward)), abs(parts["total"] - float(reward)))
                    report["maximum_recombination_error"] = max(report["maximum_recombination_error"], error)
                    report["reward_recombination_checks"] += 1
                    if not math.isclose(reconstructed, float(reward), rel_tol=1e-10, abs_tol=1e-10) or error > 1e-9:
                        raise RuntimeError(f"Reward recombination mismatch {parts} vs {reward}")
                    total += float(reward)
                    frame = snapshot(env, episode, step, actions, float(reward))
                    frame.update(initial=False, pre_action_obs=pre_obs, pre_action_state=pre_state, avail_actions=available,
                                 reward_components=parts, plan_entered=env.last_detail.get("plan_entered", []),
                                 intervention=decision, terminated=terminated, step_info=info, stream=stream_id)
                    record(frame)
                    for event in frame["events"]:
                        event_counts[f"{event.get('event')}:{event.get('force')}:{event.get('region')}"] += 1
                    attempt.update(steps=step, final_game_loop=frame["game_loop"], reward=total)
                    if terminated:
                        break
                if not terminated:
                    report["status"] = "budget_exhausted"
                    break
                result = {"episode": episode, "stream": stream_id, "outcome": frame["outcome"], "steps": step, "reward": total,
                          "initial_game_loop": initial["game_loop"], "final_game_loop": frame["game_loop"],
                          "initial_tags": sorted(tags), "overlap_with_previous_initial_tags": sorted(tags & previous_tags),
                          "initial_forces": initial["forces"], "final_forces": frame["forces"], "event_counts": dict(event_counts),
                          "policy_rng_seed": rng_seed, "final_intervention": decision, "env_stats": env.get_stats(), "reset_mode": "respawn"}
                attempt["status"] = "completed"
                report["episodes"].append(result)
                emit(episodes, result)
                save_json(out / "summary.json", report)
                print(json.dumps({"id": ident, "episode": episode, "outcome": frame["outcome"], "steps": step}), flush=True)
                previous_tags = tags
            else:
                report["status"] = "completed"
    except Exception:
        report["status"] = "failed"
        report["failures"].append({"kind": "exception", "traceback": traceback.format_exc()})
        print(traceback.format_exc(), file=sys.stderr, flush=True)
    finally:
        if env is not None:
            if getattr(env, "_controller", None) is not None:
                save_replay("stream_end")
            try:
                env.close()
            except Exception:
                report["failures"].append({"kind": "close", "traceback": traceback.format_exc()})
                report["status"] = "failed"
            report["env_stats"] = env.get_stats()
        report["outcomes"] = dict(Counter(ep["outcome"] for ep in report["episodes"]))
        report["wall_seconds"] = time.monotonic() - started
        save_json(out / "summary.json", report)
        save_json(small / "summary.json", report)
    return report


def rate(n, d):
    # Descriptive Wilson interval only; respawns/steps are not independent trials.
    if not d:
        return {"numerator": n, "denominator": d, "fraction": None, "wilson95_descriptive": None}
    p, z = n / d, 1.959963984540054
    center = (p + z*z/(2*d)) / (1 + z*z/d)
    half = z * math.sqrt(p*(1-p)/d + z*z/(4*d*d)) / (1 + z*z/d)
    return {"numerator": n, "denominator": d, "fraction": p, "wilson95_descriptive": [center-half, center+half]}


def analyze_matrix(raw, curated, reports):
    grouped = defaultdict(list)
    for report in reports:
        out = raw / report["id"]
        if not report["episodes"]:
            continue
        metrics = analyze_run(out)
        completed = {ep["episode"] for ep in report["episodes"]}
        extra = {}
        previous_fake = {}
        with (out / "steps.jsonl").open() as source:
            for line in source:
                frame = json.loads(line)
                ep = frame["episode"]
                if ep not in completed:
                    continue
                row = extra.setdefault(ep, {"battle_nonzero_steps": 0, "phase_nonzero_steps": 0, "terminal_nonzero_steps": 0,
                                          "plan_entered_count": 0, "fake_positive_damage": 0.0, "fake_destroyed_step": None,
                                          "component_totals_unscaled": {"battle": 0.0, "phase": 0.0, "terminal": 0.0}})
                units = {u["tag"]: u for u in frame["raw_units"]}
                tag = next(s["tag"] for s in frame["slots"]["enemy"] if s["force"] == "fake")
                unit = units.get(tag)
                hp = unit["health"] + unit["shield"] if unit else 0.0
                if frame["step"] == 0:
                    row["initial_fake_hp_plus_shield"] = hp
                else:
                    row["fake_positive_damage"] += max(0.0, previous_fake[ep] - hp)
                    parts = frame["reward_components"]
                    for name in ("battle", "phase", "terminal"):
                        value = parts[name + "_unscaled"]
                        row[name + "_nonzero_steps"] += int(abs(value) > 1e-12)
                        row["component_totals_unscaled"][name] += value
                    row["plan_entered_count"] += len(frame["plan_entered"])
                previous_fake[ep] = hp
                row["final_fake_hp_plus_shield"] = hp
                if frame["forces"]["fake"]["alive"] == 0 and row["fake_destroyed_step"] is None:
                    row["fake_destroyed_step"] = frame["step"]
        for row in metrics["episodes"]:
            if row["episode"] not in completed:
                continue
            row.update(extra[row["episode"]])
            row.update(seed=report["seed"], run_id=report["id"])
            counts = row["tracker_event_counts"]
            row["decoy_rally_entries"] = counts.get("enter:decoy:rally_zone", 0)
            row["relay_escape_entries"] = counts.get("enter:relay:escape_zone", 0)
            row["decoy_feint_entries"] = counts.get("enter:decoy:feint_zone", 0)
            row["both_signals_observed"] = row["decoy_rally_entries"] > 0 and row["relay_escape_entries"] > 0
            row["exactly_decoy_signal_observed"] = row["decoy_rally_entries"] > 0 and row["relay_escape_entries"] == 0
            row["fake_destroyed_without_real"] = row["fake_destroyed_step"] is not None and row["real_destroyed_step"] is None
            grouped[(report["map_id"], report["policy"])].append(row)
        save_json(curated / report["id"] / "metrics.json", metrics)
    groups = []
    for (map_id, policy), rows in grouped.items():
        n = len(rows)
        predicates = {
            "success": lambda r: r["outcome"] == "success", "feint_entry": lambda r: r["decoy_feint_entries"] > 0,
            "decoy_signal": lambda r: r["decoy_rally_entries"] > 0, "relay_signal": lambda r: r["relay_escape_entries"] > 0,
            "both_signals": lambda r: r["both_signals_observed"], "exactly_decoy_signal": lambda r: r["exactly_decoy_signal_observed"],
            "exactly_one_feint": lambda r: r["decoy_feint_entries"] == 1,
            "intact_clear": lambda r: r["first_intact_guard_clearance_step"] is not None,
            "real_first_hit": lambda r: r["first_real_damage_step"] is not None,
            "real_destroyed": lambda r: r["real_destroyed_step"] is not None,
            "strict_chain": lambda r: r["sampled_feint_chain_success"],
            "fake_damaged": lambda r: r["fake_positive_damage"] > 1e-6,
            "fake_destroyed": lambda r: r["fake_destroyed_step"] is not None,
            "fake_without_real": lambda r: r["fake_destroyed_without_real"],
        }
        rates = {name: rate(sum(bool(predicate(r)) for r in rows), n) for name, predicate in predicates.items()}
        steps = sum(r["sampled_steps"] for r in rows)
        for field in ("nonzero_reward_steps", "battle_nonzero_steps", "phase_nonzero_steps", "terminal_nonzero_steps"):
            rates[field] = rate(sum(r[field] for r in rows), steps)
        for numerator, denominator in (("intact_clear", "feint_entry"), ("real_first_hit", "intact_clear"), ("strict_chain", "real_first_hit")):
            selected = [r for r in rows if predicates[denominator](r)]
            rates[numerator + "_given_" + denominator] = rate(sum(predicates[numerator](r) for r in selected), len(selected))
        groups.append({"map": map_id, "policy": policy, "episodes": n, "outcomes": dict(Counter(r["outcome"] for r in rows)),
                       "rates": rates, "returns": [r["observed_return"] for r in rows], "per_episode": rows})
    summary = {"groups": groups, "completed_episodes": sum(len(rows) for rows in grouped.values()),
               "boundary": "Sampled raw physical metrics and tracker-derived events, not native Galaxy counters. Descriptive Wilson intervals ignore within-stream dependence and are NOT independent-replicate inference. Only three engine seeds; four random respawns per seed are correlated. Steps are correlated. These are scripted policies, not learning or universal necessity."}
    save_json(curated / "aggregate.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/stage6/scenes.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--maps", nargs="+")
    parser.add_argument("--held-out-release", type=Path, help="Verified complete frozen M01 model set")
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    maps = args.maps or cfg["maps"]
    release_record = None
    if "M05" in maps:
        release = authorize_held_out(args.held_out_release)
        frozen = json.loads((ROOT / release["frozen_configuration"]).read_text())
        if maps != ["M05"] or cfg != json.loads((ROOT / frozen["scene_configuration"]).read_text()):
            raise ValueError("Held-out scripted seeds/counts/configuration differ from the frozen schedule")
        release_record = {"path": str(args.held_out_release.resolve()), "sha256": sha256(args.held_out_release)}
    elif args.held_out_release is not None:
        parser.error("A held-out release is used only for M05")
    manifest = json.loads((ROOT / "maps/manifest.json").read_text())
    entries = {entry["id"]: entry for entry in manifest["map_entries"]}
    if any(name not in entries for name in maps):
        parser.error("Unknown map")
    raw, curated = args.raw.resolve(), args.output.resolve()
    if args.analyze_only:
        reports = [json.loads(path.read_text()) for path in sorted(raw.glob("*/summary.json"))]
        analyze_matrix(raw, curated, reports)
        return 0
    raw.mkdir(parents=True, exist_ok=False)
    curated.mkdir(parents=True, exist_ok=False)
    source = ROOT / "work/repos/StratagemDSL-MARL/examples/plan_follower.py"
    module_spec = importlib.util.spec_from_file_location("course_upstream_plan_follower", source)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    matrix = []
    for map_id in maps:
        policies = {**cfg["policies"], **cfg["map_policies"].get(map_id, {})}
        for policy_index, (policy, count) in enumerate(policies.items()):
            for seed in cfg["engine_seeds"]:
                matrix.append((map_id, policy, count, seed, policy_index))
    protocol = {"started_at": datetime.now(timezone.utc).isoformat(), "cwd": str(Path.cwd()),
                "command": [sys.executable, *sys.argv], "config": cfg, "selected_maps": maps,
                "config_sha256": sha256(args.config), "manifest_sha256": sha256(ROOT / "maps/manifest.json"),
                "matrix": matrix, "planned_episodes": sum(item[2] for item in matrix),
                "policy_source": {"path": str(source), "sha256": sha256(source)},
                "sources": snapshot_sources(raw), "held_out_release": release_record,
                "protobuf_format": "gzip stream of little-endian uint32 byte length then serialized ResponseObservation, same order as steps.jsonl",
                "replay_scope": "One accumulated replay per SC2 stream, episode loop ranges in summaries. Technical restart closes previous stream; replay-save errors retained.",
                "initial_frame": "step0 has no transition reward; excluded from all reward step denominators"}
    copied = raw / "sources" / (sha256(source) + ".py")
    shutil.copyfile(source, copied)
    protocol["policy_source"]["snapshot"] = str(copied)
    save_json(curated / "protocol.json", protocol)
    save_json(raw / "protocol.json", protocol)
    started = time.monotonic()
    deadline = started + cfg["wall_cap_seconds"]
    reports = []
    for map_id, policy, count, seed, index in matrix:
        if time.monotonic() >= deadline:
            break
        reports.append(run_stream(entries[map_id], policy, count, seed, index, cfg, raw, curated, deadline, module.PlanFollower))
    result = {"status": "completed" if len(reports) == len(matrix) and all(r["status"] == "completed" for r in reports) else "partial_or_failed",
              "wall_seconds": time.monotonic() - started, "planned_episodes": protocol["planned_episodes"],
              "completed_episodes": sum(len(r["episodes"]) for r in reports),
              "streams": [{"id": r["id"], "status": r["status"], "outcomes": r["outcomes"], "failures": r["failures"]} for r in reports],
              "not_started": matrix[len(reports):], "reward_recombination_checks": sum(r["reward_recombination_checks"] for r in reports),
              "maximum_recombination_error": max((r["maximum_recombination_error"] for r in reports), default=0)}
    save_json(curated / "execution.json", result)
    try:
        analyze_matrix(raw, curated, reports)
    except Exception:
        result["analysis_error"] = traceback.format_exc()
        save_json(curated / "execution.json", result)
        raise
    index = {str(path): {"bytes": path.stat().st_size, "sha256": sha256(path)} for path in sorted(raw.rglob("*")) if path.is_file()}
    save_json(curated / "raw-hashes.json", index)
    print(json.dumps(result), flush=True)
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
