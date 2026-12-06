> Independent reviewer: LearningReview. Main persists the reviewer output without changing its original verdict; follow-up fixes are recorded separately.

# G6 independent learning review

**Suggested destination:** `research/stage6/review-learning.md`

**Overall correctness: incorrect — fixes are needed before accepting the larger-matrix implementation.** The saved pilot supports the claimed rollout–optimization–checkpoint–fresh-evaluation chain. The findings below concern replay wraparound, abnormal-process cleanup, and prospective release validation; they do not invalidate the observed pilot or imply that main/M05 results already exist.

**Confidence:** 0.98.

## Findings

### 1. [P2] Guarantee inclusion of the final trajectory across replay wraparound

**Location:** `tools/run_rl.py:366–376`  
**Confidence:** 1.00

The final-update branch assumes that pinned `ReplayBuffer.sample_latest(4)` always includes the just-inserted budget-truncated episode, but its consumer implementation explicitly falls back to uniform sampling when `buffer_index < batch_size` (`work/repos/pymarl2/src/components/episode_buffer.py:246–253`). With the configured 32-slot buffer, this occurs when the insertion count is congruent to 0, 1, 2, or 3 modulo 32. Uniform sampling then includes the latest episode with probability only 4/32, so the final real trajectory can receive no update even though `sample_contains_budget_truncation` is unconditionally recorded as true. Select the last four slots with explicit circular indices, or otherwise guarantee the newly inserted trajectory’s membership, before…

### 2. [P2] Clean up owned engine processes after abnormal child exits

**Location:** `tools/run_stage6_matrix.py:78–94`  
**Confidence:** 0.97

Process-group cleanup is entered only when waiting for the Python child times out; a child that exits abnormally first is treated as finished without checking or terminating its SC2 descendants. For example, killing the Python runner while its engine is alive produces an immediate nonzero return from `process.wait`, after which the matrix can launch another job while the previous engine remains. The installed PySC2 launcher creates SC2 with ordinary `subprocess.Popen`, so it inherits the owned group, but waiting for the Python leader does not reap or terminate it. The graceful cleanup path is not an unconditional substitute: PySC2’s `StarcraftProcess.close` invokes controller operations before `_shutdown`, and `run_rl.py` catches and records `env.close()` er…

### 3. [P1] Bind released checkpoint identities to their actual training provenance

**Location:** `tools/stage6_release.py:51–60`  
**Confidence:** 0.99

The verifier checks each expected model ID against only its seed, step budget, mixer, and two experimental factors; the claimed training map comes solely from `release["checkpoints"][…]["map_id"]`. Checkpoint metadata written by `run_rl.py:404–410` contains no map ID, map/spec hash, or protocol/job identity. Consequently, a release entry accidentally pointing an expected M01 ID at the corresponding M02 final checkpoint passes these membership checks: those jobs deliberately share the checked seed, budget, mixer, and factor values. Full phase-interface checking later rejects an individually selected incompatible checkpoint, but it does not repair the shared authorization boundary: `run_interventions.py:372–374` and `run_oracle_control.py:29–32` authorize M05 …

### 4. [P2] Enforce the frozen held-out evaluation episode counts and seeds

**Location:** `tools/run_rl.py:161–171`  
**Confidence:** 0.99

After a valid release is supplied, the M05 branch never compares the invocation’s episode count or evaluation seed with the frozen held-out schedule; the timing branch checks its episode count but not its seed. The protocol declares 32 M05 episodes with seed `20500 + training_seed`, and 16 timing episodes with seed `30100 + training_seed` (`configs/stage6/main-v1.json:641–674`). Nevertheless, changing a generated M01 config’s map to M05 while retaining its development evaluation seed passes the current checks, as does reducing M05 evaluation to one episode. Checkpoint configuration equality does not catch this because both fields are top-level invocation settings, outside `learner_config` and `environment_config`. Validate the episode count and resolved seed…

## What the saved pilot establishes

### Policy and learner inputs

The input boundary is sound for the inspected pilot and frozen matrix configuration:

