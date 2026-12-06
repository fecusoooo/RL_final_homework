#!/usr/bin/env python3
"""Retained NET-01/02 inputs through real interchange and SNAKES consumers.

Run only after registration in results/stage5/pnml/protocol.json. --repo selects
an independent baseline/rebuilt checkout; no monkeypatch, map edits or SC2.
A failing baseline is expected to exit 1 and is never converted into a pass.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "pnml_identifier_collision": ROOT / "results/stage4/net/run02/pnml_identifier_collision",
    "plain_halt_collision": ROOT / "results/stage4/net/run03/plain_halt_collision",
}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def structure(net):
    arcs = []
    for t in net.transitions:
        arcs.extend((a.place, t.id, a.weight, a.kind) for a in t.inputs)
        arcs.extend((t.id, a.place, a.weight, "normal") for a in t.outputs)
    return {"places": net.initial_marking(), "transitions": [t.id for t in net.transitions], "arcs": arcs}


def worker(repo, output):
    sys.path.insert(0, str(repo / "src"))
    from stratagemdsl.frontend import parse_file
    from stratagemdsl.net import build_net
    from stratagemdsl.net.pnml import expand_plain, from_pnml, plain_reachability, to_pnml
    from stratagemdsl.net.snakes_bridge import snakes_reachability
    from stratagemdsl.semantics.validator import Validator
    import stratagemdsl.net.pnml as implementation
    assert Path(implementation.__file__).resolve().is_relative_to(repo)
    results = {}
    for name, frozen in CASES.items():
        folder = output / name
        folder.mkdir()
        source = frozen / "input.strat"
        (folder / "input.strat").write_bytes(source.read_bytes())
        result = {"source": str(source.relative_to(ROOT)), "input_sha256": sha(source), "checks": {}}
        try:
            strategy = parse_file(source, "lark")
            diagnostics = Validator(strategy).validate()
            dump(folder / "diagnostics.json", [asdict(d) for d in diagnostics.items])
            net = build_net(strategy)
            original = asdict(net)
            dump(folder / "net.json", original)
            plain = expand_plain(net)
            dump(folder / "plain_net.json", asdict(plain))
            result["checks"]["original_net_unchanged"] = asdict(net) == original
            result["checks"]["original_initials_preserved"] = all(
                plain.places[p].initial == m for p, m in net.initial_marking().items())
            for label, model, text in (("net", net, to_pnml(net)),
                                       ("plain", plain, to_pnml(net, plain=True))):
                (folder / f"{label}.pnml").write_text(text, encoding="utf-8")
                ids = [e.get("id") for e in ET.fromstring(text).iter() if e.get("id") is not None]
                duplicates = [key for key, count in Counter(ids).items() if count > 1]
                expected, actual = structure(model), from_pnml(text)
                dump(folder / f"{label}_readback.json", {
                    "expected": expected, "actual": actual, "duplicate_xml_ids": duplicates,
                    "equal": actual == expected})
                result["checks"][f"{label}_ids_unique"] = not duplicates
                result["checks"][f"{label}_structure_equal"] = actual == expected
            ours = {tuple(sorted(m)) for m in plain_reachability(plain, 100)}
            dump(folder / "ours.json", sorted(ours))
            theirs = snakes_reachability(plain, 100)
            dump(folder / "snakes.json", sorted(theirs))
            result["checks"]["snakes_equal_untruncated"] = ours == theirs and len(ours) < 100 and len(theirs) < 100
            result["checks"]["snakes_terminal_reached"] = any(dict(m).get("done") == 1 for m in theirs)
            result["state_counts"] = {"ours": len(ours), "snakes": len(theirs)}
            if name == "pnml_identifier_collision":
                try:
                    from_pnml((frozen / "net.pnml").read_text(encoding="utf-8"))
                except ValueError as error:
                    result["legacy_duplicate_error"] = str(error)
                    result["checks"]["legacy_duplicate_rejected"] = True
                else:
                    result["checks"]["legacy_duplicate_rejected"] = False
        except Exception:
            result["exception"] = traceback.format_exc()
            (folder / "exception.txt").write_text(result["exception"], encoding="utf-8")
        result["passed"] = bool(result["checks"]) and all(result["checks"].values()) and "exception" not in result
        dump(folder / "result.json", result)
        results[name] = result
    summary = {"repo": str(repo), "python": sys.executable, "results": results,
               "passed": all(r["passed"] for r in results.values()),
               "boundary": "Frozen original non-strict inputs, no new strict input, no SC2. Structure is not full Strategy roundtrip; SNAKES takes plain IR, not XML."}
    dump(output / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--pytest", action="store_true", help="Run only tests/l3_net/test_interchange.py after evidence collection")
    args = parser.parse_args()
    repo, output = args.repo.resolve(), args.output.resolve()
    if args.worker:
        return worker(repo, output)
    output.mkdir(parents=True, exist_ok=False)
    files = sorted((repo / "src").rglob("*.py"))
    files += [repo / "tests/l3_net/test_interchange.py", repo / "docs/COMMANDS.md", Path(__file__).resolve()]
    files += [p for folder in CASES.values() for p in sorted(folder.iterdir()) if p.is_file()]
    command = [sys.executable, str(Path(__file__).resolve()), "--repo", str(repo), "--output", str(output), "--worker"]
    tests = [sys.executable, "-m", "pytest", "-q", "tests/l3_net/test_interchange.py"]
    dump(output / "protocol.json", {
        "registered_at": datetime.now(timezone.utc).isoformat(), "parent": "results/stage5/pnml/protocol.json",
        "commands": [command] + ([tests] if args.pytest else []), "timeout_seconds_total": 180,
        "repo": str(repo), "source_hashes": {str(p): sha(p) for p in files},
        "baseline_evidence": [str(p.relative_to(ROOT)) for p in CASES.values()],
        "budget": "Offline only; 100 states per engine, two frozen sources; no random search or training",
        "success": "Unique IDs and exact arc/initial roundtrip, original initials and net unchanged, terminal actually reached by SNAKES, no exceptions/truncation; strict validity not claimed"})
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(repo / "src"))
    executions = []
    start = time.monotonic()
    for label, cmd, cwd in [("evidence", command, ROOT)] + ([("tests", tests, repo)] if args.pytest else []):
        began = datetime.now(timezone.utc).isoformat()
        with (output / f"{label}.stdout.txt").open("w") as stdout, (output / f"{label}.stderr.txt").open("w") as stderr:
            try:
                proc = subprocess.run(cmd, cwd=cwd, env=environment, stdout=stdout, stderr=stderr,
                                      timeout=max(1, 180 - (time.monotonic() - start)))
                code, timed_out = proc.returncode, False
            except subprocess.TimeoutExpired:
                code, timed_out = 124, True
        executions.append({"command": cmd, "cwd": str(cwd), "started": began,
                           "finished": datetime.now(timezone.utc).isoformat(), "exit_code": code, "timed_out": timed_out})
        dump(output / "execution.json", executions)
    print(json.dumps({"output": str(output), "executions": executions}))
    return 0 if all(e["exit_code"] == 0 for e in executions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
