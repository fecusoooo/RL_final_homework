"""RUN-OFFLINE: real FakeController/PlanProgress with upstream lesson 04.

F2_BASELINE_PROVIDER optionally selects a saved pre-fix fake_sc2.py for the
paired baseline run. Consumers and assertions are identical in both runs.
"""
import importlib
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from s2clientprotocol import debug_pb2
from stratagemdsl import paths
from stratagemdsl.core.model import Phase
from stratagemdsl.frontend import parse_file
from stratagemdsl.packaging.terrain import load_profile
from stratagemdsl.play.game import Order
from stratagemdsl.play.scenario import build_scenario


R1 = Path(__file__).resolve().parents[2] / "StratagemDSL-RL"
EXAMPLE = R1 / "examples/learning/04_petri_sync_counter.strat"


def package():
    name = "fake_death_evidence_marl"
    if name not in sys.modules:
        root = Path(__file__).resolve().parents[1] / "sc2_tactics/stratagem"
        spec = importlib.util.spec_from_file_location(name, root / "__init__.py",
                                                      submodule_search_locations=[str(root)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def controller():
    pkg = package()
    sm = importlib.import_module(pkg.__name__ + ".spec")
    fm = importlib.import_module(pkg.__name__ + ".fake_sc2")
    baseline = os.environ.get("F2_BASELINE_PROVIDER")
    if baseline:
        name = pkg.__name__ + ".baseline_fake_sc2"
        spec = importlib.util.spec_from_file_location(name, baseline)
        fm = importlib.util.module_from_spec(spec)
        sys.modules[name] = fm
        spec.loader.exec_module(fm)
    map_path = paths.base_maps_dir() / "arid_plateau.SC2Map"
    strategy = parse_file(EXAMPLE)
    sc = build_scenario(strategy, load_profile(map_path))
    forces = [sm.ForceSpec(f.name, f.kind, f.side, f.owner, f.role, f.composition,
                          f.count, f.unit_types, f.spawn, True, f.side == "ally", False)
              for f in sc.forces.values()]
    regions = [sm.RegionSpec(n, "", (r.x, r.y), r.radius) for n, r in sc.regions.items()]
    phases = [p.id for p in strategy.plan.nodes if isinstance(p, Phase)]
    spec = SimpleNamespace(strategy_source=EXAMPLE.read_text(), map_path=map_path,
                           raw={"map": {}}, gameover=False, game_version=None,
                           ally_player=1, enemy_player=2, forces=forces, regions=regions,
                           phase_ids=phases, plan={"phases": []}, unit_stats={},
                           type_ids={t: sm.resolve_unit_type(t) for f in forces for t in f.unit_types})
    ctrl = fm.FakeController(spec, seed=7)
    ctrl.join_game(None)
    plan = importlib.import_module(pkg.__name__ + ".plan").PlanProgress(spec)
    deliver(ctrl, plan)
    return ctrl, plan


def deliver(ctrl, plan):
    response = ctrl.observe()
    o = response.observation
    plan.update(o.raw_data.units, o.game_loop, o.raw_data.event.dead_units)
    return response


def count(plan):
    return plan.pt.game.marking_dict(plan.pt.state)["kills"]


def kill(ctrl, tags):
    command = debug_pb2.DebugCommand()
    command.kill_unit.tag.extend(tags)
    ctrl.debug(command)


def guards(ctrl):
    return [u for u in ctrl.sim.units if u.force == "guards"]


def test_debug_deaths_across_advances_reach_counter_once():
    ctrl, plan = controller()
    tags = [ctrl._ext(u.tag) for u in guards(ctrl)[:2]]
    kill(ctrl, tags[:1])
    ctrl.step(1)
    kill(ctrl, tags[1:])
    ctrl.step(1)  # latest Frame is empty; the ledger must retain both deaths
    response = deliver(ctrl, plan)
    print({"delivered_deaths": list(response.observation.raw_data.event.dead_units),
           "kill_counter": count(plan), "expected_counter": 2})
    assert count(plan) == 2
    assert list(response.observation.raw_data.event.dead_units) == tags
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    assert count(plan) == 2
    kill(ctrl, tags)  # already dead tags do not create events
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    assert count(plan) == 2


def test_real_combat_death_reaches_counter():
    ctrl, plan = controller()
    target = guards(ctrl)[0]
    ally = next(u for u in ctrl.sim.units if u.force == "allies")
    ally.x, ally.y = 45, 47
    target.x, target.y, target.hp, target.shield = 47, 47, 0.1, 0
    deliver(ctrl, plan)
    ctrl.sim.issue([Order("attack_unit", [ally.tag], target_tag=target.tag)])
    ctrl.step(8)
    assert target.tag not in ctrl.sim.by_tag
    response = deliver(ctrl, plan)
    assert list(response.observation.raw_data.event.dead_units) == [ctrl._ext(target.tag)]
    assert count(plan) == 1


def test_restart_discards_pending_deaths_and_old_tags():
    ctrl, plan = controller()
    old_tag = ctrl._ext(guards(ctrl)[0].tag)
    kill(ctrl, [old_tag])  # pending death must not leak into the new round
    old_serial = ctrl.serial
    ctrl.restart()
    plan.reset(0)
    assert ctrl.serial == old_serial + 1
    assert ctrl.sim.observed_deaths == []
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    kill(ctrl, [old_tag])
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    assert count(plan) == 0
    new_tag = ctrl._ext(guards(ctrl)[0].tag)
    assert new_tag != old_tag
    kill(ctrl, [new_tag])
    assert list(deliver(ctrl, plan).observation.raw_data.event.dead_units) == [new_tag]
    assert count(plan) == 1


def test_automatic_respawn_is_new_round_without_old_deaths():
    ctrl, plan = controller()
    old_tags = [ctrl._ext(u.tag) for u in ctrl.sim.units]
    old_serial = ctrl.serial
    kill(ctrl, old_tags)
    assert ctrl.serial == old_serial + 1
    assert ctrl.sim.observed_deaths == []
    plan.reset(0)
    response = deliver(ctrl, plan)
    assert not response.observation.raw_data.event.dead_units
    assert set(u.tag for u in response.observation.raw_data.units).isdisjoint(old_tags)
    assert count(plan) == 0
    kill(ctrl, [ctrl._ext(guards(ctrl)[0].tag)])
    deliver(ctrl, plan)
    assert count(plan) == 1


def test_owner_changes_do_not_create_deaths():
    ctrl, plan = controller()
    target = guards(ctrl)[0]
    target.owner = 3
    ctrl.step(0)
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    assert count(plan) == 0
    target.owner = 2
    ctrl.step(0)
    assert not deliver(ctrl, plan).observation.raw_data.event.dead_units
    assert count(plan) == 0
