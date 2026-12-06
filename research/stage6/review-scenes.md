> Independent reviewer: SceneReview. Main persists the original review; the prose correction is recorded separately and no saved aggregate is redefined.

# Independent G6 scenes/oracle mechanism review

**Scope:** The 105-episode scripted development matrix, the 12-episode oracle development control, their runners, physical analyzer, protocols, and retained evidence. This is **not stage-wide approval**, learned-performance approval, or an M05 release.

**Method:** Read-only source inspection and arithmetic/decoding of existing artifacts. No files were changed; no new games, tests, builds, linters, formatters, or Git commands were run.

## Finding

### [P2] Distinguish conditional co-occurrence from post-clearance first contact

- **File:** `research/stage6/scenes.md`
- **Lines:** 98–98
- **Priority:** 2
- **Confidence:** 1.00

The paragraph describes “subsequent first-hit conditional on clearance” and gives the corresponding M04 rate as 3/12, but `tools/run_interventions.py:349–351` counts episodes containing both events without requiring clearance to precede first contact. In `M04-random-419`, zero-based episode 1 first damages real at step 51 while all six defenders remain inside coverage; intact clearance occurs at step 56 (`results/stage6/scenes/attempt01/M04-random-419/metrics.json:151–167`). Therefore **3/12 is the conditional episode-co-occurrence rate, whereas first contact at or after clearance is 2/12**. Correct the prose to distinguish these quantities; retain the existing aggregate as an unordered conditional rather than silently changing its definition.

This is a scientific interpretation mismatch, not an arithmetic error in the saved aggregate. The affected episode already correctly records `hit_after_intact_clearance: false`.

## 1. Scene accounting and provenance

The following independently reconcile:

| Item | Reconciled result |
|---|---:|
| Engine streams | 69 |
| Completed episodes | 105 |
| Success / failure / task timeout | 27 / 66 / 12 |
| Real transitions | 17,073 |
| Initial frames | 105 |
| JSON trace frames / decoded protobuf observations | 17,178 / 17,178 |
| Reward-component recombination checks | 17,073 |
| Maximum recombination error | 0.0 |
| Recorded legal agent-action selections | 102,438 |
| Cumulative scene replays | 69 |
| Technical restarts / replay-save errors | 0 / 0 |
| Indexed raw files | 400 |
| Indexed raw bytes | 238,415,570 |

Evidence: `results/stage6/scenes/attempt01/{protocol,execution,raw-hashes}.json`, all curated stream summaries/metrics, and corresponding raw archives.

Specific reconciliation performed:

- Every raw-index file exists with its recorded size and SHA-256; the index covers the actual raw-file inventory.
- Raw and curated stream summaries agree.
- Every requested map/policy/seed stream exists, with the prescribed episode count and completed attempts.
- All 105 policy RNG seeds match the registered formula.
- Every episode’s loop interval equals eight times its transition count. Recorded initial-tag overlap with the preceding respawn is empty.
- All scene streams report **4.10.0.75689 / Base75689**.
- All 17,178 length-prefixed protobuf messages decode and align with their JSON frames. Recorded unit tags, positions, HP/shields, orders, and game loops match the corresponding protobuf fields.
- Original development map/spec bytes match the manifest hashes used by the streams.
- The archived executed intervention source is `999fe94f0449357a5483493e20fd08bb71e7f883561bb550d9cf157b000779b0`. Its differences from the inspected current runner are confined to the held-out authorization cutover and associated protocol field. Current configuration differs from executed configuration only by removal of `allow_held_out`.
- The inspected analyzer and scene snapshot recorder match their executed archived versions.

I also decoded the **69 scene and 12 oracle replay archives**. All report the expected SC2 build, and every replay’s elapsed-loop count exactly equals its stream’s final recorded loop. Requested seeds are present in replay user-initial-data `m_randomSeed`. The separate replay field `m_randomValue` is not the requested seed.

The parent’s seed501 instrumentation reconstruction is **not included** in these counts.

## 2. Policy implementation and consuming-side dispatch

### Random

The executed random branch samples `rng.choice(np.flatnonzero(mask))` separately for each agent on every transition, before any role, follower, or intervention-fact decision branch.

Using only the saved RNG seeds and masks, I reconstructed all **59,772 random action selections over 9,962 transitions**; every selection matches the archive.

The runner calculates physical facts outside the policy branch for recording purposes, but the random branch does not use them. It does not instantiate PlanFollower or inspect plan phases for its decisions.

The consuming environment’s mask and action dispatch were inspected: macro region actions become movement commands; force actions become attack commands directed toward the selected force; dead-slot noop is handled explicitly. The selected action values are not silently discarded. This supports the stated interpretation: **uniform legal semantic-macro-action exploration**, not raw-unit random walking.

### M03 single-signal assault

All three runs match the prescribed active intervention:

- One decoy rally entry.
- Zero relay escape entries.
- One decoy feint entry.
- Sampled feint stimulation at step **19**.
- Main attack release at action **52**, after the specified 32 observed transitions.
- First real damage at step **61**, with all six defenders still inside coverage and all four main units alive.
- No intact clearance or real destruction.
- Four main losses; failures at steps **77, 77, 76**.

The archived actions match the override rules throughout. This is not merely PlanFollower stalled at the join. The estimated second-signal input and strike phase remain unadvanced, consistently with the report.

The bounded conclusion is supported: this particular single-signal stimulation/assault policy failed in the fixed window. No universal single-signal impossibility follows.

### M04 matched physical-clear interventions

Both policies implement the same latched main-release condition: all original defender tags alive and none inside coverage.