- `run_rl.py` inserts only environment observations, state, action availability, actions, scalar rewards, and termination flags into the declared batch scheme.
- Actual `NMAC` dispatch reaches `BasicMAC._build_inputs`, which concatenates observation, preceding action one-hot, and agent ID. Diagnostic snapshots, resources, estimated markings, events, and script orders do not enter that input builder.
- `NQLearner` supplies `batch["state"]` to the mixers. The frozen configuration keeps both `state_plan_phase` and `obs_instead_of_state` false.
- Full saved `env_info` includes ordered phase IDs, action identities, unit families, and component shapes. Restore checks the complete JSON-normalized interface, not merely tensor dimensions.
- The environment instrumentation patch preserves the original reward calculation and exposes its actual battle, phase, terminal, and scale components through diagnostics.

The separately saved reconstruction summary reports 109 real scripted transitions with phase observation enabled, a phase-bonus sum of 20, observation size 168, and state size 252. That is additional diagnostic-consumer evidence, not evidence that a phase-enabled learned condition has trained successfully.

### Optimization and terminal/bootstrap handling

The actual pinned consumers support the padding/cropping design **once the intended trajectories are present in the sample**:

- `EpisodeBatch.update` marks real input positions filled, including the final next-state position.
- `NQLearner` excludes the final input position from transition losses and masks the position following a true terminal transition.
- The pinned TD-lambda recurrence initializes bootstrap at the tensor’s final index. Cropping to the shortest sampled nonterminal trajectory’s real next-state horizon therefore avoids bootstrapping that trajectory from nonexistent padded inputs.
- Longer trajectories cropped before their future terminal transition correctly become bootstrapped prefixes. Shorter genuinely terminal trajectories retain their terminal and padding masks.
- The final next observation, state, mask, and preceding-action information are supplied without an extra environment action.

Saved evidence is internally consistent:

| Evidence | Observed value |
|---|---:|
| Training episode/partial-episode records | 25 |
| Sum of recorded training steps | 6,000 |
| Actual optimizer post-hook count | 22 |
| Task failures / timeouts / external truncations | 18 / 6 / 1 |
| Final partial trajectory | 315 transitions |
| Final sampled filled lengths | `[601, 76, 72, 316]` |
| Final training horizon | 316 |
| Final partial trajectory learner-terminal flag | false |

All 22 optimizer rows contain finite recorded metrics. The source counts optimizer calls through an actual post-step hook, checks gradients before the optimizer step, and records a changed actor-parameter hash. These facts support real optimization—not convergence or strategic competence.

### Fresh greedy evaluation and failure history

`eval-attempt02` is a separate process from training, loads the saved actor, explicitly uses evaluation mode, and never constructs the learner/optimizer. The actual epsilon-greedy selector receives `test_mode=True` and uses the configured zero test noise.

The saved evaluation evidence records:

- Four 600-step timeout episodes: 2,400 transitions.
- Zero optimizer steps, illegal actions, and technical restarts.
- Identical training-final, restored, and evaluation-final actor hashes.
- Identical before/after hashes for all four checkpoint files.
- Complete reward/interface checks for the recorded evaluation.

`eval-attempt01` remains a separately archived, zero-transition restore failure. Its tuple/list interface-serialization failure and the repaired second attempt are not conflated with task outcomes. Nothing in this review calls for deleting, replacing, or rerunning that history.

## Matrix, archival, and aggregation assessment

- The matrix enumerates fixed jobs and evaluates the exact final-budget checkpoint. I found no score-dependent budget, peak-checkpoint selection, or adaptive winner selection in its normal scheduling path.
- Archival writes a new gzip file, hashes its decoded contents, and removes the newly generated uncompressed trace only after equality is established and the archive record is saved. It does not target old pilot or G3 data.
- The aggregation code excludes initial frames from reward-transition denominators, requires physical/evaluation episode counts to match, uses actual completed episode counts within models, and gives completed training seeds equal weight rather than pooling their episodes as independent training replicates.
- Failed jobs remain identifiable, and incomplete matrices are not represented as accepted complete matrices. I found no additional blocking denominator defect in the inspected aggregation path.
- Main’s saved refusal probes support the no-release and M05-training rejection paths. They do not establish positive-release correctness; findings 3 and 4 concern those prospective branches.

## Disposition

Preserve the accepted pilot evidence and immutable `main-v1` protocol. Correct the replay and lifecycle defects before large-matrix execution, and establish checkpoint provenance and frozen evaluation-schedule enforcement before any positive M05 release. Main can record the source-only protocol amendment without changing the predeclared budgets, seeds, or experimental factors.

This review used source inspection and saved-artifact reads/arithmetic only. I made no edits and launched no training, games, tests, builds, linters, formatters, or additional interruption probes.
