#!/usr/bin/env python3
"""Release every frozen M01 model, then run only preregistered evaluations.

This starts no training. M05, timing, fixed-checkpoint reproduction, scripted and
oracle controls run serially below the two-engine ceiling. Scores never select a model.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
import signal
import subprocess
from pathlib import Path
import shutil
import sys
import threading
import time

from run_stage6_matrix import archive_trace, digest, save, _cleanup_owned_group
from stage6_release import authorize_held_out

ROOT = Path(__file__).resolve().parents[1]


def execute_evaluation(argv, logs, timeout, stop):
    """Own the child handle here so a parent SIGINT cannot orphan its new session."""
    logs.mkdir(parents=True, exist_ok=False)
    record = {"command": argv, "cwd": str(ROOT), "timeout_seconds": timeout,
              "started_at": datetime.now(timezone.utc).isoformat(), "interrupted": False}
    save(logs / "command.json", record)
    started = time.perf_counter()
    child = None
    code = None
    cleanup = None
    interrupted_at = None

    def interrupt_child(signum=None, frame=None):
        nonlocal interrupted_at
        if signum is not None:
            record["interrupted"] = True
            stop.set()
            if interrupted_at is None:
                interrupted_at = time.perf_counter()
        if child is not None and child.returncode is None:
            try:
                os.kill(child.pid, signal.SIGINT)
            except ProcessLookupError:
                pass

    old_handler = signal.signal(signal.SIGINT, interrupt_child)
    try:
        with (logs / "stdout.log").open("w") as stdout, (logs / "stderr.log").open("w") as stderr:
            try:
                child = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
                record["pid"] = child.pid
                if record["interrupted"]:
                    interrupt_child()
                normal_deadline = started + timeout
                grace_deadline = None
                while code is None:
                    now = time.perf_counter()
                    if interrupted_at is not None:
                        grace_deadline = min(grace_deadline, interrupted_at + 10) if grace_deadline else interrupted_at + 10
                    elif now >= normal_deadline and grace_deadline is None:
                        record["timed_out"] = True
                        interrupt_child()
                        grace_deadline = now + 10
                    remaining = (grace_deadline if grace_deadline is not None else normal_deadline) - now
                    if remaining <= 0:
                        record["hard_stop"] = True
                        break
                    try:
                        code = child.wait(timeout=min(remaining, .25))
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if child is not None:
                    try:
                        cleanup = _cleanup_owned_group(child.pid)
                        record["owned_group_cleanup"] = cleanup
                        if cleanup["remaining_live_members"]:
                            stop.set()
                    except Exception as exc:
                        stop.set()
                        record["cleanup_error"] = repr(exc)
                    if code is None:
                        try:
                            code = child.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            stop.set()
                            record["leader_still_running"] = True
        record.update(stdout_sha256=digest(logs / "stdout.log"), stderr_sha256=digest(logs / "stderr.log"))
    finally:
        signal.signal(signal.SIGINT, old_handler)
    record.update(exit_code=code, success=code == 0 and not record["interrupted"] and cleanup is not None
                  and not cleanup["remaining_live_members"], wall_seconds=time.perf_counter() - started)
    save(logs / "execution.json", record)
    return record


def run_case_sequence(cases, work, summary, output, stop, started):
    """No submitted background queue: stopping prevents every later launch."""
    current = None
    interrupted = False
    try:
        for case in cases:
            if stop.is_set():
                break
            current = case
            result = work(case)
            summary["jobs"].append(result)
            save(output / "summary.json", summary)
            if result["status"] == "interrupted":
                interrupted = True
                stop.set()
                break
            current = None
    except KeyboardInterrupt:
        interrupted = True
        stop.set()
        present = {row["id"] for row in summary["jobs"]}
        if current is not None and current["id"] not in present:
            summary["jobs"].append({**current, "status": "interrupted", "error": "Parent interrupted during case finalization"})
    present = {row["id"] for row in summary["jobs"]}
    summary["jobs"].extend({**case, "status": "cancelled_not_started"} for case in cases if case["id"] not in present)
    summary["jobs"].sort(key=lambda row: row["id"])
    status = "interrupted" if interrupted else "completed" if all(row["status"] == "completed" for row in summary["jobs"]) else "incomplete"
    summary.update(status=status, wall_seconds=time.perf_counter() - started)
    save(output / "summary.json", summary)
    return 130 if interrupted else int(status != "completed")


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
                    "cases": cases, "concurrency": 1, "wall_seconds_max": 7200,
                    "minimum_free_disk_bytes": protocol["minimum_free_disk_bytes"],
                    "no_training": True, "no_automatic_retry": True,
                    "scheduling": "Serial to make cancellation stop all later launches; comparison settings unchanged, below the existing two-engine ceiling",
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
    summary["oracle_build"] = execute_evaluation(command, output / "oracle-build-command", 120, stop)
    if not summary["oracle_build"]["success"]:
        interrupted = summary["oracle_build"]["interrupted"]
        summary.update(status="interrupted" if interrupted else "build_failed", wall_seconds=time.perf_counter() - started,
                       jobs=[{**case, "status": "cancelled_not_started"} for case in cases])
        save(output / "summary.json", summary)
        return 130 if interrupted else 1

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
            record["execution"] = execute_evaluation(argv, output / f"{case['id']}-command",
                                           min(timeout, max(1, deadline - time.perf_counter())), stop)
            if record["execution"]["interrupted"]:
                return {**record, "status": "interrupted", "raw_directory": str(raw.relative_to(ROOT)),
                        "result_directory": str(result.relative_to(ROOT))}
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

    code = run_case_sequence(cases, work, summary, output, stop, started)
    print(json.dumps({"status": summary["status"], "jobs": len(summary["jobs"]), "wall_seconds": summary["wall_seconds"]}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
