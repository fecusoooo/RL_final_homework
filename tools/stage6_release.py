"""Verify an actually frozen model set before any new M05 observation."""
from __future__ import annotations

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
