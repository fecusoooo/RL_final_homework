"""RUN-OFFLINE: deterministic protobuf providers, real bridge and plan consumers."""
import json
from pathlib import Path

import pytest
from absl import flags
from pysc2.env import environment
from pysc2.lib import features, point, units
from s2clientprotocol import common_pb2 as common, raw_pb2 as raw, sc2api_pb2 as sc

from stratagemdsl import paths
from stratagemdsl.frontend import parse_file
from stratagemdsl.packaging.terrain import load_profile
from stratagemdsl.play.llm_pysc2 import build_bundle
from stratagemdsl.play.plansim import PlanSim
from llm_pysc2.stratagem.agent import StratagemMainAgent
from llm_pysc2.stratagem.bundle import TaskBundle
from llm_pysc2.stratagem.fake_sc2.engine import FakeController
from llm_pysc2.stratagem.runner import run_episode
from llm_pysc2.stratagem.runtime import StratagemRuntime

flags.FLAGS(["pytest"], known_only=True)

SOURCE = '''strategy BridgeDeaths {
 world { force main { side = ally; } force target { side = enemy; }
         region zone { role = "objective"; } }
 intent { primary defeated(target); success defeated(target); failure not alive(main); }
 plan {
  start [watch];
  phase watch { purpose "Observe first death"; actors [main]; }
  phase one { purpose "Observe distinct second death"; }
  phase both { purpose "Require closed roster destruction"; }
  phase win { purpose "Both observed deaths confirmed"; terminal success; }
  transition first: watch -> one { on unit_died(target); when alive(main); priority 10; }
  transition second: one -> both { on unit_died(target); when alive(main); priority 10; }
  transition finish: both -> win { when defeated(target); priority 10; }
 }
 binding sc2 {
  main = unit_group(owner=1, unit_type="Marine", count=1, spawn=point_xy(25.96, 38.5798));
  target = unit_group(owner=2, unit_type="Marine", count=2, spawn=point_xy(28, 39));
  zone = circle(center=point_xy(28, 39), radius=8);
  __setup__ = setup(terminal_policy="first_wins");
 }
}'''


@pytest.fixture
def bundle(tmp_path):
  source = tmp_path / "bridge_deaths.strat"
  source.write_text(SOURCE)
  profile = load_profile(paths.base_maps_dir() / "sdjx_te.SC2Map")
  data = build_bundle(parse_file(source), profile, profile.path, source=source, screen=32, minimap=32)
  return TaskBundle(data)


def controller_for(bundle):
  def factory():
    return PlanSim(parse_file(bundle.source_path), load_profile(bundle.map_path),
                   fog=False, max_loops=1000, seed=1), bundle
  controller = FakeController(factory)
  options = sc.InterfaceOptions(raw=True, score=True)
  options.feature_layer.width = bundle.camera_width
  options.feature_layer.resolution.x = options.feature_layer.resolution.y = bundle.screen
  options.feature_layer.minimap_resolution.x = options.feature_layer.minimap_resolution.y = bundle.minimap
  controller.join_game(sc.RequestJoinGame(race=common.Terran, options=options))
  return controller


def transformer(bundle):
  aif = features.AgentInterfaceFormat(
      feature_dimensions=features.Dimensions(bundle.screen, bundle.minimap),
      use_feature_units=True, use_raw_units=True, raw_resolution=bundle.raw_resolution,
      camera_width_world_units=bundle.camera_width)
  return features.Features(agent_interface_format=aif, map_size=point.Point(bundle.width, bundle.height))


