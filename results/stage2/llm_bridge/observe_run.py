"""Run the unmodified stratagem CLI while recording protocol evidence only.

No actions, observations, player results, map bytes, or termination behavior are
changed. The upstream runner owns SC2Env.close() in its finally block.
"""
import json
import os
from pathlib import Path
import runpy
import sys

from google.protobuf.json_format import MessageToDict
from pysc2.env import sc2_env

out = Path(os.environ["BRIDGE_EVIDENCE_DIR"])
out.mkdir(parents=True, exist_ok=True)
trace = (out / "steps.jsonl").open("w", encoding="utf-8")
original_observe = sc2_env.SC2Env._observe
original_step = sc2_env.SC2Env.step
original_close = sc2_env.SC2Env.close
pending_actions = None


def observed_step(self, actions, step_mul=None):
    global pending_actions
    pending_actions = {"function_calls": [str(a) for a in actions], "requested_step_mul": step_mul}
    return original_step(self, actions, step_mul=step_mul)


def observed_observe(self, target_game_loop):
    timesteps = original_observe(self, target_game_loop)
    for index, (response, timestep) in enumerate(zip(self._obs, timesteps)):
        observation = response.observation
        record = {
            "player_index": index,
            "game_loop": observation.game_loop,
            "step_type": timestep.step_type.name,
            "reward": float(timestep.reward),
            "action": pending_actions,
            "player_result": [MessageToDict(r, preserving_proto_field_name=True) for r in response.player_result],
            "action_errors": [MessageToDict(r, preserving_proto_field_name=True) for r in response.action_errors],
            "units": [MessageToDict(u, preserving_proto_field_name=True) for u in observation.raw_data.units],
        }
        trace.write(json.dumps(record) + "\n")
        trace.flush()
        if timestep.last():
            (out / "terminal-response.json").write_text(
                json.dumps(MessageToDict(response, preserving_proto_field_name=True), indent=2), encoding="utf-8"
            )
    return timesteps


def observed_close(self):
    try:
        return original_close(self)
    finally:
        (out / "environment-closed.json").write_text(json.dumps({"close_called": True}), encoding="utf-8")


sc2_env.SC2Env.step = observed_step
sc2_env.SC2Env._observe = observed_observe
sc2_env.SC2Env.close = observed_close
try:
    sys.argv[0] = "llm_pysc2.bin.stratagem_run"
    runpy.run_module("llm_pysc2.bin.stratagem_run", run_name="__main__")
finally:
    trace.close()
