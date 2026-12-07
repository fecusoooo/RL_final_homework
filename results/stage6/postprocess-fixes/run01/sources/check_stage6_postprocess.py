#!/usr/bin/env python3
"""Narrow non-game proofs for schedule identity, sparse curves and cancellation."""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from verify_stage6_runs import check_secondary_schedule, expected_secondary_cases, check_run_identity
from run_stage6_evaluation import execute_evaluation, run_case_sequence
from run_stage6_matrix import digest, save, _owned_group_members

ROOT = Path(__file__).resolve().parents[1]


def expect_rejection(records, name, operation, message):
    try:
        operation()
    except ValueError as exc:
        assert message in str(exc), (name, str(exc))
        records.append({"case": name, "rejected": str(exc)})
    else:
        raise AssertionError(f"Unsafe evidence accepted: {name}")


def schedule_checks():
    protocol = json.loads((ROOT / "configs/stage6/main-v3.json").read_text())
    planned = list(expected_secondary_cases(protocol).values())
    assert len(planned) == 35
    execution, registered = {"jobs": deepcopy(planned)}, {"cases": deepcopy(planned)}
    assert len(check_secondary_schedule(protocol, execution, registered)) == 35
    records = []
    for label, altered in (("empty", []), ("missing", planned[:-1]), ("duplicate", planned[:-1] + [planned[0]]),
                           ("missing_scripts", [row for row in planned if row["kind"] != "scripts"])):
        expect_rejection(records, label, lambda altered=altered: check_secondary_schedule(protocol, {"jobs": altered}, registered), "secondary execution schedule")
    for field, value in (("episodes", 1), ("evaluation_seed", 11101)):
        altered = deepcopy(planned)
        altered[0][field] = value
        expect_rejection(records, f"changed_{field}", lambda altered=altered: check_secondary_schedule(protocol, {"jobs": altered}, registered), "differs from frozen schedule")
    expect_rejection(records, "incomplete_registered_schedule", lambda: check_secondary_schedule(protocol, execution, {"cases": []}), "secondary registered schedule")
    return {"complete_cases": len(planned), "rejections": records}


def identity_checks():
    # A genuine retained interrupted-finalization eval; this tests identity only,
    # not check_run's separate requirement for a fully completed experiment.
    folder = ROOT / "results/stage6/interruption/finalization"
    raw = ROOT / "runs/stage6/interruption/finalization"
    checkpoint = ROOT / "runs/stage6/pilot/train-attempt01/checkpoint"
    config_path = ROOT / "configs/stage6/pilot.json"
    report = json.loads((folder / "summary.json").read_text())
    config = json.loads(config_path.read_text())
    actual = check_run_identity(folder, report, "eval", config, config, config_path, raw, checkpoint)
    assert actual["seed"] == 11 and report["seed"] == 11101
    records = []
    for label, changed in (("wrong_seed", {"seed": 23, "evaluation_seed": 11123}), ("wrong_map", {"map_id": "M02"})):
        wrong = deepcopy(config)
        wrong.update(changed)
        expect_rejection(records, label, lambda wrong=wrong: check_run_identity(folder, report, "eval", wrong, wrong, config_path, raw, checkpoint), "map/seed differs")
    wrong = deepcopy(config)
    wrong["environment"]["reward_phase"] = 10
    expect_rejection(records, "wrong_factor", lambda: check_run_identity(folder, report, "eval", wrong, wrong, config_path, raw, checkpoint), "full configuration differs")
    expect_rejection(records, "wrong_raw_directory", lambda: check_run_identity(folder, report, "eval", config, config, config_path, raw.parent / "another-seed", checkpoint), "directory assignment mismatch")
    expect_rejection(records, "wrong_checkpoint", lambda: check_run_identity(folder, report, "eval", config, config, config_path, raw, checkpoint.parent / "another-model"), "different frozen checkpoint")
    return {"source_summary": str(folder / "summary.json"), "source_sha256": digest(folder / "summary.json"),
            "boundary": "Identity consumer only; source run remains interrupted, never accepted as a completed main run", "rejections": records}


