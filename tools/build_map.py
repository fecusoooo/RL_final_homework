#!/usr/bin/env python3
"""Build one original map into a new immutable evidence directory.

Each invocation is a separate process because the vendored Galaxy compiler has
module-level state. The source snapshot, successful products and failures stay
in the requested directory; existing evidence is never overwritten.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from stratagemdsl import pipeline

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--base-map", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--limit", type=int, default=600)
    args = parser.parse_args()
    source, base, out = args.source.resolve(), args.base_map.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    snapshot = out / source.name
    shutil.copyfile(source, snapshot)
    report = {"status": "running", "source": str(source), "snapshot": str(snapshot),
              "base_map": str(base), "commands": [], "oracle": False, "episode_limit": args.limit}
    started = time.perf_counter()

    def command(label: str, argv: list[str]) -> None:
        run = subprocess.run(argv, cwd=ROOT, text=True, capture_output=True)
        (out / f"{label}.stdout.txt").write_text(run.stdout, encoding="utf-8")
        (out / f"{label}.stderr.txt").write_text(run.stderr, encoding="utf-8")
        report["commands"].append({"label": label, "argv": argv, "cwd": str(ROOT), "exit": run.returncode})
        if run.returncode:
            raise RuntimeError(f"{label} exited {run.returncode}; see retained output")

    exit_code = 0
    try:
        strat = str(Path(sys.executable).with_name("strat"))
        command("coordinates", [strat, "mapinfo", str(base), "--check", str(snapshot), "-o", str(out / "terrain-check.txt")])
        command("routes", [strat, "route", str(snapshot), "--base-map", str(base), "--strict", "--no-png", "-o", str(out / "routes")])
        marl = out / "marl"
        compiled = pipeline.run(snapshot, until="pack", strict=True, base_map=base, out_dir=marl,
                                oracle=False, gameover=False)
        report["pipeline"] = compiled.summary()
        if not report["pipeline"]["ok"]:
            raise RuntimeError(f"pipeline failed: {compiled.error}")
        pattern = compiled.validator.pattern_report
        report["pattern"] = {"pattern": pattern.pattern, "checked": pattern.checked,
                             "passed": pattern.passed, "witness_codes": [w.code for w in pattern.witnesses]}
        if not pattern.checked or not pattern.passed:
            raise RuntimeError("Original Feint maps require a checked and passing bound pattern")
        exporter_path = ROOT / "work/repos/StratagemDSL-MARL/tools/strat2sc2te.py"
        module_spec = importlib.util.spec_from_file_location("course_scene_exporter", exporter_path)
        exporter = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(exporter)
        map_path = marl / f"{source.stem}.SC2Map"
        scene = exporter.build_spec(snapshot, map_path, base, gameover=False, oracle=False,
                                    limit=args.limit, step_mul=8)
        spec_path = marl / f"{source.stem}.sc2te.json"
        spec_path.write_text(json.dumps(scene, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["spec"] = str(spec_path)
        report["sizes"] = scene["sizes"]
        command("llm_bundle", [strat, "llm-pysc2", str(snapshot), "--base-map", str(base), "-o", str(out / "llm")])
        report["llm_bundle"] = str(out / "llm" / f"{source.stem}.llm_pysc2.json")
        report["status"] = "passed"
    except Exception as exc:
        exit_code = 1
        report.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()})
        print(report["traceback"], file=sys.stderr)
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        (out / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "output": str(out), "error": report.get("error")}), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
