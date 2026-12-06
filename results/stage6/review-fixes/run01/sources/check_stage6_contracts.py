#!/usr/bin/env python3
"""Narrow RUN-OFFLINE regressions for G6 replay, process and release contracts.

No SC2 environment is constructed. Temporary release metadata is a test fixture,
not an issued experiment release. Real retained pilot weight bytes remain intact.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "work/repos/pymarl2/src"))

from run_rl import _training_sample
from run_stage6_matrix import execute, _owned_group_members
from stage6_release import authorize_held_out, authorize_evaluation, digest, resolve_job_configuration


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def replay_checks():
    import torch
    from components.episode_buffer import EpisodeBatch, ReplayBuffer
    from utils.rl_utils import build_td_lambda_targets

    torch.set_num_threads(1)
    scheme = {"state": {"vshape": (1,)}, "reward": {"vshape": (1,)},
              "terminated": {"vshape": (1,), "dtype": torch.uint8}}

    def episode(identity, transitions, terminal):
        batch = EpisodeBatch(scheme, {}, 1, 6, device="cpu")
        for t in range(transitions + 1):
            batch.update({"state": [[identity * 10 + t]]}, ts=t)
            if t < transitions:
                batch.update({"reward": [[1.0]], "terminated": [[terminal and t == transitions - 1]]}, ts=t)
        return batch

    buffer = ReplayBuffer(scheme, {}, 32, 6, device="cpu")
    boundaries = {31, 32, 33, 34, 35, 63, 64, 65, 66, 67}
    records = []
    for insertion in range(1, 68):
        partial = insertion in boundaries
        buffer.insert_episode_batch(episode(insertion, 2 if partial else 4, not partial))
        if partial:
            sample, lengths, horizon = _training_sample(buffer, 4, True)
            identities = [round(value / 10) for value in sample["state"][:, 0, 0].tolist()]
            assert identities == list(range(insertion - 3, insertion + 1)), (insertion, identities)
            assert horizon == 3 and sample["terminated"][-1].sum().item() == 0
            records.append({"insertion": insertion, "next_buffer_index": buffer.buffer_index,
                            "selected_episode_ids": identities, "original_filled_lengths": lengths.tolist(),
                            "horizon": horizon})
    mixed = ReplayBuffer(scheme, {}, 4, 6, device="cpu")
    for identity, transitions, terminal in ((1, 5, True), (2, 1, True), (3, 2, True), (4, 3, False)):
        mixed.insert_episode_batch(episode(identity, transitions, terminal))
    sample, lengths, horizon = _training_sample(mixed, 4, True)
    assert lengths.tolist() == [6, 2, 3, 4] and horizon == 4
    terminated = sample["terminated"][:, :-1].float()
    mask = sample["filled"][:, :-1].float()
    mask[:, 1:] *= 1 - terminated[:, :-1]
    q = torch.full((4, horizon, 1), 5.0)
    targets = build_td_lambda_targets(sample["reward"][:, :-1], terminated, mask, q, 1, 0.9, 0.6)
    # Cropped long and genuinely nonterminal trajectories retain r + gamma*Q.
    assert targets[0, -1, 0].item() == 5.5 and targets[3, -1, 0].item() == 5.5
    # True terminal endpoints use their reward, not the value of a padded state.
    assert targets[1, 0, 0].item() == 1.0 and targets[2, 1, 0].item() == 1.0
    assert mask[1, 1:, 0].sum().item() == 0
    return {"wraparound": records, "mixed_lengths": lengths.tolist(), "mixed_horizon": horizon,
            "actual_td_lambda_targets": targets.tolist(), "transition_mask": mask.tolist()}


def process_check(out):
    pid_file = out / "owned-descendant.pid"
    descendant = ("import os,signal,time; from pathlib import Path; "
                  "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                  f"Path({str(pid_file)!r}).write_text(str(os.getpid())); time.sleep(30)")
    leader = ("import os,subprocess,sys,time; from pathlib import Path\n"
              f"subprocess.Popen([sys.executable,'-c',{descendant!r}])\n"
              f"p=Path({str(pid_file)!r})\n"
              "while not p.exists(): time.sleep(.01)\n"
              "os._exit(7)\n")
    stop = threading.Event()
    result = execute([sys.executable, "-c", leader], out / "process-command", 10, stop)
    descendant_pid = int(pid_file.read_text())
    assert result["exit_code"] == 7 and not result["success"]
    assert descendant_pid in result["owned_group_cleanup"]["initial_live_members"]
    assert result["owned_group_cleanup"]["signals"] == ["SIGTERM", "SIGKILL"]
    assert not result["owned_group_cleanup"]["remaining_live_members"]
    assert not _owned_group_members(result["pid"]) and not stop.is_set()
    return result


def release_checks(out):
    original = ROOT / "runs/stage6/pilot/train-attempt01/checkpoint"
    original_hashes = {p.name: digest(p) for p in original.iterdir() if p.is_file()}
    records = []
    with tempfile.TemporaryDirectory(prefix="contract-fixture-", dir=ROOT / "runs/stage6") as directory:
        temp = Path(directory)
        checkpoint = temp / "checkpoint"
        shutil.copytree(original, checkpoint)
        relative = lambda p: str(p.relative_to(ROOT))
        job = {"id": "M01-contract-fixture-s11", "map_id": "M01", "variant": "qmix_o0_r0",
               "mixer": "qmix", "obs_plan_phase": False, "reward_phase": 0,
               "seed": 11, "evaluation_seed": 11101}
        protocol = {"fixture_only": True, "status": "frozen", "template": "configs/stage6/pilot.json",
                    "jobs": [job], "environment_steps_per_run": 6000, "evaluation_episodes": 4,
                    "training_wall_seconds_max": 900, "epsilon_anneal_steps": 4800,
                    "source_sha256": {"tools/stage6_release.py": digest(ROOT / "tools/stage6_release.py")},
                    "held_out": {"map_id": "M05", "episodes_per_model": 32, "evaluation_seed_offset": 20500},
                    "evaluation_perturbation": {"map_id": "M01", "episodes": 16, "evaluation_seed_offset": 30100,
                                                "environment_overrides": {"step_mul": 12, "episode_limit": 400}}}
        protocol_path = temp / "TEST-ONLY-protocol.json"
        save(protocol_path, protocol)
        config = resolve_job_configuration(protocol, job, protocol_path)
        config_path = temp / "config.json"
        save(config_path, config)
        metadata = json.loads((original / "metadata.json").read_text())
        manifest = json.loads((ROOT / "maps/manifest.json").read_text())
        entry = next(row for row in manifest["map_entries"] if row["id"] == "M01")
        metadata["training_provenance"] = {
            "map_id": "M01", "source_sha256": entry["source_sha256"], "map_sha256": entry["map_sha256"],
            "spec_sha256": entry["marl_spec_sha256"], "manifest_sha256": digest(ROOT / "maps/manifest.json"),
            "configuration": config, "configuration_sha256": digest(config_path)}
        matrix = {"fixture_only": True, "status": "completed", "protocol_sha256": digest(protocol_path),
                  "jobs": [{"id": job["id"], "status": "completed", "checkpoint": relative(checkpoint),
                            "config": relative(config_path), "config_sha256": digest(config_path)}]}
        matrix_path = temp / "TEST-ONLY-matrix.json"
        save(matrix_path, matrix)
        release = {"fixture_only": True, "status": "released", "map": "M05",
                   "frozen_configuration": relative(protocol_path), "frozen_configuration_sha256": digest(protocol_path),
                   "matrix_summary": relative(matrix_path), "matrix_summary_sha256": digest(matrix_path),
                   "checkpoints": [{"id": job["id"], "map_id": "M01", "path": relative(checkpoint), "files": {}}]}
        release_path = temp / "TEST-ONLY-release.json"

        def put_metadata(value):
            save(checkpoint / "metadata.json", value)
            release["checkpoints"][0]["files"] = {p.name: digest(p) for p in checkpoint.iterdir() if p.is_file()}
            save(release_path, release)

        def rejects(label, operation, needle):
            try:
                operation()
            except ValueError as exc:
                assert needle in str(exc), (label, str(exc))
                records.append({"case": label, "rejected": str(exc)})
            else:
                raise AssertionError(f"Unsafe contract accepted: {label}")

        put_metadata(metadata)
        save(out / "temporary-fixture-inputs.json", {"boundary": "Synthetic metadata contract fixture, NOT an experiment release or new training; temp paths are deleted",
                                                   "real_model_source": str(original.relative_to(ROOT)), "original_hashes": original_hashes,
                                                   "protocol": protocol, "matrix": matrix, "metadata": metadata, "release": release})
        assert authorize_held_out(release_path)["checkpoints"][0]["id"] == job["id"]
        wrong = deepcopy(metadata)
        wrong["training_provenance"]["map_id"] = "M02"
        put_metadata(wrong)
        rejects("wrong_actual_training_map", lambda: authorize_held_out(release_path), "training-map provenance")
        wrong = deepcopy(metadata)
        wrong["training_provenance"]["spec_sha256"] = "0" * 64
        put_metadata(wrong)
        rejects("wrong_training_spec", lambda: authorize_held_out(release_path), "source/spec identity")
        wrong = deepcopy(metadata)
        wrong["training_provenance"]["configuration"]["learner"]["lr"] = .004
        put_metadata(wrong)
        rejects("altered_complete_configuration", lambda: authorize_held_out(release_path), "complete training provenance")
        put_metadata(metadata)
        other = temp / "other-checkpoint"
        shutil.copytree(checkpoint, other)
        release["checkpoints"][0]["path"] = relative(other)
        save(release_path, release)
        rejects("wrong_completed_job_checkpoint", lambda: authorize_held_out(release_path), "actual completed matrix job")
        release["checkpoints"][0]["path"] = relative(checkpoint)
        save(release_path, release)
        holdout = deepcopy(config)
        holdout.update(map_id="M05", evaluation_seed=20511, evaluation_episodes=32)
        assert authorize_evaluation(release_path, checkpoint, holdout, {})["map"] == "M05"
        for field, value in (("evaluation_seed", 11101), ("evaluation_episodes", 1)):
            bad = deepcopy(holdout); bad[field] = value
            rejects(f"heldout_wrong_{field}", lambda bad=bad: authorize_evaluation(release_path, checkpoint, bad, {}), "frozen schedule")
        timing = deepcopy(config)
        timing.update(evaluation_seed=30111, evaluation_episodes=16)
        changes = {"step_mul": 12, "episode_limit": 400}
        timing["environment"].update(changes)
        assert authorize_evaluation(release_path, checkpoint, timing, changes)["map"] == "M05"
        for field, value in (("evaluation_seed", 11101), ("evaluation_episodes", 1)):
            bad = deepcopy(timing); bad[field] = value
            rejects(f"timing_wrong_{field}", lambda bad=bad: authorize_evaluation(release_path, checkpoint, bad, changes), "frozen schedule")
        release["checkpoints"] = []
        save(release_path, release)
        rejects("incomplete_model_set", lambda: authorize_held_out(release_path), "every predeclared M01 model")
        retained_temp = str(temp)
    assert not Path(retained_temp).exists()
    assert original_hashes == {p.name: digest(p) for p in original.iterdir() if p.is_file()}
    return {"negative_cases": records, "positive_contract_fixtures": 3, "fixture_removed": True,
            "original_checkpoint_unchanged": True, "new_games": 0, "new_M05_observations": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    own_sources = [Path(__file__).resolve(), ROOT / "tools/run_rl.py", ROOT / "tools/stage6_release.py",
                   ROOT / "tools/run_stage6_matrix.py"]
    (out / "sources").mkdir()
    for source in own_sources:
        shutil.copyfile(source, out / "sources" / source.name)
    attempt = {"label": "RUN-OFFLINE", "command": [sys.executable, *sys.argv], "cwd": str(ROOT),
               "source_sha256": {str(source.relative_to(ROOT)): digest(source) for source in own_sources},
               "dependency_sha256": {name: digest(ROOT / name) for name in (
                   "work/repos/pymarl2/src/components/episode_buffer.py", "work/repos/pymarl2/src/utils/rl_utils.py")}}
    save(out / "attempt.json", attempt)
    report = {**attempt, "replay": replay_checks(), "process": process_check(out), "release": release_checks(out),
              "status": "passed", "wall_seconds": time.perf_counter() - started}
    save(out / "summary.json", report)
    print(json.dumps({"status": report["status"], "wrap_cases": len(report["replay"]["wraparound"]),
                      "release_negative_cases": len(report["release"]["negative_cases"]),
                      "new_games": 0, "wall_seconds": report["wall_seconds"]}))


if __name__ == "__main__":
    main()
