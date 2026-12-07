# Independent learned-behavior review

**Suggested destination:** `research/stage6/review-learned-behavior.md`

## Scope and conclusion

This review follows `results/stage6/behavior-analysis-protocol.json`. It inspects completed main-v3 evaluation archives, existing physical analyses, frozen map semantics, and the earlier completed M03 scripted controls. It uses read-only archive extraction and arithmetic; no games, training, tests, verification suite, tuning, or source/data edits were performed. No secondary/M05 results were inspected.

**The evidence supports two distinct conclusions:**

1. **M04’s 96/96 baseline QMIX wins are not no-feint wins.** All 96 recorded a decoy feint entry and subsequent intact defender clearance. Their strict chains fail because real-target damage starts **before complete clearance**, not because the sampled decoy entry is absent.
2. **Learned wrong-target behavior is genuinely present.** The selected greedy policies physically damage and destroy fake while leaving real undamaged, then fail or time out. This is supported by actions, raw HP/shields, persistent slots, terminal records, and reward components—not merely high returns.

Neither conclusion establishes strategic understanding, inferred intent, a unique causal mechanism, or universal tactical necessity.

## 1. Sources and policy identity

Primary evidence:

- `results/stage6/main-analysis-v3/{summary.json,per-seed.csv}`
- `results/stage6/main-v3/<ID>/evaluation/{analysis.json,trace-archive.json}`
- `runs/stage6/main-v3/<ID>/evaluation/{summary.json,episodes.jsonl,steps.jsonl.gz,runner-source.py}`
- Frozen M03/M04 DSL and M04 generated spec/Galaxy under `maps/` and `results/stage3/M04/build-v2/marl/`
- Earlier controls: `results/stage6/scenes/attempt01/aggregate.json`

The five detailed representatives are:

| Run ID | Evaluation seed | Inspected episode | Episode game-loop interval |
|---|---:|---:|---:|
| `M04-qmix_o0_r0-s11` | 10411 | 0, fixed representative | 0–448 |
| `M01-qmix_o1_r0-s11` | 10111 | 0, lowest flagged | 0–4800 |
| `M03-qmix_o0_r0-s11` | 10311 | 0, lowest flagged | 0–2520 |
| `M04-qmix_o1_r0-s37` | 10437 | 0, lowest flagged | 0–2144 |
| `M04-qmix_o1_r10-s37` | 10437 | 0, lowest flagged | 0–4800 |

These are **trained QMIX evaluations**, not PlanFollower or oracle controls:

- Their completed training records contain 48,000 environment steps and actual optimizer updates.
- Evaluation metadata records `engine=sc2`, `mode=eval`, `policy=qmix`, `oracle=false`, restoration from each run’s own final checkpoint, and a separate evaluation process.
- Evaluation optimizer steps are zero; actor hashes before/after match; checkpoint files are recorded unchanged.
- All recorded evaluation-episode epsilons are zero, with `model_eval=true` and `test_noise=0`.
- The archived runner routes network-selected actions through `env.step(actions)`. NMAC forwards Q-values to the epsilon-greedy selector; evaluation noise zero makes selection the legal-action argmax.
- Each selected evaluation records a cumulative replay path and SHA-256, with episode loop intervals. These replay metadata were inspected; replay playback was not performed.

The `o1` conditions expose estimated plan-phase observations to the learned actor. That is not scripted control. Conversely, “non-oracle” does not mean an information-minimal interface: the frozen action space includes semantic region and enemy-force actions.

## 2. What the physical metrics actually measure

`tools/analyze_scene.py` defines the strict sampled chain as:

- task success;
- a recorded `enter:decoy:feint_zone`;
- that entry no later than first intact clearance, which is no later than first real-target damage;
- all six defenders alive and outside coverage **at first damage**;
- main still alive at first damage.

This is **not** a complete native M04 plan-execution check and does not require two signals.

“First real damage” is the first sampled HP+shield value below the initial value. “Intact clearance” requires all six defender units present and zero inside the spec’s defense circle, using individual raw positions. Neither field records an exact native event timestamp.

The event producer in `sc2_tactics/stratagem/tracker.py`:

- assigns units to fixed slots by owner/type and proximity, then retains tag identity;
- emits force-region entry when sampled occupancy changes from no member inside to at least one member inside;
- emits departure when the last sampled member leaves;
- marks an existing slot dead when its unit disappears from the observation.

These are reconstructed tracker events, not a native Galaxy event log.

