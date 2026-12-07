#!/usr/bin/env python3
"""Publish all per-seed aggregates without duplicating full local episode bundles."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def compact_signals(value):
    return {key: item for key, item in value.items() if key != "goal_alignment"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--kind", choices=("main", "secondary"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.analysis / "summary.json"
    full = json.loads(source.read_text())
    rows = []
    outcomes = Counter()
    training_outcomes = Counter()
    training_steps = optimizer_steps = strict = wrong = 0
    for original in full["runs"]:
        row = dict(original)
        if "train" in original:
            train = dict(original["train"])
            if "reward_frequencies" in train:
                train["reward_frequencies"] = compact_signals(train["reward_frequencies"])
            row["train"] = train
            training_steps += train["environment_steps"]
            optimizer_steps += train["optimizer_steps"]
            training_outcomes.update(train["outcomes"])
        if "evaluation" in original:
            evaluate = dict(original["evaluation"])
            if "reward_frequencies" in evaluate:
                evaluate["reward_frequencies"] = compact_signals(evaluate["reward_frequencies"])
            row["evaluation"] = evaluate
            outcomes.update(evaluate["outcomes"])
            strict += evaluate.get("physical", {}).get("sampled_chain_successes", 0)
            wrong += evaluate.get("reward_frequencies", {}).get("wrong_target_without_real_contact_episodes", 0)
        rows.append(row)
    result = {"scope": "Public projection: every original per-seed row retained, only large per-episode goal-alignment lists omitted here",
              "kind": args.kind, "status": full.get("matrix_status", full.get("status")),
              "full_analysis": str(source), "full_analysis_bytes": source.stat().st_size,
              "full_analysis_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "retrieval": "Full per-episode analysis and run bundles remain on the original workstation at their indexed relative paths; this projection does not replace raw evidence",
              "runs": rows, "groups": full["groups"],
              "accounting_only_not_pooled_algorithm_performance": {
                  "training_steps": training_steps, "optimizer_steps": optimizer_steps,
                  "training_episode_outcomes_including_budget_cuts": dict(training_outcomes),
                  "evaluated_episode_outcomes_across_different_conditions": dict(outcomes),
                  "strict_chain_episodes_across_conditions": strict,
                  "wrong_target_episodes_across_conditions": wrong}}
    for key in ("paired_factor_effects", "limitations", "fixed_checkpoint_reproduction", "script_oracle_controls", "boundary"):
        if key in full:
            result[key] = full[key]
    if args.kind == "secondary":
        by_kind = {}
        for kind in ("held_out", "timing", "reproduction"):
            selected = [row for row in rows if row["kind"] == kind]
            counts = Counter()
            for row in selected:
                counts.update(row.get("evaluation", {}).get("outcomes", {}))
            by_kind[kind] = {"runs": len(selected), "outcomes": dict(counts)}
        result["separate_evaluation_accounting"] = by_kind
        result["accounting_only_not_pooled_algorithm_performance"]["warning"] = "Kinds above are separate protocols; reproduction is never pooled into primary estimates"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "per_seed_rows": len(rows), "bytes": args.output.stat().st_size,
                      "accounting": result["accounting_only_not_pooled_algorithm_performance"]}))


if __name__ == "__main__":
    main()
