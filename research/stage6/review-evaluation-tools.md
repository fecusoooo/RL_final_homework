> Independent reviewer: EvaluationReview. Main preserves the original incorrect verdict; corrections remain separate and no held-out gameplay is claimed.

# Independent review: secondary evaluation orchestrator

**Report destination:** `research/stage6/review-evaluation-tools.md`

**Overall correctness:** incorrect  
**Confidence:** 0.99

The normal-path producer/consumer contracts are compatible with `main-v3`, including complete-model release and the exact secondary evaluation schedules. One interruption-handling defect remains: cancelling the orchestrator can continue launching queued evaluations and prevent their results from reaching its final summary. This is a scoped engineering verdict, not stage-wide or G6 approval.

## Finding

### [P2] Cancel queued evaluations and clean up children on interruption

**File:** `tools/run_stage6_evaluation.py`  
**Lines:** 171–175  
**Priority:** 2  
**Confidence:** 0.99

When SIGINT interrupts the main thread while it waits in `as_completed`, `KeyboardInterrupt` exits this block through `ThreadPoolExecutor.__exit__`, which waits for submitted work without cancelling queued futures. Nothing here sets `stop` or handles the interruption. Moreover, the imported `execute` starts children in new sessions (`tools/run_stage6_matrix.py:115`), so they do not receive the orchestrator’s terminal SIGINT. Consequently, workers can continue launching the remaining M05, timing, reproduction, and control cases after cancellation, while the interrupted main thread no longer collects their records or finalizes `summary.json`. Add an interruption path that stops further launches, cancels pending cases, explicitly interrupts and reaps owned chil…

## Producer/consumer compatibility

### Main matrix and checkpoint schema

The orchestrator’s required fields match the actual producers:

- `run_stage6_matrix.main` emits the final matrix status, protocol SHA, and each job’s `id`, status, configuration path/SHA, and checkpoint path.
- `resolve_job_configuration` supplies the complete training configuration, including protocol path/hash and job identity.
- `run_rl` saves actual map/source/spec/manifest provenance, full configuration, seed, exact training budget, and learner/environment settings in checkpoint metadata.
- The actual QMIX and VDN save paths both produce `agent.th`, `mixer.th`, and `opt.th`; `run_rl` adds `metadata.json`. This matches the four-file release requirement.
- Matrix configuration serialization and `run_rl`’s resolved-configuration serialization agree for these JSON configurations, supporting the configuration-SHA comparison in `authorize_held_out`.

These conclusions come from the producer implementations, not from reading the running matrix.

### Complete release before M05 access

The orchestrator selects all **15 declared M01 jobs**, without consulting scores. It constructs a candidate, calls `authorize_held_out(candidate)`, and only then publishes the official release using exclusive creation.

The authorization consumer checks:

- The frozen protocol and pinned source/configuration hashes.
- A hash-bound completed matrix containing every declared job, without duplicate records.
- Every declared M01 model, without omissions or duplicate checkpoint paths.
- Checkpoint file hashes and the actual completed-job checkpoint path.
- The original configuration file/SHA and complete expected configuration.
- Actual training-map provenance, seed, and final training budget.

The M05 oracle build occurs only after publication and another authorization check. Scripted and oracle consumers independently enforce their M05 release gates. No missing, not-yet-produced result was treated as a defect.

## Exact evaluation routing

| Branch | Generated schedule | Actual consuming path |
|---|---|---|
| M05 learned | 15 models × 32 episodes; seed `20500 + training_seed` | `run_rl` calls `authorize_evaluation`, which compares the complete expected M05 configuration. |
| M01 timing | 15 models × 16 episodes; seed `30100 + training_seed` | `--timing-perturbation` makes `run_rl` apply `step_mul=12`, `episode_limit=400` before full-configuration authorization. |
| Fixed reproduction | `M01-qmix_o0_r0-s11`; 32 episodes; seed `10111` | Ordinary M01 evaluation deliberately omits the release flag, which `run_rl` otherwise rejects for non-timing M01 evaluation. |
| M05 scripts | One queued case containing 24 episodes | The frozen scene configuration yields eight episodes per seed across `401`, `409`, and `419`; the consumer verifies the complete configuration and M05-only selection. |
| M05 oracle | Three queued cases, one fresh game per declared seed | The oracle consumer verifies release membership of each seed and consumes the single completed oracle build. |

In particular, the timing configuration file initially retaining the training environment settings is **not** a compatibility bug: the consuming runner applies the explicit timing overrides before comparison.

The queue therefore contains **35 cases: 31 learned evaluations, one scripted case, and three oracle cases**.

## Resource, failure, and artifact contracts

Apart from the interruption finding:

- One offline oracle build precedes the two-worker evaluation pool.
- Learned, scripted, and oracle calls use their respective timeouts, capped by the remaining batch launch/execution budget.
- The launch guard checks the stop event, deadline, disk floor, and release integrity.
- Job completion consumes `execute["success"]`, not merely a zero exit code. The shared helper includes owned-process-group cleanup in that result and stops subsequent launches after unsuccessful cleanup.
- There is no automatic retry or score-dependent replacement.
- New raw/curated roots and exclusive release creation reject overwriting existing destinations. Evaluation uses existing checkpoints read-only; `run_rl` checks checkpoint and actor hashes afterward and performs no optimizer updates.
- Learned runs retain raw/curated resolved configurations and input/resolved configuration SHAs through `run_rl`. Trace archival writes its verified restoration mapping beside the curated artifacts.
- Scripted raw and curated roots match their consumer’s arguments. Oracle summaries, physical metrics, and artifact indexes are copied from the raw case directory into the matching curated case directory.
- The downstream evaluation analyzer recognizes all three learned kinds, retains control records separately, and excludes reproduction from pooled estimates.

## Review boundary

I performed read-only patch, source, protocol, and existing review/fixture inspection. I did not read the running matrix’s output, modify files, issue a release, or launch games, training, tests, builds, linters, or probes. Successful secondary execution remains unobserved; the normal-path conclusions above are source-level compatibility conclusions only.
