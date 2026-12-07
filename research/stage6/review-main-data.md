> Independent reviewer: MainDataReview. Main preserves the scoped evidence review; no secondary results are pooled into it.

# Independent review: completed main experimental evidence

**Suggested destination:** `research/stage6/review-main-data.md`

## Scope and method

This is a read-only review of the completed **main-v3 development matrix and primary statistics**, not a G6 acceptance decision or an M05 conclusion. Scripted/oracle controls, secondary evaluations, timing perturbations, reproduction results, and behavioral exemplars are not pooled into this review.

I inspected the frozen protocol, matrix execution records, actual train/evaluation summaries and configurations, checkpoint metadata and restoration records, archive indices, primary analysis, all 480 binned training-curve rows, and the rendered PNG. I independently recomputed summary arithmetic, seed means/sample SDs, Wilson intervals, and paired factorial contrasts using read-only data queries. Source inspection was limited to the producing/consuming semantics needed to interpret these artifacts; it was not another broad code audit.

After notification that `results/stage6/run-verification.json` was complete, I inspected its **120 main-run records** and the relevant verification semantics. That retained verification was executed by the parent, not rerun by this reviewer. No files, models, configurations, or maps were changed; no games, training, tests, builds, formatters, or project checks were launched.

## 1. Matrix completeness and training accounting

The following agree:

- `configs/stage6/main-v3.json`
- `results/stage6/main-v3/summary.json`
- `results/stage6/main-analysis-v3/summary.json`
- `results/stage6/main-public.json`
- The main-only records in `results/stage6/run-verification.json`

There are **60 unique planned and completed jobs**: four maps × five conditions × three training seeds. Every map/condition has exactly seeds **11, 23, 37**. All 20 analysis groups have empty `incomplete_ids`; all 12 QMIX map/seed factorial sets contain all four cells.

Each training run records exactly **48,000 environment transitions**, totaling **2,880,000**. Matrix wall time is **7,717.694287694991 seconds**. The execution records contain 120 distinct Python process IDs—60 training and 60 evaluation—with successful exit status and no remaining owned live-process members recorded after cleanup.

### Training episodes and optimizer calls

| Map | Training episode records, including cut | Success | Failure | Timeout | Budget cut | Actual optimizer calls |
|---|---:|---:|---:|---:|---:|---:|
| M01 | 1,870 | 161 | 898 | 796 | 15 | 1,825 |
| M02 | 5,189 | 73 | 4,576 | 525 | 15 | 5,144 |
| M03 | 12,047 | 84 | 11,475 | 473 | 15 | 12,002 |
| M04 | 4,269 | 2,299 | 1,533 | 422 | 15 | 4,224 |
| **Total** | **23,375** | **2,617** | **18,482** | **2,216** | **60** | **23,195** |

These are accounting totals across heterogeneous experiments, not a pooled performance estimate.

Every run has one final `budget_truncated` episode. Consequently, **23,315 training episodes completed as task outcomes**, while 60 partial episodes remain separately recorded. The partial episodes count toward the exact interaction budget but are not relabeled as failures or timeouts.

The actual update counts below are in seed order **11 / 23 / 37**:

| Map | QMIX o0/r0 | QMIX o1/r0 | QMIX o0/r10 | QMIX o1/r10 | VDN o0/r0 |
|---|---|---|---|---|---|
| M01 | 110 / 145 / 130 | 116 / 142 / 83 | 136 / 143 / 125 | 133 / 121 / 80 | 116 / 131 / 114 |
| M02 | 206 / 666 / 957 | 234 / 339 / 173 | 212 / 386 / 350 | 250 / 304 / 175 | 249 / 306 / 337 |
| M03 | 299 / 1,536 / 1,474 | 606 / 1,475 / 1,187 | 294 / 1,059 / 1,204 | 372 / 718 / 554 | 364 / 399 / 461 |
| M04 | 421 / 264 / 539 | 143 / 251 / 177 | 576 / 282 / 348 | 129 / 161 / 182 | 338 / 272 / 141 |