**Initial-frame limitation:** `tools/run_scene.py::snapshot` deliberately records empty event/firing lists at step zero, although reset has already initialized tracker occupancy and plan estimates. Initial presence therefore need not produce a logged entry. With `step_mul=8`, intervening crossings and native transition timing are also not exhaustively observed. A missing sampled event cannot establish that the native event never occurred.

## 3. M04: early damage, not absence of feint

### Fixed representative: `M04-qmix_o0_r0-s11`, episode 0

| Step / loop | Archived evidence |
|---|---|
| **0 / 0** | Decoy at `(18.5,50.5)`, outside feint; relay at `(20.5,48.5)`, already inside feint. Real has `200 HP + 200 shield`; all six guards and four main units alive. Logged events are empty by recorder convention. |
| **1 / 8** | Actions `[6,3,12,12,12,12]`: decoy moves toward `defense_zone`, relay moves south, and all four main units issue `attack_force:real`. |
| **3 / 24** | Recorded `enter:decoy:feint_zone`; estimated transition `induce`. Decoy is about `(20.65,49.37)`. Its movement toward defense crosses feint; the record does not establish a deliberate deceptive intention. |
| **13 / 104 → 14 / 112** | Real changes from `200+200` to `200+188`: first sampled real damage. All six guards are alive and **all six remain inside** the radius-22 coverage circle; main alive=4. Guards have already moved west, with centroid about `(47.4,29.4)`, versus initial `(63.7,27.3)`. |
| **17 / 136** | First intact clearance: six guards alive, none inside coverage. Recorded defender departure from defense and decoy departure from feint. |
| **56 / 448** | Real disappears; its filled enemy slot 7 becomes dead, with tracker `died:real`. Actual outcome is success. All four main units, both aircraft, and all six guards survive. |

Thus **entry 3 < first damage 14 < clearance 17**. The strict metric correctly rejects the required ordering. “Inside coverage at first damage” does not mean no displacement occurred: guards were already moving away but had not all crossed the comparatively large coverage boundary.

Estimated signals reach 1, budget falls to 2, `wait_strike` remains marked, and estimated `strike`/`win` remain zero. Nevertheless, physical real destruction satisfies intent termination. The DSL’s two-signal plan gate does not prohibit external learned actions from attacking earlier.

The raw reward decomposition is:

- battle: **410** unscaled;
- phase: **0**;
- terminal: **200**;
- divisor: **182**;
- return: **610/182 = 3.351648**.

The initial relay occupancy is not evidence of a substitute relay-triggered induction. The frozen Galaxy handler explicitly checks `UnitGroupHasUnit(gv_decoy, EventUnit())`; relay occupancy alone does not satisfy that handler. The representative actually contains the required sampled **decoy** entry.

### All M04 models and episodes

Each variant below contains three trained seeds, in order **11, 23, 37**, with 32 evaluations each.

| Variant | Wins by seed | Episodes with decoy feint entry | Intact clearance | Real first damage | Clearance at/before first damage | Strict successes |
|---|---:|---:|---:|---:|---:|---:|
| `qmix_o0_r0` | 32, 32, 32 | 96 | 96 | 96 | 0 | 0 |
| `qmix_o0_r10` | 32, 0, 32 | 96 | 96 | 96 | 0 | 0 |
| `qmix_o1_r0` | 1, 32, 0 | 64 | 64 | 37 | 0 | 0 |
| `qmix_o1_r10` | 0, 0, 0 | 64 | 64 | 0 | 0 | 0 |
| `vdn_o0_r0` | 32, 0, 0 | 32 | 32 | 32 | 0 | 0 |
| **Total** | **225/480** | **352** | **352** | **261** | **0** | **0** |

For the **96 baseline QMIX episodes**:

- Every first decoy entry is step **3**.
- Seed 11: first damage step **14** throughout; clearance **17–19**.
- Seed 23: first damage step **16** in 28 episodes and **17** in four; clearance **18–19**.
- Seed 37: first damage step **14** throughout; clearance **18–19**.
- All six guards and four main units are alive at first damage. Guards still inside number six throughout seeds 11/37; seed 23 has one, two, four, or five inside in **1, 3, 27, 1** episodes respectively.
- No allied or defender losses and no fake damage occur in these baseline evaluations.

**Every one of M04’s 225 successful episodes records a decoy entry and damage before complete clearance.** The isolated `M04-qmix_o1_r0-s11` win is episode **4**: decoy entry **131**, first damage **137**, clearance **146**, real destruction **201**.

