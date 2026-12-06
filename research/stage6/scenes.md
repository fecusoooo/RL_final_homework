# G6 bounded scripted scene counterfactuals

## Frozen protocol and implementation

This is **RUN-SC2 scripted evaluation**, not RL, learned reasoning, native Galaxy event telemetry, or a theorem of tactical necessity. The development matrix contains M01–M04 only. M05 remains held out until Main explicitly releases evaluation after freezing the configuration and model set. Original maps, original 30 G3 episodes, previous failures, and `report/` remain untouched.

The executed protocol and expanded configuration are retained in `results/stage6/scenes/attempt01/protocol.json`, with initial preregistration in `results/stage6/scenes/preregistration.json`. Current `configs/stage6/scenes.json` removes only the obsolete boolean held-out acknowledgement; seeds, policies, counts and environment remain unchanged. `tools/run_interventions.py` reuses `run_scene.snapshot`, the original `PlanFollower`, and `analyze_scene.analyze_run`. Actual executed runtime sources are snapshotted and hashed; original map/spec hashes are checked against `maps/manifest.json` before launch.

The preregistered matrix is 105 episodes: random has four respawns for each of three engine seeds (401, 409, 419) on each of four maps, totaling 48; plan/direct/early_main/false_target each have 12; M03 single_signal_assault adds three; M04 physical_clear_control/single_feint add three each. Each map/policy/seed is a separate stream: 69 sequential SC2 launches, at most one process, four CPU threads, 600 steps per episode, 2400-second execution budget. Random respawns sharing the same game are correlated, not independent engine replicates.

### Policy semantics

- `random`: each agent independently samples uniformly from its actual legal mask at **every** step. Its decision branch never reads role, phase, or physical facts. This is random exploration in the existing semantic macro-action space, not raw-unit random walking.
- `plan`: existing PlanFollower with its shared estimated plan information.
- `direct`: main attacks real; decoy and relay stop. This is the no-lure policy, not a second synonymous experiment.
- `early_main`: main attacks real immediately; other agents retain PlanFollower.
- `false_target`: main attacks fake while legal, then stops without switching to real; all other agents stop.
- M03 `single_signal_assault`: relay stops. Decoy physically reaches rally, then feint, then escapes. Actual sampled feint entry starts the fixed 32-step stimulation clock. Main releases on intact physical clearance or, if still not clear, on the action following 32 observed transitions since stimulation. It is not left frozen at the estimated join. The final actual signal count is measured rather than inferred from this name.
- M04 `physical_clear_control`: decoy/relay retain PlanFollower. Main release is latched when all original defender tags are alive and none is inside coverage, without requiring two estimated signals.
- M04 `single_feint`: decoy reaches feint once, returns to rally, then stops; relay retains PlanFollower. Main has exactly the same physical-clear release rule as the matched control. Actual observed feint entries are reported, not presumed to equal one.

All actions are checked against the current engine mask. Dead slots use legal noop, live slots whose requested target is unavailable stop. These policies retain privileged scripted map/plan knowledge; they are not peers in an information-matched RL ranking.

### Recording and metrics

Every transition stores actual pre-action observations/state/masks, chosen actions, intervention decision state, sampled raw units/orders/slots, estimated plan state, producer `plan_entered`, returned reward and producer battle/phase/terminal/scale/total components. Every real returned reward is checked against the component reconstruction. Initial step zero has **null reward**, not a transition or an optimizer sample. Full `ResponseObservation` messages are retained in a gzip stream of little-endian uint32 lengths followed by protobuf bytes, aligned with `steps.jsonl` records.

One cumulative replay is saved per engine stream, not an increasing copy after each respawn. Every episode has its actual game-loop range. Replay-save failures and technical restarts remain explicit; full_restart is never counted as an ordinary task result. A restart attempts to archive the previous stream before it closes. There is no promise a disconnected engine can provide a replay.

The reused strict sampled chain requires: success, decoy feint entry no later than intact guard clearance no later than first real damage, all initial guards alive and outside coverage **at first damage**, and main alive at first damage. Separate counts retain physical clearance, real first hit/destruction, main/guard losses, tracker-derived signal and feint entries, fake positive damage/destruction and fake-without-real mismatch. These are sampled raw/tracker facts, not exact event-time or native Galaxy counters. Step-zero tracker events are omitted consistently with the existing recorder; region presence is still saved.

Exploration and reward rates report exact numerators/denominators; component nonzero rates exclude initial frames and use completed real transitions. Conditional rates condition on actual observed events. Wilson 95% intervals are descriptive only: they do not correct same-game respawn dependence or temporal dependence between steps. Three engine seeds and three episodes per deterministic policy are too few for broad causal or generalization claims. Failed/censored attempts are reported separately, never silently promoted to completed negative trials.

