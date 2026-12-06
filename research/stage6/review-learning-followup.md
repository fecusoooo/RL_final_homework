> Independent reviewer: LearningReview. Main preserves the original follow-up verdict; its remaining finalization issue is handled in a separate record.

# G6 learning review — corrective follow-up

**Suggested destination:** `research/stage6/review-learning-followup.md`

**Overall correctness: incorrect — the four original findings are closed, but one interruption-reporting path remains.**

The corrections satisfy LR1–LR4 through the actual producer/consumer paths inspected below. Main’s saved SIGINT probe also demonstrates that its original initialization-time failure is repaired. However, the new interruption handler does not cover final analysis and artifact persistence, leaving a concrete route to the same process-exit/summary contradiction.

**Confidence:** 0.99.

This follow-up supplements—and must not replace—the original `review-learning.md` incorrect report or any retained failed attempt.

## Remaining finding

### [P2] Keep interruption handling active during final artifact persistence

**Location:** `tools/run_rl.py:438–442`  
**Confidence:** 1.00

The new `except (Exception, KeyboardInterrupt)` handles interruptions in the preceding `try`, but not interruptions in its `finally` block. That block writes `summary.json` with `status="completed"` and `exit_code=0` at line 463, then performs potentially substantial trace analysis and artifact hashing at lines 466–479. If the matrix’s timeout-triggered SIGINT arrives during that work, `KeyboardInterrupt` bypasses both this handler and the analysis block’s `except Exception`, so Python exits unsuccessfully while an already-written summary still reports successful completion. An interruption during artifact hashing can leave both raw and curated summaries reporting completed/0. The matrix’s recorded child status prevents this from becoming an accepted complet…

This conclusion follows directly from the inspected exception boundaries; I did not launch another interruption probe. The saved initialization-time probe remains valid and passed.

## Closure of the original findings

### LR1 — Final replay membership across wraparound: **closed**

**Implementation:** `tools/run_rl.py`, `_training_sample`, and its actual training-loop call.

- Ordinary updates still use uniform replay.
- Final truncated updates select the latest slots explicitly: a contiguous slice where possible, circular indices otherwise.
- The caller invokes the helper only after `buffer.can_sample`.
- The selected batch retains the existing shortest-nonterminal-horizon crop before reaching `NQLearner`.

The saved check invokes the real `EpisodeBatch`, `ReplayBuffer`, and helper at insertions **31–35 and 63–67**. All ten recorded samples contain the exact latest four episode identities.

The mixed-terminal check uses the actual pinned TD-lambda function with filled lengths **[6, 2, 3, 4]**, cropped horizon **4**, and the learner’s termination-mask construction. Its recorded results distinguish the cases correctly:

- Cropped long trajectory and genuine nonterminal trajectory: final target **5.5**, equal to \(1 + 0.9 \times 5\).
- True terminal endpoints: target **1.0**.
- Padded positions following termination: zero loss mask.

This closes the upstream `sample_latest` fallback problem without changing the pinned learner or its target formula.

### LR2 — Owned-process cleanup after leader exit: **closed**

**Implementation:** `tools/run_stage6_matrix.py`, `_owned_group_members`, `_cleanup_owned_group`, `execute`, and matrix job-status consumers.

Cleanup now runs after normal/nonzero leader termination as well as after timeout handling. It enumerates live members of the newly created Linux session/process group, applies TERM/KILL escalation, and records remaining members. Cleanup failures or remaining live members stop further launches. Matrix training/evaluation decisions now consume the composite `success` result rather than merely `exit_code == 0`.

The saved OS-level check is relevant to the original defect: the leader exits **7**, leaving a same-group descendant that ignores SIGTERM. The recorded execution identifies that descendant, sends **SIGTERM then SIGKILL**, retains exit code **7** and `success=false`, and records no remaining live members.

This establishes the exercised owned-group behavior. It is not an SC2 crash experiment or a guarantee concerning programs that deliberately escape the owned session.

### LR3 — Actual checkpoint provenance and complete model-set binding: **closed**

**Implementation:** `resolve_job_configuration`, the training authorization/checkpoint producer in `run_rl.py`, and `authorize_held_out`.

The corrected chain now:

1. Generates the matrix job configuration through one shared resolver.
2. Includes protocol path/hash and job identity.
3. Checks the complete assigned training configuration before constructing the environment.
4. Saves actual map/source/spec/manifest identities and complete configuration provenance in checkpoint metadata.
5. Binds release authorization to a hash-identified completed matrix containing every declared job.
6. Verifies each released checkpoint’s actual completed-job path, configuration file/hash, full expected configuration, and training provenance.

Thus the release no longer relies solely on a release entry’s asserted M01 label and a few matching factors.

The retained narrow checks reject wrong actual training map, wrong spec identity, altered complete configuration, a different completed-job checkpoint path, and an incomplete model set. I inspected the fixture construction and rejection checks, not just their pass summary.

The fixture explicitly copied the original pilot checkpoint into a temporary directory and constructed synthetic contract metadata. Its record is not evidence of newly trained models or an official M05 release. The saved check records temporary-directory removal and unchanged original checkpoint hashes.

### LR4 — Frozen positive evaluation schedule: **closed**

**Implementation:** `authorize_evaluation` and its pre-environment call in `run_rl.py`.

Authorization now derives the expected evaluation configuration from the verified checkpoint’s training configuration, applies only the selected frozen evaluation branch, and compares the **entire resulting configuration**.

The branches enforce:

- **M05:** 32 episodes, seed `20500 + training_seed`.
- **M01 timing perturbation:** 16 episodes, seed `30100 + training_seed`, with only the declared `step_mul=12` and `episode_limit=400` environment changes.

The saved positive contract checks exercise valid M05 and timing configurations; negative checks reject incorrect seeds and episode counts for both.

I also followed the amended shared-gate consumers:

- Scripted M05 evaluation requires only M05 to be selected and the complete frozen scene configuration to match.
- Oracle execution supplies its seed to the shared map-entry authorization and checks membership in the frozen oracle seed set.

These are authorization-code and metadata-consumer conclusions, not claims that positive M05 gameplay has executed.

## Main’s SIGINT correction: observed case closed, broader boundary incomplete

The retained execution records distinguish the original counterexample and repaired attempt:

| Record | Actual process exit | Saved summary | Environment / optimizer steps |
|---|---:|---|---:|
| `before-execution.json` | −2 | running / 0 | 0 / 0 |
| `after-execution.json` | 130 | interrupted / 130 | 0 / 0 |

The repaired traceback places the interruption inside learner initialization, within the new handler’s protected region. That observed case is closed. The remaining finding above concerns finalization, outside that region; it does not dispute or require repeating the successful probe.

## Protocol and evidence disposition

The inspected `main-v2.json` job assignments preserve the original 60 jobs, maps, training/evaluation seeds, mixers, observation/reward factors, 48,000-step budgets, epsilon schedule, and primary evaluation counts. Its numeric held-out/timing seed offsets implement the previously declared formulas. The recorded source hashes for the three corrected tools in the narrow-check evidence match their v2 protocol pins.

The source/provenance amendment does not justify rewriting v1, changing pilot conclusions, or claiming numerical equivalence between the defective and corrected implementations. The original pilot remains evidence of bounded optimization and fresh greedy restoration—not main-matrix convergence.

**Disposition:** LR1–LR4 are closed. Correct the remaining finalization-time interruption reporting before treating this follow-up as pre-launch acceptance. M05 remains unreleased, and the synthetic contract fixtures must not be presented as a real release.

I performed read-only source and saved-evidence inspection. I made no changes and ran no games, training, tests, builds, or additional probes.
