"""RUN-OFFLINE: real PlanSim -> Frame -> PlanTracker, not SC2 evidence."""
from pathlib import Path

from stratagemdsl.frontend import parse_file
from stratagemdsl.packaging.terrain import MapProfile
from stratagemdsl.play.game import Order
from stratagemdsl.play.plansim import PlanSim
from stratagemdsl.play.plantracker import PlanTracker


EXAMPLE = Path(__file__).resolve().parents[2] / "examples/learning/04_petri_sync_counter.strat"


def simulator(fog=False):
    # Unmodified upstream lesson on a synthetic flat terrain, not a new map.
    profile = MapProfile(Path("offline-flat"), 96, 96, "", (0, 0, 96, 96),
                         [[1] * 96 for _ in range(96)], [], [])
    sim = PlanSim(parse_file(EXAMPLE), profile, fog=fog, seed=7)
    sim.reset()
    return sim


def counter(pt):
    return pt.game.marking_dict(pt.state)["kills"]


def consumer(sim):
    pt = PlanTracker(sim.strategy, sim.sc)
    pt.update(sim._frame(), update_tracker=True)
    return pt


def test_combat_frame_drives_original_counter():
    sim = simulator()
    attacker = next(u for u in sim.units if u.force == "allies")
    target = next(u for u in sim.units if u.force == "guards")
    attacker.x, attacker.y = 45, 47
    target.x, target.y, target.hp, target.shield = 47, 47, 0.1, 0
    pt = consumer(sim)
    frame = sim.step([Order("attack_unit", [attacker.tag], target_tag=target.tag)])
    assert target.tag not in sim.by_tag  # actual _fire -> death processing
    assert frame.dead_tags == (target.tag,)
    pt.update(frame, update_tracker=True)
    assert counter(pt) == 1
    pt.update(frame, update_tracker=True)
    assert counter(pt) == 1
    assert sim.observed_deaths == [target.tag]


def test_multiple_advances_frames_and_reset():
    sim = simulator()
    pt = consumer(sim)
    targets = [u for u in sim.units if u.force == "guards"]
    for index, target in enumerate(targets[:2], 1):
        target.hp = 0
        sim.advance(0)
        assert sim._frame().dead_tags == (target.tag,)
        pt.update(sim._frame(), update_tracker=True)
        assert counter(pt) == index
    assert sim.observed_deaths == [u.tag for u in targets[:2]]
    sim.advance(0)
    assert sim._frame().dead_tags == ()
    ledger = sim.observed_deaths
    assert sim.reset().dead_tags == ()
    assert sim.observed_deaths is ledger and ledger == []
    assert counter(consumer(sim)) == 0


def test_fog_hidden_death_is_not_observed_or_counted():
    sim = simulator(fog=True)
    target = next(u for u in sim.units if u.force == "guards")
    ally = next(u for u in sim.units if u.force == "allies")
    target.x, target.y = ally.x + 3, ally.y
    pt = consumer(sim)  # identity was observed before it disappears
    target.x, target.y = 90, 90
    sim.advance(0)
    pt.update(sim._frame(), update_tracker=True)
    target.hp = 0
    sim.advance(0)
    assert target.tag not in sim.by_tag
    assert sim.observed_deaths == [] and sim._frame().dead_tags == ()
    pt.update(sim._frame(), update_tracker=True)
    assert counter(pt) == 0


def test_simultaneous_visible_deaths_include_dying_observer():
    sim = simulator(fog=True)
    allies = [u for u in sim.units if u.force == "allies"]
    target = next(u for u in sim.units if u.force == "guards")
    target.x, target.y = 80, 80
    allies[0].x, allies[0].y = 79, 80
    pt = consumer(sim)
    allies[0].hp = target.hp = 0
    sim.advance(0)
    assert set(sim._frame().dead_tags) == {allies[0].tag, target.tag}
    pt.update(sim._frame(), update_tracker=True)
    assert counter(pt) == 1


def test_movement_and_owner_change_do_not_produce_deaths():
    sim = simulator(fog=True)
    target = next(u for u in sim.units if u.force == "guards")
    target.x, target.y = 90, 90
    target.owner = 1
    sim.advance(0)
    target.owner = 2
    sim.advance(0)
    assert sim.observed_deaths == [] and sim._frame().dead_tags == ()