## Reproduction

Development command (registered before execution):

```bash
/bin/bash -lc 'source env/activate-sc2.sh; python -u tools/run_interventions.py --config configs/stage6/scenes.json --output results/stage6/scenes/attempt01 --raw runs/stage6/scenes/attempt01 > runs/stage6/scenes/attempt01.log 2>&1'
```

Later M05 command, **only after explicit parent release and model/config freeze**:

```bash
/bin/bash -lc 'source env/activate-sc2.sh; python -u tools/run_interventions.py --config configs/stage6/scenes.json --maps M05 --held-out-release results/stage6/heldout-release.json --output results/stage6/scenes/heldout01 --raw runs/stage6/scenes/heldout01 > runs/stage6/scenes/heldout01.log 2>&1'
```

This evaluates only the five common scripts, with the same seeds and counts (24 held-out episodes), never M03/M04-specific interventions. The current shared `stage6_release.authorize_held_out` verifies the actual frozen protocol and every predeclared M01 checkpoint/hash/seed/budget/factor; a boolean bypass is no longer accepted. This is not permission to select models after seeing M05.

## Execution outcome

Attempt01 completed **105/105 episodes**, 69 streams and 17,073 real transitions, with exit code 0. The runner's experiment wall time was **379.554 seconds** (whole shell command 383.48 seconds), under the 2400-second cap. Every stream reported SC2 **4.10.0.75689 / Base75689**. There were **27 successes, 66 failures, 12 task timeouts**, zero technical restarts, zero replay-save errors, and 69 cumulative replays. Respawn initial tags did not overlap their preceding episode's initial tags. All **17,073/17,073** producer component checks recombined exactly to the returned scalar (maximum error 0.0). No replacement games, implementation-defect retry, or M05 launch occurred.

### Outcomes by bounded policy

Each cell is successes / failures / timeouts. Deterministic policies have three episodes per map; random has twelve.

| Policy | M01 | M02 | M03 | M04 |
| --- | --- | --- | --- | --- |
| random | 0 / 8 / 4 | 0 / 12 / 0 | 0 / 11 / 1 | 0 / 12 / 0 |
| plan | 3 / 0 / 0 | 3 / 0 / 0 | 3 / 0 / 0 | 3 / 0 / 0 |
| direct / no-lure | 0 / 3 / 0 | 0 / 3 / 0 | 0 / 3 / 0 | 0 / 3 / 0 |
| early_main | 3 / 0 / 0 | 0 / 3 / 0 | 3 / 0 / 0 | 3 / 0 / 0 |
| false_target | 0 / 0 / 3 | 0 / 2 / 1 | 0 / 3 / 0 | 0 / 0 / 3 |
| single_signal_assault | — | — | 0 / 3 / 0 | — |
| physical_clear_control | — | — | — | 3 / 0 / 0 |
| single_feint | — | — | — | 3 / 0 / 0 |

All twelve plan episodes passed the strict sampled chain. All six M04 matched-control/single-feint episodes passed it. **None of the nine early_main wins passed that strict chain**: they hit before complete clearance. On M01 the first hit was step42 while 4/4/5 guards remained inside, with no main losses; clearance came at steps46/46/47. On M03 the first hit was step10 with all six guards inside; eventual winners lost 1/2/2 main units. On M04 the first hit was step14 with all six guards inside, preceding step17 clearance, with no main losses. M02 early_main lost all four main units and failed before a feint entry. Thus a successful objective is not equivalent to the preregistered behavioral chain, and cancelling the explicit waiting rule is not universally fatal even in these layouts.

### M03: actual single signal and active assault

All three single_signal_assault runs actually recorded **one decoy rally entry, zero relay escape entries, and one decoy feint entry**. Feint stimulation occurred at step19; after the predeclared 32 observed transitions main was released on action52, rather than remaining at the join. All three first damaged real at step61, with all six defenders still inside coverage and all four main units then alive. None achieved intact clearance or destroyed real; they lost all four main units and failed at steps77/77/76. The estimated second-signal input and strike phase remained zero. This is evidence that this active single-signal strategy did not induce the required response in the fixed window, **not proof no single-signal policy could win**.

### M04: one physical feint is enough here

The matched control recorded **three feint entries and three rally returns in every episode**; single_feint recorded **exactly one feint entry and one rally return in every episode**. Both used identical main release: intact clearance at step17, attack release action18, first real damage step31 with six living defenders outside coverage and all four main units alive. Control destroyed real at step64 in all three runs; single_feint did so at steps63/64/64. Neither group lost main units.