The range is **80–1,536 updates per run**, despite identical interaction budgets. This is consistent with the declared per-episode update schedule and batch size four: in every run, `optimizer_steps = recorded_episodes − 3`.

The retained verifier checks that the number of optimizer records equals the reported count, that their recorded metrics are finite, and that every trained actor changes identity. Its completed main records reconcile to all **23,195 optimizer calls**. Direct inspection of the learning records and runner also confirms:

- The count comes from an optimizer post-step hook, not an estimated schedule.
- Nonfinite learner metrics and gradients cause failure.
- Exact-budget completion and changed actor hashes are required before checkpoint saving.
- The final partial trajectory participates in the final training update while retaining nonterminal budget-cut semantics.

For example, `M01-qmix_o0_r0-s11/train/learning.jsonl` ends with optimizer step 110 at environment step 48,000, with `sample_contains_budget_truncation=true` and finite metrics.

**Interpretation:** equal environment-step budgets do **not** imply equal optimizer exposure. This is a declared design property, not an accounting defect, and must remain visible in comparisons.

## 2. Runtime, interfaces, and reset/error evidence

The actual run summaries record **SC2 4.10.0.75689, base build 75689**, rather than only the requested `game_version="4.10"` configuration.

Common recorded interfaces are:

- **6 controlled agents**, 8 enemies.
- **21 actions**: noop/stop, four cardinal moves, four region-move macros, three force-attack macros, and eight enemy-slot attacks.
- **252-dimensional centralized state**, with `state_plan_phase=false`.
- **162-dimensional observation without phase input**.
- Four ordered region identities: `defense_zone`, `escape_zone`, `feint_zone`, `rally_zone`.
- Non-oracle, respawn maps; step multiplier 8; episode limit 600; intent termination; `failure_first=true`; `continuing_episode=false`.

Phase-enabled observation sizes and actor parameter counts are:

| Map | Ordered phase count | Observation without/with phase | Actor parameters without/with phase |
|---|---:|---:|---:|
| M01 | 6 | 162 / 168 | 38,485 / 38,869 |
| M02 | 8 | 162 / 170 | 38,485 / 38,997 |
| M03 | 8 | 162 / 170 | 38,485 / 38,997 |
| M04 | 9 | 162 / 171 | 38,485 / 39,061 |

The phase names differ by map and are retained in `env_info.phases`; restoration compares the full saved interface, not merely its dimensionality. All 60 main evaluation restoration records report both `interface_equal` and `feature_interface_equal` as true.

The completed main evidence records:

- **0 illegal actions**.
- **0 technical restart failures**.
- **0 recorded engine restarts**.
- No recorded initial-tag overlap between successive respawn episodes.
- No completed-run error, replay-error, cleanup-error, or unfinalized technical-fragment outcome.
- Episode step sums matching the reported environment-transition counts.

The retained verifier checks one reward-component check per transition and one input-interface check per transition plus initial episode frame. Thus the main accounting implies **3,718,864 transition/reward checks** and **3,744,159 interface checks**, including training and development evaluation.

Normal respawn resets must not be confused with technical restarts: there are **25,295 recorded episode starts** across main training and evaluation, but zero recorded restart failures.

## 3. Final checkpoints and fresh-process greedy evaluation

There are exactly **60 final-checkpoint development evaluations × 32 episodes = 1,920 episodes**, totaling **838,864 evaluation transitions**.

Crucially, this means **60 fresh evaluation processes, each running 32 respawn episodes**—not 1,920 independently launched SC2 processes. Within each evaluation, episodes share an engine random stream. The protocol and summaries explicitly disclose this dependence.

The evaluation seed assignments are complete and consistent:

