#!/usr/bin/env python3
"""Package existing map, compiler and learning evidence into an offline research display.

Reads existing evidence only; never launches SC2, a learner or a model. Rebuild:
    .conda/sc2/bin/python tools/build_map_viewer.py
"""
from __future__ import annotations

import argparse
import base64
import csv
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from stratagemdsl.packaging.terrain import load_profile

ROOT = Path(__file__).resolve().parents[1]
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
TITLES = {"M01": "双线诱敌", "M02": "隘口绕行", "M03": "双信号协同", "M04": "预算化重试", "M05": "留出布局"}
DESCRIPTIONS = {
    "M01": "空中诱饵向西南佯动，主力等待守军离岗，再经北坡攻击真实供能点。",
    "M02": "主力先安全集结；佯攻引走守军后，沿与守军撤离不同的坡道接近目标。",
    "M03": "两个不同侦察组分别提供到达信号；join all 汇合后才启动最终佯攻。",
    "M04": "每次佯攻消耗一枚预算，回程后才能重试；至少两个信号后推进主攻计划。",
    "M05": "真假目标改置西北与东南，使用不同坡道拓扑；与 M01 保持相同运行接口。",
}


def load(path: str | Path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha(path: str | Path) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def safe_svg(path: Path) -> str:
    element = ET.fromstring(path.read_text(encoding="utf-8"))
    for parent in element.iter():
        for child in list(parent):
            if child.tag.split("}")[-1] in {"script", "foreignObject"}:
                parent.remove(child)
        for key in list(parent.attrib):
            local = key.split("}")[-1].lower()
            if local.startswith("on") or (local == "href" and not parent.attrib[key].startswith("#")):
                del parent.attrib[key]
    return ET.tostring(element, encoding="unicode")


def package_run(entry: dict, policy: str, spec: dict) -> dict:
    summary_path = Path(entry[f"{policy}_summary"])
    summary = load(summary_path)
    trace_path = summary_path.parent / "steps.jsonl"
    force_specs = {force["name"]: force for force in spec["forces"]}
    grouped = defaultdict(list)
    with (ROOT / trace_path).open(encoding="utf-8") as stream:
        for line in stream:
            frame = json.loads(line)
            grouped[frame["episode"]].append(frame)
    assert summary["status"] == "completed" and summary["engine"] == "sc2"
    assert summary["map_sha256"] == entry["map_sha256"]
    episodes = []
    for outcome in summary["episodes"]:
        frames = grouped[outcome["episode"]]
        assert [frame["step"] for frame in frames] == list(range(outcome["steps"] + 1))
        assert frames[-1]["outcome"] == outcome["outcome"]
        roster, indices, packed = [], {}, []
        for frame in frames:
            tag_forces = {slot["tag"]: slot["force"] for slots in frame["slots"].values()
                          for slot in slots if slot["tag"] is not None}
            for unit in frame["raw_units"]:
                if unit["tag"] not in indices:
                    force_name = tag_forces.get(unit["tag"], "untracked")
                    force = force_specs.get(force_name)
                    indices[unit["tag"]] = len(roster)
                    roster.append({"tag": unit["tag"], "force": force_name,
                        "type": unit["type"], "name": force["composition"][0][0] if force else f"Unit {unit['type']}",
                        "side": "ally" if unit["owner"] == spec["players"]["ally"] else "enemy",
                        "kind": force["kind"] if force else "untracked",
                        "hpMax": unit["health_max"], "shieldMax": unit["shield_max"]})
            packed.append({"step": frame["step"], "time": frame["episode_seconds"], "loop": frame["game_loop"],
                "units": [[indices[u["tag"]], u["x"], u["y"], u["health"], u["shield"]] for u in frame["raw_units"]],
                "alive": {name: state["alive"] for name, state in frame["forces"].items()},
                "phases": frame["estimated_plan_phases"], "marking": frame["estimated_marking"],
                "events": frame["events"], "fired": frame["estimated_plan_fired"], "outcome": frame["outcome"]})
        replay = [path for path in entry["replays"] if Path(path).name == Path(outcome["replay"]).name]
        assert len(replay) == 1
        checkpoints = [{"label": "开始", "step": 0}]
        for frame in packed:
            if any(e.get("event") == "enter" and e.get("force") == "decoy" and e.get("region") == "feint_zone" for e in frame["events"]):
                checkpoints.append({"label": "首次佯攻入区", "step": frame["step"]})
                break
        if policy == "plan":
            analysis = next(item for item in load(entry["raw_mechanism_evidence"])["episodes"] if item["episode"] == outcome["episode"])
            for key, label in (("first_intact_guard_clearance_step", "守军完整离岗"), ("first_real_damage_step", "目标首次受伤")):
                if analysis[key] is not None:
                    checkpoints.append({"label": label, "step": analysis[key]})
        checkpoints.append({"label": "结束", "step": outcome["steps"]})
        episodes.append({"index": outcome["episode"], "outcome": outcome["outcome"], "steps": outcome["steps"],
            "seconds": packed[-1]["time"], "reward": outcome["reward"], "units": roster, "frames": packed,
            "checkpoints": checkpoints, "replay": {"path": replay[0], "sha256": outcome["replay_sha256"]}})
    assert len(episodes) == 3
    return {"summaryPath": str(summary_path), "tracePath": str(trace_path), "traceSha256": sha(trace_path),
            "seed": summary["seed"], "stepMul": summary["protocol"]["step_mul"],
            "gameVersion": summary["actual_game_version"], "outcomes": summary["outcomes"], "episodes": episodes}


def build_payload() -> dict:
    manifest = load("maps/manifest.json")
    data = {"schemaVersion": 1, "provenance": {"manifestPath": "maps/manifest.json", "manifestSha256": sha("maps/manifest.json"),
            "authorship": manifest["authorship"], "limitations": manifest["limitations"],
            "repo": "https://github.com/fecusoooo/RL_final_homework"}, "maps": []}
    for entry in manifest["map_entries"]:
        source = ROOT / entry["source_snapshot"]
        assert sha(source) == entry["source_sha256"]
        assert sha(entry["base_map"]) == entry["base_map_sha256"]
        assert sha(entry["marl_spec"]) == entry["marl_spec_sha256"]
        spec = load(entry["marl_spec"])
        profile = load_profile(ROOT / entry["base_map"])
        folder, stem = (ROOT / entry["marl_spec"]).parent, source.stem
        graph_path = folder / f"{stem}.PlanGraph.json"
        data["maps"].append({"id": entry["id"], "title": TITLES[entry["id"]], "description": DESCRIPTIONS[entry["id"]],
            "version": Path(entry["build"]).parent.name, "heldOut": entry["id"] == "M05",
            "source": {"path": entry["source_snapshot"], "sha256": entry["source_sha256"], "text": source.read_text(encoding="utf-8")},
            "terrain": {"width": profile.width, "height": profile.height, "bounds": list(profile.bounds),
                        "levels": profile.level, "ramps": [{"id": r.rid, "center": list(r.center)} for r in profile.ramps],
                        "blockers": profile.blockers, "basePath": entry["base_map"], "baseSha256": entry["base_map_sha256"]},
            "forces": spec["forces"], "regions": spec["regions"], "plan": spec["plan"], "graphModel": load(graph_path),
            "graphs": {"plan": safe_svg(folder / f"{stem}.PlanGraph.svg"), "petri": safe_svg(folder / f"{stem}.PetriNet.svg")},
            "diagnostics": entry["diagnostics"],
            "evidence": [{"label": "场景记录", "path": entry["acceptance"]}, {"label": "地图构建", "path": entry["build"]},
                         {"label": "MARL 场景描述", "path": entry["marl_spec"], "sha256": entry["marl_spec_sha256"]},
                         {"label": "最终地图", "path": entry["map"], "sha256": entry["map_sha256"]},
                         {"label": "真实状态分析", "path": entry["raw_mechanism_evidence"]}],
            "runs": {policy: package_run(entry, policy, spec) for policy in ("plan", "direct")}})
    return data


def build_research() -> dict:
    rows = []
    tables = (("results/stage6/main-analysis-v3/per-seed.csv", "development"),
              ("results/stage6/evaluation-analysis-v3/per-seed.csv", None))
    for path, default_kind in tables:
        with (ROOT / path).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                kind = default_kind or row["kind"]
                seed = int(row["train_seed"])
                model = f"{row['map'] if kind == 'development' else 'M01'}-{row['variant']}-s{seed}"
                case = "fixed-reproduction" if kind == "reproduction" else f"{kind}-{model}"
                directory = (f"runs/stage6/main-v3/{model}/evaluation" if kind == "development"
                             else f"runs/stage6/evaluation-v3/{case}")
                rows.append({"kind": kind, "map": row["map"], "variant": row["variant"],
                    "modelId": model, "trainSeed": seed,
                    "evalSeed": int(row["eval_seed"]) if default_kind is None else 10000 + int(row["map"][1:]) * 100 + seed,
                    "episodes": int(row["eval_episodes"] if default_kind else row["episodes"]),
                    "successes": int(row["successes"]), "failures": int(row["failures"]), "timeouts": int(row["timeouts"]),
                    "chain": int(row["sampled_chain_successes"] if default_kind else row["strict_chain_successes"]),
                    "wilson": [float(row["wilson95_low"] if default_kind else row["wilson_low"]),
                               float(row["wilson95_high"] if default_kind else row["wilson_high"])],
                    "meanReturn": float(row["mean_return"]), "wrongTarget": int(row["wrong_target_episodes"]),
                    "directory": directory, "tableSource": path})
    paths = {"ast": "results/stage4/M01-chain/compiler/m01_dual_lane.ast.json",
             "galaxy": "results/stage4/M01-chain/compiler/m01_dual_lane.galaxy",
             "mapping": "results/stage4/M01-chain/dsl_net_galaxy_mapping.json"}
    curve = "results/stage6/curves-v3/learning-curves.png"
    return {"rows": rows, "artifacts": {key: {"path": path, "text": (ROOT / path).read_text(encoding="utf-8")}
            for key, path in paths.items()},
            "curves": "data:image/png;base64," + base64.b64encode((ROOT / curve).read_bytes()).decode("ascii"),
            "inputs": [{"path": path, "sha256": sha(path)} for path in [*(p for p, _ in tables), *paths.values(), curve]]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "report/maps.html")
    args = parser.parse_args()
    payload = build_payload()
    payload["research"] = build_research()
    frontend = ROOT / "report/map_viewer"
    template = (frontend / "template.html").read_text(encoding="utf-8")
    css = (frontend / "style.css").read_text(encoding="utf-8")
    script = (frontend / "app.js").read_text(encoding="utf-8") + "\n" + (frontend / "research.js").read_text(encoding="utf-8")
    template = template.replace("<!--__RESEARCH__-->", (frontend / "research.html").read_text(encoding="utf-8"))
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("&", "\\u0026")
    document = template.replace("/*__STYLE__*/", css).replace("/*__APP__*/", script).replace("__VIEWER_DATA__", encoded)
    assert "__VIEWER_DATA__" not in document and "/*__APP__*/" not in document
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(document, encoding="utf-8")
    runs = [run for scene in payload["maps"] for run in scene["runs"].values()]
    episodes = [episode for run in runs for episode in run["episodes"]]
    evidence = {"status": "built", "maps": len(payload["maps"]), "runs": len(runs), "episodes": len(episodes),
                "frames": sum(len(episode["frames"]) for episode in episodes), "output": str(args.output.relative_to(ROOT)),
                "outputBytes": args.output.stat().st_size, "outputSha256": sha(args.output),
                "manifestSha256": payload["provenance"]["manifestSha256"], "traceInputs": [{"path": r["tracePath"], "sha256": r["traceSha256"]} for r in runs],
                "originalEvidenceModified": False, "newGameRuns": 0,
                "researchInputs": payload["research"]["inputs"], "evaluationRows": len(payload["research"]["rows"])}
    evidence_path = ROOT / "results/visualization/research-build.json"
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: evidence[key] for key in ("status", "maps", "episodes", "frames", "output", "outputBytes")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