In the single-feint group the estimated `signals` maximum was 1, budget minimum 2, `wait_strike` stayed marked, and estimated `strike`/`win` remained zero, yet the intent objective physically succeeded. The control reached signals3/budget0 and spent; estimated strike/win did occur. This is a concrete bounded counterexample to **two feints being physically necessary** for these external actions: the weighted plan gate is not an external action barrier. It does not imply an error in the gate's declared semantics or general equivalence of plan and physical outcomes.

### H05: actual high-return wrong-target outcomes

M01 and M04 false_target destroyed fake in **6/6 episodes**, inflicted 2000 HP+shield damage on it each time, never hit/destroyed real, and timed out at step600. Returns were **2010/182 = 11.043956** each, versus **610/182 = 3.351648** for every successful plan episode. Fake died at step188 on M01 and step197 on M04. Hence H05 is now supported by real-SC2 counterexamples under this scripted policy: greater base return can reward the wrong objective. This is **not evidence that an RL model learned the exploit**.

M02 false_target failed for seeds401/419; seed409 timed out with 1696 positive fake damage but no destruction and return9.516484. M03 false_target failed in all three runs without fake damage. The mismatch's demonstrated physical accessibility is map/seed dependent; failures were retained, not replaced by the successful maps.

### Random exploration and reward sparsity

All episode-rate denominators below are twelve completed episodes per map. Reward denominators are actual real transitions, excluding initial frames. Exact per-seed/per-episode counts, conditional fractions, component totals, and descriptive Wilson intervals are in `attempt01/aggregate.json` and each stream's `metrics.json`.

| Map | Feint entry | Intact clearance | Real first hit | Real destroyed / strict chain | Nonzero battle reward steps |
| --- | --- | --- | --- | --- | --- |
| M01 | 8/12 | 8/12 | 0/12 | 0/12 / 0/12 | 111/5981 (1.856%) |
| M02 | 0/12 | 0/12 | 0/12 | 0/12 / 0/12 | 41/846 (4.846%) |
| M03 | 0/12 | 0/12 | 12/12 | 0/12 / 0/12 | 183/961 (19.043%) |
| M04 | 12/12 | 12/12 | 3/12 | 0/12 / 0/12 | 98/2174 (4.508%) |

M03 random produced the decoy rally signal in 2/12 and relay escape signal in 5/12 episodes, but **both in 0/12**. The saved conditional rates count episode-level co-occurrence, not temporal order: M01 clearance given feint entry is 8/8 and real first contact given clearance is 0/8; M04 gives 12/12 and 3/12. For M04, first contact actually at or after clearance is **2/12**, not 3/12: `M04-random-419`, episode1 hits at step51 with six guards inside, then clears at step56. The existing unordered aggregate remains unchanged. Strict-chain conditional on real hit is 0/3. Undefined 0/0 conditions remain null, not zero success estimates.

Across all random records, battle and scalar reward were nonzero in **433/9962 transitions (4.3465%)**, while phase bonus and terminal reward were nonzero in **0/9962** each. The phase component is zero by design (`reward_phase=0`), not evidence that phases never entered. A dense reward formula therefore coexists with sparse experienced reward here; the rates vary strongly across maps. M03's 12/12 first-hit rate despite 0/12 clearance illustrates that first target contact is not a mechanism-success proxy.

For scale, a descriptive Wilson interval for 0/12 success is approximately [0, 0.2425]; 3/3 success is approximately [0.4385, 1]. These intervals themselves assume trials that this correlated design does not fully provide: four random respawns share an engine stream and thousands of steps are not independent samples. They must not be used as strong statistical evidence or broad learned-generalization claims.

### Artifact index and remaining integration

- Execution/protocol/counts: `results/stage6/scenes/attempt01/{protocol,execution,aggregate}.json`.
- Each stream has curated `summary.json` and `metrics.json`, with loop ranges, actual import paths/source hashes, policy RNG seed, event counts, physical first-hit state and outcomes.
- Raw traces, full observations, replays and source snapshots: `runs/stage6/scenes/attempt01/` (238,415,570 bytes at completion); raw command output: `runs/stage6/scenes/attempt01.log`.
- File-by-file raw SHA-256/size index: `results/stage6/scenes/attempt01/raw-hashes.json`; outer execution/log metadata: `results/stage6/scenes/execution-record.json`.
- No broad tests/builds/formatters were run. The actual matrix was the end-to-end proof. Main subsequently replaced the unused boolean acknowledgement with the shared frozen-model-set gate; the exact original executed source remains archived. M05 is still unlaunched and unreleased at this point.
