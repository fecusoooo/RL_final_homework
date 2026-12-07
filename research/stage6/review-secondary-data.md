# Secondary data and reproducibility closure review

**Suggested persistence path:** `research/stage6/review-secondary-data.md`  
**Findings:** None within this review’s scope.  
**Overall correctness:** correct — bounded secondary-data/provenance verdict.  
**Confidence:** 0.97.

The retained evidence reconciles the complete 35-case secondary schedule, frozen model identities, separate episode denominators, fixed-model reproduction, and script/oracle controls. The relevant claims in `research/stage6/results.md` accurately acknowledge seed instability and timing confounds. This is not approval of training convergence, general strategic understanding, or the stage-wide G6 gate.

## 1. Exact membership and release ordering

The following files agree on the evaluated population:

- `configs/stage6/main-v3.json`
- `results/stage6/heldout-release.json`
- `results/stage6/evaluation-v3/protocol.json`
- `results/stage6/evaluation-v3/summary.json`
- `results/stage6/evaluation-analysis-v3/summary.json`
- `results/stage6/evaluation-public.json`

The source-model set is exactly:

`M01-{qmix_o0_r0,qmix_o1_r0,qmix_o0_r10,qmix_o1_r10,vdn_o0_r0}-s{11,23,37}`

Every member is included, not merely successful development models.

| Case family | Exact membership | Cases | Episodes |
|---|---|---:|---:|
| Held-out | `held_out-` followed by each of the 15 model IDs | 15 | 15 × 32 = 480 |
| Timing | `timing-` followed by each of the same 15 IDs | 15 | 15 × 16 = 240 |
| Reproduction | `fixed-reproduction`, source `M01-qmix_o0_r0-s11` | 1 | 32 |
| Scripts | `M05-scripts`, containing 15 policy/engine-seed streams | 1 | 24 |
| Oracle | `M05-oracle-401`, `M05-oracle-409`, `M05-oracle-419` | 3 | 3 |
| **Case count** | | **35** | Separate protocols |

All 35 execution records are completed, with successful exit records and no recorded interruption. The 31 rows in the secondary analysis/public projection are **model-evaluation cases**, not 31 separately trained models; the four script/oracle case records are retained separately.

The official release was recorded at **00:46:52.039970 UTC**. The first held-out learned evaluation started at **00:46:54.015494 UTC**. Script execution began at **01:04:44.805937 UTC**, and the three oracle runs began after **01:06:20 UTC**.

The release binds:

- frozen main configuration SHA;
- completed 60-job matrix summary SHA;
- all four files of each of the 15 final M01 checkpoints: `agent.th`, `mixer.th`, `opt.th`, and `metadata.json`.

The recorded identities agree with the restore records. The consuming gate in `tools/stage6_release.py` checks complete membership, completed matrix status, full training configuration, training-map/source/spec provenance, seed, and exact 48,000-step checkpoint budget. It contains no score-dependent model-selection branch.

This supports release-before-new-secondary-execution for this batch. It does not imply M05 had never been observed historically: the separate G3 map-construction/acceptance evidence remains explicitly referenced.

## 2. Map, phase, action, state, and frozen-weight identity

The local learned-evaluation summaries consistently record:

- real SC2 **4.10.0.75689**;
- `oracle=false`;
- six agents, 21 actions, state dimension 252;
- observation dimension 162 without phase and 168 with phase;
- zero optimizer steps, illegal actions, and restart failures;
- unchanged actor and checkpoint files;
- evaluation-mode actor at completion.

The target-map identities are distinct and correctly assigned:

| Target | Map SHA-256 | Spec SHA-256 |
|---|---|---|
| M01 timing/reproduction | `b34c0c33d99f4e704c515b8418155ee19495b10530f6f1667cf49274bf6857f7` | `9ff0c5c62d3e877a3db6a2766f19ce7bfa66d360418d5c48b11140a76b9f68b6` |
| M05 learned/scripts | `45a94dc2a056452440fa743b14ad6e0f622f0b4e682e9d6b4d45702a8d4fb11f` | `8e42dd73e28b035523c1120673ac66f969fd943f33f21a2797186192aa47c2c1` |

Feature identity is more than dimension equality. The checkpoint interface and secondary summaries preserve:

- ordered phases: `feint`, `observe`, `strike`, `win`, `fail_watch`, `loss`;
- ordered regions: `defense_zone`, `escape_zone`, `feint_zone`, `rally_zone`;
- ordered unit families and agent/enemy feature definitions;
- state components `[54,72,126]`;
- ordered action semantics: noop/stop, four movement directions, four region moves, three force attacks, and eight enemy-slot attacks.

`tools/run_rl.py:253–280` compares the complete saved interface with the actual interface before loading the actor. Timing permits the declared episode-limit change only. Consequently, timing’s `interface_equal=false` alongside `feature_interface_equal=true` is expected, not an unexplained mismatch.

The same source’s evaluation branch creates no `NQLearner`; optimizer creation and training calls are confined to training mode. All 31 recorded restores show matching before/after checkpoint hashes, unchanged actor parameters, zero test noise, and fresh evaluation PIDs.

The retained `results/stage6/run-verification.json` additionally records successful contracts for these 31 secondary evaluations within its 151 learning-run records. I inspected that existing result and its consumer assertions; I did not rerun it.

## 3. Denominators and outcomes

The per-case summaries, analysis, public projection, and `results/stage6/evaluation-analysis-v3/per-seed.csv` reconcile to:

| Protocol | Evaluations | Episodes | Success | Failure | Timeout | Sampled-chain successes |
|---|---:|---:|---:|---:|---:|---:|
| M05 held-out | 15 | **480** | **33** | **104** | **343** | 33 |
| M01 timing | 15 | **240** | **19** | **22** | **199** | 19 |
| Fixed reproduction | 1 | **32** | **0** | **0** | **32** | 0 |

These counts are not pooled into an algorithm-performance estimate. `evaluation-public.json` also contains a plainly labelled accounting-only total across different conditions, but supplies separate accounting for all three protocols and an explicit reproduction warning.

The aggregation consumer derives outcomes from the individual episode records, rather than merely trusting a precomputed outcome dictionary: `tools/analyze_stage6_matrix.py:108–140`.

Successful episodes are confined to the following models:

| Source condition | M05 successes, seeds 11 / 23 / 37, each out of 32 | Timing successes, seeds 11 / 23 / 37, each out of 16 |
|---|---:|---:|
| QMIX baseline | 0 / 0 / 0 | 0 / 0 / 0 |
| QMIX obs-only | 0 / 0 / 0 | 0 / 15 / 0 |
| QMIX reward-only | 0 / 0 / 0 | 0 / 0 / 0 |
| QMIX both | **31 / 0 / 0** | 0 / 0 / 0 |
| VDN baseline | 0 / 2 / 0 | 0 / 4 / 0 |

The complete local physical analyses for those four successful evaluation cases account for all 33 held-out and 19 timing successes, with their recorded sampled-chain flags.

## 4. Rare M05 result and timing interpretation

### M05

The 31/32 result belongs specifically to `held_out-M01-qmix_o1_r10-s11`. Seeds 23 and 37 of the same condition each produced 0/32.

The analysis records the across-training-seed rates as:

- `(0.96875, 0, 0)`;
- mean **0.3229166667**;
- sample SD **0.5593080733**.

Thus the reported **32.29% mean and 55.93-percentage-point SD** are correct. The corresponding primary M01 evaluation was 0/32, with the same actor identity.

`research/stage6/results.md`, section 5, explicitly rejects using the isolated 31/32 model as evidence of stable generalization. It also avoids claiming that the model first mastered M01 and then retained that mastery on M05. No corrective finding is warranted.

### Timing

Timing changes all of the following relative to primary M01 evaluation:

| Property | Primary | Timing |
|---|---|---|
| Decision interval | 8 | 12 |
| Episode limit | 600 | 400 |
| Nominal raw-loop cap | 4,800 | 4,800 |
| Engine evaluation seed | `10100 + train_seed` | `30100 + train_seed` |
| Episodes per model | 32 | 16 |

Section 5 explicitly identifies the changed seeds and episode counts and says this is **not a matched-random-stream, single-factor causal experiment**. In particular, it does not attribute the 15/16 result solely to the decision interval.

That language appropriately bounds the evidence. Equal nominal raw-loop caps do not establish identical trajectories, information, random streams, or Galaxy-time equivalence.

## 5. Fixed-model reproduction

The reproduction model and seed were declared in advance:

- model: `M01-qmix_o0_r0-s11`;
- evaluation seed: **10111**;
- episodes: **32**.

