#!/usr/bin/env python3
"""Stage 4 read-only compiler study; all outputs go to the assigned evidence trees."""
from __future__ import annotations

import argparse
import ast
import contextlib
import dataclasses
import hashlib
import importlib.metadata
import io
import json
import math
import random
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / "work/repos/StratagemDSL-RL"
SOURCE = REPO / "src/stratagemdsl"
BASELINE = "a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def norm(value):
    """Keep nominal node type, field order-independent dicts and full list order."""
    if dataclasses.is_dataclass(value):
        return {"__type__": type(value).__name__, **{f.name: norm(getattr(value, f.name)) for f in dataclasses.fields(value)}}
    if isinstance(value, dict):
        return {str(k): norm(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [norm(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"__float__": repr(value)}
    return value


def fingerprint(value):
    return sha(json.dumps(norm(value), sort_keys=True, ensure_ascii=True))


def error_record(exc):
    root = getattr(exc, "orig_exc", exc)
    return {"class": type(exc).__module__ + "." + type(exc).__name__, "message": str(exc),
            "root_class": type(root).__module__ + "." + type(root).__name__, "root_message": str(root)}


def parse_one(text, frontend):
    from stratagemdsl.frontend import antlr_parser, lark_parser
    result = {"syntax_ok": False, "ast_ok": False}
    output, errors = io.StringIO(), io.StringIO()
    value = None
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        try:
            if frontend == "lark":
                tree = lark_parser.parse_tree(text)
            else:
                tree, _ = antlr_parser.parse_document(text)
            result["syntax_ok"] = True
            value = lark_parser._T().transform(tree) if frontend == "lark" else antlr_parser.parse_source(text)
            result.update(ast_ok=True, ast_sha256=fingerprint(value), primary=norm(value.intent.primary))
        except Exception as exc:
            result["error"] = error_record(exc)
    result["stdout"], result["stderr"] = output.getvalue(), errors.getvalue()
    return result, value


def compare(text, roundtrip=True):
    from stratagemdsl.frontend.unparse import unparse
    results, values = {}, {}
    issues = []
    for frontend in ("lark", "antlr"):
        results[frontend], values[frontend] = parse_one(text, frontend)
    if results["lark"]["syntax_ok"] != results["antlr"]["syntax_ok"]:
        issues.append("syntax_acceptance")
    if results["lark"]["ast_ok"] != results["antlr"]["ast_ok"]:
        issues.append("ast_acceptance")
    if all(r["ast_ok"] for r in results.values()) and norm(values["lark"]) != norm(values["antlr"]):
        issues.append("normalized_ast")
    if roundtrip:
        for frontend, value in values.items():
            if value is None:
                continue
            try:
                rendered = unparse(value)
                rt = {"source": rendered, "source_sha256": sha(rendered), "parsers": {}}
                for target in ("lark", "antlr"):
                    parsed, again = parse_one(rendered, target)
                    parsed["equal"] = parsed["ast_ok"] and norm(value) == norm(again)
                    rt["parsers"][target] = parsed
                    if not parsed["equal"]:
                        issues.append(f"roundtrip:{frontend}:{target}")
                results[frontend]["roundtrip"] = rt
            except Exception as exc:
                results[frontend]["roundtrip"] = {"error": error_record(exc)}
                issues.append(f"unparse_error:{frontend}")
    return {"parsers": results, "issues": issues}, values


def strategy(expr="true", world="", plan='start []; phase p { purpose ""; }', binding="", initial="", semantics=""):
    return f"strategy s {{ world {{ {world} }} {initial} intent {{ primary {expr}; success true; failure false; }} {semantics} plan {{ {plan} }} {binding} }}"


def designed_cases():
    cases = []
    def add(category, label, text):
        cases.append({"id": "boundary/" + label, "category": category, "source": text})
    expressions = ["1+2*3", "8-3-1", "8/4/2", "a implies b implies c", "a or b and c", "not a == b", "not (a == b)",
                   "-1*2", "--1", "- 1", "3-1", "3--1", "1+-2", "-not true", "not not true", "a<b<c", "a<b==c", "(a<b)==c",
                   "f()", "f(1,g(2))", "f(1,)", "f(x=1)", "1e3", ".5", "1.", "+1", "01", "0.00000000001",
                   "9007199254740993", "9" * 310, "true", '"hello"', '"a\\n"', '"\\u4e2d"', '"\\q"', '"a\tb"', '"a\rb"', '"a\nb"', '"\\uZZZZ"', '"\\uD800"']
    for i, expr in enumerate(expressions):
        add("expression", f"expr-{i:02d}", strategy(expr))
    for i, value in enumerate(["-3", "- 3", "-\n3", "-/*c*/3", "--3", "-0", "1+2", "[]", "[1,true,[x]]", "[1,]", "phase", "true", "9" * 310]):
        add("property", f"property-{i:02d}", strategy(world=f"force f {{ x={value}; }}"))
        add("binding", f"binding-{i:02d}", strategy(binding=f"binding sc2 {{ x={value}; }}"))
    for word in ["phase", "route", "repeatable", "initial", "true", "not", "and", "or", "implies", "phase_1", "only", "中文"]:
        add("reserved", "name-" + word, strategy().replace("strategy s", "strategy " + word))
        add("reserved", "field-" + word, strategy(world=f"force f {{ {word}=true; }}"))
    for i, text in enumerate([strategy()+" garbage", strategy()+strategy(), strategy()[:-1], strategy()+"//EOF", strategy()+"/*ok*/", strategy()+"/*open",
                             strategy().replace("world", "//comment\rworld"), strategy().replace("world", "//comment\r\nworld"),
                             strategy().replace("world", "/*a/*b*/world"), strategy().replace("world", "\fworld"), strategy().replace("world", "\vworld"), strategy().replace("world", "\u00a0world")]):
        add("lexical_eof_comment", f"lexical-{i:02d}", text)
    for i, binding in enumerate(["binding sc2 {}", "binding sc2 { x=route(); }", "binding sc2 { x=unit(a=1,2); }", "binding sc2 { x=unit(1,); }"]):
        add("binding", f"binding-special-{i}", strategy(binding=binding))
    for i, plan in enumerate(["", "start [];", "start []; place x {}", 'start []; phase p {}', 'start []; phase p { purpose ""; do {} }',
                             'start []; phase p { purpose ""; do sequence {} }', 'start []; phase p { purpose ""; do parallel {} }',
                             'start []; phase p { purpose ""; do parallel { sequence {} } }',
                             'start []; phase p { purpose ""; focus []; actors []; }',
                             "start []; join j all;", "start []; join j any;", "start []; join j atleast(0);", "start []; join j atleast(-1);",
                             "start []; place p { initial 0; capacity 0; }", "start []; place p { capacity 1; initial 0; }"]):
        add("empty_concurrency", f"plan-{i:02d}", strategy(plan=plan))
    for i, body in enumerate(["on f(); when true; do parallel {} priority 0;", "when true; on f(); priority 1;", "on true; priority 1;", "priority -1;", "priority 1.0;", "priority 1;", ""]):
        add("concurrency", f"transition-{i:02d}", strategy(plan=f"start [p]; place p {{}} place q {{}} transition t: p, ?q*2, !p -> q, p*2 {{ {body} }}"))
    for i, arcs in enumerate(["p -> ?q", "p -> !q", "p*0 -> q", "?p -> q", "!p -> q", "-> q", "p ->", "p, -> q", "p*1.5 -> q"]):
        add("concurrency", f"arc-{i:02d}", strategy(plan=f"start []; place p {{}} place q {{}} transition t: {arcs} {{ priority 1; }}"))
    add("empty", "empty-initial-semantics", strategy(initial="initial {}", semantics="semantics {}"))
    add("empty", "empty-pattern", strategy().replace("primary", "pattern P {} primary"))
    return cases


def corpus_cases():
    paths = sorted({p for directory in (REPO / "examples", REPO / "tests/fixtures", ROOT / "maps", ROOT / "cases") for p in directory.rglob("*.strat")})
    cases = [{"id": str(p.relative_to(ROOT)), "category": "corpus", "source": p.read_text(encoding="utf-8")} for p in paths]
    # Read literal complete programs embedded in frontend regressions without importing/running tests.
    for path in sorted((REPO / "tests/l1_frontend").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.strip().startswith("strategy ") and "{{" not in node.value:
                cases.append({"id": str(path.relative_to(ROOT)) + f":{node.lineno}", "category": "regression_literal", "source": node.value})
    return cases


def mutate(cases, count, seed):
    rng = random.Random(seed)
    pool = [case for case in cases if len(case["source"]) < 8500]
    fragments = [";", "}", "{", "(", ")", ",", "-", "not ", "\f", "\r", "/*x*/", "//x\n", "  ", "true", "phase", "0", "1.0", "?", "!", "*2", '"\\q"']
    for i in range(count):
        original = rng.choice(pool)
        text = original["source"]
        operations = []
        for _ in range(rng.randint(1, 3)):
            position = rng.randrange(len(text) + 1)
            action = rng.choice(["insert", "delete", "replace", "duplicate"])
            length = rng.randint(1, min(12, max(1, len(text) - position)))
            fragment = rng.choice(fragments)
            if action == "insert":
                text = text[:position] + fragment + text[position:]
            elif action == "delete":
                text = text[:position] + text[position + length:]
            elif action == "replace":
                text = text[:position] + fragment + text[position + length:]
            else:
                text = text[:position] + text[position:position + length] + text[position:]
            operations.append({"operation": action, "position": position, "length": length, "fragment": fragment})
        yield {"id": f"mutation/{i:04d}", "category": "mutation", "parent": original["id"], "operations": operations, "source": text}


def annotate(directory):
    notes = json.loads((directory / "rule_notes.json").read_text(encoding="utf-8"))
    coverage = {}
    special = {
        "ID": "严格标识符：ASCII字母或下划线开头，后接字母数字下划线；g4靠关键字优先匹配，Lark靠负向前瞻排除关键字。",
        "NUMBER": "无符号十进制整数或带小数部分数字；不支持科学记数、前导小数点、尾小数点；ANTLR整数优先成为INT。",
        "PROP_NUMBER": "仅属性/绑定位置使用的负十进制token，负号必须紧邻数字；不是表达式减号。",
        "INT": "一个或多个ASCII数字，非负整数；允许前导零与0，不自行检查上下限。",
        "STRING": "双引号字符串，转义必须为JSON允许的集合，排除原始CR/LF；构造器再用json.loads解码。",
        "STRING_ESC": "字符串转义片段：反斜杠后是引号/反斜杠/斜杠/b/f/n/r/t或u加四个十六进制字符。",
        "HEX": "单个十六进制字符，仅供Unicode转义片段复用，不独立发token。",
        "COMMENT": "双斜杠单行注释，遇CR或LF结束并跳过；注意Lark忽略规则仅以LF结束。",
        "BLOCK_COMMENT": "非贪婪多行块注释，到首个*/结束；不支持嵌套，跳过。",
        "WS": "ANTLR跳过空格/TAB/CR/LF；Lark导入的common.WS还接受换页符FF，存在词法边界差异。"
    }
    for ext in ("lark", "g4"):
        path = SOURCE / "frontend/grammar" / ("StratagemDSL." + ext)
        original = path.read_text(encoding="utf-8")
        lines, entries = [], []
        for number, line in enumerate(original.splitlines(keepends=True), 1):
            match = re.match(r"[?!]?([a-z][a-zA-Z_0-9]*)\s*(?::|$)", line) if ext == "lark" else re.match(r"([a-z][a-zA-Z_0-9]*)\s*$", line)
            lex = re.match(r"(?:fragment )?([A-Z][A-Z_0-9]*)\s*(?::|$)", line)
            note = None
            if match:
                name = match.group(1)
                key = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
                note = notes[key]
                entries.append({"kind": "parser_rule", "name": name, "line": number, "note": note})
            elif lex:
                name = lex.group(1)
                literal = re.search(r"['\"]([^'\"]*)['\"]", line)
                note = special.get(name, "精确字面量token " + (repr(literal.group(1)) if literal else name) + "；供结构产生式或表达式使用，名称与含义见引用规则。")
                entries.append({"kind": "lexer_rule", "name": name, "line": number, "note": note})
            elif line.startswith("%"):
                note = {"%import common.ESCAPED_STRING": "导入Lark通用引号字符串；其词法比JSON宽，非法转义/原始控制字符可能留到json.loads才失败。",
                        "%import common.INT": special["INT"], "%import common.WS": special["WS"], "%ignore WS": "忽略导入的WS空白token。"}.get(line.strip(), "忽略注释；//只排除LF，块注释非贪婪且允许换行，不做嵌套。")
                entries.append({"kind": "lexer_directive", "name": line.strip(), "line": number, "note": note})
            if note:
                lines.append(f"// 中文注释 [原L{number}]：{note}\n")
            lines.append(line)
        rendered = "".join(lines)
        recovered = "".join(line for line in rendered.splitlines(keepends=True) if not line.startswith("// 中文注释 [原L"))
        if recovered != original:
            raise AssertionError("Annotation changed grammar: " + ext)
        destination = directory / ("StratagemDSL.annotated." + ext)
        destination.write_text(rendered, encoding="utf-8")
        coverage[ext] = {"source": str(path.relative_to(ROOT)), "source_sha256": sha(original), "annotated_sha256": sha(rendered),
                         "comment_removal_exact": True, "counts": dict(Counter(e["kind"] for e in entries)), "entries": entries}
    dump(directory / "rule_coverage.json", coverage)
    return {ext: data["counts"] for ext, data in coverage.items()}


def trace_m01(out):
    from stratagemdsl.frontend import antlr_parser, lark_parser
    from stratagemdsl.frontend.pretty import pretty
    source = (ROOT / "maps/m01_dual_lane.strat").read_text(encoding="utf-8")
    selected = {"_binary", "phase_decl", "transition_decl", "strategy_decl", "make_transition", "visitPhaseDecl", "visitTransitionDecl", "visitStrategyDecl", "_left_op", "visitImplication"}
    summary = {}
    for name, module in (("lark", lark_parser), ("antlr", antlr_parser)):
        events, counts = [], Counter()
        def short(value):
            if hasattr(value, "getText"):
                return {"context_type": type(value).__name__, "text": value.getText()[:1800]}
            if dataclasses.is_dataclass(value):
                return norm(value)
            return repr(value)[:1800]
        def tracer(frame, event, arg):
            filename = frame.f_code.co_filename
            if filename not in (lark_parser.__file__, antlr_parser.__file__):
                return None
            function = frame.f_code.co_name
            if event == "call":
                counts[function] += 1
            if event in ("call", "return") or (event == "line" and function in selected):
                entry = {"index": len(events), "event": event, "function": function,
                         "source": str(Path(filename).relative_to(ROOT)), "line": frame.f_lineno}
                if function in selected:
                    entry["locals"] = {k: short(v) for k, v in frame.f_locals.items() if k in ("xs", "ctx", "tid", "inputs", "outputs", "priority", "d", "pid", "name", "world", "plan", "intent", "backend")}
                    if event == "return":
                        entry["returned"] = norm(arg) if dataclasses.is_dataclass(arg) else short(arg)
                events.append(entry)
            return tracer
        sys.settrace(tracer)
        try:
            value = module.parse_source(source)
        finally:
            sys.settrace(None)
        dump(out / f"m01-{name}-ast.json", norm(value))
        (out / f"m01-{name}-ast.txt").write_text(pretty(value) + "\n", encoding="utf-8")
        with (out / f"m01-{name}-trace.jsonl").open("w", encoding="utf-8") as stream:
            for event in events:
                stream.write(json.dumps(event, ensure_ascii=True) + "\n")
        (out / f"m01-{name}-trace.txt").write_text("\n".join(f"{e['index']:05d} {e['event']:6s} {e['source']}:{e['line']} {e['function']} " + json.dumps(e.get("locals", {}), ensure_ascii=True) for e in events) + "\n", encoding="utf-8")
        summary[name] = {"calls": dict(counts), "events": len(events), "ast_sha256": fingerprint(value), "source_sha256": sha(source)}
    dump(out / "m01-trace-summary.json", summary)
    return summary


def minimize(text, predicate, deadline, max_calls=160):
    """Bounded ddmin on characters; preserve issue signature, not lexical category."""
    calls, n = 0, 2
    while len(text) >= 2 and calls < max_calls and time.monotonic() < deadline:
        chunk = math.ceil(len(text) / n)
        reduced = False
        for begin in range(0, len(text), chunk):
            if calls >= max_calls or time.monotonic() >= deadline:
                break
            candidate = text[:begin] + text[begin + chunk:]
            calls += 1
            if predicate(candidate):
                text, n, reduced = candidate, max(2, n - 1), True
                break
        if not reduced:
            if n >= len(text):
                break
            n = min(len(text), n * 2)
    return text, calls


def followup(out):
    """Small, independently designed reductions preserving the diagnosed mechanism."""
    from stratagemdsl.frontend import antlr_parser, lark_parser
    compact = 'strategy s{world{}intent{primary true;success true;failure false;}plan{start[];join j all;}}'
    cases = [
        ("control", compact, "已接受的紧凑对照"),
        ("keyword-primary", compact.replace("primary true", "primarytrue"), "mutation/1085关键字前缀切分机制"),
        ("keyword-strategy", compact.replace("strategy s", "strategys"), "关键字前缀切分推广，非全局最小声明"),
        ("keyword-failure", compact.replace("failure false", "failurenot x"), "mutation/1085的结构化缩减"),
        ("whitespace-ff", compact.replace("world", "\fworld"), "保持换页符边界，不让ddmin转移到关键字机制"),
        ("comment-cr", compact.replace("world", "//x\rworld"), "保持仅CR注释终止；通过source JSON重放避免文本文件通用换行转换"),
        ("string-invalid-escape", compact.replace("primary true", 'primary "\\q"'), "保持非法JSON转义"),
        ("string-raw-tab", compact.replace("primary true", 'primary "a\tb"'), "双语法均可能接收但JSON构造失败，不是有效AST"),
        ("empty-backend", compact[:-1] + 'binding sc2{}}', "保持空binding块及backend名称"),
        ("overflow-expr", compact.replace("primary true", "primary " + "9" * 309), "保持数字转float溢出"),
        ("overflow-property", compact.replace("world{}", "world{force f{x=" + "9" * 309 + ";}}"), "属性数值溢出往返成字符串"),
        ("overflow-binding", compact[:-1] + "binding sc2{x=" + "9" * 309 + ";}}", "绑定数值溢出往返成字符串"),
    ]
    records = []
    for name, text, reason in cases:
        result, values = compare(text)
        record = {"id": name, "source": text, "source_sha256": sha(text), "reason": reason,
                  "minimality": "结构化短反例；不宣称全局最小", **result, "asts": {k: norm(v) for k, v in values.items()}}
        dump(out / (name + ".json"), record)
        (out / (name + ".strat")).write_text(text, encoding="utf-8")
        records.append({"id": name, "issues": result["issues"], "chars": len(text),
                        "syntax_ok": {k: v["syntax_ok"] for k, v in result["parsers"].items()},
                        "ast_ok": {k: v["ast_ok"] for k, v in result["parsers"].items()}})
    dump(out / "summary.json", records)
    print(json.dumps(records, ensure_ascii=True, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results/stage4/grammar/run01")
    parser.add_argument("--seed", type=int, default=406)
    parser.add_argument("--mutations", type=int, default=1200)
    parser.add_argument("--budget-seconds", type=int, default=540)
    parser.add_argument("--followup", action="store_true", help="Replay mechanism-preserving short counterexamples only")
    args = parser.parse_args()
    out = ROOT / args.output
    out.mkdir(parents=True, exist_ok=True)
    if (out / "records.jsonl").exists() or (out / "summary.json").exists():
        raise SystemExit("Refusing to overwrite prior run; select a new --output")
    protocol_name = "followup-protocol.json" if args.followup else "protocol.json"
    protocol = json.loads((ROOT / "results/stage4/grammar" / protocol_name).read_text(encoding="utf-8"))
    dump(out / "protocol.json", {**protocol, "actual_arguments": vars(args)})
    start = time.monotonic()
    deadline = start + args.budget_seconds
    version = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    if version != BASELINE:
        raise RuntimeError(f"Expected baseline {BASELINE}, got {version}")
    from stratagemdsl.frontend import antlr_parser, lark_parser
    if Path(lark_parser.__file__).resolve().parent.parent != SOURCE:
        raise RuntimeError("Wrong source import: " + lark_parser.__file__)
    files = sorted((SOURCE / "frontend").rglob("*.py")) + sorted((SOURCE / "frontend/grammar").glob("*")) + [SOURCE / "core/model.py", ROOT / "env/sc2-requirements.lock.txt", Path(__file__)]
    manifest = {"baseline": version, "python": sys.version, "executable": sys.executable,
                "packages": {n: importlib.metadata.version(n) for n in ("lark", "antlr4-python3-runtime")},
                "files": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                "module_paths": {"lark": lark_parser.__file__, "antlr": antlr_parser.__file__}}
    dump(out / "manifest.json", manifest)
    if args.followup:
        return followup(out)
    coverage = annotate(ROOT / "research/stage4/grammar")
    trace = trace_m01(out)
    base = corpus_cases() + designed_cases()
    cases = base + list(mutate(base, args.mutations, args.seed))
    counts, issue_counts, error_counts = Counter(), Counter(), Counter()
    discrepancies = []
    input_hashes = []
    with (out / "records.jsonl").open("w", encoding="utf-8") as stream:
        for case in cases:
            if time.monotonic() >= deadline:
                break
            result, values = compare(case["source"])
            case = {**case, "source_sha256": sha(case["source"]), **result}
            counts[case["category"]] += 1
            for frontend, parsed in result["parsers"].items():
                counts[f"{frontend}:syntax_{parsed['syntax_ok']}"] += 1
                counts[f"{frontend}:ast_{parsed['ast_ok']}"] += 1
                if "error" in parsed:
                    error_counts[f"{frontend}:{parsed['error']['root_class']}"] += 1
            if result["issues"]:
                case["asts"] = {k: norm(v) for k, v in values.items()}
                discrepancies.append(case)
                issue_counts.update(result["issues"])
            input_hashes.append({"id": case["id"], "sha256": case["source_sha256"]})
            stream.write(json.dumps(case, ensure_ascii=True) + "\n")
            if len(input_hashes) % 200 == 0:
                print(f"processed={len(input_hashes)} differences={len(discrepancies)} elapsed={time.monotonic()-start:.3f}", flush=True)
    dump(out / "inputs.json", input_hashes)
    dump(out / "discrepancies.json", discrepancies)
    # One short representative per category/outcome; raw cases remain all available.
    representatives = {}
    for case in sorted(discrepancies, key=lambda c: len(c["source"])):
        signature = (case["category"], tuple(case["issues"]), tuple((k, v.get("error", {}).get("root_class")) for k, v in case["parsers"].items()))
        representatives.setdefault(signature, case)
    minimized = []
    for index, case in enumerate(list(representatives.values())[:12]):
        if time.monotonic() >= deadline:
            break
        issues = case["issues"]
        def same_issue(text):
            result, _ = compare(text)
            return result["issues"] == issues
        reduced, attempts = minimize(case["source"], same_issue, deadline)
        result, values = compare(reduced)
        stem = f"counterexample-{index:02d}"
        (out / (stem + ".strat")).write_text(reduced, encoding="utf-8")
        record = {"original_id": case["id"], "original_sha256": case["source_sha256"], "original_chars": len(case["source"]),
                  "source": reduced, "sha256": sha(reduced), "chars": len(reduced), "reduction_calls": attempts,
                  "minimality": "bounded ddmin only; no global minimality claim", **result, "asts": {k: norm(v) for k, v in values.items()}}
        dump(out / (stem + ".json"), record)
        minimized.append({"file": stem + ".json", "original_id": case["id"], "chars": len(reduced), "issues": result["issues"]})
    summary = {"seed": args.seed, "requested_mutations": args.mutations, "completed_mutations": counts["mutation"],
               "planned_cases": len(cases), "completed_cases": len(input_hashes), "counts": dict(counts), "issue_counts": dict(issue_counts),
               "error_counts": dict(error_counts), "discrepancy_cases": len(discrepancies), "minimized": minimized,
               "coverage": coverage, "trace_events": {k: v["events"] for k, v in trace.items()},
               "elapsed_seconds": time.monotonic() - start, "budget_seconds": args.budget_seconds,
               "completed": len(input_hashes) == len(cases), "scope": "RUN-OFFLINE; parser/AST/unparse only, no SC2 or semantic validator"}
    dump(out / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=True, indent=2), flush=True)
    return 0 if summary["completed"] and counts["mutation"] >= 1000 else 2


if __name__ == "__main__":
    raise SystemExit(main())