def plot_check(out):
    fixture = out / "plot-input"
    fixture.mkdir()
    catalog = fixture / "catalog"
    catalog.mkdir()
    scope = fixture / "display-scope.json"
    save(scope, {"fixture_only": True, "environment_steps_per_run": 48000,
                 "meaning": "Display canvas for existing6000-step pilot; no48000-step result is claimed"})
    save(catalog / "summary.json", {"protocol": str(scope)})
    save(fixture / "summary.json", {"matrix": str(catalog), "matrix_status": "visualization_fixture_from_retained_pilot",
                                    "groups": [{"map_id": "M01", "variant": "qmix_o0_r0", "planned_training_seeds": [11, 23, 37]}]})
    source = ROOT / "results/stage6/pilot/train-attempt01/learning.jsonl"
    fields = ["id", "map_id", "variant", "train_seed", "environment_steps", "episode", "return", "success", "outcome", "episode_steps", "epsilon"]
    with (fixture / "learning-curves.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for line in source.read_text().splitlines():
            item = json.loads(line)
            if item["kind"] == "episode":
                writer.writerow({"id": "retained-pilot-s11", "map_id": "M01", "variant": "qmix_o0_r0", "train_seed": 11,
                                 "environment_steps": item["environment_steps"], "episode": item["episode"], "return": item["reward"],
                                 "success": int(item["outcome"] == "success"), "outcome": item["outcome"], "episode_steps": item["steps"], "epsilon": item["epsilon"]})
    image_out = out / "isolated-bin-plot"
    command = [sys.executable, "-B", "tools/plot_stage6_curves.py", str(fixture), "--output", str(image_out), "--bin-steps", "6000"]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)
    (out / "plot.stdout.log").write_text(run.stdout)
    (out / "plot.stderr.log").write_text(run.stderr)
    assert run.returncode == 0, run.stderr
    with (image_out / "binned-curves.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    observed = [row for row in rows if int(row["completed_episodes"]) > 0]
    assert len(observed) == 1 and observed[0]["seed"] == "11" and int(observed[0]["completed_episodes"]) == 24
    assert all(row["mean_return"] == row["training_success_fraction"] == "" for row in rows if not int(row["completed_episodes"]))
    return {"command": command, "exit_code": run.returncode, "actual_pilot_input_sha256": digest(source),
            "observed_bins": observed, "blank_seed_bins": len(rows) - len(observed),
            "image": str(image_out / "learning-curves.png"), "visual_verification": "Main must open the actual PNG; this record alone does not certify visibility"}


def cancellation_check(out):
    stop = threading.Event()
    cases = [{"id": f"os-case-{i}", "kind": "process_only"} for i in range(4)]
    summary = {"status": "running", "jobs": []}
    launched = []
    started = time.perf_counter()
    def work(case):
        launched.append(case["id"])
        code = "import signal,time; signal.signal(signal.SIGINT,signal.SIG_IGN); time.sleep(30)"
        result = execute_evaluation([sys.executable, "-c", code], out / case["id"], 30, stop)
        return {**case, "status": "interrupted" if result["interrupted"] else "completed" if result["success"] else "failed", "execution": result}
    timer = threading.Timer(.5, lambda: os.kill(os.getpid(), signal.SIGINT))
    timer.start()
    try:
        result_code = run_case_sequence(cases, work, summary, out, stop, started)
    finally:
        timer.cancel()
    assert result_code == 130 and summary["status"] == "interrupted" and launched == ["os-case-0"]
    assert len(summary["jobs"]) == 4
    assert sum(row["status"] == "cancelled_not_started" for row in summary["jobs"]) == 3
    active = next(row for row in summary["jobs"] if row["status"] == "interrupted")
    assert active["execution"]["interrupted"] and not active["execution"]["success"]
    assert not active["execution"]["owned_group_cleanup"]["remaining_live_members"]
    assert not _owned_group_members(active["execution"]["pid"])
    return {"returned_code": result_code, "launched": launched, "batch": summary, "new_games": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "cancellation").mkdir()
    sources = ["tools/check_stage6_postprocess.py", "tools/verify_stage6_runs.py", "tools/plot_stage6_curves.py", "tools/run_stage6_evaluation.py"]
    (out / "sources").mkdir()
    for path in sources:
        (out / "sources" / Path(path).name).write_bytes((ROOT / path).read_bytes())
    save(out / "attempt.json", {"command": [sys.executable, *sys.argv], "cwd": str(ROOT), "label": "RUN-OFFLINE",
                                "source_sha256": {path: digest(ROOT / path) for path in sources}, "new_games": 0})
    started = time.perf_counter()
    report = {"schedule": schedule_checks(), "identity": identity_checks(), "plot": plot_check(out),
              "cancellation": cancellation_check(out / "cancellation"), "status": "passed", "new_games": 0,
              "wall_seconds": time.perf_counter() - started}
    save(out / "summary.json", report)
    print(json.dumps({"status": "passed", "schedule_rejections": len(report["schedule"]["rejections"]),
                      "identity_rejections": len(report["identity"]["rejections"]), "launched_cancel_probe": len(report["cancellation"]["launched"]),
                      "new_games": 0, "wall_seconds": report["wall_seconds"]}))


if __name__ == "__main__":
    main()