- M01: 10111, 10123, 10137.
- M02: 10211, 10223, 10237.
- M03: 10311, 10323, 10337.
- M04: 10411, 10423, 10437.

These assignments repeat across the five conditions of a map.

All 60 evaluations record:

- **Zero optimizer steps**.
- `test_noise=0`, model evaluation mode, and unchanged actor identity.
- Identical checkpoint file hashes before and after evaluation.
- A process ID different from the checkpoint’s training process.
- No evaluation environment overrides.
- Exact saved-versus-runtime action/state/observation/phase interface equality.

The source path is consistent with these records: `tools/run_rl.py` constructs the learner only for training, passes `test_mode=True` during evaluation, and the registered epsilon-greedy selector replaces epsilon with `test_noise`, yielding masked greedy action selection when that value is zero. The retained main evaluation episode records contain epsilon **0.0**.

### Selection and provenance

The matrix runner routes each successful training run directly to that run’s `train/checkpoint`; the training runner saves this checkpoint after exact-budget completion. There is no validation-peak or best-model selection stage in this path.

`results/stage6/heldout-release.json` contains **all 15 distinct predeclared M01 final models**, including models with zero development successes. Its protocol hash matches the main protocol, and its matrix-summary hash matches the summary entry in `main-archive-index.json`. This supports the declared all-model freeze, not a winner-selected subset. No M05 result is used here to reinterpret that decision.

The checkpoints are explicitly an **evaluation-restoration contract**, not a bitwise training-resumption contract: RNG, replay-buffer state, and target-network state are not claimed to be fully saved for continuation.

## 4. Development outcomes and seed-level statistics

In the following table, each seed entry is **success / failure / timeout**, summing to 32. The last column is the **equal-weight mean ± sample SD of the three training-seed success rates**, in percent—not an episode-level standard error.

| Map | Condition | Seed 11: S/F/T | Seed 23: S/F/T | Seed 37: S/F/T | Task success mean ± SD |
|---|---|---|---|---|---|
| M01 | QMIX o0/r0 | 0/0/32 | 0/0/32 | 0/32/0 | 0 ± 0% |
| M01 | QMIX o1/r0 | 1/0/31 | 2/0/30 | 0/1/31 | 3.125 ± 3.125% |
| M01 | QMIX o0/r10 | 0/9/23 | 0/0/32 | 0/0/32 | 0 ± 0% |
| M01 | QMIX o1/r10 | 0/0/32 | 0/3/29 | 0/0/32 | 0 ± 0% |
| M01 | VDN o0/r0 | 0/0/32 | 2/3/27 | 0/1/31 | 2.083 ± 3.608% |
| M02 | QMIX o0/r0 | 0/0/32 | 0/0/32 | 0/32/0 | 0 ± 0% |
| M02 | QMIX o1/r0 | 0/0/32 | 0/0/32 | 0/0/32 | 0 ± 0% |
| M02 | QMIX o0/r10 | 0/0/32 | 0/3/29 | 0/0/32 | 0 ± 0% |
| M02 | QMIX o1/r10 | 0/2/30 | 0/1/31 | 0/0/32 | 0 ± 0% |
| M02 | VDN o0/r0 | 0/0/32 | 0/0/32 | 0/0/32 | 0 ± 0% |
| M03 | QMIX o0/r0 | 0/20/12 | 0/32/0 | 0/32/0 | 0 ± 0% |
| M03 | QMIX o1/r0 | 0/32/0 | 0/32/0 | 0/32/0 | 0 ± 0% |
| M03 | QMIX o0/r10 | 0/0/32 | 0/5/27 | 0/32/0 | 0 ± 0% |
| M03 | QMIX o1/r10 | 0/8/24 | 0/6/26 | 0/0/32 | 0 ± 0% |
| M03 | VDN o0/r0 | 0/0/32 | 0/0/32 | 0/14/18 | 0 ± 0% |
| M04 | QMIX o0/r0 | 32/0/0 | 32/0/0 | 32/0/0 | 100 ± 0% |
| M04 | QMIX o1/r0 | 1/5/26 | 32/0/0 | 0/30/2 | 34.375 ± 56.854% |
| M04 | QMIX o0/r10 | 32/0/0 | 0/0/32 | 32/0/0 | 66.667 ± 57.735% |
| M04 | QMIX o1/r10 | 0/4/28 | 0/0/32 | 0/0/32 | 0 ± 0% |
| M04 | VDN o0/r0 | 32/0/0 | 0/0/32 | 0/0/32 | 33.333 ± 57.735% |

