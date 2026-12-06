#!/usr/bin/env python3
"""Analyze actual frozen-model evaluations; never pool reproduction episodes."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics

from analyze_scene import analyze_run
from analyze_stage6_matrix import evaluation_summary, moments, read_json, reward_frequencies

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluation", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    execution = json.loads((args.evaluation / "summary.json").read_text())
    release = json.loads((ROOT / execution["release"]).read_text())
    matrix_path = ROOT / release["matrix_summary"]
    matrix = json.loads(matrix_path.read_text())
    rows, controls = [], []
    reproduction = None
    for case in execution["jobs"]:
        if case["kind"] not in ("held_out", "timing", "reproduction"):
            controls.append(case)
            continue
        folder = args.evaluation / case["id"]
        report = read_json(folder / "summary.json")
        analysis = read_json(folder / "analysis.json")
        row = {key: case[key] for key in ("id", "kind", "model_id", "map_id", "variant", "train_seed", "evaluation_seed", "status")}
        if report is not None:
            row["evaluation"] = evaluation_summary(report, analysis)
            artifacts = read_json(folder / "artifacts.json")
            if artifacts and report["environment_steps"]:
                row["evaluation"]["reward_frequencies"] = reward_frequencies(Path(artifacts["raw_directory"]))
        rows.append(row)
        if case["kind"] == "reproduction" and case["status"] == "completed":
            original_folder = matrix_path.parent / case["model_id"] / "evaluation"
            original = json.loads((original_folder / "summary.json").read_text())
            original_analysis = json.loads((original_folder / "analysis.json").read_text())
            original_archive = json.loads((original_folder / "artifacts.json").read_text())
            rebuilt = analyze_run(Path(original_archive["raw_directory"]))
            if rebuilt["episodes"] != original_analysis["episodes"] or rebuilt["input_sha256"] != original_analysis["input_sha256"]:
                raise ValueError("Original primary physical aggregate did not rebuild from its retained raw trace")
            a, b = original["episodes"], report["episodes"]
            reproduction = {"model_id": case["model_id"], "primary_seed": original["seed"], "repeat_seed": report["seed"],
                            "primary_pid": original["pid"], "repeat_pid": report["pid"],
                            "actor_hash_equal": original["actor_sha256_after"] == report["actor_sha256_after"],
                            "same_episode_count": len(a) == len(b),
                            "same_outcome_sequence": [e["outcome"] for e in a] == [e["outcome"] for e in b],
                            "same_step_sequence": [e["steps"] for e in a] == [e["steps"] for e in b],
                            "max_abs_return_difference": max((abs(x["reward"] - y["reward"]) for x, y in zip(a, b)), default=None),
                            "original_aggregate_rebuilt_exactly": True, "original_input_sha256": rebuilt["input_sha256"],
                            "pooled_into_primary": False,
                            "boundary": "Record any replayed-evaluation differences; no automatic rerun or seed selection."}
    groups = defaultdict(list)
    for row in rows:
        if row["kind"] != "reproduction":
            groups[(row["kind"], row["map_id"], row["variant"])].append(row)
    grouped = []
    for (kind, map_id, variant), members in sorted(groups.items()):
        complete = [row for row in members if row["status"] == "completed"]
        grouped.append({"kind": kind, "map_id": map_id, "variant": variant,
                        "training_seeds": [row["train_seed"] for row in members],
                        "incomplete_ids": [row["id"] for row in members if row["status"] != "completed"],
                        "success_rate_across_training_seeds": moments([row["evaluation"]["success_rate"] for row in complete]),
                        "strict_chain_rate_across_training_seeds": moments([
                            row["evaluation"]["physical"]["sampled_chain_successes"] / row["evaluation"]["episodes"]
                            for row in complete])})
    result = {"status": execution["status"], "runs": rows, "groups": grouped, "script_oracle_controls": controls,
              "fixed_checkpoint_reproduction": reproduction,
              "boundary": "M05, changed decision interval and reproduction remain separate; seeds, not episodes, are the training-repetition unit. No significance/intent/strategic-understanding claim."}
    (out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    fields = ["kind", "map", "variant", "train_seed", "eval_seed", "status", "episodes", "successes", "failures", "timeouts",
              "success_rate", "wilson_low", "wilson_high", "mean_return", "mean_steps", "mean_success_steps", "strict_chain_successes",
              "mean_allied_losses", "wrong_target_episodes"]
    with (out / "per-seed.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            evaluation = row.get("evaluation", {})
            counts = evaluation.get("outcomes", {})
            interval = evaluation.get("wilson95_conditional") or [None, None]
            physical = evaluation.get("physical", {})
            writer.writerow({"kind": row["kind"], "map": row["map_id"], "variant": row["variant"],
                             "train_seed": row["train_seed"], "eval_seed": row["evaluation_seed"], "status": row["status"],
                             "episodes": evaluation.get("episodes"), "successes": counts.get("success", 0),
                             "failures": counts.get("failure", 0), "timeouts": counts.get("timeout", 0),
                             "success_rate": evaluation.get("success_rate"), "wilson_low": interval[0], "wilson_high": interval[1],
                             "mean_return": evaluation.get("mean_return"), "mean_steps": evaluation.get("mean_steps"),
                             "mean_success_steps": evaluation.get("mean_success_steps"),
                             "strict_chain_successes": physical.get("sampled_chain_successes"),
                             "mean_allied_losses": physical.get("mean_allied_losses"),
                             "wrong_target_episodes": evaluation.get("reward_frequencies", {}).get("wrong_target_without_real_contact_episodes")})
    print(json.dumps({"status": execution["status"], "learned_evaluation_runs": len(rows), "groups": len(grouped),
                      "reproduction_rebuilt": bool(reproduction and reproduction["original_aggregate_rebuilt_exactly"])}))


if __name__ == "__main__":
    main()
