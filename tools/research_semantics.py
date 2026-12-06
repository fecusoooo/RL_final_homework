#!/usr/bin/env python3
"""Bounded offline Q03/Q08/Q09 research; never edits upstream or starts SC2.

Source AST inspection inventories diagnostic definitions only. Behavioral evidence
comes from calling the real parser, Validator, pipeline and MARL consumers.
Each output directory is immutable; a repeated run needs a new --output.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
RL = ROOT / "work/repos/StratagemDSL-RL"
MARL = ROOT / "work/repos/StratagemDSL-MARL"
SRC = RL / "src/stratagemdsl"


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return str(path.relative_to(ROOT))


BASE = '''strategy SemanticsProbe {
 world {
  force f { side = ally; }
  force e { side = enemy; }
  asset a { side = enemy; }
  region r { }
 }
 intent { primary destroyed(a); success destroyed(a); failure not alive(f); }
 plan {
  start [s, watch];
  phase s { purpose "Observe stimulus"; actors [f]; focus [a]; do { hold(e); } }
  phase mid { purpose "Exploit"; do { attack(f, a); } }
  phase win { purpose "Confirmed success"; terminal success; }
  phase watch { purpose "Independent failure monitor"; }
  phase loss { purpose "Confirmed failure"; terminal failure; }
  transition go: s -> mid { on enter(f, r); when alive(f); do { retarget(e, a); } priority 10; }
  transition finish: mid -> win { when destroyed(a) and not (not alive(f)); priority 10; }
  transition lose: watch -> loss { when not alive(f); priority 0; }
 }
 binding sc2 {
  f = unit_group(owner=1, unit_type="Marine", count=1, spawn=point_xy(10,10));
  e = unit_group(owner=2, unit_type="Marine", count=1, spawn=point_xy(20,20));
  a = unit(owner=2, unit_type="Pylon", at=point_xy(25,25));
  r = circle(center=point_xy(15,15), radius=3);
  __setup__ = setup(terminal_policy="first_wins", fog=false);
 }
}
'''


def new_cases():
    cases = []

    def case(name, source, expected=(), note="deterministic minimal source mutation"):
        cases.append({"id": name, "source": source, "expected": list(expected), "origin": note})

    def mutate(name, old, new, expected, source=BASE):
        if old not in source:
            raise ValueError(f"case authoring anchor absent: {name}")
        case(name, source.replace(old, new, 1), expected)

    case("minimal_valid", BASE)
    guard = "when alive(f);"
    expressions = {
        "unknown_name": ("alive(ghost)", "T001_UNKNOWN_NAME"),
        "not_number": ("not 1", "T010_EXPECT_BOOL"),
        "minus_bool": ("-true > 0", "T011_EXPECT_NUMBER"),
        "arithmetic_type": ("true + 1 > 0", "T020_ARITH_TYPES"),
        "comparison_type": ("true < 1", "T021_COMPARE_TYPES"),
        "equality_type": ("f == r", "T022_EQUALITY_TYPES"),
        "bool_type": ("1 and true", "T023_BOOL_TYPES"),
        "unknown_function": ("unregistered(f)", "T030_UNKNOWN_FUNCTION"),
        "negative_time": ("after(-1)", "T080_NEGATIVE_TIME"),
        "phase_reference": ("active(ghost)", "T081_PHASE_REFERENCE"),
        "visibility_side": ('visible_to("neutral", a)', "T091_VISIBILITY_SIDE"),
        "bad_filter": ('count_matching(f, "Bogus") > 0', "T090_FILTER_SPEC"),
        "bad_vocabulary": ('state(f, "Bogus")', "T101_VOCAB"),
        "empty_memory_key": ('marked("")', "T110_MEMORY_KEY"),
        "unwritten_memory": ('marked("flag")', "W111_MEMORY_UNWRITTEN"),
        "arity": ("alive(f, e)", "T060_ARITY"),
        "argument_type": ("alive(r)", "T061_ARGUMENT_TYPES"),
        "boolean_context": ("count(f)", "T070_BOOL_CONTEXT"),
        "legacy_alias": ("path_passable(r)", "W110_LEGACY_API"),
        "impossible_guard": ("count(f) > 1", "E004_IMPOSSIBLE_GUARD"),
        "empty_distance": ("distance(f, e) < 5", "E005_EMPTY_DISTANCE"),
        "elapsed_scope": ("elapsed(mid) > 1", "E011_ELAPSED_SCOPE"),
        "visibility_without_fog": ('visible_to("ally", a)', "W103_VISIBILITY_WITHOUT_FOG"),
        "unsupported_guard": ("relieved(a)", "E010_BACKEND_CAPABILITY"),
        "window_without_timer": ("window_held(s, 1)", "E120_WINDOW_TIMER"),
    }
    for name, (expr, code) in expressions.items():
        mutate(name, guard, f"when {expr};", [code])
    mutate("event_context", "primary destroyed(a);", "primary event_amount() > 0;", ["T080_EVENT_CONTEXT"])
    mutate("unknown_event", "on enter(f, r);", "on unregistered(f);", ["T040_UNKNOWN_EVENT"])
    mutate("timer_duration", "on enter(f, r);", "on timer(s, 0);", ["T082_TIMER_DURATION"])
    mutate("unknown_action", "hold(e);", "unregistered(e);", ["T050_UNKNOWN_ACTION"])
    mutate("memory_kind", "hold(e);", 'remember("x", 1); mark("x");', ["T111_MEMORY_KIND"])
    mutate("tag_slots", "hold(e);", " ".join(f'tag(f, "k{i}", 1);' for i in range(65)), ["T112_TAG_SLOTS"])
    mutate("duplicate_entity", "force f { side = ally; }", "force f { side = ally; } force f { }", ["S001_DUP_ENTITY"])
    mutate("unknown_side", "side = ally;", "side = unusual;", ["S010_UNKNOWN_SIDE"])
    for name, decl, code in [
        ("derived_shadow", "derive f = true;", "D001_DERIVED_SHADOWS_SYMBOL"),
        ("derived_cycle", "derive x = y; derive y = x;", "D002_DERIVED_CYCLE"),
        ("derived_type", "derive x = r;", "D003_DERIVED_TYPE"),
    ]:
        mutate(name, " plan {", " semantics { " + decl + " }\n plan {", [code])
    edits = [
        ("duplicate_node", 'phase mid {', 'phase s { purpose "duplicate"; } phase mid {', "P002_DUP_NODE"),
        ("start_unknown", "start [s, watch];", "start [ghost, watch];", "P003_START_NOT_FOUND"),
        ("start_duplicate", "start [s, watch];", "start [s, s, watch];", "P006_DUP_START"),
        ("start_not_phase", "start [s, watch];", "start [p, watch]; place p { initial 1; capacity 1; }", "P004_START_NOT_PHASE"),
        ("duplicate_transition", "transition finish:", "transition go:", "P005_DUP_TRANSITION"),
        ("bad_source", "go: s -> mid", "go: ghost -> mid", "P006_BAD_SOURCE"),
        ("bad_target", "go: s -> mid", "go: s -> ghost", "P007_BAD_TARGET"),
        ("duplicate_priority", "transition go:", "transition other: s -> mid { when alive(f); priority 10; } transition go:", "P009_DUP_PRIORITY"),
        ("no_trigger", "on enter(f, r); when alive(f);", "", "P010_NO_TRIGGER"),
        ("empty_purpose", 'purpose "Observe stimulus";', 'purpose "";', "P011_EMPTY_PURPOSE"),
        ("unknown_actor", "actors [f]", "actors [ghost]", "P012_UNKNOWN_ACTOR"),
        ("actor_not_force", "actors [f]", "actors [a]", "P013_ACTOR_NOT_FORCE"),
        ("unknown_focus", "focus [a]", "focus [ghost]", "P014_UNKNOWN_FOCUS"),
        ("terminal_outgoing", 'do { hold(e); } }', 'do { hold(e); } terminal failure; }', "P015_TERMINAL_OUTGOING"),
        ("local_dead_end", 'phase mid {', 'phase stranded { purpose "Deliberate idle branch"; } phase mid {', "P016_NONTERMINAL_DEAD_END"),
        ("unreachable", 'phase mid {', 'phase isolated { purpose "Unreachable"; terminal failure; } phase mid {', "P030_UNREACHABLE"),
        ("place_capacity", 'phase mid {', 'place p { initial 2; capacity 1; } phase mid {', "P050_PLACE_CAPACITY"),
        ("repeatable_terminal", 'purpose "Confirmed success";', 'purpose "Confirmed success"; repeatable;', "P052_REPEATABLE_TERMINAL"),
        ("missing_binding", '  r = circle(center=point_xy(15,15), radius=3);', '', "B003_MISSING_BINDING"),
        ("duplicate_binding", '  r = circle', '  r = circle(center=point_xy(15,15), radius=3);\n  r = circle', "B002_DUP_BINDING"),
        ("binding_literal", 'r = circle(center=point_xy(15,15), radius=3);', 'r = 1;', "B004_BINDING_CALL_EXPECTED"),
        ("binding_kind", 'r = circle(center=point_xy(15,15), radius=3);', 'r = route();', "B005_BINDING_KIND"),
        ("unknown_binding", '  r = circle', '  ghost = circle(center=point_xy(1,1), radius=1);\n  r = circle', "B006_UNKNOWN_BINDING_TARGET"),
        ("bad_setup", 'fog=false', 'fog=1', "B008_BAD_SETUP"),
        ("bad_sides", 'fog=false', 'fog=false, sides=1', "B110_BAD_SIDES"),
        ("unsupported_sides", 'fog=false', 'fog=false, sides=[side("ally", players=[1,3])]', "B112_UNSUPPORTED_SIDES"),
        ("strict_owner", 'f = unit_group(owner=1', 'f = unit_group(owner=2', "E014_OWNER_SIDE_MISMATCH"),
        ("terminal_policy", 'terminal_policy="first_wins"', 'terminal_policy="legacy"', "E001_TERMINAL_POLICY"),
        ("phase_contract", 'focus [a];', 'focus [a]; entry alive(f);', "E002_PHASE_CONTRACT"),
        ("terminal_start", "start [s, watch];", "start [s, watch, win];", "E003_TERMINAL_START"),
        ("unconfirmed_success", 'when destroyed(a) and not (not alive(f));', 'when alive(f);', "E007_UNCONFIRMED_SUCCESS"),
        ("success_race", 'when destroyed(a) and not (not alive(f));', 'when destroyed(a);', "E008_SUCCESS_FAILURE_RACE"),
        ("parallel_orders", 'do { hold(e); }', 'do parallel { hold(e); move(e, r); }', "W102_REPLACED_ORDER"),
        ("rewrite_warning", 'hold(e);', 'force_kill(e);', "W110_REWRITE"),
        ("rewrite_success", 'purpose "Confirmed success";', 'purpose "Confirmed success"; do { force_kill(e); }', "E122_REWRITE_SUCCESS"),
        ("reveal_scope", 'retarget(e, a);', 'reveal_while("ally", r);', "E123_REVEAL_SCOPE"),
        ("no_fly_warning", 'hold(e);', 'no_fly(r);', "W112_NO_FLY"),
        ("scripted_build", 'hold(e);', 'build(e, a, r);', "W113_SCRIPTED_BUILD"),
    ]
    for name, old, new, code in edits:
        mutate(name, old, new, [code])
    mutate("no_backend", " binding sc2 {" + BASE.split(" binding sc2 {", 1)[1], "}\n", ["B001_NO_BACKEND"])
    mutate("focus_type", "focus [a]", "focus [x]", ["P014_FOCUS_TYPE"], BASE.replace(" plan {", " semantics { derive x = true; } plan {"))
    mutate("owner_side_table", 'f = unit_group(owner=1', 'f = unit_group(owner=2', ["B111_OWNER_SIDE"], BASE.replace('fog=false', 'fog=false, sides=[side("ally", players=[1])]'))
    mutate("dynamic_death", "on enter(f, r);", "on unit_died(e);", ["E006_DYNAMIC_DEATH"], BASE.replace('e = unit_group(owner=2, unit_type="Marine", count=1, spawn=point_xy(20,20))', 'e = dynamic_group(owner=2, unit_type="Marine")'))
    mutate("shadowed_branch", "transition go:", "transition first: s -> mid { on enter(f, r); when true; priority 0; } transition go:", ["E009_SHADOWED_BRANCH"])
    expr = " and ".join("(alive(f) or alive(e))" for _ in range(7))
    mutate("proof_limit", guard, f"when {expr};", ["W101_PROOF_LIMIT"])
    # A legal type signature with an unsupported concrete point demonstrates the probe gap.
    mutate("capability_probe_only", 'r = circle(center=point_xy(15,15), radius=3);', 'r = region_id(1);', ["E010_BACKEND_CAPABILITY"])
    # Parser accepts explicit arcs; each malformed semantic condition stays in its own source.
    for name, frm, to, extras, code in [
        ("unknown_arc", "s, ghost", "mid", "", "P040_BAD_ARC"),
        ("duplicate_arc", "s, s", "mid", "", "P043_DUP_ARC"),
        ("weighted_phase", "s*2", "mid", "", "P042_ARC_WEIGHT"),
        ("read_output", "s", "?mid", "", "P041_ARC_KIND"),
        ("no_consume", "?s", "mid", "", "P044_NO_CONSUME"),
    ]:
        mutate(name, "go: s -> mid", f"go: {frm} -> {to}", [code])
    # Reuse real M01 for role/path checks, not a hand-made stand-in fact graph.
    m01 = (ROOT / "maps/m01_dual_lane.strat").read_text()
    case("pattern_legal", m01, note="read-only M01 source")
    for name, old, new, code in [
        ("pattern_missing_role", "      decoy = decoy;\n", "", "C091_PATTERN_ROLE_MISSING"),
        ("pattern_unknown_entity", "decoy = decoy;", "decoy = ghost;", "C092_PATTERN_ENTITY_UNKNOWN"),
        ("pattern_role_type", "decoy = decoy;", "decoy = real;", "C093_PATTERN_ROLE_TYPE"),
        ("pattern_unknown_role", "decoy = decoy;", "wrong = decoy;", "C094_PATTERN_ROLE_UNKNOWN"),
        ("pattern_distinct", "fake_target = fake;", "fake_target = real;", "C095_PATTERN_DISTINCT"),
    ]:
        mutate(name, old, new, [code], m01)
    bound = m01[m01.index("    pattern Feint {"):m01.index("    primary destroyed(real);")]
    mutate("pattern_unbound", bound, "    pattern Feint;\n", ["C090_PATTERN_UNBOUND"], m01)
    mutate("pattern_undefined", bound, "    pattern ForwardDeployment;\n", [], m01)
    mutate("pattern_unknown", bound, "    pattern FeintTypo;\n", ["C096_PATTERN_UNKNOWN"], m01)
    for pattern, codes in [
        ("Feint", ["C001_FEINT_NO_REDEPLOY", "C002_FEINT_NO_EXPLOIT"]),
        ("Trap", ["C010_TRAP_NO_CLOSURE", "C011_TRAP_NO_COMMIT"]),
        ("IndirectRelief", ["C020_RELIEF_NO_RETARGET", "C021_RELIEF_NO_EXPLOIT"]),
        ("SacrificeBait", ["C030_SACRIFICE_NO_LOSS_TRIGGER", "C031_SACRIFICE_NO_COMPENSATION"]),
        ("BorrowedWeapon", ["C040_BORROW_NO_CONTROL", "C041_BORROW_NO_REDIRECT"]),
    ]:
        source = BASE.replace("intent {", f"intent {{ pattern {pattern};").replace("attack(f, a);", "hold(f);").replace("retarget(e, a);", "hold(e);").replace("on enter(f, r);", "on timer(s, 1);")
        case("legacy_lint_" + pattern, source, codes)
    return cases


def source_inventory():
    """Catalog source declarations, NOT test source spelling or infer execution."""
    paths = [SRC / "semantics/validator.py", SRC / "semantics/execution.py", SRC / "semantics/patterns/checker.py", SRC / "semantics/patterns/library.py"]
    catalog = {}
    for path in paths:
        text = path.read_text()
        tree = ast.parse(text)
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in ast.walk(tree):
            code = severity = message = None
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {"error", "warn"} and len(node.args) >= 2 and isinstance(node.args[0], ast.Constant):
                code = node.args[0].value
                severity = "error" if node.func.attr == "error" else "warning"
                message = ast.get_source_segment(text, node.args[1])
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "CausalObligation":
                kws = {k.arg: k.value for k in node.keywords}
                if "code" in kws:
                    code = ast.literal_eval(kws["code"])
                    severity = "error"
                    message = ast.literal_eval(kws["message"])
            if not code:
                continue
            context, cursor = [], node
            while cursor in parents:
                cursor = parents[cursor]
                if isinstance(cursor, ast.If):
                    context.append(ast.get_source_segment(text, cursor.test))
                elif isinstance(cursor, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    context.append("function " + cursor.name)
                    break
            item = catalog.setdefault(code, {"code": code, "severity": severity, "sites": []})
            item["sites"].append({"path": rel(path), "line": node.lineno, "end_line": node.end_lineno, "trigger_source": list(reversed(context)), "message_template": message})
    return [catalog[k] for k in sorted(catalog)]


def run_case(case, out, golden, net_golden):
    from stratagemdsl.frontend import parse_source
    from stratagemdsl.semantics import Validator
    from stratagemdsl import pipeline
    from stratagemdsl.semantics.patterns.facts import FactExtractor
    from stratagemdsl.semantics.patterns.report import format_pattern_report

    directory = out / "cases" / case["id"]
    directory.mkdir(parents=True)
    source_path = directory / "input.strat"
    source_path.write_text(case["source"], encoding="utf-8")
    record = {k: v for k, v in case.items() if k != "source"}
    record.update(input=rel(source_path), sha256=digest(source_path), profiles={})
    stdout, stderr = io.StringIO(), io.StringIO()
    start = time.perf_counter()
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            strategy = parse_source(case["source"], "lark")
            for profile in ("loose", "strict", "pipeline"):
                if profile == "pipeline":
                    validator = pipeline.validate(strategy, strict=True)
                else:
                    validator = Validator(strategy, strict_sc2=profile == "strict")
                    validator.validate()
                diagnostics = [asdict(d) for d in validator.diagnostics.items]
                pattern = validator.pattern_report
                current = {"diagnostics": diagnostics, "has_errors": validator.diagnostics.has_errors,
                           "api_status": 1 if validator.diagnostics.has_errors else 0,
                           "pattern": {**asdict(pattern), "status": pattern.status}}
                if validator.net_report is not None:
                    current["net_summary"] = {"states": validator.net_report.states, "complete": validator.net_report.complete}
                origin = case.get("golden_key")
                if origin and profile != "pipeline":
                    classic = [str(d) for d in validator.diagnostics.items if not d.code.startswith("N0")]
                    net = [str(d) for d in validator.diagnostics.items if d.code.startswith("N0")]
                    current["golden_classic_match"] = classic == golden[origin][profile]
                    current["golden_net_match"] = net == net_golden.get(origin, {}).get(profile, [])
                    if not current["golden_classic_match"] or not current["golden_net_match"]:
                        current["golden_expected"] = {"classic": golden[origin][profile], "net": net_golden.get(origin, {}).get(profile, [])}
                record["profiles"][profile] = current
                print(profile, "error" if current["has_errors"] else "no-error", pattern.status)
                for diagnostic in validator.diagnostics.items:
                    print(diagnostic)
                if profile == "pipeline":
                    (directory / "pattern.txt").write_text(format_pattern_report(pattern) + "\n", encoding="utf-8")
                    if pattern.checked and pattern.passed:
                        dump(directory / "fact_graph.json", asdict(FactExtractor(strategy).extract()))
            actual = {d["code"] for p in record["profiles"].values() for d in p["diagnostics"]}
            record["missing_expected"] = sorted(set(case.get("expected", [])) - actual)
            record["status"] = "unexpected_missing_code" if record["missing_expected"] else "recorded"
    except Exception:
        record["status"] = "collector_exception"
        record["traceback"] = traceback.format_exc()
        stderr.write(record["traceback"])
    record["wall_seconds"] = time.perf_counter() - start
    dump(directory / "result.json", record)
    (directory / "stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")
    (directory / "stderr.txt").write_text(stderr.getvalue(), encoding="utf-8")
    return record


def consumers(out):
    from stratagemdsl.backend.galaxy import GalaxyLowerer
    from stratagemdsl.frontend import parse_source
    from stratagemdsl.core.model import CallExpr, NameExpr, NumberExpr, StringExpr
    from stratagemdsl.registry.schema import _expr_to_s
    # Use the actual installed consumer package through its declared project source.
    sys.path.insert(0, str(MARL))
    from sc2_tactics.stratagem import conditions
    from sc2_tactics.stratagem.spec import ScenarioSpec
    from sc2_tactics.stratagem.tracker import UnitTracker

    spec_path = ROOT / "results/stage3/llm/M01/raw_build/marl/raw_candidate.sc2te.json"
    spec = ScenarioSpec.load(spec_path)
    tracker = UnitTracker(spec)
    tracker.reset(2240)
    tracker.observe([], 2262)
    strategy = parse_source((ROOT / "maps/m01_dual_lane.strat").read_text(), "lark")
    lowerer = GalaxyLowerer(strategy)
    expressions = [CallExpr("visible_to", [StringExpr("ally"), NameExpr("real")]),
                   CallExpr("path_passable", [NameExpr("defense_zone")]),
                   CallExpr("center_passable", [NameExpr("defense_zone")]),
                   CallExpr("path_connected", [NameExpr("feint_zone"), NameExpr("defense_zone")]),
                   CallExpr("mission_time", []), CallExpr("after", [NumberExpr(5)])]
    data = {"scope": "offline real evaluator and UnitTracker; deliberately empty observation and controlled clock inputs, NOT SC2 or physical false-world proof", "spec": rel(spec_path), "spec_sha256": digest(spec_path),
            "module": str(Path(conditions.__file__).resolve()), "clock_inputs": {"loop0": 2240, "loop": 2262, "loops_per_second": 22.4}, "rows": []}
    for expr in expressions:
        exported = _expr_to_s(expr)
        data["rows"].append({"expression": exported, "consumer_value": conditions.evaluate(exported, tracker),
                             "unsupported_calls": sorted(conditions.unsupported_calls(exported)), "emitted_galaxy_expression": lowerer.emit_expr(expr)})
    data["absolute_clock_arithmetic_not_engine_measurement"] = 2262 / 22.4
    dump(out / "consumer_probes.json", data)
    return data


def render_catalog(run):
    """Render existing observations only; does not rerun parser or validator."""
    import csv
    import os

    research = ROOT / "research/stage4/semantics"
    notes = json.loads((research / "diagnostic-guide.json").read_text())
    catalog = json.loads((run / "diagnostic_coverage.json").read_text())
    matrix = json.loads((run / "matrix.json").read_text())
    missing_notes = [row["code"] for row in catalog if row["code"] not in notes]
    if missing_notes:
        raise ValueError(f"Diagnostic guidance missing: {missing_notes}")
    target = research / "diagnostic-catalog.md"
    if target.exists():
        raise FileExistsError(target)
    lines = ["# Q08 静态与严格语义诊断全集", "",
             "固定 R1 a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71。范围：Validator、execution、PatternChecker 与当前 library 实际义务定义，共135个 distinct code；不包含解析器异常、下游工具异常或任意 Galaxy 编译器错误。C100_CAUSAL_OBLIGATION 只是 dataclass 默认值，当前5个 pattern 全部显式覆盖，不计入可发射全集。", "",
             "RUN-OFFLINE 表示本轮至少一次实际发出该 code；SRC 表示源码定义存在但本轮未触发。覆盖是 code 覆盖，不是每个同码分支/行覆盖。完整精确条件、所有实际输入与 message 在 diagnostic-catalog.json；完整158输入×3配置在 trigger-matrix.csv。severity 是源码实际 error/warning，不按字母前缀猜测。", "",
             "触发条件和建议为中文分析；source 行定位的是诊断发射点/义务定义，不是 DSL 输入位置（Diagnostic 本身没有源码 span）。以下链接保留相对路径。", "",
             "| Code / severity | 源码位置 | 条件 | 修复建议 | 本轮证据与代表输入 |",
             "| --- | --- | --- | --- | --- | --- |"]
    for row in catalog:
        row["trigger_zh"], row["remediation_zh"] = notes[row["code"]]
        locations = [f"{site['path'].split('src/stratagemdsl/', 1)[-1]}:{site['line']}" for site in row["sites"]]
        observed = list(dict.fromkeys(o["input"] for o in row["observations"]))
        row["distinct_input_count"] = len(observed)
        links = [f"[{Path(p).parent.name}]({os.path.relpath(ROOT / p, research)})" for p in observed[:2]]
        cells = [f"`{row['code']}` / {row['severity']}", "<br>".join(locations), row["trigger_zh"], row["remediation_zh"], row["evidence"] + (f"（{len(observed)}输入） " + "; ".join(links) if observed else "：未触发")]
        lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    dump(research / "diagnostic-catalog.json", catalog)
    with (research / "trigger-matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case", "profile", "api_status", "pattern_status", "codes", "raw_input", "status"])
        for case in matrix:
            for profile, data in case["profiles"].items():
                writer.writerow([case["id"], profile, int(data["has_errors"]), data["pattern_status"], ";".join(data["codes"]), case["input"], case["status"]])
    print(json.dumps({"catalog_rows": len(catalog), "matrix_rows": sum(len(c["profiles"]) for c in matrix), "source_evidence": rel(run), "behavioral_reruns": 0}, ensure_ascii=False))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--catalog-from", type=Path, help="Render existing evidence without behavioral reruns")
    args = parser.parse_args()
    if args.catalog_from:
        return render_catalog(args.catalog_from.resolve())
    if args.output is None:
        parser.error("--output is required for a research run")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    # The protocol is written before this process is invoked.
    protocol = ROOT / "results/stage4/semantics/protocol.json"
    dump(out / "environment.json", {"executable": sys.executable, "python": sys.version, "cwd": str(Path.cwd()), "argv": sys.argv, "protocol": rel(protocol), "protocol_sha256": digest(protocol)})
    golden_path = RL / "tests/golden/diagnostics.json"
    net_path = RL / "tests/golden/net_diagnostics.json"
    golden = json.loads(golden_path.read_text())
    net_golden = json.loads(net_path.read_text())
    cases, missing = new_cases(), []
    for i, key in enumerate(sorted(golden)):
        path = RL / key
        if not path.is_file():
            missing.append(key)
            continue
        cases.append({"id": f"fixture_{i:03d}_{path.stem}", "source": path.read_text(), "expected": [], "origin": rel(path), "golden_key": key})
    for path in sorted((ROOT / "maps").glob("*.strat")):
        cases.append({"id": path.stem, "source": path.read_text(), "expected": [], "origin": rel(path)})
    candidate = ROOT / "results/stage3/llm/M01/raw_candidate.strat"
    cases.append({"id": "g3_bad_candidate", "source": candidate.read_text(), "expected": [], "origin": rel(candidate)})
    if len(cases) > 250:
        raise RuntimeError("registered source budget exceeded")
    dump(out / "missing_golden_sources.json", missing)
    catalog = source_inventory()
    dump(out / "source_inventory.json", catalog)
    results = []
    for case in cases:
        result = run_case(case, out, golden, net_golden)
        results.append(result)
        print(case["id"], result["status"], flush=True)
    from stratagemdsl.registry.contracts import catalog_json
    from stratagemdsl.semantics.patterns.library import PATTERNS, UNCHECKED_PATTERNS
    dump(out / "api_contracts.json", catalog_json())
    dump(out / "pattern_definitions.json", {"defined": {k: asdict(v) for k, v in PATTERNS.items()}, "unchecked": sorted(UNCHECKED_PATTERNS)})
    consumer_data = consumers(out)
    coverage = {}
    for result in results:
        for profile, data in result["profiles"].items():
            for d in data["diagnostics"]:
                coverage.setdefault(d["code"], []).append({"case": result["id"], "profile": profile, "message": d["message"], "input": result["input"]})
    for row in catalog:
        row["observations"] = coverage.get(row["code"], [])
        row["evidence"] = "RUN-OFFLINE" if row["observations"] else "SRC"
    dump(out / "diagnostic_coverage.json", catalog)
    failures = [r["id"] for r in results if r["status"] != "recorded"]
    mismatches = [{"case": r["id"], "profile": p} for r in results for p, d in r["profiles"].items() if d.get("golden_classic_match") is False or d.get("golden_net_match") is False]
    summary = {"case_count": len(results), "profile_count": sum(len(r["profiles"]) for r in results), "catalog_codes": len(catalog), "triggered_codes": sum(bool(r["observations"]) for r in catalog), "source_only_codes": [r["code"] for r in catalog if not r["observations"]], "uncatalogued_observed_codes": sorted(set(coverage) - {r["code"] for r in catalog}), "missing_golden_count": len(missing), "failures": failures, "golden_mismatches": mismatches, "consumer_probe_count": len(consumer_data["rows"]), "wall_seconds": time.perf_counter() - started, "new_sc2_runs": 0, "exit_code": int(bool(failures or mismatches))}
    dump(out / "summary.json", summary)
    dump(out / "matrix.json", [{"id": r["id"], "status": r["status"], "input": r["input"], "profiles": {p: {"has_errors": d["has_errors"], "codes": [x["code"] for x in d["diagnostics"]], "pattern_status": d["pattern"]["status"]} for p, d in r["profiles"].items()}} for r in results])
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return summary["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
