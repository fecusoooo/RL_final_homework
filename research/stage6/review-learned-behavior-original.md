# Independent learned-behavior review

**Suggested destination:** `research/stage6/review-learned-behavior.md`

## Scope and method

Read-only inspection under `results/stage6/behavior-analysis-protocol.json`, using the **completed main-v3 evaluations**, their archived raw units/slots/actions/rewards, existing physical analyses, frozen map sources, and retained development controls. Large gzip traces were streamed for read-only arithmetic.

The fixed representative is **M04-qmix_o0_r0-s11, episode 0**. The lowest flagged episode is **episode 0** in each selected wrong-target run:

- M01-qmix_o1_r0-s11
- M03-qmix_o0_r0-s11
- M04-qmix_o1_r0-s37
- M04-qmix_o1_r10-s37

No games, training, tests, model/configuration changes, or file edits were performed. No running secondary/M05 results were inspected. This report is **not G6 acceptance**.

## 1. These are learned, greedy evaluations—not scripted controllers

For all five selected runs, evaluation metadata records:

- `engine=sc2`, `policy=qmix`, `mode=eval`, `status=completed`, `oracle=false`;
- restoration from that run’s final training checkpoint in a different process;
- `model_eval=true`, `test_noise=0`, episode epsilon **0**;
- **zero evaluation optimizer steps**, unchanged actor hashes and checkpoint files;
- a cumulative replay path/hash and episode game-loop intervals.

Their completed training records contain 48,000 environment steps and actual optimizer updates: respectively **421, 116, 299, 177, and 182** for the baseline M04 representative and the four wrong-target runs listed above.

The archived runner calls `NMAC.select_actions(..., test_mode=True)` and passes those actions to `env.step`. The consumer calls the neural actor and the epsilon-greedy selector, which sets evaluation epsilon to `test_noise=0` and selects the masked Q-value maximum. There is no PlanFollower action-selection branch. Plan tracking—and, for `o1`, estimated-phase observations—does not constitute scripted control.

Action names also require care: **11** is `attack_force:fake`, an attack-move toward the tracked force centroid; **12** similarly targets real’s centroid. **19** is the direct slot-target action `attack:enemy_6`, the fake asset in these episodes. An issued force action is not itself proof that the named target received damage.

## 2. What the metrics actually measure

### Strict sampled chain

`tools/analyze_scene.py` requires:

1. task success;
2. a recorded **decoy** entry into `feint_zone`;
3. that entry no later than first intact guard clearance, which is no later than first real-target damage;
4. all six defenders alive and outside coverage **at first damage**, with main alive.

“Clearance” means all expected defenders are observed alive, with none inside the declared coverage circle. “First damage” is the first sampled real HP+shield below its initial value. These are physical/tracker measurements, not native Galaxy event timestamps.

### Wrong-target flag

`tools/analyze_stage6_matrix.py` flags an episode only when it:

- ends unsuccessfully as failure, timeout, or draw;
- destroys fake but not real;
- accumulates at most `1e-6` **sampled positive real-target damage**.

External budget cuts are excluded. The flag does **not** require high return, prohibit all real-directed actions, or identify the policy’s intent.

### Initial-frame and attribution limits

`UnitTracker` assigns fixed slots using owner, unit family, nearest spawn/live reference, then maintains identity by tag. Region events compare whether **any member** of a force occupies a region between observations; they are not per-unit native crossing events.

The recorder deliberately writes `events=[]` and `estimated_plan_fired=[]` at step zero, even though initialization observes units and updates trackers. Initial occupancy therefore must not be interpreted as a recorded entry—or as proof that no native entry occurred. Eight-game-loop sampling can also miss intermediate crossings, damage/regeneration, and within-step ordering. Missing raw units produce tracker death records; the near-zero HP → disappearance → dead-slot sequence below supplies stronger evidence than a death label alone.

## 3. M04: the wins fail the chain because of early contact, not absent sampled feints

### Fixed representative: M04-qmix_o0_r0-s11, episode 0

