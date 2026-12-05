#!/usr/bin/env python3
"""Verify the frozen G3 delivery against actual artifacts, not new game runs."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = {
    "M01": ("build_v02", "plan_v02", "direct_v02", "plan-evidence.json"),
    "M02": ("build_v02", "plan_v02", "direct_v02", "plan_v02/temporal-evidence.json"),
    "M03": ("build-v3", "plan-v3", "direct-v3", "plan-v3/trajectory-analysis.json"),
    "M04": ("build-v2", "plan-v2", "direct-v2", "plan-v2/trajectory-analysis.json"),
    "M05": ("build_v02", "plan_v02", "direct_v02", "plan-evidence.json"),
}


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(path):
    checksum = hashlib.sha256()
    with (ROOT / path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def relative(path):
    return str(Path(path).resolve().relative_to(ROOT))


def main():
    designs = load("maps/designs.json")
    entries, rows, reference_interface = [], [], None
    full_interfaces = {}
    replay_count = 0
    for design in designs["maps"]:
        mid = design["id"]
        build_version, plan_version, direct_version, analysis_file = VERSIONS[mid]
        folder = Path("results/stage3") / mid
        source = Path(design["source"])
        base = Path("work/repos/StratagemDSL-RL/assets/base_maps") / design["base"]
        build_dir = folder / build_version
        snapshot = build_dir / source.name
        build = load(build_dir / "build.json")
        scene_path = build_dir / "marl" / f"{source.stem}.sc2te.json"
        map_path = build_dir / "marl" / f"{source.stem}.SC2Map"
        bundle_path = build_dir / "llm" / f"{source.stem}.llm_pysc2.json"
        llm_map_path = build_dir / "llm" / f"{source.stem}.SC2Map"
        scene, bundle = load(scene_path), load(bundle_path)
        plan = load(folder / plan_version / "summary.json")
        direct = load(folder / direct_version / "summary.json")
        evidence = load(folder / analysis_file)
        assert digest(source) == digest(snapshot), (mid, "source changed after build")
        assert scene["strategy_source"] == (ROOT / source).read_text(encoding="utf-8")
        assert build["status"] == "passed" and all(value == "passed" for value in build["pipeline"]["stages"].values())
        assert all(command["exit"] == 0 for command in build["commands"])
        assert build["pattern"]["checked"] and build["pattern"]["passed"]
        assert len(build["pattern"]["witness_codes"]) == 3
        assert build["pipeline"]["net"]["complete"]
        assert scene["map"]["gameover"] is False and scene["map"]["oracle"] is False
        assert bundle["map"]["gameover"] is True and bundle["map"]["oracle"] is False
        assert scene["env"] == {"limit": 600, "step_mul": 8}
        actual_map_hash = digest(map_path)
        assert actual_map_hash == scene["map"]["sha256"] == build["pipeline"]["map"]["map_sha256"]
        assert plan["outcomes"] == {"success": 3} and direct["outcomes"] == {"failure": 3}
        for policy, run, version in (("plan", plan, plan_version), ("direct", direct, direct_version)):
            assert run["status"] == "completed" and len(run["episodes"]) == 3
            assert run["engine"] == "sc2" and run["actual_base_build"] == 75689
            assert run["seed"] == 11 and not run["oracle"] and not run["formal_rl_training"]
            assert run["map_sha256"] == actual_map_hash and run["spec_sha256"] == digest(scene_path)
            assert run["env_stats"]["restarts"] == 0 and run["env_stats"]["timeouts"] == 0
            steps_path = folder / version / "steps.jsonl"
            with (ROOT / steps_path).open(encoding="utf-8") as stream:
                recorded_rows = sum(bool(line.strip()) for line in stream)
            assert recorded_rows == sum(episode["steps"] + 1 for episode in run["episodes"])
            for episode in run["episodes"]:
                assert not episode["overlap_with_previous_initial_tags"]
                assert digest(episode["replay"]) == episode["replay_sha256"]
                replay_count += 1
                if policy == "plan":
                    assert episode["final_forces"]["real"]["alive"] == 0
                    assert episode["final_forces"]["main"]["alive"] > 0
        assert all(item["hit_after_intact_clearance"] for item in evidence["episodes"])
        assert all(item["first_damage_guard_state"] == {"alive": 6, "inside_coverage": 0, "main_alive": 4}
                   for item in evidence["episodes"])
        fields = ("n_agents", "n_enemies", "n_regions", "n_actions", "obs_shape", "state_shape", "unit_families", "action_names")
        interface = {key: plan["env_info"][key] for key in fields}
        assert interface["n_agents"] == 6 and interface["n_enemies"] == 8 and interface["n_regions"] == 4
        if reference_interface is None:
            reference_interface = interface
        assert interface == reference_interface, (mid, "incompatible runtime interface")
        full_interfaces[mid] = {**interface, "phases": plan["env_info"]["phases"]}
        diagnostics = build["pipeline"].get("diagnostics", [])
        entry = {"id": mid, "title": load(f"maps/{mid}.design.json").get("title", design["mechanism"]),
            "source": str(source), "source_sha256": digest(source), "source_snapshot": str(snapshot),
            "design_card": f"maps/{mid}.design.json", "acceptance": str(folder / "acceptance.json"),
            "base_map": str(base), "base_map_sha256": digest(base),
            "build": str(build_dir / "build.json"), "map": str(map_path), "map_sha256": actual_map_hash,
            "marl_spec": str(scene_path), "marl_spec_sha256": digest(scene_path),
            "llm_map": str(llm_map_path), "llm_map_sha256": digest(llm_map_path),
            "llm_bundle": str(bundle_path), "llm_bundle_sha256": digest(bundle_path),
            "llm_runtime_tested_on_this_map": False,
            "plan_summary": str(folder / plan_version / "summary.json"),
            "direct_summary": str(folder / direct_version / "summary.json"),
            "raw_mechanism_evidence": str(folder / analysis_file),
            "plan_wins": 3, "plan_episodes": 3, "direct_wins": 0, "direct_episodes": 3,
            "net_states": build["pipeline"]["net"]["states"], "diagnostics": diagnostics,
            "replays": [relative(episode["replay"]) for run in (plan, direct) for episode in run["episodes"]]}
        entries.append(entry)
        rows.append({"map": mid, "version": build_version, "plan_wins": 3, "plan_episodes": 3,
                     "direct_wins": 0, "direct_episodes": 3, "net_states": entry["net_states"],
                     "warnings": " | ".join(diagnostics)})
    assert len(entries) == 5 and replay_count == 30
    assert full_interfaces["M01"] == full_interfaces["M05"]
    manifest = {"schema_version": 1, "scope": "Five original Feint engineering scenarios, not RL benchmark scores",
                "authorship": designs["authorship"], "common_runtime_interface": reference_interface,
                "map_entries": entries, "model_assistance": "results/stage3/llm/M01/review.json",
                "held_out": {"map": "M05", "reference": "M01", "exact_runtime_interface_and_phase_ids": True,
                             "trained_or_selected_on": False},
                "limitations": ["One seed and three respawn rounds per fixed script; no universal necessity or learned-policy claim.",
                    "All five MARL maps were played in real SC2. Five separate gameover LLM bundles were built, not each played via LLM-PySC2; the real feature-layer bridge was validated on the tutorial in stage 2.",
                    "Plan tokens/phases are estimates. M04's weighted gate governs plan progression, not a restriction on every possible external agent action.",
                    "Archived paths retain their original location; rebuild from source with tools/build_map.py after relocation."]}
    (ROOT / "maps/manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (ROOT / "results/stage3/summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    acceptance = {"stage": 3, "status": "passed", "verified_at": datetime.now(timezone.utc).isoformat(),
                  "maps": 5, "final_scripted_episodes": 30, "final_replays_verified_by_hash": replay_count,
                  "all_final_builds_and_bound_patterns_pass": True,
                  "all_final_plan_runs": "3/3 success each", "all_final_direct_runs": "0/3 success each",
                  "raw_intact_clearance_before_damage": True, "shared_runtime_interface": reference_interface,
                  "M01_M05_phase_interface_matches": True, "manifest": "maps/manifest.json",
                  "retained_warning": "M04 P016_NONTERMINAL_DEAD_END: spent is deliberate decoy parking, with independent strike/failure branches.",
                  "known_skips": ["Optional plaxtony checker not installed.", "Original-map LLM bundles exported but not all replayed through LLM-PySC2."],
                  "formal_rl_training_runs": 0, "project_paid_API_calls": 0,
                  "next_action": "Save and stop. Stage 4 requires new user authorization."}
    (ROOT / "results/stage3/acceptance.json").write_text(json.dumps(acceptance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "G3_ACCEPTED", "maps": len(entries), "final_scripted_episodes": 30,
                      "replays": replay_count, "interface": {key: reference_interface[key] for key in ("n_agents", "n_actions", "obs_shape", "state_shape")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
