#!/usr/bin/env python3
"""Retain narrow RUN-OFFLINE bridge regression attempts, never launch real SC2 or remote clients."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
R1 = ROOT / "work/repos/StratagemDSL-RL"
R3 = ROOT / "work/repos/LLM-PySC2"


def child(output):
    import pysc2
    import stratagemdsl
    import stratagemdsl.play.observe as observe
    import stratagemdsl.play.plansim as plansim
    import llm_pysc2.stratagem.runtime as runtime
    import pytest
    modules = {name: str(Path(module.__file__).resolve()) for name, module in
               (("pysc2", pysc2), ("stratagemdsl", stratagemdsl), ("observe", observe),
                ("plansim", plansim), ("runtime", runtime))}
    (output / "imports.json").write_text(json.dumps(modules, indent=2) + "\n")
    assert Path(sys.executable).resolve().is_relative_to(ROOT / ".conda/llm")
    assert Path(modules["pysc2"]).is_relative_to(R3)
    assert Path(modules["runtime"]).is_relative_to(R3)
    for name in ("stratagemdsl", "observe", "plansim"):
        assert Path(modules[name]).is_relative_to(R1 / "src")
    return pytest.main(["-q", "-ra", str(R3 / "tests/test_stratagem_evidence.py"),
        str(R3 / "tests/test_stratagem_bridge.py") + "::test_bundle_and_config",
        str(R3 / "tests/test_stratagem_bridge.py") + "::test_zerg_forces_get_their_own_commanders_on_the_fake_engine",
        str(R3 / "tests/test_stratagem_bridge.py") + "::test_terran_plan_runs_to_a_result",
        "--basetemp=" + str(output / "pytest"), "--junitxml=" + str(output / "junit.xml")])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    if args.child:
        return child(out)
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join((str(R1 / "src"), str(R3)))
    command = [str(ROOT / ".conda/llm/bin/python"), str(Path(__file__).resolve()),
               "--child", "--output", str(out)]
    files = [Path(__file__), R3 / "tests/test_stratagem_evidence.py", R3 / "tests/test_stratagem_bridge.py",
             R3 / "docs/STRATAGEM_BRIDGE.md"]
    files += [R3 / "llm_pysc2/stratagem" / name for name in
              ("runtime.py", "agent.py", "runner.py", "fake_sc2/engine.py")]
    files += [R1 / "src/stratagemdsl/play" / name for name in
              ("game.py", "observe.py", "plantracker.py", "plansim.py")]
    hashes = {}
    for path in files:
        rel = path.relative_to(ROOT)
        blob = path.read_bytes()
        hashes[str(rel)] = hashlib.sha256(blob).hexdigest()
        copy = out / "source" / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(blob)
    protocol = {"label": "RUN-OFFLINE", "parent": "results/stage5/bridge/protocol.json",
                "created_at": datetime.now(timezone.utc).isoformat(), "command": command,
                "cwd": str(out), "PYTHONPATH": env["PYTHONPATH"], "timeout_seconds": 300,
                "source_hashes": hashes}
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=out, env=env, capture_output=True, timeout=300)
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr = 124, error.stdout or b"", error.stderr or b""
    (out / "stdout.txt").write_bytes(stdout)
    (out / "stderr.txt").write_bytes(stderr)
    inputs = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (out / "pytest").rglob("*") if p.is_file() and p.suffix in (".pb", ".strat", ".SC2Map")}
    summary = {"label": "RUN-OFFLINE", "exit_code": code, "seconds": time.monotonic() - started,
               "input_hashes": inputs, "boundary": "Deterministic provider and fake engine only; no new SC2, no LLM inference."}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"output": str(out), "exit_code": code, "seconds": summary["seconds"]}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