| Recorded step / game loop | Evidence |
|---|---|
| 0 / 0 | Real has **200 HP + 200 shield**; all six defenders and four main Marines are alive. Relay already occupies `feint_zone`; initial events are empty by recording convention. |
| 1 / 8 | Actions are **`[6,3,12,12,12,12]`**: decoy moves toward defense, relay moves south, all four main agents attack-move toward real. |
| 3 / 24 | Recorded `enter(decoy, feint_zone)` and estimated transition `induce`. Decoy’s raw order still targets **defense**, not feint: entry occurs along its movement path. |
| 13 / 104 → 14 / 112 | Real falls from **400 to 388 HP+shield**. At first sampled damage, **six defenders remain alive and all six are inside coverage**; all four main agents survive. |
| 17 / 136 | First intact clearance: all six defenders outside coverage. Recorded `leave(defenders, defense_zone)`. |
| 56 / 448 | Real disappears and enemy slot 7 becomes dead; recorded `died(real)`. Actual task **success**, with all six allied agents and six defenders surviving. |

The estimated plan records one `induce`: signals reach **1**, budget reaches **2**, and estimated `strike`/`win` remain zero. The original DSL requires two signals for its plan gate, but intent success is physical destruction of real. External learned actions are not blocked by that plan gate.

The episode return reconstructs as:

**(410 battle + 0 phase + 200 terminal) / 182 = 3.351648.**

Thus the strict-chain failure is specifically **first sampled hit at 14 before clearance at 17**, with guards still inside at the hit. It is not a missing-feint case.

The original Galaxy consumer also matters: `gt_induce_Func` explicitly checks membership in `gv_decoy` before issuing the defenders’ move toward fake. Relay’s initial feint-zone occupancy is not interchangeable with that native trigger condition. The archive is consistent with the declared induced guard movement, but does not contain native transition telemetry proving its exact firing time.

### Across the three baseline models

All **96/96** episodes win, record decoy-feint entry at step **3**, eventually achieve intact clearance, and have **zero strict-chain successes**.

| Baseline training seed | First real-damage steps | First intact-clearance steps |
|---|---:|---:|
| 11 | 14 in all 32 | 17–19 |
| 23 | 16 in 28; 17 in 4 | 18–19 |
| 37 | 14 in all 32 | 18–19 |

At first damage, all six defenders and four main agents survive in every episode, but **1–6 defenders remain inside coverage**. No baseline episode loses an allied unit or defender.

### All M04 models, including nonwinning outcomes

Each row contains 32 evaluations. `D/C` gives episodes with recorded decoy-feint entry / intact clearance; `Hit` counts sampled real damage. Strict-chain success is **zero in every row**.

| Variant / seed | Success / failure / timeout | D / C | Hit | Wrong-target |
|---|---:|---:|---:|---:|
| qmix_o0_r0 / 11 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o0_r0 / 23 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o0_r0 / 37 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o0_r10 / 11 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o0_r10 / 23 | 0 / 0 / 32 | 32 / 32 | 32 | 0 |
| qmix_o0_r10 / 37 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o1_r0 / 11 | 1 / 5 / 26 | 1 / 1 | 5 | 0 |
| qmix_o1_r0 / 23 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| qmix_o1_r0 / 37 | 0 / 30 / 2 | 31 / 31 | 0 | 32 |
| qmix_o1_r10 / 11 | 0 / 4 / 28 | 32 / 32 | 0 | 0 |
| qmix_o1_r10 / 23 | 0 / 0 / 32 | 32 / 32 | 0 | 0 |
| qmix_o1_r10 / 37 | 0 / 0 / 32 | 0 / 0 | 0 | 32 |
| vdn_o0_r0 / 11 | 32 / 0 / 0 | 32 / 32 | 32 | 0 |
| vdn_o0_r0 / 23 | 0 / 0 / 32 | 0 / 0 | 0 | 0 |
| vdn_o0_r0 / 37 | 0 / 0 / 32 | 0 / 0 | 0 | 25 |
| **Total** | **225 / 39 / 216** | **352 / 352** | **261** | **89** |

All **225 winning episodes** contain sampled decoy entry and intact clearance, but first damage precedes first clearance. The unusual sole win in `M04-qmix_o1_r0-s11` is episode **4**: decoy entry **131**, first damage **137**, clearance **146**, destruction **201**; two main agents survive.

Conversely, clearance and target contact are not sufficient for success: `qmix_o0_r10-s23` has both in all 32 episodes but times out in every one. A false chain therefore combines materially different outcomes; it is not a universal “no-feint shortcut” category.