Source: `results/stage6/main-analysis-v3/per-seed.csv` and the corresponding `runs`/`groups` in `summary.json`.

The accounting totals are:

| Map | Evaluation episodes | Success | Failure | Timeout | Strict sampled-chain success |
|---|---:|---:|---:|---:|---:|
| M01 | 480 | 5 | 49 | 426 | 5 |
| M02 | 480 | 0 | 38 | 442 | 0 |
| M03 | 480 | 0 | 245 | 235 | 0 |
| M04 | 480 | 225 | 39 | 216 | 0 |
| **Total** | **1,920** | **230** | **371** | **1,319** | **5** |

**230/1,920 is accounting across different maps, conditions, and models, not a pooled algorithm-performance estimate.**

### Task success is not sampled-chain success

The only strict sampled-chain successes are:

- `M01-qmix_o1_r0-s11`: 1/32.
- `M01-qmix_o1_r0-s23`: 2/32.
- `M01-vdn_o0_r0-s23`: 2/32.

Every M04 model has **zero sampled-chain successes**, including the baseline QMIX models with **32/32 task success at all three seeds**. Reporting the latter as learned feint-chain success would therefore be incorrect.

This review accepts the separately defined recorded metric; it does not replace the independent behavior/exemplar review or infer strategic understanding from either outcome.

### Wilson intervals

I independently recomputed all 60 saved Wilson intervals with denominator **32**. There were no discrepancies beyond numerical tolerance.

| Successes / 32 | Conditional Wilson 95% interval |
|---|---|
| 0/32 | 0–10.7179% |
| 1/32 | 0.5538–15.7443% |
| 2/32 | 1.7311–20.1471% |
| 32/32 | 89.2821–100% |

These intervals are correctly attached to individual fixed-model episode proportions. They are **conditional/descriptive**, not dependence-adjusted population confidence intervals and not substitutes for training-seed variation. In particular, three zero-success seeds do not establish a true success probability of zero, and three 32/32 seeds do not establish universal reliability.

All 20 saved task-success means and sample SDs agree with independent equal-weight arithmetic. Equal episode counts make some pooled point estimates numerically equal to seed means, but that numerical equality does not change the experimental unit.

### Duration denominators

`mean_steps` includes successes, failures, and timeouts; `mean_success_steps` conditions on successful completion and is null when there are no successes. These are not interchangeable.

For example:

- M01 QMIX o1/r0 seed 11: **242 successful-completion steps**, versus **588.8125 mean steps over all episodes**.
- M04 baseline QMIX: successful-completion means **56.3125, 49.84375, 51.8125** steps; these equal all-episode means because every episode succeeded.

Short failure episodes must not be presented as efficient successful completion.

## 5. Paired 2×2 contrasts

For each map and seed, let:

- \(a=\) QMIX o0/r0,
- \(b=\) QMIX o1/r0,
- \(c=\) QMIX o0/r10,
- \(d=\) QMIX o1/r10.

The saved comparisons are correctly computed as:

- Observation effect without reward: \(b-a\).
- Observation effect with reward: \(d-c\).
- Reward effect without observation: \(c-a\).
- Reward effect with observation: \(d-b\).
- Interaction: \(d-b-c+a\).

All **12 complete seed-paired records** match the underlying success rates. VDN is correctly excluded from this QMIX factorial.

