#!/usr/bin/env python3
"""Stage 4 finite net/Galaxy-VM research. Never launch SC2 or change compiler sources."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               default=lambda x: sorted(x) if isinstance(x, set) else str(x)) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wrap(plan):
    return '''strategy NetResearch {
 world { force f { side = ally; role = "probe"; }
 region r { role = "first"; } region s { role = "second"; } }
 intent { primary alive(f); success alive(f); failure not alive(f); }
 plan {\n''' + plan + '''\n }
 binding sc2 {
 f = unit_group(owner=1, unit_type="Marine", count=1, spawn=point_xy(1, 1));
 r = circle(center=point_xy(1, 1), radius=2);
 s = circle(center=point_xy(5, 5), radius=2);
 __setup__ = setup(terminal_policy="first_wins"); }
}\n'''


def action(tid, guards=None, marking=None, fired=None):
    return {"transition_trigger": tid, "guards": guards or {},
            "expected_marking_subset": marking, "expected_fired": fired}


def suite():
    m03 = (ROOT / "maps/m03_two_signals.strat").read_text()
    m04 = (ROOT / "maps/m04_bounded_retry.strat").read_text()
    rows = []
    def add(name, text, steps, purpose):
        rows.append((name, text, steps, purpose))
    a = action("first_signal", {"first_signal": True}, fired=["first_signal"])
    b = action("second_signal", {"second_signal": True}, fired=["second_signal", "rendezvous.sync"])
    tail = [action("joined", {"joined": True}, {"feint": 1}, ["joined"]),
            action("induce", {"induce": True}, {"observe": 1}, ["induce"]),
            action("exploit", {"exploit": True}, {"strike": 1}, ["exploit"]),
            action("finish", {"finish": True}, {"win": 1}, ["finish"])]
    add("M03_decoy_first", m03, [a, b] + tail, "Two independent arrivals, then explicit world-guard polls")
    add("M03_relay_first", m03,
        [action("second_signal", {"second_signal": True}, fired=["second_signal"]),
         action("first_signal", {"first_signal": True}, fired=["first_signal", "rendezvous.sync"])] + tail,
        "Reverse order of the same two input signals")
    add("M03_duplicate_missing", m03, [a,
        action("first_signal", {"first_signal": True}, {"rendezvous.in.first_signal": 1, "rendezvous": 0}, []),
        action("joined", {"joined": True}, {"feint": 0}, [])], "Duplicate first signal cannot replace missing second")
    add("M03_guard_event_loss", m03,
        [action("first_signal", {}, {"signal_decoy": 1}, []),
         action("joined", {"first_signal": True, "joined": True}, {"signal_decoy": 1}, []), a, b],
        "A false event guard is not queued; later poll does not replay that occurrence")
    budget = [action("begin", {"begin": True}, {"budget": 3, "feint": 1}, ["begin"]),
              action("induce", {"induce": True}, {"budget": 2, "signals": 1}, ["induce"]),
              action("induce", {"induce": True}, {"budget": 2, "signals": 1}, []),
              action("again", {"again": True, "exhausted": True}, {"feint": 1}, ["again"]),
              action("induce", {"induce": True}, {"budget": 1, "signals": 2}, ["induce"]),
              action("exploit", {"exploit": True}, {"strike": 1, "signals": 2}, ["exploit"]),
              action("again", {"again": True, "exhausted": True}, {"feint": 1}, ["again"]),
              action("induce", {"induce": True}, {"budget": 0, "signals": 3}, ["induce"]),
              action("again", {"again": True, "exhausted": True}, {"spent": 1, "strike": 1}, ["exhausted"]),
              action("induce", {"induce": True}, {"budget": 0, "signals": 3}, [])]
    add("M04_budget_success", m04, budget + [action("finish", {"finish": True}, {"win": 1, "spent": 0}, ["finish"])],
        "Three credits, weighted read leaves signals unchanged, exhausted is local, finish still fires")
    add("M04_spent_failure", m04, budget + [action("lose", {"lose": True}, {"loss": 1, "spent": 0}, ["lose"])],
        "A fail_watch token survives the spent dead end and can terminate the whole net")
    for policy in ("all", "any", "atleast(2)"):
        text = wrap('''start [a, b];
 phase a { purpose "a"; repeatable; } phase b { purpose "b"; repeatable; }
 join j POLICY; phase done { purpose "released"; }
 transition ta: a -> a, j { on enter(f, r); priority 10; }
 transition tb: b -> b, j { on enter(f, s); priority 10; }
 transition release: j -> done { when true; priority 10; }'''.replace("POLICY", policy))
        sync = ["j.sync", "release"]
        expected1 = ["ta"] + (sync if policy == "any" else [])
        expected2 = ["ta"] + (sync if policy == "atleast(2)" else [])
        expected3 = ["tb"] + (sync if policy == "all" else [])
        add("join_" + policy.replace("(", "_").replace(")", ""), text,
            [action("ta", fired=expected1), action("ta", fired=expected2), action("tb", fired=expected3),
             action("ta", fired=[] if policy == "any" else ["ta"])],
            "Repeatable same-edge arrivals: all is per edge, any/atleast counts tokens and armed releases once")
    add("snapshot_chain", wrap('''start [a]; phase a { purpose "a"; } phase b { purpose "b"; }
 phase c { purpose "c"; terminal success; }
 transition ab: a -> b { on enter(f, r); priority 10; }
 transition bc: b -> c { on enter(f, r); priority 20; }'''),
        [action("ab", marking={"b": 1, "c": 0}, fired=["ab"]), action("ab", marking={"c": 1}, fired=["bc"])],
        "Newly enabled same-event transition waits for the next occurrence")
    add("snapshot_guard", wrap('''start [a, b]; phase a { purpose "a"; } phase b { purpose "b"; }
 place q { capacity 1; } phase c { purpose "c"; }
 transition aq: a -> q { on enter(f, r); priority 10; }
 transition bc: b -> c { on enter(f, r); when tokens(q) == 0; priority 20; }'''),
        [action("aq", marking={"q": 1, "c": 1}, fired=["aq", "bc"])],
        "Guard value is snapshotted, structural enabling rechecked, disjoint candidates both fire")
    for priority, reversed_order in ((10, False), (0, False), (10, True)):
        transitions = ['transition win: a -> good { on enter(f, r); priority 10; }',
                       f'transition lose: a -> bad {{ on enter(f, r); priority {priority}; }}']
        if reversed_order:
            transitions.reverse()
        winner = "lose" if reversed_order or priority == 0 else "win"
        add(f"priority_{priority}_{int(reversed_order)}", wrap('''start [a]; phase a { purpose "a"; }
 phase good { purpose "good"; terminal success; } phase bad { purpose "bad"; terminal failure; }
''' + "\n".join(transitions)), [action("win", fired=[winner])], "Lower numeric priority wins; equal priority uses declaration order")
    add("settle_cascade", wrap('''start [a]; phase a { purpose "a"; } phase b { purpose "b"; }
 phase c { purpose "c"; } phase done { purpose "done"; terminal success; }
 transition ab: a -> b { on enter(f, r); priority 20; }
 transition bc: b -> c { when true; priority 10; }
 transition cd: c -> done { when true; priority 10; }'''),
        [action("ab", marking={"done": 1}, fired=["ab", "bc", "cd"])], "One event followed by eager settle closure")
    for mode in ("once", "repeatable"):
        add("phase_" + mode, wrap('''start [a]; phase a { purpose "a"; MODE }
 place credit { initial 2; capacity 2; }
 transition loop: a, credit -> a { on enter(f, r); priority 10; }'''.replace("MODE", "repeatable;" if mode == "repeatable" else "")),
            [action("loop", marking={"a": int(mode == "repeatable"), "credit": 1}, fired=["loop"]),
             action("loop", marking={"credit": 0 if mode == "repeatable" else 1}, fired=["loop"] if mode == "repeatable" else [])],
            "Once stale output is discarded; repeatable self-loop spends each event credit")
    add("weighted_capacity", wrap('''start [a]; phase a { purpose "a"; repeatable; }
 place budget { initial 4; capacity 4; } place signals { capacity 3; }
 phase watch { purpose "watch"; } phase readout { purpose "readout"; }
 transition put: a, budget*2 -> a, signals*2 { on enter(f, r); priority 10; }
 transition readgate: ?signals*2 -> readout { on enter(f, s); priority 10; }'''),
        [action("put", marking={"budget": 2, "signals": 2}, fired=["put"]),
         action("put", marking={"budget": 2, "signals": 2}, fired=[]),
         action("readgate", marking={"signals": 2, "readout": 1}, fired=["readgate"])],
        "Consume/output weights two, output capacity blocks atomically, read weight does not consume")
    add("weighted_inhibitor", wrap('''start [a]; phase a { purpose "a"; repeatable; }
 place q { initial 1; capacity 3; } phase done { purpose "done"; }
 transition below: ?a, !q*2 -> done { on enter(f, s); priority 10; }
 transition inc: ?a -> q { on enter(f, r); priority 10; }'''),
        [action("below", marking={"q": 1, "done": 1}, fired=["below"]),
         action("inc", marking={"q": 2}, fired=["inc"]), action("below", fired=[])],
        "Weighted inhibitor is m(q)<2, not q==0")
    add("pnml_identifier_collision", wrap('''start [a, b]; phase a { purpose "a"; } phase b { purpose "b"; }
 place j_in_ta { initial 1; capacity 1; } join j all; phase done { purpose "done"; terminal success; }
 transition ta: a, ?j_in_ta -> j { on enter(f, r); priority 10; }
 transition tb: b -> j { on enter(f, s); priority 10; }
 transition release: j -> done { when true; priority 10; }'''),
        [action("ta", fired=["ta"]), action("tb", fired=["tb", "j.sync", "release"])],
        "Legal DSL resource j_in_ta collides with generated j.in.ta after PNML sanitization")
    add("plain_halt_collision", wrap('''start [halt]; phase halt { purpose "ordinary start phase"; }
 phase done { purpose "done"; terminal success; }
 transition go: halt -> done { on enter(f, r); priority 10; }'''),
        [action("go", marking={"halt": 0, "done": 1}, fired=["go"])],
        "Plain expansion must not overwrite a legal user phase named halt with the auxiliary halt place")
    return rows


def worker(out, cases):
    from stratagemdsl.backend.galaxy import GalaxyLowerer
    from stratagemdsl.debug.galaxy_vm import GalaxyVM
    from stratagemdsl.debug.net_diff import _galaxy_state, _python_state, run as net_diff
    from stratagemdsl.frontend import parse_source
    from stratagemdsl.net import TokenGame, analyze
    from stratagemdsl.net.semantics import StepLog
    from stratagemdsl.net.pnml import to_pnml, from_pnml, expand_plain, plain_reachability
    from stratagemdsl.net.snakes_bridge import cross_check, snakes_reachability
    from stratagemdsl.semantics import Validator

    class RecordingVM(GalaxyVM):
        # Observe actual interpreter calls; no alternate enabling/firing semantics.
        def _call(self, name, args):
            if name in self.fire_names:
                self.fired.append(self.fire_names[name])
            return super()._call(name, args)

    results = []
    for name, source, inputs, purpose in suite():
        if cases and name not in cases:
            continue
        folder = out / name
        folder.mkdir(parents=True)
        (folder / "input.strat").write_text(source)
        save(folder / "inputs.json", {"purpose": purpose, "steps": inputs})
        record = {"case": name, "purpose": purpose, "exceptions": [], "mismatches": [], "hand_check_failures": []}
        try:
            strategy = parse_source(source, "lark")
            validation = Validator(strategy).validate()
            save(folder / "diagnostics.json", [asdict(d) for d in validation.items])
            lo = GalaxyLowerer(strategy, guard_oracle=True)
            galaxy = lo.emit()
            (folder / "oracle.galaxy").write_text(galaxy)
            (folder / "production.galaxy").write_text(GalaxyLowerer(strategy).emit())
            net = lo.net
            save(folder / "net.json", asdict(net))
            report = analyze(net, limit=50000)
            save(folder / "analysis.json", {"summary": report.summary(), "components": [asdict(c) for c in report.components]})
            record["analysis"] = report.summary()
            record["truncated_choices"] = any(c.truncated_choices for c in report.components)
            game = TokenGame(net)
            vm = RecordingVM(galaxy)
            vm.fire_names = {lo.net_name("fire", t.id): t.id for t in net.transitions}
            vm.fired = []
            log = StepLog()
            state = game.initial(log)
            vm.boot()
            states = []
            def snapshot(i, label, log):
                formal = _python_state(game, state)
                emitted = _galaxy_state(vm, lo)
                row = {"step": i, "input": label,
                       "formal": {"marking": formal[0], "seen": formal[1], "outcome": formal[2], **asdict(log)},
                       "galaxy_vm": {"marking": emitted[0], "seen": emitted[1], "outcome": emitted[2], "fired": list(vm.fired)},
                       "abstract_stuck": game.stuck(state),
                       "structurally_enabled": [x.id for x in game.ts.values() if game.enabled(state, x)]}
                row["equal"] = formal == emitted and log.fired == vm.fired
                if not row["equal"]:
                    record["mismatches"].append(row)
                states.append(row)
                vm.fired.clear()
            snapshot(0, "boot", log)
            for i, inp in enumerate(inputs, 1):
                t = net.transition(inp["transition_trigger"])
                for candidate in net.transitions:
                    if lo._uses_oracle(candidate):
                        vm.globals[lo.net_name("guard", candidate.id)] = bool(inp["guards"].get(candidate.id, False))
                log = StepLog()
                state = game.step(state, t.trigger, lambda x: inp["guards"].get(x.id, False), log)
                vm.run_trigger(lo.transition_kinds[t.id]["trigger"])
                snapshot(i, inp, log)
                expected = inp["expected_marking_subset"]
                bad_marking = expected is not None and any(game.marking_dict(state)[k] != v for k, v in expected.items())
                bad_fired = inp["expected_fired"] is not None and log.fired != inp["expected_fired"]
                if bad_marking or bad_fired:
                    record["hand_check_failures"].append(states[-1])
            save(folder / "steps.json", states)
            record["trace_steps"] = len(states)
            lines = ["step\tinput\tformal_marked\tformal_fired\tvm_fired\toutcome\tequal\tabstract_stuck"]
            for row in states:
                f = row["formal"]
                lines.append("\t".join(map(str, [row["step"], row["input"], {k:v for k,v in f["marking"].items() if v},
                                                    f["fired"], row["galaxy_vm"]["fired"], f["outcome"], row["equal"], row["abstract_stuck"]])))
            (folder / "steps.tsv").write_text("\n".join(lines) + "\n")
            pnml = to_pnml(net)
            (folder / "net.pnml").write_text(pnml)
            (folder / "plain.pnml").write_text(to_pnml(net, plain=True))
            readback = from_pnml(pnml)
            arcs = [(a.place, t.id, a.weight, a.kind) for t in net.transitions for a in t.inputs]
            arcs += [(t.id, a.place, a.weight, a.kind) for t in net.transitions for a in t.outputs]
            expected = {"places": net.initial_marking(), "transitions": [t.id for t in net.transitions], "arcs": arcs}
            structural_equal = (readback["places"] == expected["places"] and readback["transitions"] == expected["transitions"]
                                and sorted(readback["arcs"]) == sorted(arcs))
            ids = [el.attrib["id"] for el in ET.fromstring(pnml).iter() if "id" in el.attrib]
            duplicate_ids = [key for key, count in Counter(ids).items() if count > 1]
            record["pnml_roundtrip_equal"] = structural_equal
            record["pnml_duplicate_ids"] = duplicate_ids
            save(folder / "pnml_readback.json", {"actual": readback, "expected": expected, "equal": structural_equal,
                                                 "duplicate_xml_ids": duplicate_ids,
                                                 "boundary": "from_pnml returns structure only, not a runnable restored Strategy/PetriNet"})
            plain = expand_plain(net)
            save(folder / "plain_net.json", asdict(plain))
            record["plain_initial_overwrites"] = {
                pid: {"original": p.initial, "plain": plain.places[pid].initial}
                for pid, p in net.places.items() if p.initial != plain.places[pid].initial}
            ours = {tuple(sorted(m)) for m in plain_reachability(plain, 20000)}
            save(folder / "plain_ours_markings.json", {"markings": sorted(ours), "limit": 20000, "truncated": len(ours) >= 20000})
            theirs = snakes_reachability(plain, 20000) if len(ours) < 20000 else set()
            cc = cross_check(net, limit=20000)
            record["snakes"] = asdict(cc)
            save(folder / "snakes.json", {"cross_check": asdict(cc), "ours_markings": sorted(ours), "snakes_markings": sorted(theirs),
                                          "explicit_reachability_limit": 20000, "finite_set_equal": ours == theirs,
                                          "truncated": len(ours) >= 20000 or len(theirs) >= 20000})
            if name in {"M03_decoy_first", "M04_budget_success"}:
                diff = net_diff(strategy, steps=40, seeds=3, reset_every=15)
                record["upstream_diff"] = asdict(diff)
                save(folder / "upstream_net_diff.json", asdict(diff))
        except Exception:
            failure = traceback.format_exc()
            record["exceptions"].append(failure)
            (folder / "exception.txt").write_text(failure)
        save(folder / "result.json", record)
        results.append(record)
        print(json.dumps({k:v for k,v in record.items() if k not in {"analysis", "upstream_diff"}}, default=str), flush=True)

    # Explicitly demonstrate budget metadata rather than interpreting ok=True as proof.
    probe = parse_source(wrap('''start [a]; phase a { purpose "a"; }
 phase b { purpose "b"; } transition ab: a -> b { on enter(f, r); priority 1; }'''), "lark")
    probe_net = GalaxyLowerer(probe).net
    save(out / "budget_boundaries.json", {"analysis_limit_1": analyze(probe_net, limit=1).summary(),
                                          "snakes_limit_1": asdict(cross_check(probe_net, limit=1))})
    g3 = []
    for name, run in (("M03_v2", "M03/plan-v2"), ("M03_v3", "M03/plan-v3"), ("M04_v2", "M04/plan-v2")):
        path = ROOT / "results/stage3" / run / "trajectory-analysis.json"
        g3.append({"id": name, "path": str(path.relative_to(ROOT)), "sha256": digest(path), "record": json.loads(path.read_text())})
    save(out / "g3_observation_evidence.json", g3)
    summary = {"engine": "RUN-OFFLINE: existing TokenGame and GalaxyVM; not SC2", "baseline": BASELINE,
               "python": sys.executable, "versions": {p: importlib.metadata.version(p) for p in ("lark", "snakes")},
               "cases": len(results), "trace_rows": sum(r.get("trace_steps", 0) for r in results),
               "exceptions": sum(bool(r["exceptions"]) for r in results),
               "vm_mismatches": sum(len(r["mismatches"]) for r in results),
               "hand_check_failures": sum(len(r["hand_check_failures"]) for r in results),
               "pnml_failures": [r["case"] for r in results if r.get("pnml_roundtrip_equal") is False or r.get("pnml_duplicate_ids")],
               "snakes_mismatches": [r["case"] for r in results if not r.get("snakes", {"ok": True})["ok"]],
               "plain_initial_overwrites": [r["case"] for r in results if r.get("plain_initial_overwrites")],
               "results": results}
    save(out / "summary.json", summary)
    print(json.dumps({k:v for k,v in summary.items() if k != "results"}, ensure_ascii=False), flush=True)
    return int(bool(summary["exceptions"] or summary["hand_check_failures"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--case", action="append", choices=[row[0] for row in suite()], default=[])
    args = parser.parse_args()
    out = args.output.resolve()
    if args.worker:
        return worker(out, args.case)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "protocol.json").exists():
        raise SystemExit("Refusing to overwrite an existing evidence run; use a new --output")
    command = [sys.executable, str(Path(__file__).resolve()), "--output", str(out), "--worker"]
    for case in args.case:
        command += ["--case", case]
    save(out / "protocol.json", {
        "id": "S4-NET", "baseline": BASELINE, "engine": "offline; no SC2, RL, package installs or compiler edits",
        "goals": ["Q05/Q11", "M03/M04 finite paired execution", "PNML structural readback", "SNAKES plain reachability"],
        "seed": [0, 1, 2], "selected_cases": args.case or "all", "budget": {"wall_seconds": 240, "cases": len(args.case) if args.case else len(suite()), "random_steps_per_map_per_seed": 40,
                                           "analysis_states_per_component": 50000, "plain_markings": 20000},
        "command": command, "cwd": str(ROOT), "script_sha256": digest(Path(__file__)),
        "source_sha256": {p: digest(ROOT / p) for p in ("maps/m03_two_signals.strat", "maps/m04_bounded_retry.strat")},
        "success": "All cases produce raw trace/outputs and explicit finite boundary flags; disagreements are retained, not suppressed",
        "collector_failure": "Exception or disagreement with predeclared hand-calculation requires recording failure before collector correction",
        "semantic_counterexample": "Difference in full marking/once/outcome/fired, PNML structural arcs/ids, or complete plain reachability sets",
        "limits": ["world guards supplied as explicit per-transition booleans, not physical SC2 observations",
                   "event dispatch manually injected, native APIs remain upstream VM stubs",
                   "plain net removes timing, event order, priorities and maximal progress; halt stops but does not clear other places"]})
    started = time.time()
    with (out / "stdout.txt").open("w") as stdout, (out / "stderr.txt").open("w") as stderr:
        try:
            proc = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=240)
            code, timeout = proc.returncode, False
        except subprocess.TimeoutExpired:
            code, timeout = 124, True
    save(out / "execution.json", {"command": command, "exit_code": code, "timeout": timeout, "seconds": time.time() - started})
    print(json.dumps({"output": str(out), "exit_code": code, "seconds": time.time() - started}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