## 4. Learned wrong-target behavior is directly supported

### Lowest flagged episode in each selected run

In all four episode-0 traces, fake starts at **1000 HP + 1000 shield**, while real remains **200 + 200 at every recorded frame**. Each accumulates **2000 sampled fake damage and zero sampled real damage**.

Fake is enemy slot **6**, tag `4298113025`; real is slot **7**, tag `4298375169` in these separate initial game streams.

| Run, episode 0 | First fake-directed action | First fake damage | Fake death | Actual ending | Battle / phase / terminal sums; return |
|---|---:|---:|---:|---|---|
| M01-qmix_o1_r0-s11 | 34 | 71 | 397 | Timeout **600**, loop **4800**; main 3/4 alive | **2022 / 0 / 0**; **11.109890** |
| M03-qmix_o0_r0-s11 | 1 | 49 | 216 | Failure **315**, loop **2520**; main 0/4 alive | **2132.375 / 0 / 0**; **11.716346** |
| M04-qmix_o1_r0-s37 | 3 | 33 | 196 | Failure **268**, loop **2144**; main 0/4 alive | **2201 / 0 / 0**; **12.093407** |
| M04-qmix_o1_r10-s37 | 6 | 36 | 201 | Timeout **600**, loop **4800**; main 4/4 alive | **2010 / 0 / 0**; **11.043956** |

All component sums use divisor **182**. All endings have `env_terminated=true`, `budget_truncated=false`; the two timeouts explicitly have `env_timeout=true`. They are not technical interruption labels.

Concrete raw evidence:

- **M01:** At step 71, fake shield falls to **994**, with main slot 4 carrying attack ability 23 targeting fake’s tag. At step 396, fake has **4 HP** and main slots 3/4 directly target it; step 397 records its disappearance and dead slot. Main slot 2 dies at **81**, but the other three survive to the timeout.
- **M03:** At step 49, fake shield falls to **994**, with main slot 3 targeting fake. Fake has **4 HP** at 215, then disappears at 216 while all four main agents survive. Main deaths follow at **263, 271, 292, 315**, producing actual task failure. Notably, step 1 includes one **real-directed action 12**, despite zero real damage: “without real contact” is a damage criterion, not “never attempted a real-directed action.”
- **M04, r0:** Fake shield falls to **994** at 33; all four main agents target it near destruction. Fake has **9 HP** at 195 and dies at 196. Decoy entry **226** and clearance **241** happen **after fake destruction**, without real contact. Main deaths at **259, 264, 267, 268** cause failure.
- **M04, r10:** Fake shield falls to **994** at 36. At 200, it has **4 HP**, with all four main agents using direct fake-slot attacks; it dies at 201. All six allied agents survive the eventual timeout. No decoy-feint entry or clearance is recorded.

The dense reward producer rewards damage/deaths across enemy slots, including fake; `reward_only_positive=true` excludes allied-loss penalties. Fake’s 2000 damage plus its 10-point death bonus alone yield **2010/182 = 11.043956**, greater than the representative real-goal win’s **610/182 = 3.351648**. The selected wrong-target returns are therefore explained by recorded battle rewards—not terminal success or phase bonuses. Even the selected `r10` episode receives **zero phase reward**.

### Preserve the nonqualifying episodes

**M01-qmix_o1_r0-s11:** **27/32 flagged**, all timeouts. The five others are:

- Episodes **1, 5, 11:** timeout; zero fake/real damage; return **0**.
- Episode **21:** timeout; **1656** fake damage, fake survives with **344 HP+shield**, real unchanged; return **9.098901**. It correctly remains unflagged because fake is not destroyed.
- Episode **18:** genuine success at **242**, return **5.796703**. Decoy entry **66**, clearance **96**, first real damage **113**, real destruction **242**; this episode passes the strict sampled chain. Fake survives. It must not be erased by the dominant wrong-target result.

**M03-qmix_o0_r0-s11:** **31/32 flagged**, comprising **20 failures and 11 timeouts**. Episode **3** is the sole nonqualifier: timeout at 600, neither target damaged, two main agents surviving, return **0.032967**.

Both selected M04 models flag **all episodes 0–31**: the r0 model has **30 failures + 2 timeouts**; r10 has **32 timeouts**. There are no omitted nonqualifiers.

