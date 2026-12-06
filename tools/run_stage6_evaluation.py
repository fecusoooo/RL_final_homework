#!/usr/bin/env python3
"""Release every frozen M01 model, then run only preregistered evaluations.

This starts no training. M05, timing, fixed-checkpoint reproduction, scripted and
oracle controls share two bounded engine slots. Scores never select a model.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import threading
import time

from run_stage6_matrix import archive_trace, digest, execute, save
from stage6_release import authorize_held_out

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--release", type=Path, default=ROOT / "results/stage6/heldout-release.json")
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    matrix_path = args.matrix / "summary.json"
    matrix = json.loads(matrix_path.read_text())
    if matrix["status"] != "completed" or matrix["protocol_sha256"] != digest(args.protocol):
        raise ValueError("Only the actually completed frozen main matrix can be released")
    completed = {row["id"]: row for row in matrix["jobs"]}
    if len(completed) != len(protocol["jobs"]) or set(completed) != {row["id"] for row in protocol["jobs"]}:
        raise ValueError("Missing or duplicate completed matrix jobs")
    if any(row["status"] != "completed" for row in completed.values()):
        raise ValueError("A matrix job remains incomplete")
    models = [job for job in protocol["jobs"] if job["map_id"] == "M01"]
    output, runs = args.output.resolve(), args.runs.resolve()
    output.mkdir(parents=True, exist_ok=False)
    runs.mkdir(parents=True, exist_ok=False)
    (output / "configs").mkdir()
    release_path = args.release.resolve()
    if release_path.exists():
        raise FileExistsError("Never overwrite a previously issued model-set release")
    release = {"status": "released", "map": "M05", "created_at": datetime.now(timezone.utc).isoformat(),
               "frozen_configuration": str(args.protocol.resolve().relative_to(ROOT)),
               "frozen_configuration_sha256": digest(args.protocol),
               "matrix_summary": str(matrix_path.resolve().relative_to(ROOT)),
               "matrix_summary_sha256": digest(matrix_path), "checkpoints": [],
               "rule": "Every predeclared final M01 checkpoint, no score-dependent selection; zero M05 observations used for this freeze"}
    for job in models:
        checkpoint = ROOT / completed[job["id"]]["checkpoint"]
        release["checkpoints"].append({"id": job["id"], "map_id": "M01",
                                       "path": str(checkpoint.relative_to(ROOT)),
                                       "files": {p.name: digest(p) for p in checkpoint.iterdir() if p.is_file()}})
    candidate = output / "release-candidate.json"
    save(candidate, release)
    # Validate the complete candidate before publishing an experiment release.
    authorize_held_out(candidate)
    release_path.parent.mkdir(parents=True, exist_ok=True)
    with release_path.open("x") as stream:
        stream.write(candidate.read_text())
    stop = threading.Event()
    started = time.perf_counter()
    deadline = started + 7200
    cases = []
    for job in models:
        base = json.loads((ROOT / completed[job["id"]]["config"]).read_text())
        for kind in ("held_out", "timing"):
            config = deepcopy(base)
            schedule = protocol["held_out"] if kind == "held_out" else protocol["evaluation_perturbation"]
            config.update(map_id=schedule["map_id"], evaluation_seed=schedule["evaluation_seed_offset"] + job["seed"],
                          evaluation_episodes=schedule["episodes_per_model"] if kind == "held_out" else schedule["episodes"])
            ident = f"{kind}-{job['id']}"
            config_path = output / "configs" / f"{ident}.json"
            save(config_path, config)
            cases.append({"id": ident, "kind": kind, "model_id": job["id"], "map_id": config["map_id"],
                          "variant": job["variant"], "train_seed": job["seed"],
                          "evaluation_seed": config["evaluation_seed"], "episodes": config["evaluation_episodes"],
                          "config": str(config_path.relative_to(ROOT)), "checkpoint": completed[job["id"]]["checkpoint"]})
    reproduce = protocol["reproduction"]
    fixed = next(job for job in models if job["id"] == reproduce["model_id"])
    config = json.loads((ROOT / completed[fixed["id"]]["config"]).read_text())
    config.update(evaluation_seed=reproduce["seed"], evaluation_episodes=reproduce["episodes"])
    config_path = output / "configs" / "fixed-reproduction.json"
    save(config_path, config)
    cases.append({"id": "fixed-reproduction", "kind": "reproduction", "model_id": fixed["id"],
                  "map_id": "M01", "variant": fixed["variant"], "train_seed": fixed["seed"],
                  "evaluation_seed": reproduce["seed"], "episodes": reproduce["episodes"],
                  "config": str(config_path.relative_to(ROOT)), "checkpoint": completed[fixed["id"]]["checkpoint"]})
    cases.append({"id": "M05-scripts", "kind": "scripts", "map_id": "M05",
                  "episodes": protocol["held_out"]["scripts"]["total_episodes"]})
    for seed in protocol["held_out"]["oracle"]["engine_seeds"]:
        cases.append({"id": f"M05-oracle-{seed}", "kind": "oracle", "map_id": "M05", "evaluation_seed": seed, "episodes": 1})
    run_protocol = {"id": "S6-FROZEN-EVALUATION", "status": "frozen", "command": [sys.executable, *sys.argv],
                    "cwd": str(ROOT), "main_protocol_sha256": digest(args.protocol),
                    "release": str(release_path.relative_to(ROOT)), "release_sha256": digest(release_path),
                    "matrix_summary_sha256": digest(matrix_path), "runner_sha256": digest(Path(__file__)),
                    "cases": cases, "concurrency": 2, "wall_seconds_max": 7200,
                    "minimum_free_disk_bytes": protocol["minimum_free_disk_bytes"],
                    "no_training": True, "no_automatic_retry": True,
                    "scope": "M05 and timing are separate from development; fixed reproduction is never pooled into primary estimates"}
    save(output / "protocol.json", run_protocol)
    summary = {"status": "running", "protocol": str((output / "protocol.json").relative_to(ROOT)),
               "release": str(release_path.relative_to(ROOT)), "jobs": []}
    save(output / "summary.json", summary)

    def allowed():
        if stop.is_set() or time.perf_counter() >= deadline:
            raise RuntimeError("Evaluation launch stopped by owned-process or wall-budget guard")
        if shutil.disk_usage(ROOT).free < protocol["minimum_free_disk_bytes"]:
            raise RuntimeError("Frozen free-disk floor reached")
        authorize_held_out(release_path)

    # Building the oracle derivative is not a game and happens only after release.
    allowed()
    oracle_build = output / "M05-oracle-build"
    command = [sys.executable, "-B", "tools/run_oracle_control.py", "build", "--map", "M05",
               "--held-out-release", str(release_path), "--output", str(oracle_build)]
    summary["oracle_build"] = execute(command, output / "oracle-build-command", 120, stop)
    if not summary["oracle_build"]["success"]:
        summary.update(status="build_failed", wall_seconds=time.perf_counter() - started)
        save(output / "summary.json", summary)
        return 1

    def work(case):
        record = {**case, "status": "not_started"}
        try:
            allowed()
            raw, result = runs / case["id"], output / case["id"]
            common = [sys.executable, "-B"]
            if case["kind"] in ("held_out", "timing", "reproduction"):
                argv = common + ["tools/run_rl.py", "eval", "--config", str(ROOT / case["config"]),
                                 "--checkpoint", str(ROOT / case["checkpoint"]), "--output", str(raw), "--results", str(result)]
                if case["kind"] != "reproduction":
                    argv += ["--held-out-release", str(release_path)]
                if case["kind"] == "timing":
                    argv += ["--timing-perturbation"]
                timeout = protocol["evaluation_wall_seconds_max"]
            elif case["kind"] == "scripts":
                argv = common + ["tools/run_interventions.py", "--config", str(ROOT / protocol["scene_configuration"]),
                                 "--maps", "M05", "--held-out-release", str(release_path), "--output", str(result), "--raw", str(raw)]
                timeout = 2400
            else:
                argv = common + ["tools/run_oracle_control.py", "run", "--map", "M05", "--build", str(oracle_build),
                                 "--seed", str(case["evaluation_seed"]), "--held-out-release", str(release_path), "--output", str(raw)]
                timeout = 180
            record["execution"] = execute(argv, output / f"{case['id']}-command",
                                           min(timeout, max(1, deadline - time.perf_counter())), stop)
            if case["kind"] in ("held_out", "timing", "reproduction") and result.exists():
                archive_trace(raw, result)
            if case["kind"] == "oracle" and (raw / "summary.json").exists():
                result.mkdir()
                for name in ("summary.json", "physical-metrics.json", "artifacts.json"):
                    if (raw / name).exists():
                        shutil.copyfile(raw / name, result / name)
            record.update(status="completed" if record["execution"]["success"] else "failed",
                          raw_directory=str(raw.relative_to(ROOT)), result_directory=str(result.relative_to(ROOT)))
        except Exception as exc:
            record.update(status="error", error=f"{type(exc).__name__}: {exc}")
        print(json.dumps({"id": record["id"], "status": record["status"]}), flush=True)
        return record

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(work, case) for case in cases]
        for future in as_completed(futures):
            summary["jobs"].append(future.result())
            save(output / "summary.json", summary)
    summary["jobs"].sort(key=lambda row: row["id"])
    summary.update(status="completed" if all(row["status"] == "completed" for row in summary["jobs"]) else "incomplete",
                   wall_seconds=time.perf_counter() - started)
    save(output / "summary.json", summary)
    print(json.dumps({"status": summary["status"], "jobs": len(summary["jobs"]), "wall_seconds": summary["wall_seconds"]}), flush=True)
    return int(summary["status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
