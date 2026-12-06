#!/usr/bin/env python3
"""Archive focused RUN-OFFLINE simulator/provider evidence without launching SC2."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
R1 = ROOT / "work/repos/StratagemDSL-RL"
R2 = ROOT / "work/repos/StratagemDSL-MARL"
BASELINE = "19c48063fc735824d7021e95a8c2cad94ed02098"
TEST1 = R1 / "tests/play/test_plansim_death_evidence.py"
TEST2 = R2 / "tests/test_fake_death_evidence.py"


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", help="Unique immutable run directory name")
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    out = ROOT / "results/stage5/simulator" / args.run
    out.mkdir(parents=True, exist_ok=False)
    inputs = [Path(__file__).resolve(), ROOT / "results/stage5/simulator/protocol.json", TEST1, TEST2,
              R1 / "examples/learning/04_petri_sync_counter.strat",
              R1 / "assets/base_maps/arid_plateau.SC2Map",
              R1 / "src/stratagemdsl/play/plansim.py", R1 / "src/stratagemdsl/play/game.py",
              R1 / "src/stratagemdsl/play/observe.py", R1 / "src/stratagemdsl/play/plantracker.py",
              R1 / "src/stratagemdsl/play/unitdata.py", R1 / "src/stratagemdsl/net.py",
              R2 / "sc2_tactics/stratagem/fake_sc2.py", R2 / "sc2_tactics/stratagem/plan.py",
              R2 / "sc2_tactics/stratagem/env.py", R2 / "sc2_tactics/stratagem/spec.py"]
    manifest = []
    for path in inputs:
        # The net module may be a package; archive all its Python source instead.
        paths = [path] if path.is_file() else sorted(path.with_suffix("").rglob("*.py"))
        for source in paths:
            relative = source.relative_to(ROOT)
            data = source.read_bytes()
            dest = out / "inputs" / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            manifest.append({"path": str(relative), "sha256": hashlib.sha256(data).hexdigest()})
    env = os.environ.copy()
    env["PYTHONPATH"] = str(R1 / "src")
    env["PYTHONNOUSERSITE"] = "1"
    env["STRAT_BASE_MAPS"] = str(R1 / "assets/base_maps")
    env["STORMLIB_PATH"] = str(R1 / "assets/native/libstorm.so")
    env["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
    cmd = [sys.executable, "-m", "pytest", "-q", "-s", "--disable-warnings", str(TEST1), str(TEST2)]
    if args.baseline:
        baseline_cmd = ["git", "-C", str(R2), "show", BASELINE + ":sc2_tactics/stratagem/fake_sc2.py"]
        result = subprocess.run(baseline_cmd, capture_output=True)
        (out / "baseline.stderr").write_bytes(result.stderr)
        save(out / "baseline-command.json", {"command": baseline_cmd, "exit_code": result.returncode})
        result.check_returncode()
        source = out / "baseline_fake_sc2.py"
        source.write_bytes(result.stdout)
        manifest.append({"path": str(source.relative_to(ROOT)), "sha256": hashlib.sha256(result.stdout).hexdigest()})
        env["F2_BASELINE_PROVIDER"] = str(source)
        cmd = cmd[:6] + [str(TEST2), "-k", "debug_deaths_across_advances"]
    save(out / "manifest.json", manifest)
    save(out / "command.json", {"label": "RUN-OFFLINE", "command": cmd, "cwd": str(ROOT),
                                "environment": {key: env[key] for key in (
                                    "PYTHONPATH", "PYTHONNOUSERSITE", "STRAT_BASE_MAPS", "STORMLIB_PATH",
                                    "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION")},
                                "baseline_provider": env.get("F2_BASELINE_PROVIDER"),
                                "expected_failure": args.baseline})
    result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, timeout=240)
    (out / "stdout.txt").write_bytes(result.stdout)
    (out / "stderr.txt").write_bytes(result.stderr)
    save(out / "result.json", {"label": "RUN-OFFLINE", "exit_code": result.returncode,
                              "expected_failure": args.baseline})
    print(result.stdout.decode(errors="replace"))
    print(result.stderr.decode(errors="replace"), file=sys.stderr)
    print(json.dumps({"artifacts": str(out.relative_to(ROOT)), "exit_code": result.returncode}))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