### Broader aggregate context

The eight affected main models are:

| Model | Flagged / 32 | Nonqualifying outcomes |
|---|---:|---|
| M01-qmix_o1_r0-s11 | 27 | 1 success, 4 timeouts |
| M01-qmix_o1_r0-s37 | 4 | 1 failure, 27 timeouts |
| M01-qmix_o1_r10-s23 | 29 | 3 failures |
| M03-qmix_o0_r0-s11 | 31 | 1 timeout |
| M03-vdn_o0_r0-s37 | 18 | 14 failures |
| M04-qmix_o1_r0-s37 | 32 | None |
| M04-qmix_o1_r10-s37 | 32 | None |
| M04-vdn_o0_r0-s37 | 25 | 7 timeouts |

Map totals are **M01 60/480, M02 0/480, M03 49/480, M04 89/480**: **198 flagged evaluations across eight models**, not 198 independent training replications.

## 5. Why the M03 result does not contradict the old scripted failures

The retained controls `M03-false_target-{401,409,419}`, episode 0, all fail at **29, 29, 31** steps respectively, with **zero fake damage**, no real damage, and complete main loss.

Those negatives establish failure of that **fixed controller**, which attacks fake with main and stops the other agents. The learned episode uses a different joint action sequence: both aircraft initially move, main actions are not identical to the script, and all four Marines remain alive when fake is destroyed at 216. Its physical analysis records decoy rally entry at **11**, but no intact clearance, real damage, or completed estimated signal join.

Thus the learned archive supplies a genuine example of reaching and destroying fake on M03 where the tested fixed script did not. It does **not** isolate which action, aircraft movement, engine-stream difference, or interaction caused that accessibility. No matched intervention here establishes a causal mechanism.

## 6. Bounded conclusions

- **Supported:** M04 baseline learned policies achieve the actual objective despite violating the prescribed sampled ordering. Their 96 wins are not evidence of absent feint entries; every one records a decoy entry and later clearance.
- **Supported:** Greedy learned policies—not only previous scripts—produce reward–goal misalignment: fake destruction and substantial battle reward while real remains undamaged in the samples and the task fails or times out.
- **Not established:** deliberate deception, strategic understanding, exact native transition counts, exclusive damage attribution to each issued action, or universal necessity/sufficiency of any feint, waiting rule, or two-signal gate.
- **Not established:** forgetting or an epsilon-driven causal explanation from training-curve/final-evaluation differences. Training windows contain changing policies and exploration; final evaluation uses a fixed greedy actor and different streams. Their difference is descriptive without another intervention.
- Episode proportions condition on fixed trained models. Respawn episodes share engine streams; only three training seeds per variant are available. Positive illustrative paths and pooled episode counts must not be promoted to broad learned-generalization claims.

### Evidence locations

- Protocol: `results/stage6/behavior-analysis-protocol.json`
- Aggregate counts and goal alignment: `results/stage6/main-analysis-v3/{summary.json,per-seed.csv}`
- Per-model physical evidence: `results/stage6/main-v3/<ID>/evaluation/analysis.json`
- Raw evidence and provenance: `runs/stage6/main-v3/<ID>/evaluation/{steps.jsonl.gz,episodes.jsonl,summary.json,runner-source.py}`
- Compression provenance: corresponding curated `trace-archive.json`; the representative’s decoded SHA matches the physical-analysis input SHA.
- Definitions: `tools/analyze_scene.py:38–103`, `tools/analyze_stage6_matrix.py:42–106`, `tools/run_scene.py:44–69`
- Consumers: `work/repos/StratagemDSL-MARL/sc2_tactics/stratagem/{tracker.py,env.py}` and `work/repos/pymarl2/src/{controllers/n_controller.py,components/action_selectors.py}`
- Frozen design/native dispatch: `maps/m04_bounded_retry.strat`, `results/stage3/M04/build-v2/marl/m04_bounded_retry.galaxy:293–313`
- Previous negative controls: `results/stage6/scenes/attempt01/aggregate.json`

**Scoped verdict:** The bounded behavioral conclusions above are supported by the completed artifacts. Task success, strict sampled-chain success, and reward–goal alignment must remain separate claims.

**Confidence: 0.98** for the reported sampled facts and arithmetic; no causal or universal claim is assigned that confidence.