The recorded comparison is supported by the original and repeated local summaries:

- original PID **1583515**, repeated PID **1672304**;
- identical actor identity;
- identical 32-episode outcome and step sequences;
- all episodes timeout at 600 steps;
- identical per-episode rewards;
- maximum absolute return difference **0**.

The original physical-metric reconstruction is separate from comparing the new evaluation. In `tools/analyze_stage6_evaluation.py:46–62`, the analyzer reopens the **original primary raw directory**, invokes `analyze_run` on that directory, and compares reconstructed episodes and input hashes with the original analysis. It then compares the original and new evaluation summaries.

The retained original analysis and archive records agree on decoded trace SHA:

`b67796aa2eac5f0e115495ba9421196fb33c6fe78e6c6c3205a66f61a5e3bdc2`

The reproduction archive records the same decoded trace identity. The two replay-file hashes differ, so this evidence should not be described as byte-identical replay containers; the current research text does not make that claim.

Reproduction is explicitly excluded from the secondary grouped performance estimates and is not added to the 1,920 primary evaluation episodes. This is neither best-model selection nor an extra primary replicate.

## 6. M05 scripts and oracle controls

### External scripts: 24 episodes

`M05-scripts/protocol.json`, `execution.json`, all 15 local stream summaries, and `aggregate.json` agree on:

- engine seeds **401, 409, 419**;
- random: four episodes per seed, **12** total;
- plan/direct/early_main/false_target: one episode per seed each, **12** total;
- **24 completed episodes**, no unstarted streams or recorded technical failures.

| Script | Success | Failure | Timeout |
|---|---:|---:|---:|
| Random | 0 | 5 | 7 |
| Plan | 3 | 0 | 0 |
| Direct | 0 | 3 | 0 |
| Early main | 3 | 0 | 0 |
| False target | 0 | 0 | 3 |

The dispatch in `tools/run_interventions.py` distinguishes these policies correctly:

- random samples legal actions without consulting physical facts or plan phases;
- plan uses the external plan follower;
- early_main overrides main-force commands to attack the real target;
- direct and false_target issue distinct target overrides;
- the selected commands are passed to `env.step` and recorded.

All three early_main episodes satisfy the **defined sampled-chain metric**. Their first recorded clearance and first real damage both occur at step 25; this does not establish sub-step event ordering. The research text’s distinction between issuing an early attack command and actually causing damage before clearance is appropriate at this evidence level.

False_target destroys the fake target, records no real-target contact, and times out with return approximately **11.043956** in each seed. These are script observations, not learned-policy results.

### Oracle: three separate fresh-game episodes

The three oracle summaries record successes at **76, 76, and 77 steps**, respectively. They use a separate oracle build, with map SHA beginning `66a24363…`, rather than silently substituting that map into learned evaluation.

The records identify:

- `policy=oracle_galaxy`;
- `oracle=true`;
- `formal_rl_training=false`;
- one fresh-game episode per seed;
- diagnostic reconstructed reward, not an `Env.step` return.

The inspected oracle loop only steps and observes the engine. Recorded controller calls contain 76/76/77 steps and 77/77/78 observations, with no recorded action/act/debug calls. The source consumer routes these cases into the separate control collection, not learned-policy groups.

No script/oracle inference conflation was found in the scoped results text or aggregation.

## 7. Evidence depth and limits

I inspected the registered and executed membership, all per-seed secondary rows, local learned-summary identity/outcome fields, checkpoint restore records, successful-case physical episode records, original/repeated reproduction summaries and archive provenance, all script-stream identity/outcome records, and all three oracle summaries.

Raw examples included:

- M05 learned success episode and learning-log records;
- timing raw initial/transition frames, showing six 168-element observations, a 252-element state, six 21-action masks, zero evaluation epsilon, and a 12-loop transition;
- the oracle raw initial frame and its separately recorded Galaxy-controlled orders.

The reader could not extract the selected 203.8 MB M05 compressed trace member because of its 64 MB extraction limit. I used the accessible timing trace for raw-frame inspection and the M05 episode/physical/archive evidence for that case. I did not independently decode every trace or replay, recompute every artifact hash, or rerun the existing full verifier.

No files were edited and no games, training, tests, builds, linters, formatters, or new experiment programs were run. The conclusion is limited to secondary data, provenance, denominators, reproduction, and the associated claims—not blanket training-convergence or G6 approval.