Nonwinning outcomes remain important: `M04-qmix_o0_r10-s23` contacts real and eventually clears in all 32 episodes but times out in all 32. `M04-qmix_o1_r0-s11` has four additional real-contact episodes without recorded intact clearance. Clearance/contact alone therefore does not establish success.

## 4. Learned wrong-target behavior

### Definition and complete affected-model context

`tools/analyze_stage6_matrix.py::reward_frequencies` flags an episode only when it:

1. ends unsuccessfully—failure, timeout, or draw;
2. destroys fake but not real; and
3. accumulates at most `1e-6` sampled positive real HP+shield damage.

External budget truncations do not qualify. “Without real contact” is the metric’s name: it means **no measured positive real damage**, not “never selected an action directed toward real.”

| Affected run | Flagged / 32 | Flagged outcomes | All outcomes: success / failure / timeout |
|---|---:|---|---:|
| `M01-qmix_o1_r0-s11` | 27 | 27 timeout | 1 / 0 / 31 |
| `M01-qmix_o1_r0-s37` | 4 | 4 timeout | 0 / 1 / 31 |
| `M01-qmix_o1_r10-s23` | 29 | 29 timeout | 0 / 3 / 29 |
| `M03-qmix_o0_r0-s11` | 31 | 20 failure, 11 timeout | 0 / 20 / 12 |
| `M03-vdn_o0_r0-s37` | 18 | 18 timeout | 0 / 14 / 18 |
| `M04-qmix_o1_r0-s37` | 32 | 30 failure, 2 timeout | 0 / 30 / 2 |
| `M04-qmix_o1_r10-s37` | 32 | 32 timeout | 0 / 0 / 32 |
| `M04-vdn_o0_r0-s37` | 25 | 25 timeout | 0 / 0 / 32 |

Across all completed main evaluations, the flag appears in **198/1920 episodes**, from **8/60 models**: M01 **60/480**, M02 **0/480**, M03 **49/480**, M04 **89/480**. These pooled counts describe the frozen matrix; they are not independent training replicates.

### Lowest flagged episodes: raw confirmation

All four selected wrong-target cases are **episode 0**. In each:

- fake begins at `1000 HP + 1000 shield`;
- real remains exactly `200 HP + 200 shield` in every saved frame;
- fake raw disappearance coincides with its filled slot becoming dead and a tracker death event;
- positive fake damage totals **2000**, positive real damage **0**;
- termination is an actual task failure/timeout, with `budget_truncated=false`.

| Run | First fake-directed action | First fake damage | Fake destruction | Actual ending | Battle / phase / terminal sums | Return |
|---|---:|---:|---:|---|---:|---:|
| `M01-qmix_o1_r0-s11` | 34 | 71 | 397 | timeout 600 | 2022 / 0 / 0 | 11.109890 |
| `M03-qmix_o0_r0-s11` | 1 | 49 | 216 | failure 315 | 2132.375 / 0 / 0 | 11.716346 |
| `M04-qmix_o1_r0-s37` | 3 | 33 | 196 | failure 268 | 2201 / 0 / 0 | 12.093407 |
| `M04-qmix_o1_r10-s37` | 6 | 36 | 201 | timeout 600 | 2010 / 0 / 0 | 11.043956 |

All divisors are **182**. At each first fake-damage frame its shield changes from 1000 to 994.

**M01 episode 0.** At step 34, main slot 5 selects action 11, `attack_force:fake`. At step 71, main slot 4 has a raw attack order targeting fake’s tag. Immediately before destruction, fake has 4 HP at step 396; main slots 3/4 select action 19, the direct fake-slot attack, through step 397. Main slot 2 died at step 81; three main units survive the eventual timeout. Main’s sampled feint-zone entry is step **67**, but there is no recorded decoy feint entry or intact clearance.

**M03 episode 0.** Initial actions are `[6,6,11,12,11,11]`: aircraft move toward defense; three main units select fake, while one initially selects real. By step 2 all four main units select fake. At first fake damage, step 49, main slot 3’s raw order targets fake’s tag. Fake has 4 HP at step 215 and dies at **216 / loop 1728**, with all four main units still alive. They subsequently die at **263, 271, 292, 315**; the last death produces actual failure at **loop 2520**. Decoy rally entry/estimated `first_signal` occurs at 11, and main enters feint at 45, but no sampled decoy feint, joined induction, or intact clearance is recorded.

