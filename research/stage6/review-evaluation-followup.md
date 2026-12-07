> Independent reviewer: EvaluationReview. Main preserves the scoped cancellation closure; this is not a G6 or M05 acceptance.

# Secondary evaluation review — cancellation follow-up

**Report destination:** `research/stage6/review-evaluation-followup.md`

**Overall correctness:** correct — scoped cancellation correction  
**Confidence:** 0.99

The original cancellation finding is closed by the inspected secondary-orchestrator changes and the retained non-game OS probe. The correction stops later launches, cleans up the owned child, and preserves interrupted/cancelled case records. This is not stage-wide approval or evidence that the secondary SC2 evaluations have executed.

## Original finding: closed

The previous threaded implementation submitted every case before waiting for results. Interrupting its main thread could therefore leave the executor running queued evaluations without collecting their final records.

The replacement addresses that path end to end:

- **Owned subprocess lifecycle — `tools/run_stage6_evaluation.py:28–101`:** `execute_evaluation` retains the actual `Popen` handle and installs a non-raising SIGINT handler through child waiting, owned-group cleanup, and log hashing. A parent interruption records `interrupted=true`, sets the stop event, and forwards SIGINT to the child. An unresponsive child receives a bounded grace period before the existing owned-group TERM/KILL cleanup; the leader is subsequently waited for. Interrupted execution cannot report `success=true`.
- **Queue cancellation and persistence — lines 104–133:** `run_case_sequence` launches serially rather than submitting background futures. It consumes the current case’s interrupted status, stops iteration, records all remaining cases as `cancelled_not_started`, persists the batch as interrupted, and returns 130. It also catches `KeyboardInterrupt` during case finalization.
- **Actual production callers — lines 238–244 and 268–272:** both the offline oracle build and evaluation cases use the new execution helper. Build interruption records all evaluation cases as unstarted; case interruption propagates into the sequence controller rather than being converted to ordinary completion.

These source-level paths close the reported “continue launching after cancellation” defect.

## Retained execution evidence

I inspected the probe implementation, attempt provenance, saved batch summary, and child execution record under:

`results/stage6/postprocess-fixes/run01/`

The probe invokes the real `execute_evaluation` and `run_case_sequence` functions with four non-game cases. A timer sends SIGINT to the parent while its first child deliberately ignores SIGINT.

The saved result records:

| Property | Observed result |
|---|---|
| Cases launched | Only `os-case-0` |
| Sequence return code | 130 |
| Batch/current-case status | `interrupted` |
| Remaining cases | Three `cancelled_not_started` |
| Child execution success | `false` |
| Cleanup signal used | SIGTERM |
| Child exit code | −15 |
| Remaining live owned members | None |
| New games | 0 |

The probe additionally checks the owned-group membership after execution. Its runner source snapshot matches the reviewed file’s contents; the comparison showed only the expected file-mode difference.

This evidence demonstrates the TERM escalation path after the interruption grace period. It does **not** claim that this particular probe exercised SIGKILL, SC2 shutdown, or a full 35-case evaluation batch.

## Schedule and consumer compatibility

The corrective diff preserves all **35 cases**, their models, counts, seeds, configurations, and the **7,200-second cap**. Execution is now serial, with recorded concurrency 1, below the existing two-engine ceiling. This does not establish that every future batch will finish within the cap.

I also followed the new statuses into their consumers:

- The evaluation analyzer retains noncompleted cases, lists them as incomplete, and excludes them from completed-case aggregates.
- The verification consumer rejects any secondary case whose status is not `completed`.

Thus `interrupted` and `cancelled_not_started` are neither silently discarded nor accepted as successful evaluations.

## Disposition and boundary

**No remaining finding in this scoped follow-up.** Preserve the original incorrect review and this closure record together.

This conclusion applies only to the new secondary orchestrator. It does not establish that the frozen main orchestrator’s parent-cancellation behavior changed, authorize an M05 run, issue a release, or approve G6.

I performed read-only source and retained-evidence inspection. I made no changes, read no running-matrix output, and ran no tests, games, training, builds, linters, or additional probes.