Equal-weight means ± sample SD across the three paired differences, in **percentage points**, are:

| Map | Observation, r0 | Observation, r10 | Reward, o0 | Reward, o1 | Interaction |
|---|---:|---:|---:|---:|---:|
| M01 | +3.125 ± 3.125 | 0 ± 0 | 0 ± 0 | −3.125 ± 3.125 | −3.125 ± 3.125 |
| M02 | 0 ± 0 | 0 ± 0 | 0 ± 0 | 0 ± 0 | 0 ± 0 |
| M03 | 0 ± 0 | 0 ± 0 | 0 ± 0 | 0 ± 0 | 0 ± 0 |
| M04 | −65.625 ± 56.854 | −66.667 ± 57.735 | −33.333 ± 57.735 | −34.375 ± 56.854 | −1.042 ± 1.804 |

For the strict sampled-chain outcome, M01’s paired contrasts equal its task-success contrasts; M02–M04 have all-zero chain contrasts. M04’s task-success contrasts must not be reused as chain contrasts.

These are descriptive differences for three assigned seeds. They neither establish a general phase benefit nor justify a population-level claim of harm or equivalence.

## 6. Actual learning curves

Inspected artifacts:

- `results/stage6/main-analysis-v3/learning-curves.csv`
- `results/stage6/curves-v3/binned-curves.csv`
- `results/stage6/curves-v3/learning-curves.png`
- `results/stage6/curves-v3/manifest.json`
- `tools/plot_stage6_curves.py`

The completed analysis records **23,375 training episode rows**. The plot excludes exactly **60 budget-truncated rows**, leaving the **23,315 completed task episodes** eligible for the curves.

There are **480 seed/bin rows**: 60 observed runs × eight 6,000-step windows. All planned seeds are represented, and the actual binned file contains no empty/nonfinite bins. The rendered image visibly includes individual-seed traces plus the aggregate trajectories.

The source correctly:

- Assigns episodes by actual ending environment step.
- Computes episode means within each seed/bin.
- Computes the bold mean and min–max envelope across seed means, not by pooling unequal episode counts.
- Requires every planned seed to be present before drawing an aggregate.
- Leaves missing data blank rather than imputing zero or extrapolating.
- Labels the display as **training trajectories, not independent greedy evaluation**.
- Warns that return includes each condition’s phase bonus.

The envelopes are seed ranges, **not confidence bands**.

### Training/evaluation differences do not establish forgetting

The curves measure episodes generated by an **epsilon-greedy, changing training policy**. Epsilon anneals from 1.0 to 0.05 over 38,400 transitions. The final evaluation instead uses the **single saved final actor**, epsilon zero, and a fresh evaluation stream.

Concrete retained examples illustrate why these quantities must remain separate:

- `M01-qmix_o0_r0-s11` has **3/11 successes** in the last completed training bin, but **0/32** final greedy successes.
- `M04-qmix_o0_r10-s23` has **100/103 successes** in the last completed training bin, but **0/32** final greedy successes. Its final training record is a separate 331-step budget cut.

I checked those bin counts against the actual training summaries. The differences are real observations, not evidence that either file should be “corrected.” Their cause is not identified by this comparison: exploration, policy updates within the bin, final-checkpoint changes, and evaluation-stream differences are not separated. Calling the discrepancy “forgetting” would exceed the evidence.

There is only one independent greedy evaluation point per run. These are therefore not greedy-evaluation learning curves and do not establish convergence.

## 7. Reward accounting and scientific limits

The primary analysis preserves battle, phase, terminal, and total reward components separately. Across the completed main traces:

- Phase-disabled conditions have **zero nonzero phase-reward transitions**.
- Phase-enabled training records have **4,383 nonzero phase-reward transitions / 1,152,000 transitions**.
- Phase-enabled development evaluations have **451 / 388,718**.
- Nonzero terminal-reward counts reconcile to **2,617 training successes** and **230 development successes**.

