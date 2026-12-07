> Independent reviewer: AnalysisReview. Main preserves the original incorrect verdict; corrections and consumer evidence are recorded separately.

# Independent review: Stage 6 analysis and run-verification tools

**Report destination:** `research/stage6/review-analysis-tools.md`  
**Scope:** The four new analysis/plotting/verification tools, their registered analysis and goal-metric protocols, and their compatibility with existing producers and retained evidence. This is not approval of G6, the running main matrix, or an M05 release.

**Method:** Read-only patch and source inspection, plus inspection of retained pilot, scene, compression-proof, and interruption artifacts. No programs, experiments, tests, builds, linters, or plots were launched. No files were changed. No in-flight formal matrix results or output were read.

## Findings

### 1. [P2] Validate the complete secondary schedule before returning a pass

- **File:** `tools/verify_stage6_runs.py`
- **Lines:** 120–124
- **Priority:** 2
- **Confidence:** 1.00

The verifier checks only the secondary cases present in `secondary["jobs"]`, and takes each evaluation’s expected episode count from that same case rather than the frozen schedule. Unlike the main matrix, it never checks the secondary job set against either the preregistered schedule or the generated `protocol.json`. The frozen schedule requires 15 held-out evaluations, 15 timing evaluations, one fixed reproduction, one scripted-control case, and three oracle cases. **[INFERENCE, source-derived; not executed]** A secondary summary marked `completed` with a required case removed—or even an empty `jobs` list—passes this loop, provided the main/release checks succeed. A smaller episode count can likewise be accepted when supplied through `case["episodes"]`. Thi…

### 2. [P2] Bind each checked run to its declared model, seed, and configuration

- **File:** `tools/verify_stage6_runs.py`
- **Lines:** 81–85
- **Priority:** 2
- **Confidence:** 0.99

The evaluation branch checks episode count, greedy/no-update properties, and different training/evaluation PIDs, but never compares the report’s map, evaluation seed, resolved configuration, or restored checkpoint identity with the declared case. The training branch similarly checks checkpoint map provenance at line 75 without checking the assigned training seed or factor configuration. **[INFERENCE, source-derived; not executed]** A valid same-map, same-condition seed-11 evaluation copied into the seed-23 curated directory can satisfy these checks: its `artifacts.json` still points to valid seed-11 raw files, and `check_artifacts()` hashes those files without establishing that they belong to the seed-23 case. The analyzers then label the observations using …

### 3. [P2] Render isolated populated training bins explicitly

- **File:** `tools/plot_stage6_curves.py`
- **Lines:** 64–65
- **Priority:** 2
- **Confidence:** 0.99

Individual seeds are drawn as markerless lines over arrays containing `NaN` for missing bins. **[INFERENCE, source-derived; not rendered]** If a failed training run contributes completed episodes only in the first 6000-step bin, its series contains one finite point and no drawable line segment, so that seed disappears from the image despite having retained observations in `binned-curves.csv`. An isolated all-seed aggregate bin has the same problem at lines 75–76. This violates the registered requirement to show every observed seed/window, particularly for failed attempts. Add explicit point markers or another representation that makes isolated observed bins visible while preserving gaps.

## Schema and aggregation review

### Producer-to-consumer compatibility

The inspected producers provide the fields consumed by these tools:

- `run_rl.py` emits `learning.jsonl` episode records with `environment_steps`, `episode`, `steps`, `reward`, `outcome`, and `epsilon`.
- Actual optimizer records use `kind: optimizer` and a nested numeric `metrics` dictionary, matching the verifier’s dispatch. A retained pilot record contains `loss_td`, `grad_norm`, `td_error_abs`, `q_taken_mean`, and `target_mean`.
- Run summaries provide episode force counts, optimizer counts, restoration evidence, and environment interfaces.
- `run_scene.snapshot()` records string tags consistently in both raw units and slots, together with raw health/shield and slot-alive fields. The goal-alignment consumer joins those fields correctly.
- Artifact manifests identify the raw directory and original files. `archive_trace()` provides the original/compressed identity fields consumed by `check_artifacts()`.

No missing-field mismatch was found on these inspected normal producer paths. The findings concern independent validation and presentation, not an incompatible optimizer or episode schema.

### Statistical units and outcome handling

For the normal finalized matrix produced by `run_stage6_matrix.py`:

