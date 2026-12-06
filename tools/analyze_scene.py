#!/usr/bin/env python3
"""Derive small, auditable scene metrics from saved real SC2 observations.

No game is run. Coverage and target damage use raw unit positions/health, while
Petri counters remain explicitly labelled as plan-tracker estimates.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path


def analyze_run(run: Path) -> dict:
    """Analyze saved fully observed scene records without starting a game.

    Event counts are tracker-derived, plan markings are estimates, and positions
    and health are sampled raw fields. None is a native Galaxy event stream.
    """
    run = Path(run)
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    spec = json.loads(Path(summary["scenario"]).read_text(encoding="utf-8"))
    coverage = next(region for region in spec["regions"] if region["name"] == "defense_zone")
    expected_guards = next(force["count"] for force in spec["forces"] if force["name"] == "defenders")
    cx, cy = coverage["center"]
    radius_squared = coverage["radius"] ** 2
    episodes = {}
    trace_path = run / "steps.jsonl"
    compressed = not trace_path.exists()
    if compressed:
        trace_path = run / "steps.jsonl.gz"
    trace_hash = hashlib.sha256()
    opener = gzip.open if compressed else open
    with opener(trace_path, "rb") as stream:
        for line in stream:
            trace_hash.update(line)
            frame = json.loads(line)
            index, step = frame["episode"], frame["step"]
            evidence = episodes.setdefault(index, {"episode": index, "first_enter_events": {},
                "first_intact_guard_clearance_step": None, "first_real_damage_step": None,
                "real_destroyed_step": None, "first_damage_guard_state": None,
                "estimated_marking_ranges": {}, "estimated_transitions": [],
                "sampled_steps": 0, "nonzero_reward_steps": 0, "observed_return": 0.0,
                "tracker_event_counts": {}})
            by_tag = {unit["tag"]: unit for unit in frame["raw_units"]}
            enemy_slots = frame["slots"]["enemy"]
            real_tag = next(slot["tag"] for slot in enemy_slots if slot["force"] == "real")
            real = by_tag.get(real_tag)
            guards = [by_tag[slot["tag"]] for slot in enemy_slots
                      if slot["force"] == "defenders" and slot["alive"] and slot["tag"] in by_tag]
            inside = sum((unit["x"] - cx) ** 2 + (unit["y"] - cy) ** 2 <= radius_squared for unit in guards)
            if step == 0:
                if real is None:
                    raise ValueError(f"episode {index}: no initial real target in raw observation")
                evidence["initial_real_hp_plus_shield"] = real["health"] + real["shield"]
                evidence["initial_real_xy"] = [real["x"], real["y"]]
                evidence["initial_main_alive"] = frame["forces"]["main"]["alive"]
            else:
                reward = float(frame["reward"])
                evidence["sampled_steps"] += 1
                evidence["nonzero_reward_steps"] += int(abs(reward) > 1e-12)
                evidence["observed_return"] += reward
            if len(guards) == expected_guards and inside == 0 and evidence["first_intact_guard_clearance_step"] is None:
                evidence["first_intact_guard_clearance_step"] = step
            hp = real["health"] + real["shield"] if real else 0.0
            if hp < evidence["initial_real_hp_plus_shield"] - 1e-6 and evidence["first_real_damage_step"] is None:
                evidence["first_real_damage_step"] = step
                evidence["first_damage_guard_state"] = {"alive": len(guards), "inside_coverage": inside,
                                                       "main_alive": frame["forces"]["main"]["alive"]}
            if frame["forces"]["real"]["alive"] == 0 and evidence["real_destroyed_step"] is None:
                evidence["real_destroyed_step"] = step
            for event in frame["events"]:
                key = f"{event.get('event')}:{event.get('force')}:{event.get('region')}"
                counts = evidence["tracker_event_counts"]
                counts[key] = counts.get(key, 0) + 1
                if event.get("event") == "enter":
                    evidence["first_enter_events"].setdefault(f"{event['force']}:{event['region']}", step)
            for name, value in frame["estimated_marking"].items():
                bounds = evidence["estimated_marking_ranges"].setdefault(name, {"min": value, "max": value})
                bounds["min"], bounds["max"] = min(bounds["min"], value), max(bounds["max"], value)
            for transition in frame["estimated_plan_fired"]:
                evidence["estimated_transitions"].append({"step": step, "transition": transition})
            evidence["final_main_alive"] = frame["forces"]["main"]["alive"]
            evidence["final_guard_alive"] = len(guards)
            evidence["final_real_hp_plus_shield"] = hp
    for episode in summary["episodes"]:
        evidence = episodes[episode["episode"]]
        evidence["outcome"] = episode["outcome"]
        clear, hit = evidence["first_intact_guard_clearance_step"], evidence["first_real_damage_step"]
        evidence["hit_after_intact_clearance"] = clear is not None and hit is not None and clear <= hit
        lure = evidence["first_enter_events"].get("decoy:feint_zone")
        at_hit = evidence["first_damage_guard_state"]
        evidence["sampled_feint_chain_success"] = bool(
            episode["outcome"] == "success" and lure is not None and clear is not None and hit is not None
            and lure <= clear <= hit and at_hit and at_hit["alive"] == expected_guards
            and at_hit["inside_coverage"] == 0 and at_hit["main_alive"] > 0)
        n = evidence["sampled_steps"]
        evidence["nonzero_reward_fraction"] = evidence["nonzero_reward_steps"] / n if n else 0.0
        evidence["main_losses"] = evidence["initial_main_alive"] - evidence["final_main_alive"]
        evidence["guard_losses"] = expected_guards - evidence["final_guard_alive"]
    return {"run": str(run), "engine": summary["engine"], "policy": summary["policy"],
            "map_sha256": summary["map_sha256"], "outcomes": summary["outcomes"],
            "episodes": [episodes[index] for index in sorted(episodes)],
            "analysis_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "input_sha256": {"summary.json": hashlib.sha256((run / "summary.json").read_bytes()).hexdigest(),
                             "steps.jsonl": trace_hash.hexdigest()},
            "boundary": "Frozen fog=false scene records: sampled unit fields and tracker-derived events, not native events or internal tokens. Chain success is a defined behavioral metric, not strategic understanding or universal necessity."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = analyze_run(args.run)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "outcomes": output["outcomes"],
                      "hit_after_intact_clearance": [item["hit_after_intact_clearance"] for item in output["episodes"]]}))


if __name__ == "__main__":
    main()
