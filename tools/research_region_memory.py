#!/usr/bin/env python3
"""Record the actual R1 region/plan consumer on fixed partial-visibility frames."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--expect", choices=("regression", "fixed"), required=True)
    args = p.parse_args()
    repo, out = args.repo.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    test = repo / "tests/play/test_observed_regions.py"
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in
              (test, repo / "src/stratagemdsl/play/observe.py", repo / "src/stratagemdsl/play/plantracker.py")}
    protocol = {"id": "S5-R1-PARTIAL-REGION", "parent": "results/stage5/observer-followup/protocol.json",
        "command": [sys.executable, *sys.argv], "cwd": str(ROOT), "created_at": datetime.now(timezone.utc).isoformat(),
        "repo": str(repo), "expect": args.expect, "source_hashes": hashes,
        "engine": "RUN-OFFLINE actual Frame/ForceTracker/PlanTracker, no SC2", "budget_seconds": 30}
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    start = time.perf_counter()
    sys.path.insert(0, str(repo / "src"))
    spec = importlib.util.spec_from_file_location("region_consumer_probe", test)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    trace = module.partial_visibility_trace()
    import stratagemdsl.play.observe as implementation
    assert Path(implementation.__file__).resolve().is_relative_to(repo)
    (out / "trace.json").write_text(json.dumps(trace, indent=2) + "\n")
    inputs_hash = hashlib.sha256(json.dumps(trace["inputs"], sort_keys=True).encode()).hexdigest()
    rows = trace["rows"]
    premature = rows[2]["outcome"] == 1
    retained_movement = rows[4]["outcome"] == 1
    fixed = (not premature and rows[1]["events"] == rows[2]["events"] == [] and retained_movement)
    passed = premature if args.expect == "regression" else fixed
    result = {"expectation_met": passed, "premature_terminal_on_resighting": premature,
        "genuine_movement_still_reaches_terminal": retained_movement, "input_sha256": inputs_hash,
        "source_module": implementation.__file__, "wall_seconds": time.perf_counter() - start,
        "exit_code": 0 if passed else 1, "active_trace": [r["active"] for r in rows],
        "boundary": "Synthetic visible-only frames model adapter Snapshot filtering; this is not a new game or full visibility proof."}
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
