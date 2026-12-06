#!/usr/bin/env python3
"""Execute a pre-frozen training matrix with independent final evaluations.

No adaptive budgets, best-checkpoint selection, silent retries or held-out runs.
Each child uses the real run_rl tool. New large trace files are losslessly
archived with both decoded and compressed hashes; earlier project data is never
touched. Invoke after the pilot and other SC2 work release the two engine slots.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

from stage6_release import resolve_job_configuration

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def archive_trace(run: Path, results: Path) -> None:
    source = run / "steps.jsonl"
    if not source.exists():
        return  # A recorded pre-rollout failure has no trace to archive.
    target = run / "steps.jsonl.gz"
    if target.exists():
        raise FileExistsError(target)
    original_hash, original_size = digest(source), source.stat().st_size
    with source.open("rb") as reader, target.open("xb") as output:
        with gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0) as writer:
            shutil.copyfileobj(reader, writer, length=1024 * 1024)
    restored = hashlib.sha256()
    with gzip.open(target, "rb") as reader:
        for block in iter(lambda: reader.read(1024 * 1024), b""):
            restored.update(block)
    if restored.hexdigest() != original_hash:
        raise RuntimeError("New trace archive did not reproduce its original bytes")
    save(results / "trace-archive.json", {
        "original_path": str(source.relative_to(ROOT)), "original_sha256": original_hash,
        "original_bytes": original_size, "archive_path": str(target.relative_to(ROOT)),
        "archive_sha256": digest(target), "archive_bytes": target.stat().st_size,
        "decoded_sha256_verified": restored.hexdigest(),
        "restore": f"gzip -dc {target.relative_to(ROOT)} > <new-scratch-directory>/steps.jsonl",
        "analysis": "analyze_scene.analyze_run reads this gzip directly and retains original decoded input SHA",
        "scope": "Only this newly created run; no pre-existing experiment data removed"})
    source.unlink()  # Exact decoded bytes remain in the just-verified archive.


def _owned_group_members(group: int) -> list[int]:
    """Live members of the new Linux session/group created for this child only."""
    members = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            pid = int(entry.name)
            if os.getpgid(pid) != group or os.getsid(pid) != group:
                continue
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if int(fields[2]) == group and int(fields[3]) == group and fields[0] not in ("Z", "X"):
            members.append(int(entry.name))
    return sorted(members)


def _cleanup_owned_group(group: int) -> dict:
    remaining = _owned_group_members(group)
    record = {"initial_live_members": remaining, "signals": []}
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not remaining:
            break
        try:
            os.killpg(group, sig)
            record["signals"].append(sig.name)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 2.0
        while remaining and time.monotonic() < deadline:
            time.sleep(0.05)
            remaining = _owned_group_members(group)
    record["remaining_live_members"] = remaining
    return record


def execute(argv: list[str], logs: Path, timeout: float, stop: threading.Event) -> dict:
    logs.mkdir(parents=True, exist_ok=False)
    record = {"command": argv, "cwd": str(ROOT), "started_at": datetime.now(timezone.utc).isoformat(),
              "timeout_seconds": timeout}
    save(logs / "command.json", record)
    started = time.perf_counter()
    with (logs / "stdout.log").open("w") as stdout, (logs / "stderr.log").open("w") as stderr:
        process = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
        record["pid"] = process.pid
        code = None
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            # Let Python execute its finally/SC2 close before group escalation.
            try:
                process.send_signal(signal.SIGINT)
            except ProcessLookupError:
                pass
            try:
                code = process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                record["hard_stop"] = True
        try:
            cleanup = _cleanup_owned_group(process.pid)
            record["owned_group_cleanup"] = cleanup
            if cleanup["remaining_live_members"]:
                stop.set()
        except Exception as exc:
            stop.set()
            cleanup = None
            record["cleanup_error"] = f"{type(exc).__name__}: {exc}"
        if code is None:
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                stop.set()
                record["leader_still_running"] = True
        record["success"] = code == 0 and cleanup is not None and not cleanup["remaining_live_members"]
    record.update(exit_code=code, wall_seconds=time.perf_counter() - started,
                  stdout_sha256=digest(logs / "stdout.log"), stderr_sha256=digest(logs / "stderr.log"))
    save(logs / "execution.json", record)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New curated matrix root")
    parser.add_argument("--runs", required=True, type=Path, help="New ignored raw matrix root")
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    if protocol["status"] != "frozen" or protocol["concurrency"] not in (1, 2):
        raise ValueError("A frozen bounded protocol is required")
    if any(job["map_id"] == "M05" for job in protocol["jobs"]):
        raise ValueError("This training/development matrix must never contain M05")
    output, runs = args.output.resolve(), args.runs.resolve()
    output.mkdir(parents=True, exist_ok=False)
    runs.mkdir(parents=True, exist_ok=False)
    stop = threading.Event()
    started = time.perf_counter()
    deadline = started + protocol["matrix_wall_seconds_max"]
    result = {"protocol": str(args.protocol.resolve()), "protocol_sha256": digest(args.protocol),
              "runner_sha256": digest(Path(__file__)), "command": [sys.executable, *sys.argv],
              "started_at": datetime.now(timezone.utc).isoformat(), "jobs": []}
    save(output / "summary.json", result)

    def allowed() -> None:
        if stop.is_set():
            raise RuntimeError("Further launches stopped after an unclean child shutdown")
        if time.perf_counter() >= deadline:
            raise TimeoutError("Frozen matrix wall budget exhausted")
        if shutil.disk_usage(ROOT).free < protocol["minimum_free_disk_bytes"]:
            raise RuntimeError("Frozen free-disk floor reached")
        for filename, expected in protocol["source_sha256"].items():
            if digest(ROOT / filename) != expected:
                stop.set()
                raise RuntimeError(f"Frozen implementation changed: {filename}")

    def work(job: dict) -> dict:
        record = {"id": job["id"], "map_id": job["map_id"], "variant": job["variant"],
                  "train_seed": job["seed"], "evaluation_seed": job["evaluation_seed"],
                  "status": "not_started"}
        try:
            allowed()
            folder = output / job["id"]
            folder.mkdir()
            raw = runs / job["id"]
            raw.mkdir()
            config = resolve_job_configuration(protocol, job, args.protocol)
            path = folder / "config.json"
            save(path, config)
            record.update(config=str(path.relative_to(ROOT)), config_sha256=digest(path))
            train = [sys.executable, "-B", "tools/run_rl.py", "train", "--config", str(path),
                     "--output", str(raw / "train"), "--results", str(folder / "train")]
            record["training"] = execute(train, folder / "train-command",
                                         min(protocol["training_wall_seconds_max"] + 180,
                                             max(1, deadline - time.perf_counter())), stop)
            train_result = folder / "train"
            if train_result.is_dir():
                archive_trace(raw / "train", train_result)
            if not record["training"]["success"]:
                record["status"] = "training_failed"
                return record
            allowed()
            checkpoint = raw / "train/checkpoint"
            record["checkpoint"] = str(checkpoint.relative_to(ROOT))
            evaluate = [sys.executable, "-B", "tools/run_rl.py", "eval", "--config", str(path),
                        "--checkpoint", str(checkpoint), "--output", str(raw / "evaluation"),
                        "--results", str(folder / "evaluation")]
            record["evaluation"] = execute(evaluate, folder / "evaluation-command",
                                           min(protocol["evaluation_wall_seconds_max"],
                                               max(1, deadline - time.perf_counter())), stop)
            eval_result = folder / "evaluation"
            if eval_result.is_dir():
                archive_trace(raw / "evaluation", eval_result)
            record["status"] = "completed" if record["evaluation"]["success"] else "evaluation_failed"
        except Exception as exc:
            record.update(status="error", error=f"{type(exc).__name__}: {exc}")
        finally:
            print(json.dumps({key: record[key] for key in ("id", "status")}), flush=True)
        return record

    with ThreadPoolExecutor(max_workers=protocol["concurrency"]) as pool:
        futures = [pool.submit(work, job) for job in protocol["jobs"]]
        for future in as_completed(futures):
            result["jobs"].append(future.result())
            save(output / "summary.json", result)
    result["jobs"].sort(key=lambda row: row["id"])
    result.update(status="completed" if all(row["status"] == "completed" for row in result["jobs"]) else "incomplete",
                  wall_seconds=time.perf_counter() - started)
    save(output / "summary.json", result)
    print(json.dumps({"status": result["status"], "jobs": len(result["jobs"]),
                      "wall_seconds": result["wall_seconds"]}), flush=True)
    return int(result["status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
