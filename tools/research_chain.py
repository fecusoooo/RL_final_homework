#!/usr/bin/env python3
"""Stage-four M01 tracing; writes a new evidence directory, never the frozen map."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import sys
import time
import traceback
import xml.etree.ElementTree as ET

from stratagemdsl import pipeline
from stratagemdsl.backend.galaxy.actions import ActionLowering
from stratagemdsl.packaging.mpq import open_archive
from trace_case import describe

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n")


def relative(path):
    return str(Path(path).resolve().relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    entry = next(m for m in json.loads((ROOT / "maps/manifest.json").read_text())["map_entries"] if m["id"] == "M01")
    source, base = ROOT / entry["source"], ROOT / entry["base_map"]
    assert digest(source) == entry["source_sha256"]
    save(out / "protocol.json", {"id": "S4-M01-CHAIN", "created_at": datetime.now(timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv], "cwd": str(ROOT), "engine": "offline compiler, not SC2",
        "source": entry, "goal": "Trace M01 through parse/check/lower/compile/pack and render canonical net views",
        "criterion": "All strict pipeline stages pass; retain inputs, returns, line-breakpoint locals, XML/MPQ readback and rendered SVGs",
        "budget_seconds": 180, "seed": None, "oracle": False, "frozen_outputs_modified": False})
    functions = {"parse", "parse_file", "parse_source", "validate", "lower", "emit", "build_net", "analyze", "compile_galaxy",
                 "compile_galaxy_source", "pack", "pack_and_verify", "build_graph_model", "to_dot", "to_net_dot", "render_svg"}
    events, breaks, active, counts = [], [], set(), Counter()
    def profile(frame, event, arg):
        code = frame.f_code
        if "stratagemdsl/" not in code.co_filename or code.co_name not in functions:
            return
        key = (code.co_filename, code.co_firstlineno)
        if event == "call" and counts[key] < 8:
            counts[key] += 1
            active.add(id(frame))
            names = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
            events.append({"event": event, "file": relative(code.co_filename), "line": code.co_firstlineno,
                "function": code.co_name, "inputs": {n: describe(frame.f_locals[n]) for n in names if n in frame.f_locals}})
        elif event == "return" and id(frame) in active:
            active.remove(id(frame))
            events.append({"event": event, "file": relative(code.co_filename), "line": frame.f_lineno,
                "function": code.co_name, "output": describe(arg)})
    def trace(frame, event, arg):
        if frame.f_code.co_filename != pipeline.__file__:
            return None
        if frame.f_code.co_name == "run" and event == "line" and frame.f_lineno in (157, 161, 165, 167, 177, 179, 184):
            r = frame.f_locals.get("r")
            breaks.append({"file": relative(pipeline.__file__), "line": frame.f_lineno,
                "stage": frame.f_locals.get("stage"), "completed": dict(r.stages) if r else {},
                "locals": {n: describe(frame.f_locals[n]) for n in ("strict", "oracle", "gameover", "source", "base_map") if n in frame.f_locals},
                "ast_entities": len(r.strategy.world) if r and r.strategy else None})
        return trace
    start = time.perf_counter()
    report = {"status": "running", "exit_code": 1}
    try:
        sys.setprofile(profile)
        sys.settrace(trace)
        try:
            run = pipeline.run(source, until="pack", strict=True, base_map=base, out_dir=out / "compiler", oracle=False, gameover=False)
        finally:
            sys.setprofile(None)
            sys.settrace(None)
            save(out / "dynamic_calls.json", events)
            save(out / "line_breakpoints.json", breaks)
        save(out / "pipeline.json", {"summary": run.summary(), "traceback": run.traceback})
        if not run.ok:
            raise RuntimeError(run.error)
        readback = {}
        with open_archive(out / "compiler" / (source.stem + ".SC2Map")) as archive:
            for member, expected in (("MapScript.galaxy", run.galaxy.encode()), ("Triggers", run.compiled.trigger_xml.encode())):
                actual = archive.read(member)
                assert actual == expected
                readback[member] = {"exact_equal": True, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()}
            ET.fromstring(archive.read("Objects"))
        save(out / "mpq_readback.json", readback)
        mapping = {"entities": [], "places": [], "transitions": [], "control": []}
        lines = run.galaxy.splitlines()
        def at(symbol):
            return [i + 1 for i, line in enumerate(lines) if symbol in line]
        for name, bound in run.lowerer.bound.items():
            mapping["entities"].append({"dsl": name, "galaxy_global": bound.global_name, "lines": at(bound.global_name)})
        for pid in run.lowerer.net.places:
            symbol = run.lowerer.net_name("m", pid)
            mapping["places"].append({"place": pid, "global": symbol, "lines": at(symbol)})
        for t in run.lowerer.net.transitions:
            mapping["transitions"].append({"transition": t.id, "net": asdict(t), "classification": run.lowerer.transition_kinds[t.id],
                "enabling_lines": at(run.lowerer.net_name("en", t.id)), "firing_lines": at(run.lowerer.net_name("fire", t.id))})
        for obj in [*run.strategy.plan.nodes, *run.strategy.plan.transitions]:
            block = getattr(obj, "actions", None)
            if block:
                for call in block.actions:
                    mapping["control"].append({"site": obj.id, "action": asdict(call), "environment_issues": run.lowerer._is_environment_action(call)})
        mapping["control_source"] = {"file": relative(inspect.getsourcefile(ActionLowering._is_environment_action)),
            "line": inspect.getsourcelines(ActionLowering._is_environment_action)[1]}
        save(out / "dsl_net_galaxy_mapping.json", mapping)
        svgs = []
        for p in sorted((out / "compiler").glob("*.svg")):
            xml = ET.fromstring(p.read_text())
            svgs.append({"path": relative(p), "sha256": digest(p), "labels": [n.text for n in xml.iter() if n.tag.endswith("}text")]})
        assert len(svgs) >= 2
        save(out / "svg_inventory.json", svgs)
        report.update(status="passed", exit_code=0, pipeline=run.summary(), rendered_svgs=len(svgs), dynamic_events=len(events), line_breakpoints=len(breaks),
            source_sha256=digest(source), base_sha256=digest(base), compiler_revision="a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71",
            limitations=["Compiler tracing and MPQ checks are RUN-OFFLINE, not gameplay.", "Graphviz renders canonical graph projections, not observed execution.", "Actual SC2 telemetry is a separate experiment."])
    except Exception:
        report.update(status="failed", traceback=traceback.format_exc())
        print(report["traceback"], file=sys.stderr)
    finally:
        report["wall_seconds"] = time.perf_counter() - start
        save(out / "summary.json", report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
