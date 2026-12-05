#!/usr/bin/env python3
"""Collect the single tutorial case's compiler evidence; never launch StarCraft II.

Run under env/activate-sc2.sh: python tools/trace_case.py prepare, then analyze.
The prepare phase packs exactly one strict, non-oracle, non-gameover map and
exports its R2 spec without repacking. Analyze only lowers an oracle comparison.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import difflib
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "cases/tutorial/01_event_redeploy.strat"
TYPED = ROOT / "cases/tutorial/03_typed_feint.strat"
BASE = ROOT / "work/repos/StratagemDSL-RL/assets/base_maps/sdjx_te.SC2Map"
OUT = ROOT / "results/stage2/compiler"
TRACE = ROOT / "results/stage2/trace"
MARL = ROOT / "results/stage2/marl"
STEM = SOURCE.stem


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def command(label, args, expected=0):
    started = time.time()
    p = subprocess.run([str(a) for a in args], cwd=ROOT, capture_output=True, text=True)
    (TRACE / f"{label}.stdout.txt").write_text(p.stdout, encoding="utf-8")
    (TRACE / f"{label}.stderr.txt").write_text(p.stderr, encoding="utf-8")
    record = {"label": label, "argv": [str(a) for a in args], "cwd": str(ROOT),
              "exit_code": p.returncode, "expected_exit": expected, "seconds": time.time() - started,
              "stdout": relative(TRACE / f"{label}.stdout.txt"), "stderr": relative(TRACE / f"{label}.stderr.txt")}
    with (TRACE / "commands.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)
    if p.returncode != expected:
        raise RuntimeError(f"{label}: exit {p.returncode}; see saved stdout/stderr")
    return p


def describe(value):
    out = {"type": f"{type(value).__module__}.{type(value).__qualname__}"}
    if value is None or isinstance(value, (bool, int, float, Path)):
        out["value"] = str(value) if isinstance(value, Path) else value
    elif isinstance(value, str):
        out.update(length=len(value), preview=value[:160])
    elif isinstance(value, (list, tuple, dict, set)):
        out["length"] = len(value)
    elif hasattr(value, "name"):
        out["name"] = value.name
    return out


def pipeline_trace():
    from stratagemdsl import pipeline
    selected = {"parse", "parse_file", "parse_source", "validate", "lower", "emit", "build_net", "analyze",
                "compile_galaxy", "compile_galaxy_source", "pack", "pack_and_verify", "_is_environment_action"}
    events, hits, active = [], Counter(), set()
    def profile(frame, event, arg):
        code = frame.f_code
        filename = code.co_filename
        if "stratagemdsl/" not in filename or code.co_name not in selected:
            return
        key = (filename, code.co_firstlineno)
        if event == "call" and hits[key] < 6:
            hits[key] += 1
            active.add(id(frame))
            names = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
            events.append({"event": "call", "symbol": code.co_qualname if hasattr(code, "co_qualname") else code.co_name,
                           "file": relative(filename), "line": code.co_firstlineno,
                           "inputs": {n: describe(frame.f_locals[n]) for n in names if n in frame.f_locals}})
        elif event == "return" and id(frame) in active:
            active.remove(id(frame))
            events.append({"event": "return", "symbol": code.co_name, "file": relative(filename),
                           "line": frame.f_lineno, "output": describe(arg)})
    breaks = []
    def trace(frame, event, arg):
        if frame.f_code.co_filename == pipeline.__file__ and frame.f_code.co_name == "run" and event == "line" and frame.f_lineno in {157, 161, 165, 167, 177}:
            breaks.append({"file": relative(frame.f_code.co_filename), "line": frame.f_lineno,
                           "stage": frame.f_locals.get("stage"),
                           "locals": {n: describe(frame.f_locals[n]) for n in ("strict", "oracle", "gameover", "source", "base_map") if n in frame.f_locals}})
        return trace if frame.f_code.co_filename == pipeline.__file__ else None
    sys.setprofile(profile)
    sys.settrace(trace)
    try:
        result = pipeline.run(SOURCE, until="pack", strict=True, frontend="lark", base_map=BASE,
                              out_dir=OUT, oracle=False, gameover=False)
    finally:
        sys.setprofile(None)
        sys.settrace(None)
        save(TRACE / "dynamic_calls.json", events)
        save(TRACE / "breakpoints.json", breaks)
    save(TRACE / "pipeline_execution.json", {"summary": result.summary(), "traceback": result.traceback})
    print(json.dumps(result.summary(), indent=2))
    return 0 if result.ok else 1


def prepare():
    command("strict_pack", [sys.executable, __file__, "_pipeline"])
    command("export_spec", [sys.executable, ROOT / "work/repos/StratagemDSL-MARL/tools/strat2sc2te.py", SOURCE,
                             "--map", OUT / f"{STEM}.SC2Map", "--base-map", BASE,
                             "--step-mul", "8", "--limit", "400", "-o", MARL])
    spec = json.loads((MARL / STEM / f"{STEM}.sc2te.json").read_text())
    assert spec["map"]["sha256"] == digest(OUT / f"{STEM}.SC2Map")
    assert spec["env"] == {"limit": 400, "step_mul": 8}
    assert not spec["map"]["oracle"] and not spec["map"]["gameover"]
    save(TRACE / "spec_ready.json", {"spec": relative(MARL / STEM / f"{STEM}.sc2te.json"), "sha256": digest(MARL / STEM / f"{STEM}.sc2te.json"), "checks": "passed"})

def analyze(*, resume=False):
    from stratagemdsl import pipeline
    from stratagemdsl.frontend import parse_file
    from stratagemdsl.net import analyze as net_analyze, build_net
    from stratagemdsl.net.pnml import expand_plain, from_pnml, plain_reachability, to_pnml
    from stratagemdsl.net.snakes_bridge import cross_check, snakes_reachability
    from stratagemdsl.packaging.mpq import open_archive
    from stratagemdsl.semantics.patterns.checker import PatternChecker
    from stratagemdsl.semantics.patterns.report import format_pattern_report
    from stratagemdsl.backend.galaxy.actions import ActionLowering

    asts = {}
    for frontend in ("lark", "antlr"):
        if not resume:
            command(f"parse_{frontend}", [ROOT / ".conda/sc2/bin/strat", "parse", SOURCE, "--frontend", frontend,
                                          "--json", TRACE / f"{STEM}.{frontend}.ast.json"])
        asts[frontend] = json.loads((TRACE / f"{STEM}.{frontend}.ast.json").read_text())
    equal = asts["lark"] == asts["antlr"]
    assert equal
    save(TRACE / "parser_agreement.json", {"equal": equal, "frontends": ["lark", "antlr"], "fallback_used": False})
    if not resume:
        command("strict_check", [ROOT / ".conda/sc2/bin/strat", "check", SOURCE, "--pattern-report"])
        command("net_cross_check", [ROOT / ".conda/sc2/bin/strat", "net", SOURCE, "--cross-check", "--pnml", TRACE / f"{STEM}.pnml"])
    strategy = parse_file(SOURCE, "lark")
    if not (resume and (TRACE / "net_reachability.json").exists()):
        net = build_net(strategy)
        report = net_analyze(net)
        plain = expand_plain(net)
        ours = {tuple(sorted(marking)) for marking in plain_reachability(plain)}
        theirs = snakes_reachability(plain)
        cc = cross_check(net)
        assert cc.ok and not cc.skipped and ours == theirs
        plain_text = to_pnml(net, plain=True)
        (TRACE / f"{STEM}.plain.pnml").write_text(plain_text)
        save(TRACE / "net_reachability.json", {"analysis": report.summary(), "components": [asdict(c) for c in report.components],
             "cross_check": asdict(cc), "ours_plain_markings": sorted(ours), "snakes_plain_markings": sorted(theirs),
             "pnml_readback": from_pnml((TRACE / f"{STEM}.pnml").read_text()), "plain_pnml_readback": from_pnml(plain_text),
             "limits": {"analysis_per_component": 50000, "cross_check_ours": 20000, "snakes": 200000},
             "boundary": "SNAKES compares untimed guard-free P/T skeleton only; no priorities, maximal progress, SC2 geometry, event truth or gameplay proof."})
    net_evidence = json.loads((TRACE / "net_reachability.json").read_text())
    from stratagemdsl.registry.builtins import ENTITY_KIND_TYPE
    primary_pattern = PatternChecker(strategy, {e.name: ENTITY_KIND_TYPE[e.kind] for e in strategy.world}).check()
    typed = parse_file(TYPED, "lark")
    typed_pattern = PatternChecker(typed, {e.name: ENTITY_KIND_TYPE[e.kind] for e in typed.world}).check()
    assert typed_pattern.checked and typed_pattern.passed and typed_pattern.witnesses
    save(TRACE / "pattern_witnesses.json", {"primary": asdict(primary_pattern), "primary_status": primary_pattern.status,
         "typed": asdict(typed_pattern), "typed_status": typed_pattern.status, "typed_bindings": typed.intent.pattern_bindings,
         "boundary": "01 has no pattern; only 03's explicit typed bindings and causal fact witnesses are checked, not compiled or played."})
    (TRACE / "typed_pattern_report.txt").write_text(format_pattern_report(typed_pattern))
    negative = TRACE / "negative_unknown_actor.strat"
    original = SOURCE.read_text()
    changed = original.replace("move(allies, gate);", "move(ghost, gate);", 1)
    assert changed != original
    negative.write_text(changed)
    command("negative_strict_check", [ROOT / ".conda/sc2/bin/strat", "check", negative], expected=1)
    oracle = pipeline.run(SOURCE, until="lower", strict=True, out_dir=OUT / "oracle", oracle=True, gameover=False)
    assert oracle.ok, oracle.error
    normal_text = (OUT / f"{STEM}.galaxy").read_text()
    (TRACE / "oracle.diff").write_text("".join(difflib.unified_diff(normal_text.splitlines(True), oracle.galaxy.splitlines(True), fromfile="non_oracle.galaxy", tofile="oracle.galaxy")))
    decisions = []
    from stratagemdsl.backend.galaxy import GalaxyLowerer
    for mode in (False, True):
        lowerer = GalaxyLowerer(strategy, oracle=mode, gameover=False)
        calls = [a for n in strategy.plan.nodes if getattr(n, "actions", None) for a in n.actions.actions]
        calls += [a for t in strategy.plan.transitions if t.actions for a in t.actions.actions]
        for call in calls:
            decisions.append({"oracle": mode, "action": asdict(call), "emit_in_environment": lowerer._is_environment_action(call)})
    save(TRACE / "control_ownership.json", {"decisions": decisions, "implementation": {"file": relative(inspect.getsourcefile(ActionLowering._is_environment_action)), "line": inspect.getsourcelines(ActionLowering._is_environment_action)[1], "source": inspect.getsource(ActionLowering._is_environment_action)}, "boundary": "Actual lowering and function-return evidence only, not a gameplay claim; oracle map was not compiled or packed."})
    readback = {}
    with open_archive(OUT / f"{STEM}.SC2Map") as archive:
        for member, expected in (("MapScript.galaxy", normal_text.encode()), ("Triggers", (OUT / f"{STEM}.Triggers.xml").read_bytes())):
            data = archive.read(member)
            assert data == expected
            readback[member] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "exact_equal": True}
        objects = archive.read("Objects")
        ET.fromstring(objects)
        readback["Objects"] = {"bytes": len(objects), "sha256": hashlib.sha256(objects).hexdigest(), "xml_parse": "passed", "merge_verification": "compiler/result.json map fields"}
    save(TRACE / "map_readback.json", readback)
    svg = []
    for path in sorted(OUT.glob("*.svg")):
        root = ET.fromstring(path.read_text())
        svg.append({"file": relative(path), "root": root.tag, "bytes": path.stat().st_size, "text_labels": [e.text for e in root.iter() if e.tag.endswith("}text")]})
    assert len(svg) >= 2
    save(TRACE / "svg_readback.json", svg)
    inventory = {}
    for path in [SOURCE, TYPED, BASE, Path(__file__)] + [p for folder in (OUT, TRACE, MARL / STEM) for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "summary.json"]:
        inventory[relative(path)] = {"sha256": digest(path), "bytes": path.stat().st_size}
    save(TRACE / "summary.json", {"case": STEM, "tutorial_not_original": True, "source_sha256": digest(SOURCE), "base_map_sha256": digest(BASE),
         "commands": "results/stage2/trace/commands.jsonl", "dynamic_calls": "results/stage2/trace/dynamic_calls.json", "breakpoints": "results/stage2/trace/breakpoints.json",
         "pipeline": json.loads((OUT / "result.json").read_text()), "parser_equal": equal, "strict": True,
         "net": net_evidence["analysis"], "snakes": net_evidence["cross_check"], "primary_pattern_status": primary_pattern.status,
         "typed_pattern_status": typed_pattern.status, "negative_expected_exit": 1, "map_readback": readback,
         "svg_readback": svg, "spec": relative(MARL / STEM / f"{STEM}.sc2te.json"), "hashes": inventory,
         "boundaries": ["No SC2 process launched by this runner; map readback is not gameplay proof.", "Oracle control comparison is source-level and dynamic function-return evidence only.", "SNAKES is guard-free structural comparison, not event or geometry verification.", "Plaxtony optional checker skip is recorded in compiler/galaxy_check.json.", "The 03 case is only a typed pattern witness, never a second original scenario."]})


def main():
    mode = argparse.ArgumentParser(description=__doc__)
    mode.add_argument("phase", choices=("prepare", "analyze", "analyze-resume", "_pipeline"))
    args = mode.parse_args()
    for path in (OUT, TRACE, MARL):
        path.mkdir(parents=True, exist_ok=True)
    try:
        if args.phase == "_pipeline":
            return pipeline_trace()
        if args.phase == "prepare":
            prepare()
        else:
            analyze(resume=args.phase == "analyze-resume")
        return 0
    except Exception:
        failure = traceback.format_exc()
        with (TRACE / "runner_failures.jsonl").open("a") as f:
            f.write(json.dumps({"phase": args.phase, "traceback": failure, "exit": 1}) + "\n")
        print(failure, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
