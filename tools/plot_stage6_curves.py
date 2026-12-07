#!/usr/bin/env python3
"""Plot recorded training windows; no interpolation, evaluation reuse, or zero-fill."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bin-steps", type=int, default=6000)
    args = parser.parse_args()
    if args.bin_steps <= 0:
        parser.error("bin-steps must be positive")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    summary_path = args.analysis / "summary.json"
    curves_path = args.analysis / "learning-curves.csv"
    summary = json.loads(summary_path.read_text())
    matrix = json.loads((Path(summary["matrix"]) / "summary.json").read_text())
    protocol = json.loads(Path(matrix["protocol"]).read_text())
    maximum = protocol["environment_steps_per_run"]
    edges = np.arange(args.bin_steps, maximum + args.bin_steps, args.bin_steps)
    groups = {(row["map_id"], row["variant"]): row["planned_training_seeds"] for row in summary["groups"]}
    samples = defaultdict(list)
    excluded = defaultdict(int)
    with curves_path.open() as stream:
        for row in csv.DictReader(stream):
            key = (row["map_id"], row["variant"], int(row["train_seed"]))
            if row["outcome"] not in ("success", "failure", "timeout", "draw"):
                excluded[row["outcome"]] += 1
                continue
            index = (int(row["environment_steps"]) - 1) // args.bin_steps
            samples[key, index].append((float(row["return"]), float(row["success"])))
    maps = sorted({key[0] for key in groups})
    variants = [name for name in ("qmix_o0_r0", "qmix_o1_r0", "qmix_o0_r10", "qmix_o1_r10", "vdn_o0_r0")
                if any(key[1] == name for key in groups)]
    colors = plt.get_cmap("tab10").colors
    figure, axes = plt.subplots(len(maps), 2, figsize=(12, 3 * len(maps)), squeeze=False, sharex=True)
    binned = []
    for r, map_id in enumerate(maps):
        for v, variant in enumerate(variants):
            seeds = groups.get((map_id, variant), [])
            values = np.full((len(seeds), len(edges), 2), np.nan)
            for s, seed in enumerate(seeds):
                for index, end in enumerate(edges):
                    observed = samples.get(((map_id, variant, seed), index), [])
                    if observed:
                        values[s, index] = np.asarray(observed).mean(axis=0)
                    binned.append({"map": map_id, "variant": variant, "seed": seed,
                                   "bin_start_exclusive": int(end - args.bin_steps), "bin_end_inclusive": int(end),
                                   "completed_episodes": len(observed),
                                   "mean_return": float(values[s, index, 0]) if observed else None,
                                   "training_success_fraction": float(values[s, index, 1]) if observed else None})
                for column in range(2):
                    axes[r, column].plot(edges, values[s, :, column], color=colors[v], alpha=.45, linewidth=.8,
                                         marker="o", markersize=3)
            if not seeds:
                continue
            complete = np.isfinite(values).all(axis=(0, 2))
            for column in range(2):
                mean = np.full(len(edges), np.nan)
                low, high = mean.copy(), mean.copy()
                mean[complete] = values[:, complete, column].mean(axis=0)
                low[complete] = values[:, complete, column].min(axis=0)
                high[complete] = values[:, complete, column].max(axis=0)
                axes[r, column].plot(edges, mean, color=colors[v], label=variant, linewidth=1.8,
                                     marker="o", markersize=4)
                axes[r, column].fill_between(edges, low, high, color=colors[v], alpha=.09)
        for column, title in enumerate(("Observed training return", "Observed training success fraction")):
            axes[r, column].set_title(f"{map_id}: {title}", fontsize=11)
            axes[r, column].grid(alpha=.2)
            axes[r, column].set_xlim(0, maximum)
        axes[r, 1].set_ylim(-.02, 1.02)
    axes[-1, 0].set_xlabel("Actual environment transitions")
    axes[-1, 1].set_xlabel("Actual environment transitions")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    height = figure.get_figheight()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, 1 - .30 / height),
                  ncol=len(variants), fontsize=8, frameon=False)
    figure.suptitle("Training trajectories, not independent greedy evaluation", y=1 - .03 / height, fontsize=13)
    figure.text(.5, .05 / height,
                f"Episodes ending in {args.bin_steps}-step bins. Thin: each training seed; bold/range: all planned seeds present. "
                "Missing windows stay blank. Return includes each condition's phase bonus.", ha="center", fontsize=8)
    figure.tight_layout(rect=(0, .25 / height, 1, 1 - .65 / height))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    image = out / "learning-curves.png"
    figure.savefig(image, dpi=150)
    plt.close(figure)
    csv_path = out / "binned-curves.csv"
    with csv_path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=["map", "variant", "seed", "bin_start_exclusive", "bin_end_inclusive",
                                                   "completed_episodes", "mean_return", "training_success_fraction"])
        writer.writeheader()
        writer.writerows(binned)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {"matrix_status": summary["matrix_status"], "maps": maps, "conditions": variants,
                "bin_steps": args.bin_steps, "excluded_incomplete_episode_rows": dict(excluded),
                "input_sha256": {str(summary_path): sha(summary_path), str(curves_path): sha(curves_path)},
                "output_sha256": {image.name: sha(image), csv_path.name: sha(csv_path)},
                "meaning": "Exploration-policy training episode windows. Mean/range only with every planned seed present; no confidence band, no extrapolation, no independent-eval or convergence claim."}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"output": str(out), "binned_seed_rows": len(binned), "excluded": dict(excluded)}))


if __name__ == "__main__":
    main()
