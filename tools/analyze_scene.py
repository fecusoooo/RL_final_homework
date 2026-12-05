#!/usr/bin/env python3
"""Derive small, auditable scene metrics from saved real SC2 observations.

No game is run. Coverage and target damage use raw unit positions/health, while
Petri counters remain explicitly labelled as plan-tracker estimates.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    summary = json.loads((args.run / "summary.json").read_text(encoding="utf-8"))
    spec = json.loads(Path(summary["scenario"]).read_text(encoding="utf-8"))
    coverage = next(region for region in spec["regions"] if region["name"] == "defense_zone")
    cx, cy = coverage["center"]
    radius_squared = coverage["radius"] ** 2
    episodes = {}
    with (args.run / "steps.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            frame = json.loads(line)
            index, step = frame["episode"], frame["step"]
            evidence = episodes.setdefault(index, {"episode": index, "first_enter_events": {},
                "first_intact_guard_clearance_step": None, "first_real_damage_step": None,
                "real_destroyed_step": None, "first_damage_guard_state": None,
                "estimated_marking_ranges": {}, "estimated_transitions": []})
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
            if len(guards) == 6 and inside == 0 and evidence["first_intact_guard_clearance_step"] is None:
                evidence["first_intact_guard_clearance_step"] = step
            hp = real["health"] + real["shield"] if real else 0.0
            if hp < evidence["initial_real_hp_plus_shield"] - 1e-6 and evidence["first_real_damage_step"] is None:
                evidence["first_real_damage_step"] = step
                evidence["first_damage_guard_state"] = {"alive": len(guards), "inside_coverage": inside,
                                                       "main_alive": frame["forces"]["main"]["alive"]}
            if frame["forces"]["real"]["alive"] == 0 and evidence["real_destroyed_step"] is None:
                evidence["real_destroyed_step"] = step
            for event in frame["events"]:
                if event.get("event") == "enter":
                    evidence["first_enter_events"].setdefault(f"{event['force']}:{event['region']}", step)
            for name, value in frame["estimated_marking"].items():
                bounds = evidence["estimated_marking_ranges"].setdefault(name, {"min": value, "max": value})
                bounds["min"], bounds["max"] = min(bounds["min"], value), max(bounds["max"], value)
            for transition in frame["estimated_plan_fired"]:
                evidence["estimated_transitions"].append({"step": step, "transition": transition})
    for episode in summary["episodes"]:
        evidence = episodes[episode["episode"]]
        evidence["outcome"] = episode["outcome"]
        clear, hit = evidence["first_intact_guard_clearance_step"], evidence["first_real_damage_step"]
        evidence["hit_after_intact_clearance"] = clear is not None and hit is not None and clear <= hit
    output = {"run": str(args.run), "engine": summary["engine"], "policy": summary["policy"],
              "map_sha256": summary["map_sha256"], "outcomes": summary["outcomes"],
              "episodes": [episodes[index] for index in sorted(episodes)],
              "boundary": "Raw sampled-state evidence for these scripted episodes; estimated markings are not game-internal values, and finite policy controls do not prove universal necessity."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "outcomes": output["outcomes"],
                      "hit_after_intact_clearance": [item["hit_after_intact_clearance"] for item in output["episodes"]]}))


if __name__ == "__main__":
    main()