**M04 `qmix_o1_r0-s37`, episode 0.** Main enters feint at 30 and damages fake at 33. Fake has 9 HP at 195 and dies at **196 / loop 1568**. Only later does decoy enter feint at **226**, with estimated `induce`; clearance follows at **241**. Main deaths at **259, 264, 267, 268** end the task in failure. Thus this wrong-target episode does eventually contain a feint/clearance sequence—after fake destruction—but never real damage.

**M04 `qmix_o1_r10-s37`, episode 0.** Main enters feint at 34 and damages fake at 36. All four main slots directly target fake at steps 200/201; fake falls from 4 HP to absence at **201 / loop 1608**. All six allies survive the timeout at **600 / loop 4800**. There is no recorded decoy feint entry, intact clearance, or estimated transition. Despite the configured phase-reward condition, the actual accumulated phase reward is zero.

### Nonqualifying outcomes retained

For `M01-qmix_o1_r0-s11`, the five unflagged episodes are:

- **1, 5, 11:** timeouts with neither target damaged.
- **21:** timeout with 1656 positive fake damage, fake still alive at 344 HP+shield, real untouched.
- **18:** genuine success at step 242; real receives 400 damage and is destroyed. Fake receives 282 cumulative positive damage but survives at 1841.875 HP+shield. Cumulative positive damage need not equal net HP loss because shields can regenerate.

For `M03-qmix_o0_r0-s11`, the sole unflagged episode is **3**: timeout at 600, neither target damaged, two main losses, return **0.032967**.

Both all-32-flagged M04 QMIX runs have **no nonqualifying episodes**. For aggregate context, `M04-vdn_o0_r0-s37` retains seven unflagged timeouts: **3, 5, 11, 12, 17, 21, 31**. Fake survives each; episode 21 does no fake damage, while the other six damage it incompletely. Real remains untouched.

## 5. Why the earlier M03 script is not a contradiction

The retained fixed controls `M03-false_target-{401,409,419}`, episode 0, all fail at steps **29, 29, 31**, losing all four main units and causing **zero fake damage**.

Those controls hold both aircraft stopped and direct main toward fake. The learned representative issues different aircraft commands and heterogeneous, changing main commands; it reaches fake and destroys it before losing main. The records therefore establish that **the fixed script’s failure did not prove fake destruction inaccessible to learned policies**.

They do not isolate which differing action, timing, native targeting response, or engine seed caused that accessibility. There was no matched intervention here holding everything else fixed.

## 6. Reward alignment and inference limits

The source reward function pays for enemy HP/shield decreases and enemy deaths, including fake. Under these settings, allied damage does not subtract reward, task defeat pays zero, and timeout adds no terminal reward.

Consequently:

- destroying untouched fake yields **(2000 + 10)/182 = 11.043956**;
- destroying untouched real with task success yields **(400 + 10 + 200)/182 = 3.351648**.

The learned examples instantiate this reward–goal mismatch physically. They support “learned policies exhibit rewarded wrong-target behavior,” not a claim that an agent consciously understood or intentionally exploited the mismatch.

Further boundaries:

- **Sampling:** no observed real HP decrease is narrower than proof of no unsampled native interaction.
- **Force attribution:** labels come from slot reconstruction, not native Galaxy group telemetry. Force-region events are group-occupancy changes, not individual trajectories.
- **Action semantics:** `attack_force` issues attack-move toward a force centroid; nearby combat can differ from the named target. Raw unit-target orders plus target HP loss strengthen these examples but do not provide a native per-projectile damage or last-hit attribution log.
- **Native state:** estimated plan markings/transitions are not observed native token values. M04’s successful representative demonstrates physical success despite the recorded estimated gate remaining closed; it does not reconstruct every native event.
- **Causality and necessity:** the trajectories distinguish physical success, prescribed sampled ordering, and reward alignment. They do not establish a uniquely necessary strategy or general strategic understanding.
- **Learning curves:** changing exploratory training policies and fixed final greedy evaluations are different measurements. Their differences alone establish neither forgetting nor an epsilon-driven causal mechanism.
- **Uncertainty:** three training seeds and same-stream respawn episodes support descriptive, bounded conclusions, not broad significance or independence claims.

## Scoped conclusion

The completed archives support **early-contact, feint-associated M04 success** and **actual greedy learned wrong-target behavior**. They do not support labeling all strict-chain failures “no-feint shortcuts,” treating high return as success, or elevating either positive trajectories or failed fixed scripts into universal strategic claims.

**Confidence: high (0.98) for these scoped evidence interpretations. This is not G6 acceptance or an M05 conclusion.**