def response(base, loop, tags=(), deaths=(), display=raw.Visible, hallucination=False):
  result = sc.ResponseObservation()
  result.CopyFrom(base)
  result.observation.game_loop = loop
  data = result.observation.raw_data
  del data.units[:]
  del data.event.dead_units[:]
  own = data.units.add(tag=1, owner=1, alliance=raw.Self, unit_type=int(units.Terran.Marine),
                       display_type=raw.Visible, health=45, health_max=45, build_progress=1)
  own.pos.x, own.pos.y = 25.96, 38.5798
  for i, tag in enumerate(tags):
    enemy = data.units.add(tag=tag, owner=2, alliance=raw.Enemy, unit_type=int(units.Terran.Marine),
                          display_type=display, health=45, health_max=45, build_progress=1,
                          is_hallucination=hallucination)
    enemy.pos.x, enemy.pos.y = 28 + i, 39
  data.event.dead_units.extend(deaths)
  return result


class ResponseReplay:
  """Finite deterministic provider; same _obs/transform pair as SC2Env, no game process."""
  def __init__(self, bundle, responses, runtime):
    self.transform = transformer(bundle)
    self.responses = responses
    self.runtime = runtime
    self._episode_length = 1000
    self.step_muls = []
    self.rows = []
    self.observations = 0

  def observation_spec(self):
    return [self.transform.observation_spec()]

  def action_spec(self):
    return [self.transform.action_spec()]

  def _publish(self):
    self._obs = [self.responses[self.index]]
    self.observations += 1
    kind = (environment.StepType.LAST if self.index == len(self.responses) - 1 else
            environment.StepType.FIRST if self.index == 0 else environment.StepType.MID)
    return [environment.TimeStep(kind, 0, 1, self.transform.transform_obs(self._obs[0]))]

  def reset(self):
    self.index = 0
    self.step_muls.clear()
    self.rows.clear()
    self.observations = 0
    return self._publish()

  def capture(self):
    self.rows.append({"loop": self.runtime.game_loop, "active": self.runtime.plan.active_phases(),
                      "outcome": self.runtime.plan.state.outcome,
                      "events": list(self.runtime.tracker.events),
                      "known": sorted(self.runtime.tracker.states["target"].known_tags)})

  def step(self, actions, step_mul=None):
    self.capture()
    self.step_muls.append(step_mul)
    self.index += 1
    return self._publish()


def save_trace(directory, responses, replay):
  directory.mkdir()
  for i, item in enumerate(responses):
    (directory / f"input-{i:02d}.pb").write_bytes(item.SerializeToString())
  (directory / "trace.json").write_text(json.dumps({"label": "RUN-OFFLINE", "rows": replay.rows,
      "step_muls": replay.step_muls, "observations": replay.observations}, indent=2))


@pytest.mark.parametrize("fast_setup", [False, True])
def test_standard_runner_deaths_reach_real_plan(bundle, tmp_path, monkeypatch, fast_setup):
  monkeypatch.chdir(tmp_path)  # keep the actual MainAgent logs in the evidence directory
  base = controller_for(bundle).observe()
  responses = [response(base, 0, [10, 11]), response(base, 1, [11]),
               response(base, 2, [10, 11], display=raw.Snapshot),
               response(base, 3, [10, 11], hallucination=True),
               response(base, 4), response(base, 5, deaths=[10]),
               response(base, 6, deaths=[10]), response(base, 7, deaths=[11])]
  agent = StratagemMainAgent(bundle, model_name="offline")
  replay = ResponseReplay(bundle, responses, agent.runtime)
  run_episode(replay, agent, fast_setup=fast_setup)
  replay.capture()
  save_trace(tmp_path / "first", responses, replay)
  assert replay.observations == len(responses)  # exactly one publication per reset/step
  assert replay.step_muls[0] == (1 if fast_setup else None)
  assert [r["active"] for r in replay.rows[:5]] == [["watch"]] * 5
  assert replay.rows[5]["active"] == replay.rows[6]["active"] == ["one"]
  assert replay.rows[-1]["active"] == ["win"]
  assert replay.rows[-1]["outcome"] == 1
  assert sum(e["event"] == "unit_died" for e in agent.runtime.tracker.events) == 2
  assert agent.runtime.tracker.confirmed_destroyed("target")

  # Same agent/Runtime, new episode: late old evidence cannot identify new units.
  replay.responses = [response(base, 0, deaths=[10, 11]), response(base, 1, [20, 21]),
                      response(base, 2, deaths=[10, 11]), response(base, 3, deaths=[20]),
                      response(base, 4, deaths=[21])]
  run_episode(replay, agent, fast_setup=fast_setup)
  replay.capture()
  save_trace(tmp_path / "reset", replay.responses, replay)
  assert replay.rows[0]["known"] == []
  assert [r["active"] for r in replay.rows[:3]] == [["watch"]] * 3
  assert replay.rows[3]["active"] == ["one"] and replay.rows[4]["active"] == ["win"]
  assert replay.rows[-1]["known"] == [20, 21]


