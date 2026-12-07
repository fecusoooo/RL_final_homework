#!/usr/bin/env python3
"""Verify completed G6 run contracts and retained artifact identities, no games."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path

from stage6_release import authorize_held_out, digest, resolve_job_configuration

ROOT = Path(__file__).resolve().parents[1]


def _path(value):
    return (ROOT / value).resolve()


def _argument(command, name):
    if command.count(name) != 1:
        raise ValueError(f"Missing/ambiguous recorded command argument: {name}")
    return command[command.index(name) + 1]


def expected_secondary_cases(protocol):
    expected = {}
    models = {job["id"]: job for job in protocol["jobs"] if job["map_id"] == "M01"}
    for job in models.values():
        for kind, schedule in (("held_out", protocol["held_out"]), ("timing", protocol["evaluation_perturbation"])):
            ident = f"{kind}-{job['id']}"
            expected[ident] = {"id": ident, "kind": kind, "model_id": job["id"], "map_id": schedule["map_id"],
                               "variant": job["variant"], "train_seed": job["seed"],
                               "evaluation_seed": schedule["evaluation_seed_offset"] + job["seed"],
                               "episodes": schedule["episodes_per_model"] if kind == "held_out" else schedule["episodes"]}
    repeated = protocol["reproduction"]
    job = models[repeated["model_id"]]
    expected["fixed-reproduction"] = {"id": "fixed-reproduction", "kind": "reproduction", "model_id": job["id"],
                                      "map_id": "M01", "variant": job["variant"], "train_seed": job["seed"],
                                      "evaluation_seed": repeated["seed"], "episodes": repeated["episodes"]}
    expected["M05-scripts"] = {"id": "M05-scripts", "kind": "scripts", "map_id": "M05",
                                "episodes": protocol["held_out"]["scripts"]["total_episodes"]}
    for seed in protocol["held_out"]["oracle"]["engine_seeds"]:
        ident = f"M05-oracle-{seed}"
        expected[ident] = {"id": ident, "kind": "oracle", "map_id": "M05", "evaluation_seed": seed,
                           "episodes": protocol["held_out"]["oracle"]["fresh_game_episodes_per_seed"]}
    return expected


def check_secondary_schedule(protocol, secondary, registered):
    expected = expected_secondary_cases(protocol)
    for label, cases in (("execution", secondary["jobs"]), ("registered", registered["cases"])):
        if len(cases) != len(expected) or {row["id"] for row in cases} != set(expected):
            raise ValueError(f"Incomplete/duplicate secondary {label} schedule")
        for case in cases:
            if any(case.get(key) != value for key, value in expected[case["id"]].items()):
                raise ValueError(f"Secondary {label} identity/seed/episode count differs from frozen schedule")
    return expected


def check_run_identity(folder, report, mode, expected_config, training_config, config_path, raw, checkpoint):
    seed = expected_config["seed"] if mode == "train" else expected_config["evaluation_seed"]
    if report["map_id"] != expected_config["map_id"] or report["seed"] != seed:
        raise ValueError("Run map/seed differs from its frozen case")
    if report["config"] != expected_config:
        raise ValueError("Run full configuration differs from its frozen case")
    input_config = deepcopy(expected_config)
    input_config["environment"] = deepcopy(training_config["environment"])
    if json.loads(config_path.read_text()) != input_config or report["config_sha256"] != digest(config_path):
        raise ValueError("Run invocation configuration identity mismatch")
    for flag, target in (("--config", config_path), ("--output", raw), ("--results", folder)):
        if _path(_argument(report["command"], flag)) != target.resolve():
            raise ValueError(f"Run raw/curated/config directory assignment mismatch: {flag}")
    if (report["resolved_config_sha256"] != digest(raw / "resolved-config.json")
            or json.loads((raw / "resolved-config.json").read_text()) != expected_config
            or digest(raw / "summary.json") != digest(folder / "summary.json")):
        raise ValueError("Resolved configuration or raw/curated summary identity mismatch")
    actual_checkpoint = report["checkpoint"]["path"] if mode == "train" else report["restore"]["checkpoint"]
    if _path(actual_checkpoint) != checkpoint.resolve():
        raise ValueError("Run restored/saved a different frozen checkpoint")
    metadata = json.loads((checkpoint / "metadata.json").read_text())
    if (metadata["seed"] != training_config["seed"]
            or metadata["environment_steps"] != training_config["environment_steps"]
            or metadata["learner_config"] != training_config["learner"]
            or metadata["environment_config"] != training_config["environment"]):
        raise ValueError("Checkpoint seed/budget/factor identity differs from frozen training case")
    hashes = {p.name: digest(p) for p in checkpoint.iterdir() if p.is_file()}
    if report["actor_sha256_after"] != metadata["actor_sha256"]:
        raise ValueError("Run actor identity differs from the declared checkpoint")
    if mode == "eval":
        restore = report["restore"]
        if (restore["checkpoint_hashes_before"] != hashes or restore["checkpoint_hashes_after"] != hashes
                or report["actor_sha256_before"] != metadata["actor_sha256"]
                or report["actor_sha256_after"] != metadata["actor_sha256"]
                or restore["actor_sha256"] != metadata["actor_sha256"]):
            raise ValueError("Evaluation checkpoint files/actor do not match the declared model")
    return metadata


def check_artifacts(folder, raw):
    manifest = json.loads((folder / "artifacts.json").read_text())
    if manifest.get("complete") is not True:
        raise ValueError(f"Incomplete artifact index: {folder}")
    if _path(manifest["raw_directory"]) != raw.resolve():
        raise ValueError("Artifact index belongs to another raw run")
    archive_file = folder / "trace-archive.json"
    archive = json.loads(archive_file.read_text()) if archive_file.exists() else None
    checked, compressed = 0, 0
    for item in manifest["files"]:
        path = ROOT / item["path"]
        if not path.resolve().is_relative_to(raw.resolve()):
            raise ValueError("Indexed artifact belongs to another raw run")
        if path.exists():
            if path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
                raise ValueError(f"Artifact mismatch: {path}")
        elif archive and path.resolve() == (ROOT / archive["original_path"]).resolve():
            retained = ROOT / archive["archive_path"]
            if (digest(retained) != archive["archive_sha256"] or retained.stat().st_size != archive["archive_bytes"]
                    or item["sha256"] != archive["original_sha256"]
                    or archive["decoded_sha256_verified"] != item["sha256"]):
                raise ValueError(f"Lossless archive identity mismatch: {path}")
            compressed += 1
        else:
            raise FileNotFoundError(path)
        checked += 1
    return {"indexed_files_checked": checked, "lossless_trace_substitutions": compressed,
            "boundary": "Current archive SHA checked; decoded identity was measured by the archiver before original removal, not re-decoded here."}


def check_run(folder, mode, expected_config, training_config, config_path, raw, checkpoint):
    report = json.loads((folder / "summary.json").read_text())
    metadata = check_run_identity(folder, report, mode, expected_config, training_config, config_path, raw, checkpoint)
    expected = expected_config["environment_steps"] if mode == "train" else expected_config["evaluation_episodes"]
    provenance = metadata["training_provenance"]
    if (provenance["map_id"] != training_config["map_id"] or provenance["configuration"] != training_config
            or provenance["configuration_sha256"] != digest(checkpoint.parent / "resolved-config.json")):
        raise ValueError("Checkpoint complete training provenance mismatch")
    manifest = json.loads((ROOT / expected_config["manifest"]).read_text())
    entry = next(row for row in manifest["map_entries"] if row["id"] == expected_config["map_id"])
    training_entry = next(row for row in manifest["map_entries"] if row["id"] == training_config["map_id"])
    if (provenance["source_sha256"] != training_entry["source_sha256"]
            or provenance["map_sha256"] != training_entry["map_sha256"]
            or provenance["spec_sha256"] != training_entry["marl_spec_sha256"]
            or provenance["manifest_sha256"] != digest(ROOT / training_config["manifest"])):
        raise ValueError("Checkpoint training source/map/spec identity mismatch")
    if report["map_sha256"] != entry["map_sha256"] or report["spec_sha256"] != entry["marl_spec_sha256"]:
        raise ValueError("Run map/spec differs from the frozen target map")
    if report["status"] != "completed" or report["exit_code"] != 0 or report["mode"] != mode:
        raise ValueError(f"Run not completed: {folder}")
    if report["engine"] != "sc2" or report["actual_base_build"] != 75689 or report["oracle"] or report["gameover"]:
        raise ValueError(f"Wrong real-engine/control contract: {folder}")
    n = report["environment_steps"]
    if report["illegal_actions"] or report["restart_failures"] or report["reward_component_checks"] != n:
        raise ValueError(f"Invalid transition protocol: {folder}")
    if report["interface_checks"] != n + len(report["episodes"]):
        raise ValueError(f"Input/frame count mismatch: {folder}")
    if any(episode["overlap_with_previous_initial_tags"] for episode in report["episodes"]):
        raise ValueError(f"Reset identity overlap: {folder}")
    if sum(episode["steps"] for episode in report["episodes"]) != n:
        raise ValueError(f"Episode transition sum mismatch: {folder}")
    info = report["env_info"]
    if info["n_agents"] != 6 or info["n_actions"] != 21 or info["state_shape"] != 252:
        raise ValueError(f"Changed common action/state contract: {folder}")
    expected_obs = 162 + (len(info["phases"]) if report["config"]["environment"]["obs_plan_phase"] else 0)
    if info["obs_shape"] != expected_obs or report["config"]["environment"]["state_plan_phase"]:
        raise ValueError(f"Changed phase/state information contract: {folder}")
    if mode == "train":
        if n != expected or not report["optimizer_steps"] or report["actor_sha256_before"] == report["actor_sha256_after"]:
            raise ValueError(f"Missing actual bounded optimization: {folder}")
        updates = []
        with (folder / "learning.jsonl").open() as stream:
            for line in stream:
                row = json.loads(line)
                if row["kind"] == "optimizer":
                    updates.append(row)
        if len(updates) != report["optimizer_steps"] or any(not math.isfinite(v) for row in updates for v in row["metrics"].values()):
            raise ValueError(f"Optimizer/finite-curve proof mismatch: {folder}")
        for name, wanted in metadata["file_sha256"].items():
            if digest(checkpoint / name) != wanted:
                raise ValueError(f"Checkpoint file mismatch: {folder}/{name}")
    else:
        restore = report["restore"]
        if (len(report["episodes"]) != expected or report["optimizer_steps"] or report["config"]["learner"]["test_noise"] != 0
                or not restore["files_unchanged"] or not restore["actor_unchanged"] or not restore["model_eval_at_end"]
                or restore["training_pid"] == restore["evaluation_pid"]):
            raise ValueError(f"Independent greedy evaluation contract failed: {folder}")
    analysis = json.loads((folder / "analysis.json").read_text())
    if len(analysis["episodes"]) != len(report["episodes"]) or sum(e["sampled_steps"] for e in analysis["episodes"]) != n:
        raise ValueError(f"Physical metric denominator mismatch: {folder}")
    for physical, episode in zip(analysis["episodes"], report["episodes"]):
        if physical["episode"] != episode["episode"] or not math.isclose(physical["observed_return"], episode["reward"], abs_tol=1e-7, rel_tol=1e-9):
            raise ValueError(f"Raw return/episode mismatch: {folder}")
    return {"directory": str(folder.resolve().relative_to(ROOT)), "mode": mode, "map_id": report["map_id"],
            "environment_steps": n, "optimizer_steps": report["optimizer_steps"], "episodes": len(report["episodes"]),
            "outcomes": report["outcomes"], **check_artifacts(folder, raw)}


def check_control_files(items, raw):
    for path, item in items:
        path = _path(path)
        if not path.is_relative_to(raw.resolve()) or path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
            raise ValueError("Control artifact identity/raw-directory mismatch")


def check_script_control(folder, raw, protocol):
    cfg = json.loads((ROOT / protocol["scene_configuration"]).read_text())
    execution = json.loads((folder / "execution.json").read_text())
    policies = {**cfg["policies"], **cfg["map_policies"].get("M05", {})}
    streams = {f"M05-{policy}-{seed}": (policy, seed, count, order)
               for order, (policy, count) in enumerate(policies.items()) for seed in cfg["engine_seeds"]}
    total = sum(row[2] for row in streams.values())
    if (execution["status"] != "completed" or execution["planned_episodes"] != total
            or execution["completed_episodes"] != total or total != protocol["held_out"]["scripts"]["total_episodes"]
            or len(execution["streams"]) != len(streams) or {row["id"] for row in execution["streams"]} != set(streams)):
        raise ValueError("Scripted control matrix differs from the complete frozen schedule")
    manifest = json.loads((ROOT / "maps/manifest.json").read_text())
    entry = next(row for row in manifest["map_entries"] if row["id"] == "M05")
    for ident, (policy, seed, count, order) in streams.items():
        report_path = folder / ident / "summary.json"
        report = json.loads(report_path.read_text())
        if digest(report_path) != digest(raw / ident / "summary.json"):
            raise ValueError("Scripted raw/curated summary mismatch")
        if (report["status"] != "completed" or report["map_id"] != "M05" or report["policy"] != policy
                or report["seed"] != seed or report["requested_episodes"] != count or len(report["episodes"]) != count
                or report["actual_base_build"] != 75689 or report["oracle"] or report["formal_rl_training"]
                or report["env_flags"] != cfg["env"] or report["map_sha256"] != entry["map_sha256"]
                or report["spec_sha256"] != entry["marl_spec_sha256"] or report["failures"] or report["env_stats"]["restarts"]):
            raise ValueError("Scripted control identity/outcome contract mismatch")
        for episode in report["episodes"]:
            if (episode["policy_rng_seed"] != seed * 100000 + 5000 + order * 100 + episode["episode"]
                    or episode["overlap_with_previous_initial_tags"]):
                raise ValueError("Scripted policy seed/reset mismatch")
        if report["reward_recombination_checks"] != sum(e["steps"] for e in report["episodes"]):
            raise ValueError("Scripted transition count mismatch")
    files = json.loads((folder / "raw-hashes.json").read_text())
    check_control_files(files.items(), raw)
    return {"kind": "scripts", "episodes": total, "streams": len(streams), "checked_files": len(files)}


def check_oracle_control(folder, raw, expected, oracle_build):
    report = json.loads((folder / "summary.json").read_text())
    if digest(folder / "summary.json") != digest(raw / "summary.json"):
        raise ValueError("Oracle raw/curated summary mismatch")
    if (report["status"] != "completed" or report["map_id"] != expected["map_id"]
            or report["seed"] != expected["evaluation_seed"] or len(report["episodes"]) != expected["episodes"]
            or not report["oracle"] or report["formal_rl_training"] or report["actual_base_build"] != 75689
            or report["map_sha256"] != oracle_build["map_sha256"] or report["spec_sha256"] != oracle_build["spec_sha256"]):
        raise ValueError("Oracle identity/episode contract mismatch")
    n = sum(episode["steps"] for episode in report["episodes"])
    calls = report["controller_calls"]
    if calls.get("step", 0) < n or calls.get("observe", 0) < n + 1 or any(calls.get(name, 0) for name in ("actions", "act", "debug")):
        raise ValueError("Oracle control separation not demonstrated")
    files = json.loads((folder / "artifacts.json").read_text())["files"]
    check_control_files(((item["path"], item) for item in files), raw)
    return {"kind": "oracle", "episodes": expected["episodes"], "seed": expected["evaluation_seed"], "checked_files": len(files)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    matrix_path = args.matrix / "summary.json"
    matrix = json.loads(matrix_path.read_text())
    secondary = json.loads((args.evaluation / "summary.json").read_text())
    registered_path = args.evaluation / "protocol.json"
    registered = json.loads(registered_path.read_text())
    protocol_sha = digest(args.protocol)
    if matrix["status"] != "completed" or secondary["status"] != "completed":
        raise ValueError("The requested experiment matrices are not complete")
    expected = {row["id"]: row for row in protocol["jobs"]}
    if len(matrix["jobs"]) != len(expected) or {row["id"] for row in matrix["jobs"]} != set(expected):
        raise ValueError("Main matrix differs from full frozen job set")
    if matrix["protocol_sha256"] != protocol_sha or registered["main_protocol_sha256"] != protocol_sha:
        raise ValueError("Supplied matrices are not bound to the supplied frozen protocol")
    release = authorize_held_out(ROOT / secondary["release"])
    if (release["frozen_configuration_sha256"] != protocol_sha
            or _path(release["matrix_summary"]) != matrix_path.resolve()
            or release["matrix_summary_sha256"] != digest(matrix_path)
            or registered["matrix_summary_sha256"] != digest(matrix_path)
            or _path(registered["release"]) != _path(secondary["release"])
            or registered["release_sha256"] != digest(_path(secondary["release"]))
            or _path(secondary["protocol"]) != registered_path.resolve()):
        raise ValueError("Release/matrix/secondary evidence identity mismatch")
    planned_secondary = check_secondary_schedule(protocol, secondary, registered)
    main_raw = _path(_argument(matrix["command"], "--runs"))
    secondary_raw = _path(_argument(registered["command"], "--runs"))
    if (_path(_argument(matrix["command"], "--output")) != args.matrix.resolve()
            or _path(_argument(registered["command"], "--output")) != args.evaluation.resolve()):
        raise ValueError("Recorded matrix output locations differ from supplied evidence")
    controls = []
    oracle_build = json.loads((args.evaluation / "M05-oracle-build/build.json").read_text())
    if oracle_build["status"] != "completed" or oracle_build["map_id"] != "M05" or not oracle_build["oracle"]:
        raise ValueError("Held-out oracle build is incomplete")
    rows = []
    for job in matrix["jobs"]:
        if job["status"] != "completed":
            raise ValueError("A main job failed")
        folder = args.matrix / job["id"]
        config = resolve_job_configuration(protocol, expected[job["id"]], args.protocol)
        config_path = folder / "config.json"
        checkpoint = main_raw / job["id"] / "train/checkpoint"
        if (_path(job["config"]) != config_path.resolve() or job["config_sha256"] != digest(config_path)
                or _path(job["checkpoint"]) != checkpoint.resolve()):
            raise ValueError("Main job config/checkpoint paths are misassigned")
        rows.append(check_run(folder / "train", "train", config, config, config_path, main_raw / job["id"] / "train", checkpoint))
        rows.append(check_run(folder / "evaluation", "eval", config, config, config_path, main_raw / job["id"] / "evaluation", checkpoint))
    for case in secondary["jobs"]:
        if case["status"] != "completed":
            raise ValueError("A secondary case failed")
        declared = planned_secondary[case["id"]]
        raw, folder = secondary_raw / case["id"], args.evaluation / case["id"]
        if _path(case["raw_directory"]) != raw.resolve() or _path(case["result_directory"]) != folder.resolve():
            raise ValueError("Secondary case raw/curated paths are misassigned")
        if declared["kind"] in ("held_out", "timing", "reproduction"):
            training = resolve_job_configuration(protocol, expected[declared["model_id"]], args.protocol)
            config = deepcopy(training)
            config.update(map_id=declared["map_id"], evaluation_seed=declared["evaluation_seed"], evaluation_episodes=declared["episodes"])
            if declared["kind"] == "timing":
                config["environment"].update(protocol["evaluation_perturbation"]["environment_overrides"])
            config_path = args.evaluation / "configs" / f"{case['id']}.json"
            checkpoint = main_raw / declared["model_id"] / "train/checkpoint"
            if _path(case["config"]) != config_path.resolve() or _path(case["checkpoint"]) != checkpoint.resolve():
                raise ValueError("Secondary case model/config paths are misassigned")
            rows.append(check_run(folder, "eval", config, training, config_path, raw, checkpoint))
        elif declared["kind"] == "scripts":
            controls.append(check_script_control(folder, raw, protocol))
        else:
            controls.append(check_oracle_control(folder, raw, declared, oracle_build))
    result = {"status": "passed_run_contracts", "scope": "No stage-wide scientific approval; independent review and final research gate remain separate",
              "protocol_sha256": digest(args.protocol), "real_training_steps": sum(row["environment_steps"] for row in rows if row["mode"] == "train"),
              "main_training_runs": len(matrix["jobs"]), "frozen_M01_models": len(release["checkpoints"]), "runs": rows,
              "owned_scripts_and_oracles": controls}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "checked_learning_runs": len(rows), "real_training_steps": result["real_training_steps"]}))


if __name__ == "__main__":
    main()