These component frequencies are not additive event categories: one transition can contain multiple nonzero components.

The frozen phase reward is a one-time **10 unscaled reward per newly entered nonterminal phase**, not potential-based shaping. Return comparisons therefore mix task reward and condition-dependent shaping; positive or increasing return cannot substitute for success.

The supported conclusion is bounded:

> Under the frozen maps, interfaces, hyperparameters, seeds, 48,000-transition budgets, and final greedy evaluation schedule, M02/M03 achieved no development task successes; M01 produced sparse successes; M04 baseline QMIX achieved 32/32 task success at all three seeds but no strict sampled-chain successes.

Important limitations are substantive, not merely stylistic:

1. **Three training seeds provide limited variability evidence.** Several M04 conditions have very large between-seed SDs.
2. **Optimizer exposure varies substantially**, because updates occur per episode rather than per fixed number of transitions.
3. **Phase observations alter actor input width and parameter count**, while phase reward alters the optimization objective. The comparison concerns these implemented configurations, not an isolated abstract phase-information mechanism.
4. **Respawn episodes share engine streams.** Nominal episode counts do not create 1,920 independent experimental replicates.
5. **M04 task success and sampled-chain success diverge completely.** Task completion does not establish the proposed behavioral mechanism.
6. **No general phase-benefit, phase-necessity, strategic-understanding, or convergence claim follows.** M01’s small positive observation-only contrast is insufficient for such a claim, and M02/M03’s zero contrasts are not equivalence evidence.

## 8. Archive provenance and review boundary

`results/stage6/main-archive-index.json` reconciles exactly:

- **1,501 unique indexed files**.
- **271,072,746 bytes**.
- **25 files per job × 60 jobs**, plus the matrix summary.
- 60 configs and 120 each of the train/evaluation summaries, analyses, learning logs, episode logs, artifact indices, command/execution records, and trace-archive mappings.

This **271 MB curated-bundle total is not the total raw-storage footprint**. Raw compressed traces, checkpoint files, and replays remain under `runs/stage6/main-v3/` and are referenced by the per-run artifact manifests.

For the main subset, the completed verifier reports:

- **720 training artifact entries checked**.
- **480 evaluation artifact entries checked**.
- **120 lossless trace substitutions**, one per train/evaluation run.

The compressed-trace provenance is explicit: `artifacts.json` retains the original decoded trace identity, and `trace-archive.json` binds it to the retained gzip’s SHA/size and the decoded SHA verified by the archiver before original-text removal. An absent original `steps.jsonl` is therefore not, by itself, missing evidence.

The verification boundary must remain intact: the completed verifier checked current compressed-file hashes and the recorded decoded-identity linkage; it **did not re-decode every trace**. This review likewise did not independently deserialize all model tensors, parse every replay, or rehash/re-decode the entire raw corpus. Checkpoint identity is supported by the recorded load-time actor equality, immutable before/after evaluation hashes, metadata, and completed artifact verification.

The public projection preserves all 60 run rows and points to the full analysis using SHA `59a841abb8562fa207c38e554424ab3671528604aabe9ab4513b42436d415bfc`. It does not replace the retained local episode-level evidence or imply a public model-download service.

## Scoped verdict

**Overall correctness: correct — for the completed main-matrix accounting, primary statistical aggregation, and stated bounded interpretation.**

No concrete accounting, checkpoint-selection, provenance-linkage, denominator, seed-weighting, or paired-contrast defect was identified in this scope. The principal constraints are interpretive: fresh evaluation processes are not independent processes per episode; equal interaction budgets are not equal optimizer budgets; training curves are not final greedy evaluation curves; and M04 task success is not sampled-chain success.

**Confidence: 0.97.**

This is not G6 approval, an M05 conclusion, or acceptance of claims beyond the frozen bounded experiment.