Across all six episodes:

- Clearance: step **17**.
- Main release: action **18**.
- First real damage: step **31**.
- First-hit state: six living defenders outside coverage; four main units alive.
- Main losses: zero.
- Strict sampled chain: true.

The matched control has **three feint entries and three rally returns** per episode. Single-feint has **one of each**. Control finishes at step64; single-feint finishes at steps63/64/64.

For single-feint, the saved estimates retain `signals.max = 1`, `budget.min = 2`, marked `wait_strike`, and zero `strike`/`win`, while raw physical objective destruction succeeds. The reported distinction between a weighted plan gate and an external-action barrier is supported.

## 3. Early-main and wrong-target results

### Early main

The **nine early-main wins all fail the strict sampled chain**:

- M01: first hit42 precedes clearance46/46/47; 4/4/5 defenders remain inside at first hit.
- M03: first hit10 occurs with all six defenders inside; eventual winners lose 1/2/2 main units.
- M04: first hit14 precedes clearance17, with all six defenders inside at first hit.
- M02: all three episodes fail with four main losses and no feint entry.

These are correctly separated from the 12 plan episodes and six M04 matched-intervention episodes that pass the chain.

### H05 false-target counterexamples

The six M01/M04 false-target episodes reconcile to:

- Fake destroyed, with **2000 positive HP-plus-shield damage** each.
- No real hit or destruction.
- Timeout at step600.
- Battle total2010, terminal total0, divisor182.
- Return approximately **11.043956**, versus **3.351648** for each successful plan episode.
- Fake destruction at step188 on M01 and step197 on M04.

The remaining false-target outcomes are retained:

- M02 seeds401/419 fail.
- M02 seed409 times out with1696 positive fake damage, no destruction, three main losses, and return9.516484.
- All three M03 episodes fail without fake damage.

Thus there are **six fake-destruction counterexamples**, not universal accessibility across all false-target runs. The additional M02 high-return timeout is explicitly distinguished. The report appropriately makes **no learned-exploitation claim**.

## 4. Metrics, denominators, and uncertainty

Independent recomputation from raw traces agrees with the curated per-episode physical metrics, event counts, marking ranges, rewards, component totals, outcomes, and aggregate fractions.

Random-policy reward counts reconcile:

| Map | Nonzero battle-reward transitions |
|---|---:|
| M01 | 111 / 5,981 |
| M02 | 41 / 846 |
| M03 | 183 / 961 |
| M04 | 98 / 2,174 |
| **Total** | **433 / 9,962** |

Phase and terminal reward are each nonzero in **0/9,962** random transitions. Phase reward is zero by configuration, not evidence that no phases were entered.

Other denominator conclusions:

- Each random map has 12 completed episodes.
- Task failures and timeouts remain in episode denominators.
- Initial frames are excluded from reward-transition denominators.
- Conditional denominators select episodes with the conditioning event.
- Undefined 0/0 aggregate conditions retain null fraction and null interval.
- Saved Wilson intervals reproduce the declared calculation.
- Same-stream respawns and temporally correlated steps are explicitly acknowledged; the intervals are not presented as dependence-adjusted inference.

**Required qualification:** Conditional co-occurrence does not establish event order. The single finding above concerns the prose’s failure to preserve that distinction.

## 5. Oracle control

The oracle evidence separately reconciles to:

| Map | Episode steps, seeds401/409/419 | Successes |
|---|---|---:|
| M01 | 108 / 108 / 108 | 3 |
| M02 | 98 / 98 / 99 | 3 |
| M03 | 75 / 77 / 75 | 3 |
| M04 | 66 / 66 / 66 | 3 |
| **Total** | **1,044 transitions** | **12** |

- **1,056 observations** equal one initial observation plus every transition.
- Recorded controller counts total **1,044 `step` and 1,056 `observe` calls**.
- `actions`, `act`, and `debug` counts are zero. Their absent serialized keys represent zero-valued Counter entries, not missing positive-coverage evidence.
- Profiling covers the actual controller method bodies; the runner requires positive stepping/observation coverage before accepting zero forbidden calls.
- The 12 decoded oracle replays contain **no `SCmdEvent` player-command events**, corroborating the control separation.
- All60 indexed oracle files match their hashes and sizes.
- Derived oracle source bytes match the frozen original sources. Map/spec hashes reconcile.
- The inspected oracle runner matches the recorded executed runner hash.

I independently reconstructed each diagnostic reward from saved enemy-health changes, death bonuses, and the terminal bonus. Every oracle episode has battle total410 and terminal total200, divided by182. These values are correctly labeled **diagnostic reconstruction without `Env.step`**, not returned training-environment reward.

The fresh-game reset difference and privileged Galaxy control are explicit. No information-matched or learned-performance ranking is justified.

An important preserved distinction: **all12 oracle episodes physically succeed, but only the six M01/M02 episodes pass the strict sampled feint chain**. M03/M04 have no sampled decoy feint-entry event, so their saved strict-chain flags remain false despite clearance-before-hit and physical success. This is not evidence that no native event occurred between samples, and the reviewed artifacts do not claim otherwise.

## Scoped verdict

**Overall correctness: incorrect** — one evidence-backed reporting correction is required for the M04 conditional first-contact interpretation. Otherwise, the executed scene interventions, 105-episode accounting, reward checks, archived physical metrics, and separate 12-episode oracle-control evidence reconcile.

**Confidence: 0.99.**

No additional cases are needed to resolve the finding: the saved episode already establishes the ordering. This verdict does not approve the broader G6 learning experiment or authorize or infer anything about M05.