- Every scheduled job returns a record, including launch/training/evaluation failures.
- The analyzer preserves those records and lists incomplete IDs.
- Cross-run means and sample standard deviations use per-training-seed rates, not pooled episode observations.
- Within-run Wilson intervals use `len(report["episodes"])`.
- Missing evaluations leave the success rate and interval absent rather than manufacturing a 0% evaluated-model result.
- Completed episodes from a failed evaluation can remain descriptive evidence, while the failed run is excluded from completed-run cross-seed means.

The analyzers are not independent schedule validators: their row catalogs come from execution summaries. Findings 1 and 2 therefore matter before using the verifier’s output as final-gate evidence.

The paired QMIX arithmetic is correct. For cells \(a=(0,0)\), \(b=(1,0)\), \(c=(0,1)\), and \(d=(1,1)\), the implementation computes:

- Observation effects: \(b-a\), \(d-c\).
- Reward effects: \(c-a\), \(d-b\).
- Interaction: \(d-b-c+a\).

Contrasts require all four completed cells for a map/training-seed pair; VDN is excluded.

### Physical goal alignment, losses, and duration

The implementation distinguishes sampled physical evidence from reward magnitude:

- Fake/real positive damage accumulates decreases in raw HP-plus-shield joined through target slots.
- Wrong-target classification requires an unsuccessful completed task outcome, fake destruction, no real destruction, and no sampled positive real damage.
- Budget truncations and unfinalized technical fragments do not enter that classification.
- Successful completion duration uses only successful episodes; mean all-episode duration remains separate.
- Allied losses include all controlled forces from the scenario—not just the four main units.

Retained evidence supports these distinctions:

- In `M01-false_target-401`, inspected frames show fake HP-plus-shield starting at 2000, reaching 4 at step 187, and disappearing with its slot marked dead at step 188. Real remains at 400 through the step-600 timeout. The retained proof records 2000 positive fake damage, no real damage, and one wrong-target episode.
- In `M01-plan-401`, the successful final frame is step 108, real is destroyed, fake remains at 2000, and all six controlled allies remain alive. The proof correctly does not classify it as wrong-target behavior.
- The retained pilot evaluation has four timeouts and 2400 transitions. Its proof uses Wilson \(n=4\), reports `mean_steps: 600`, and leaves `mean_success_steps` null.
- Pilot force counts give controlled-allied losses of 2, 2, 3, and 3: mean 2.5, distinct from mean main-unit losses of 2.
- The retained pilot’s last training episode is explicitly `budget_truncated`; the plotting filter excludes that outcome.

These are sampled behavioral measurements. The existing scene review’s distinction between unordered event co-occurrence and ordered first contact remains relevant; the new consumers use the existing strict-chain flag rather than redefining that distinction. Oracle sampling limitations are not converted into learned-performance or universal mechanism claims.

### Curves

Apart from finding 3, the inspected binning implements the registered rule:

- With the frozen 48,000-step budget and 6000-step bins, there are eight end-bin windows.
- `(environment_steps - 1) // bin_steps` assigns an episode ending exactly at step 6000 to the first bin.
- Only completed task outcomes contribute plotted episode return/success.
- Missing observations remain `NaN`, not zero.
- Mean/min–max values are computed only where every listed planned seed has finite observations.
- Inputs are training episode records, not greedy evaluation records.
- Labels explicitly identify exploration-policy training and condition-dependent shaping returns.

No rendered-plot or convergence claim is made by this review.

### Archive identity and reproduction

The archive identity handling is compatible with the producer:

- If the original trace exists, its indexed size/hash are checked.
- Otherwise, the verifier recognizes the original-to-gzip substitution and checks the retained archive size/hash plus the recorded decoded identity.
- Its output explicitly states that it does not independently re-decode the archive during this verification.

For reproduction, `analyze_stage6_evaluation.py` rebuilds the **original primary** physical analysis from its retained raw trace and compares both episode metrics and decoded input hashes. It separately records repeated-evaluation outcome, step, return, actor, PID, and episode-count differences. Reproduction rows are excluded from held-out/timing cross-seed groups and are not pooled into primary estimates.

Those distinctions are correct by source inspection. This review did not execute reconstruction or certify any future reproduction result.

## Scoped verdict

**Overall correctness: incorrect.**

Two run-verification gaps can certify incomplete or misidentified evidence, and the plotter can omit an observed seed when only an isolated bin is populated. Otherwise, the inspected schemas, episode-versus-seed denominators, paired arithmetic, physical goal metrics, truncation exclusions, and original-versus-repeat reconstruction separation are consistent with the registered protocol.

**Confidence: 0.98.**

This verdict concerns the reviewed post-main tools only. It neither evaluates the running formal matrix nor authorizes M05 or G6.
