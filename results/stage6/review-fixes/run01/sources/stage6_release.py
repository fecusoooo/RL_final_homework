"""Verify an actually frozen model set before any new M05 observation."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def resolve_job_configuration(protocol: dict, job: dict, protocol_path: Path) -> dict:
    config = json.loads((ROOT / protocol["template"]).read_text())
    config.update(map_id=job["map_id"], seed=job["seed"], evaluation_seed=job["evaluation_seed"],
                  environment_steps=protocol["environment_steps_per_run"],
                  evaluation_episodes=protocol["evaluation_episodes"],
                  wall_seconds_max=protocol["training_wall_seconds_max"])
    config["environment"].update(obs_plan_phase=job["obs_plan_phase"], reward_phase=job["reward_phase"])
    config["learner"].update(mixer=job["mixer"], t_max=protocol["environment_steps_per_run"],
                            epsilon_anneal_time=protocol["epsilon_anneal_steps"])
    config["experiment"] = {"protocol": str(protocol_path.resolve().relative_to(ROOT)),
                            "protocol_sha256": digest(protocol_path), "job_id": job["id"]}
    return config


def authorize_held_out(release_path: Path | None, checkpoint: Path | None = None) -> dict:
    if release_path is None:
        raise ValueError("M05 is sealed until an explicit frozen-model-set release")
    release = json.loads(release_path.read_text())
    if release.get("status") != "released" or release.get("map") != "M05":
        raise ValueError("Not an M05 held-out release")
    protocol_path = ROOT / release["frozen_configuration"]
    if digest(protocol_path) != release["frozen_configuration_sha256"]:
        raise ValueError("Frozen experiment protocol changed after release")
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("Experiment protocol is not frozen")
    for filename, wanted in protocol["source_sha256"].items():
        if digest(ROOT / filename) != wanted:
            raise ValueError(f"Frozen runtime/configuration changed before held-out evaluation: {filename}")
    matrix_path = ROOT / release["matrix_summary"]
    if digest(matrix_path) != release["matrix_summary_sha256"]:
        raise ValueError("Completed matrix record changed after release")
    matrix = json.loads(matrix_path.read_text())
    if matrix["status"] != "completed" or matrix["protocol_sha256"] != release["frozen_configuration_sha256"]:
        raise ValueError("Release is not bound to the completed frozen experiment")
    jobs = {row["id"]: row for row in matrix["jobs"]}
    if (len(jobs) != len(matrix["jobs"]) or set(jobs) != {job["id"] for job in protocol["jobs"]}
            or any(row["status"] != "completed" for row in jobs.values())):
        raise ValueError("Completed matrix does not contain every frozen job")
    template = json.loads((ROOT / protocol["template"]).read_text())
    manifest_path = ROOT / template["manifest"]
    manifest = {entry["id"]: entry for entry in json.loads(manifest_path.read_text())["map_entries"]}
    expected = {job["id"]: job for job in protocol["jobs"] if job["map_id"] == "M01"}
    models = release["checkpoints"]
    if not expected or len(models) != len(expected) or {model["id"] for model in models} != set(expected):
        raise ValueError("Release must include every predeclared M01 model, not selected winners")
    paths = set()
    for model in models:
        path = (ROOT / model["path"]).resolve()
        if not path.is_relative_to(ROOT / "runs/stage6"):
            raise ValueError("Checkpoint is outside this experiment's archive")
        if model["map_id"] != "M01" or path in paths:
            raise ValueError("Release has an invalid or duplicate checkpoint")
        paths.add(path)
        if set(model["files"]) != {"agent.th", "mixer.th", "opt.th", "metadata.json"}:
            raise ValueError("Release does not identify the full saved checkpoint")
        for name, wanted in model["files"].items():
            if digest(path / name) != wanted:
                raise ValueError(f"Frozen checkpoint changed: {model['id']}/{name}")
        metadata = json.loads((path / "metadata.json").read_text())
        job = expected[model["id"]]
        completed = jobs[model["id"]]
        if (ROOT / completed["checkpoint"]).resolve() != path:
            raise ValueError("Released checkpoint differs from its actual completed matrix job")
        config_path = ROOT / completed["config"]
        if digest(config_path) != completed["config_sha256"]:
            raise ValueError("Completed training configuration changed")
        expected_config = resolve_job_configuration(protocol, job, protocol_path)
        if json.loads(config_path.read_text()) != expected_config:
            raise ValueError("Completed training configuration differs from its full frozen job")
        provenance = metadata.get("training_provenance")
        if not isinstance(provenance, dict) or provenance.get("map_id") != job["map_id"]:
            raise ValueError("Checkpoint actual training-map provenance mismatch")
        entry = manifest[job["map_id"]]
        for key, field in (("source_sha256", "source_sha256"), ("map_sha256", "map_sha256"),
                           ("spec_sha256", "marl_spec_sha256")):
            if provenance[key] != entry[field]:
                raise ValueError("Checkpoint training-map/source/spec identity mismatch")
        if (provenance["manifest_sha256"] != digest(manifest_path)
                or provenance["configuration"] != expected_config
                or provenance["configuration_sha256"] != completed["config_sha256"]
                or metadata["learner_config"] != expected_config["learner"]
                or metadata["environment_config"] != expected_config["environment"]):
            raise ValueError("Checkpoint complete training provenance differs from the frozen job")
        if metadata["seed"] != job["seed"] or metadata["environment_steps"] != protocol["environment_steps_per_run"]:
            raise ValueError("Checkpoint seed/budget differs from the predeclared model set")
        if metadata["learner_config"]["mixer"] != job["mixer"]:
            raise ValueError("Checkpoint algorithm differs from its declared cell")
        for key in ("obs_plan_phase", "reward_phase"):
            if metadata["environment_config"][key] != job[key]:
                raise ValueError("Checkpoint information/reward factor differs from its declared cell")
    if checkpoint is not None and checkpoint.resolve() not in paths:
        raise ValueError("Evaluation checkpoint is not a member of the complete frozen set")
    return release


def authorize_evaluation(release_path: Path | None, checkpoint: Path, config: dict, changes: dict) -> dict:
    release = authorize_held_out(release_path, checkpoint)
    protocol = json.loads((ROOT / release["frozen_configuration"]).read_text())
    metadata = json.loads((checkpoint / "metadata.json").read_text())
    expected = deepcopy(metadata["training_provenance"]["configuration"])
    if config["map_id"] == "M05" and not changes:
        schedule = protocol["held_out"]
        expected["map_id"] = schedule["map_id"]
        expected["evaluation_episodes"] = schedule["episodes_per_model"]
    elif config["map_id"] == "M01" and changes:
        schedule = protocol["evaluation_perturbation"]
        if schedule["map_id"] != "M01" or changes != schedule["environment_overrides"]:
            raise ValueError("Evaluation perturbation differs from the frozen schedule")
        expected["environment"].update(changes)
        expected["evaluation_episodes"] = schedule["episodes"]
    else:
        raise ValueError("No frozen held-out schedule for this evaluation branch")
    expected["evaluation_seed"] = schedule["evaluation_seed_offset"] + metadata["seed"]
    if config != expected:
        raise ValueError("Evaluation seed/count/configuration differs from the complete frozen schedule")
    return release
