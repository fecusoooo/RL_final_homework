#!/usr/bin/env python3
"""Aggregate frozen real-run evidence without treating episodes as training seeds.

Reads completed and failed attempts. Wilson intervals describe conditional
within-model episode proportions; paired factor effects use training seeds.
No winner selection, significance claim, or game/model execution occurs here.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]


def wilson(successes: int, total: int):
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [max(0.0, center - half), min(1.0, center + half)]


def moments(values):
    return {"n_training_seeds": len(values), "values": values,
            "mean": statistics.mean(values) if values else None,
            "sample_sd": statistics.stdev(values) if len(values) > 1 else None}


def read_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def reward_frequencies(run: Path) -> dict:
    path = run / "steps.jsonl"
    opener = open
    if not path.exists():
        path, opener = run / "steps.jsonl.gz", gzip.open
    counts = Counter()
    sums = Counter()
    summary = json.loads((run / "summary.json").read_text())
    episode_details = {}
    with opener(path, "rb") as stream:
        for line in stream:
            frame = json.loads(line)
            index, step = frame["episode"], frame["step"]
            by_tag = {unit["tag"]: unit for unit in frame["raw_units"]}
            hp = {force: sum(by_tag[slot["tag"]]["health"] + by_tag[slot["tag"]]["shield"]
                             for slot in frame["slots"]["enemy"]
                             if slot["force"] == force and slot["tag"] in by_tag)
                  for force in ("fake", "real")}
            allied_alive = sum(slot["alive"] for slot in frame["slots"]["agent"])
            if step == 0:
                episode_details[index] = {"episode": index, "previous_hp": hp,
                                          "fake_positive_damage": 0.0, "real_positive_damage": 0.0,
                                          "fake_destroyed_step": None, "real_destroyed_step": None,
                                          "initial_allied_alive": allied_alive}
            evidence = episode_details[index]
            if step:
                for force in ("fake", "real"):
                    evidence[f"{force}_positive_damage"] += max(0.0, evidence["previous_hp"][force] - hp[force])
                    if frame["forces"][force]["alive"] == 0 and evidence[f"{force}_destroyed_step"] is None:
                        evidence[f"{force}_destroyed_step"] = step
            evidence["previous_hp"] = hp
            evidence["final_allied_alive"] = allied_alive
            if frame["step"] == 0:
                continue
            counts["steps"] += 1
            components = frame["reward_components"]
            for field in ("battle_unscaled", "phase_unscaled", "terminal_unscaled", "total"):
                value = float(components[field])
                if not math.isfinite(value):
                    raise ValueError("Nonfinite recorded reward component")
                counts[field] += int(abs(value) > 1e-12)
                sums[field] += value
            counts["estimated_new_phase_entries"] += len(frame["plan_entered"])
    outcomes = {episode["episode"]: episode["outcome"] for episode in summary["episodes"]}
    for index, evidence in episode_details.items():
        evidence["final_hp_plus_shield"] = evidence.pop("previous_hp")
        evidence["outcome"] = outcomes.get(index, "unfinalized_technical_fragment")
        evidence["allied_losses"] = evidence["initial_allied_alive"] - evidence["final_allied_alive"]
        ended_unsuccessfully = evidence["outcome"] in ("failure", "timeout", "draw")
        evidence["fake_destroyed_without_goal"] = bool(ended_unsuccessfully and evidence["fake_destroyed_step"] is not None
                                                       and evidence["real_destroyed_step"] is None)
        evidence["wrong_target_without_real_contact"] = bool(evidence["fake_destroyed_without_goal"]
                                                              and evidence["real_positive_damage"] <= 1e-6)
    if summary["status"] == "completed" and counts["steps"] != sum(episode["steps"] for episode in summary["episodes"]):
        raise ValueError("Raw transition count differs from completed episode records")
    n = counts["steps"]
    return {"steps": n, "nonzero_counts": dict(counts), "sums": dict(sums),
            "nonzero_fractions": {key: counts[key] / n if n else None for key in
                                  ("battle_unscaled", "phase_unscaled", "terminal_unscaled", "total")},
            "goal_alignment": list(episode_details.values()),
            "wrong_target_without_real_contact_episodes": sum(e["wrong_target_without_real_contact"] for e in episode_details.values()),
            "boundary": "Sampled fully observed target HP/slots; unsuccessful completed episodes only. External budget cuts are not classified as exploits; no intent/understanding claim."}


def evaluation_summary(report: dict, analysis: dict | None) -> dict:
    episodes = report["episodes"]
    outcomes = Counter(episode["outcome"] for episode in episodes)
    n = len(episodes)
    successful_steps = [episode["steps"] for episode in episodes if episode["outcome"] == "success"]
    result = {"status": report["status"], "episodes": n, "outcomes": dict(outcomes),
              "success_rate": outcomes["success"] / n if n else None,
              "wilson95_conditional": wilson(outcomes["success"], n),
              "mean_return": statistics.mean(e["reward"] for e in episodes) if n else None,
              "mean_steps": statistics.mean(e["steps"] for e in episodes) if n else None,
              "mean_success_steps": statistics.mean(successful_steps) if successful_steps else None,
              "optimizer_steps": report["optimizer_steps"], "restart_failures": report["restart_failures"],
              "error": report.get("error"), "restore": report.get("restore")}
    if analysis is not None:
        physical = analysis["episodes"]
        if len(physical) != n:
            raise ValueError("Physical/evaluation episode denominator mismatch")
        spec = json.loads(Path(report["scenario"]).read_text())
        controlled = [force["name"] for force in spec["forces"] if force["controlled"]]
        allied_losses = [sum(e["initial_forces"][name]["alive"] - e["final_forces"][name]["alive"]
                             for name in controlled) for e in episodes]
        result["physical"] = {
            "sampled_chain_successes": sum(e["sampled_feint_chain_success"] for e in physical),
            "intact_guard_clearance_episodes": sum(e["first_intact_guard_clearance_step"] is not None for e in physical),
            "real_damage_episodes": sum(e["first_real_damage_step"] is not None for e in physical),
            "real_destroyed_episodes": sum(e["real_destroyed_step"] is not None for e in physical),
            "mean_main_losses": statistics.mean(e["main_losses"] for e in physical) if n else None,
            "mean_allied_losses": statistics.mean(allied_losses) if n else None,
            "mean_guard_losses": statistics.mean(e["guard_losses"] for e in physical) if n else None}
        result["physical_input_sha256"] = analysis["input_sha256"]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    matrix = json.loads((args.matrix / "summary.json").read_text())
    protocol = json.loads(Path(matrix["protocol"]).read_text())
    planned = {job["id"]: job for job in protocol["jobs"]}
    rows = []
    curves = []
    for job in matrix["jobs"]:
        folder = args.matrix / job["id"]
        train = read_json(folder / "train/summary.json")
        evaluate = read_json(folder / "evaluation/summary.json")
        analysis = read_json(folder / "evaluation/analysis.json")
        row = {key: job[key] for key in ("id", "map_id", "variant", "train_seed", "evaluation_seed", "status")}
        row["planned"] = planned[job["id"]]
        if train is not None:
            row["train"] = {key: train.get(key) for key in
                            ("status", "environment_steps", "optimizer_steps", "outcomes", "actor_parameters",
                             "env_info", "wall_seconds", "environment_steps_per_second", "restart_failures", "error")}
            archive = read_json(folder / "train/artifacts.json")
            if archive and train["environment_steps"]:
                row["train"]["reward_frequencies"] = reward_frequencies(Path(archive["raw_directory"]))
            curve_path = folder / "train/learning.jsonl"
            if curve_path.exists():
                with curve_path.open() as stream:
                    for line in stream:
                        item = json.loads(line)
                        if item["kind"] == "episode":
                            curves.append({"id": job["id"], "map_id": job["map_id"], "variant": job["variant"],
                                           "train_seed": job["train_seed"], "environment_steps": item["environment_steps"],
                                           "episode": item["episode"], "return": item["reward"],
                                           "success": int(item["outcome"] == "success"), "outcome": item["outcome"],
                                           "episode_steps": item["steps"], "epsilon": item["epsilon"]})
        if evaluate is not None:
            row["evaluation"] = evaluation_summary(evaluate, analysis)
            archive = read_json(folder / "evaluation/artifacts.json")
            if archive and evaluate["environment_steps"]:
                row["evaluation"]["reward_frequencies"] = reward_frequencies(Path(archive["raw_directory"]))
        rows.append(row)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["map_id"], row["variant"])].append(row)
    aggregate = []
    for (map_id, variant), members in sorted(groups.items()):
        complete = [row for row in members if row["status"] == "completed"]
        aggregate.append({"map_id": map_id, "variant": variant,
                          "planned_training_seeds": [row["train_seed"] for row in members],
                          "incomplete_ids": [row["id"] for row in members if row["status"] != "completed"],
                          "success_rate_across_training_seeds": moments([row["evaluation"]["success_rate"] for row in complete]),
                          "sampled_chain_rate_across_training_seeds": moments([
                              row["evaluation"]["physical"]["sampled_chain_successes"] / row["evaluation"]["episodes"]
                              for row in complete]),
                          "scope": "Equal-weight training seeds; not pooled episodes and not a population significance claim"})
    factors = defaultdict(dict)
    for row in rows:
        cell = row["planned"]
        if row["status"] == "completed" and cell["mixer"] == "qmix":
            key = (bool(cell["obs_plan_phase"]), bool(cell["reward_phase"]))
            factors[(row["map_id"], row["train_seed"])][key] = row["evaluation"]["success_rate"]
    paired = []
    for (map_id, seed), cells in sorted(factors.items()):
        if len(cells) != 4:
            paired.append({"map_id": map_id, "seed": seed, "status": "incomplete_factorial"})
            continue
        a, b, c, d = (cells[key] for key in ((False, False), (True, False), (False, True), (True, True)))
        paired.append({"map_id": map_id, "seed": seed, "status": "complete",
                       "obs_effect_without_reward": b - a, "obs_effect_with_reward": d - c,
                       "reward_effect_without_obs": c - a, "reward_effect_with_obs": d - b,
                       "interaction": d - b - c + a})
    result = {"matrix": str(args.matrix.resolve()), "matrix_status": matrix["status"], "runs": rows,
              "groups": aggregate, "paired_factor_effects": paired,
              "limitations": ["Three training seeds support descriptive variability, not a broad significance claim.",
                              "Wilson intervals condition on the fixed trained model; respawn episodes share a game stream and may be dependent.",
                              "A sampled physical chain is a behavior metric, not strategic understanding.",
                              "Nonzero dense/phase/terminal rewards are separate; positive return is not task success.",
                              "Failed attempts remain in runs/incomplete_ids; summaries of completed runs do not turn an incomplete matrix into acceptance."]}
    (output / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    with (output / "learning-curves.csv").open("w") as stream:
        fields = ["id", "map_id", "variant", "train_seed", "environment_steps", "episode", "return", "success", "outcome", "episode_steps", "epsilon"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(curves)
    with (output / "per-seed.csv").open("w") as stream:
        fields = ["map", "variant", "train_seed", "status", "eval_episodes", "successes", "failures", "timeouts", "success_rate", "wilson95_low", "wilson95_high", "mean_return", "mean_steps", "mean_success_steps", "sampled_chain_successes", "mean_main_losses", "mean_allied_losses", "wrong_target_episodes"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            evaluation = row.get("evaluation", {})
            outcomes = evaluation.get("outcomes", {})
            interval = evaluation.get("wilson95_conditional") or [None, None]
            physical = evaluation.get("physical", {})
            writer.writerow({"map": row["map_id"], "variant": row["variant"], "train_seed": row["train_seed"],
                             "status": row["status"], "eval_episodes": evaluation.get("episodes"),
                             "successes": outcomes.get("success", 0), "failures": outcomes.get("failure", 0),
                             "timeouts": outcomes.get("timeout", 0), "success_rate": evaluation.get("success_rate"),
                             "wilson95_low": interval[0], "wilson95_high": interval[1],
                             "mean_return": evaluation.get("mean_return"), "mean_steps": evaluation.get("mean_steps"),
                             "mean_success_steps": evaluation.get("mean_success_steps"),
                             "sampled_chain_successes": physical.get("sampled_chain_successes"),
                             "mean_main_losses": physical.get("mean_main_losses"),
                             "mean_allied_losses": physical.get("mean_allied_losses"),
                             "wrong_target_episodes": evaluation.get("reward_frequencies", {}).get("wrong_target_without_real_contact_episodes")})
    print(json.dumps({"matrix_status": matrix["status"], "runs": len(rows), "groups": len(aggregate),
                      "paired_factor_rows": len(paired), "learning_curve_rows": len(curves), "output": str(output)}))


if __name__ == "__main__":
    main()
