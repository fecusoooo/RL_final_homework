> Independent reviewer: AnalysisReview. Main preserves the scoped corrective verdict; this is not a G6 or M05 acceptance.

# Independent corrective follow-up: Stage 6 analysis tools

**Report destination:** `research/stage6/review-analysis-followup.md`

**Scope:** Closure review of the three findings in `review-analysis-tools.md`, limited to the corrected verifier, sparse-bin plotting behavior, and retained correction evidence. The original review and its original verdict remain unchanged.

**Method:** Read-only inspection of the revised source, producer schemas, `results/stage6/postprocess-fixes/run01/`, the correction record, and the actual final PNG. I did not launch programs, tests, experiments, builds, or linters; modify files; or read in-flight formal matrix results.

## Finding closures

### 1. Complete secondary schedule — closed

`expected_secondary_cases()` independently reconstructs the frozen schedule:

- 15 held-out model evaluations.
- 15 timing evaluations.
- One fixed reproduction.
- One scripted-control matrix.
- Three oracle controls.

`check_secondary_schedule()` checks both registered and executed case collections for exact membership, count, and declared identity fields, including model, map, training/evaluation seeds, and episode counts. Individual evaluation expectations subsequently come from reconstructed declarations rather than unchecked self-reported counts.

The main dispatch also binds the supplied protocol, matrix, registered secondary protocol, and release. Script and oracle cases now reach explicit validation branches rather than merely being copied into the verification output. I traced their consumed fields against the existing control producers and found no schema mismatch.

The retained run01 proof records seven expected rejection cases: empty, missing, duplicate, missing scripted control, altered episode count, altered evaluation seed, and incomplete registered schedule. I inspected those results and their proof implementation without rerunning them.

**Conclusion:** The original missing/shrunken secondary schedule acceptance path is closed.

### 2. Run-to-case identity — closed

The revised `check_run_identity()` checks:

- Actual report map and seed against the assigned configuration.
- Full resolved configuration.
- Input configuration contents and SHA.
- Recorded config/raw/curated command paths.
- Resolved raw configuration and raw/curated summary identity.
- Assigned checkpoint location.
- Checkpoint training seed, budget, learner configuration, and environment configuration.
- Evaluation checkpoint file hashes and actor identity.

The surrounding verifier additionally checks full training provenance, map/spec identities, artifact ownership by the assigned raw directory, and main/protocol/release linkage.

These checks address the original substitution example: a valid seed-11 archive cannot satisfy a seed-23 assignment merely by being placed under its curated directory while retaining pointers to the original raw files.

The retained proof records five expected identity rejections: wrong seed, map, factor, raw directory, and checkpoint. Its positive identity input is the genuine retained interrupted-finalization report. Both the implementation and evidence explicitly limit that positive case to **identity validation**; they do not accept the interrupted run as a completed experiment.

**Conclusion:** The original archive/model/seed substitution path is closed.

### 3. Isolated populated bins — closed

The plotter now supplies explicit markers for individual seeds and aggregate means. Missing bins remain `NaN`; the all-seed completeness condition remains in place.

I opened both the initial correction PNG and the final image:

`results/stage6/postprocess-fixes/plot-layout02/learning-curves.png`

In the final image:

- The isolated return observation at the first 6000-step endpoint is visible.
- The isolated zero-success observation is visible.
- Missing later windows remain blank.
- No line extrapolates the observation across the remaining canvas.
- The title and legend no longer overlap.

The retained fixture contains 24 completed pilot episodes in one populated seed/bin combination, with the other 23 seed/bin combinations blank. The budget-truncated episode is excluded. Its scope declaration explicitly identifies the 48,000-step extent as a display canvas for existing 6000-step pilot evidence—not a formal 48,000-step training result or additional observed seeds.

**Conclusion:** The original invisible-isolated-observation defect is closed. The subsequent layout correction preserves the binning and missing-data rules.

## Evidence boundaries

- The seven schedule and five identity rejection results are retained execution evidence inspected here, not tests rerun by this reviewer.
- Source inspection supports the new control-validation dispatch and schema compatibility; it does not certify future M05 control results.
- The visualization fixture establishes sparse-window rendering behavior only. It supplies no formal performance, convergence, additional-seed, held-out, or timing evidence.
- The verifier still explicitly distinguishes `passed_run_contracts` from stage-wide scientific approval.
- Secondary cancellation changes are outside this three-finding closure review; no cancellation or frozen-main interruption approval is issued here.
- No full completed formal-matrix verification or new reproduction execution was performed in this review.

## Scoped verdict

**Overall correctness: correct — for the reviewed corrective changes.**

All three original findings are closed by the revised source and the inspected retained evidence. No additional actionable defect was identified within this corrective scope; the original review remains preserved as the record of the earlier implementation.

**Confidence: 0.98.**

This is not G6 approval, M05 authorization, or acceptance of any unfinished formal experiment.