@pytest.mark.parametrize("display,hallucination", [(raw.Snapshot, False), (raw.Visible, True)])
def test_filtered_units_never_establish_roster(bundle, display, hallucination):
  base = controller_for(bundle).observe()
  runtime = StratagemRuntime(bundle)
  transform = transformer(bundle)
  for item in [response(base, 0, [10, 11], display=display, hallucination=hallucination),
               response(base, 8, deaths=[10, 11])]:
    ts = environment.TimeStep(environment.StepType.MID, 0, 1, transform.transform_obs(item))
    runtime.update(ts, dead_tags=tuple(item.observation.raw_data.event.dead_units))
  assert runtime.tracker.states["target"].known_tags == set()
  assert runtime.plan.active_phases() == ["watch"]
  assert not runtime.tracker.confirmed_destroyed("target")


def test_fake_multiple_steps_observes_and_restart(bundle, tmp_path):
  controller = controller_for(bundle)
  runtime = StratagemRuntime(bundle)
  transform = transformer(bundle)
  records = []

  def consume():
    item = controller.observe()
    ts = environment.TimeStep(environment.StepType.MID, 0, 1, transform.transform_obs(item))
    runtime.update(ts, dead_tags=tuple(item.observation.raw_data.event.dead_units))
    records.append({"loop": runtime.game_loop, "deaths": list(item.observation.raw_data.event.dead_units),
                    "active": runtime.plan.active_phases(), "outcome": runtime.plan.state.outcome})
    (tmp_path / f"fake-input-{len(records):02d}.pb").write_bytes(item.SerializeToString())
    return records[-1]["deaths"]

  assert consume() == []
  enemies = [u for u in controller.sim.units if u.owner == 2]
  tags = [u.tag for u in enemies]
  assert runtime.tracker.states["target"].known_tags == set(tags)
  # Set lethal fixture HP; only PlanSim.advance performs death processing/ledger append.
  enemies[0].hp = 0
  controller.step(1)
  controller.step(1)
  enemies[1].hp = 0
  controller.step(1)
  controller.step(1)
  assert consume() == tags
  assert runtime.plan.active_phases() == ["win"] and runtime.plan.state.outcome == 1
  assert consume() == []
  assert sum(e["event"] == "unit_died" for e in runtime.tracker.events) == 2

  # Restart the same controller and consumer; reused simulator tags carry no old knowledge.
  controller.restart()
  runtime.reset()
  assert consume() == []
  assert runtime.plan.active_phases() == ["watch"]
  new_enemies = [u for u in controller.sim.units if u.owner == 2]
  assert [u.tag for u in new_enemies] == tags
  new_enemies[0].hp = 0
  controller.step(1)
  assert consume() == [tags[0]]
  assert runtime.plan.active_phases() == ["one"]
  assert consume() == []
  new_enemies[1].hp = 0
  controller.step(1)
  assert consume() == [tags[1]]
  assert runtime.plan.active_phases() == ["win"]
  (tmp_path / "fake-trace.json").write_text(json.dumps({"label": "RUN-OFFLINE", "rows": records}, indent=2))
