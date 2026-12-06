# G6 bounded real-SC2 learning pilot

## Scope and implementation

`tools/run_rl.py` is orchestration around the pinned PyMARL2 `NMAC`, `NRNNAgent`, `NQLearner`, `EpisodeBatch`, `ReplayBuffer`, and existing QMIX/VDN mixers. It is not a replacement learner or a new algorithm. `configs/stage6/pilot.json` explicitly resolves the settings used by the pilot; no Sacred/default runner is invoked, and no 10-million-step/8-worker/128-batch defaults are inherited. The tool has separate `train` and `eval` modes. It accepts QMIX/VDN through `learner.mixer`, phase observation through `environment.obs_plan_phase`, and numeric phase shaping through `environment.reward_phase`. VDN and nonzero phase settings are supported code paths, **not pilot-tested conditions**.

Only frozen manifest map IDs M01–M04 are admitted during this pilot; M05 is explicitly rejected pending Main's held-out release. The runner verifies source/map/spec SHA-256 and the actual resolved runtime map. Original maps, work/upstream code, old trajectories and `report/` are not modified. The actual pilot uses M01, train seed 11, evaluation seed 11101, real SC2 4.10/Base75689, CPU four Torch/BLAS threads, one environment, and no paid services or upgrades.

The policy receives only actual environment observations, its previous action and agent ID. The QMIX learner receives the actual environment state. Neither raw diagnostic frames, resource telemetry, estimated marking, events nor script orders enter the policy. Shared estimated phase features are optional existing environment inputs, not Galaxy internal token truth. `state_plan_phase=False` is fixed. Normal environment scalar reward is unmodified.

## Commands

Execute from the project root using the existing isolated environment. Every output/result directory must be new; old attempts cannot be overwritten.

```bash
/bin/bash -lc 'source env/activate-sc2.sh; python tools/run_rl.py train --config configs/stage6/pilot.json --output runs/stage6/pilot/train-attempt01 --results results/stage6/pilot/train-attempt01 > runs/stage6/pilot/train-attempt01.log 2>&1'
/bin/bash -lc 'source env/activate-sc2.sh; python tools/run_rl.py eval --config configs/stage6/pilot.json --checkpoint runs/stage6/pilot/train-attempt01/checkpoint --output runs/stage6/pilot/eval-attempt01 --results results/stage6/pilot/eval-attempt01 > runs/stage6/pilot/eval-attempt01.log 2>&1'
/bin/bash -lc 'source env/activate-sc2.sh; python tools/run_rl.py eval --config configs/stage6/pilot.json --checkpoint runs/stage6/pilot/train-attempt01/checkpoint --output runs/stage6/pilot/eval-attempt02 --results results/stage6/pilot/eval-attempt02 > runs/stage6/pilot/eval-attempt02.log 2>&1'
```

The invocation wrapper captured each process exit code and printed the final log lines; full stdout/stderr remains in the indicated log. Per-attempt summaries additionally retain cwd, interpreter, argv/shell command, PID, source module paths and hashes, resolved arguments, map/spec hashes, observed SC2 version/build, seeds, flags and elapsed times. The first evaluation attempt and its exact source snapshot are retained, not overwritten by the repaired run.

## Exact budget, learning and bootstrap contract

Training stops at exactly 6000 successful environment transitions; reset/internal SC2 loops do not count as policy steps. The 900-second training ceiling starts before constructing the environment/learner; at a step boundary it records an unfinished trajectory as a wall-budget truncation and exits unsuccessfully rather than claiming all steps completed. There is no extra post-budget environment action. The last real next observation/state/action mask is stored in `EpisodeBatch`, including at truncation.

- True task terminal and environment task timeout are recorded separately. The configured `continuing_episode=False` treats the 600-step task timeout as terminal for learning, matching the frozen task horizon.
- External training-budget truncation is **not** an environment terminal, timeout or task failure. Its learner `terminated` value is false, with real next inputs retained for bootstrap.
- Initial frame step 0 has no transition reward and is not an extra optimizer sample. Every subsequent trace row includes actual pre-action and next inputs, chosen action, reward producer components, actual `plan_entered`, environment info, termination flags, loop and compatible raw/slot snapshot.
- Illegal masked actions and any `full_restart` (including one occurring inside reset) fail explicitly. There is no action remap or silent restart-as-defeat. Cleanup closes SC2 in `finally` and preserves error/replay diagnostics.
- After every completed/truncated training trajectory, the existing replay buffer receives its padded batch. Once four episodes are available, one actual `NQLearner.train` call runs per episode. Ordinary updates use uniform replay, not every-step learning. Optimizer post-hooks count actual `optimiser.step` calls; gradient finiteness is checked before each step, and the learner logs every finite loss/gradient/Q statistic.

**Explicit deviation from the stock PyMARL2 runner:** the final budget-cut update requests `ReplayBuffer.sample_latest(4)` so that the partial trajectory participates. The pinned TD-lambda utility initializes bootstrap only at the tensor's final index; padding a nonterminal short trajectory to a later nonexistent state would therefore be incorrect. The orchestration crops the entire sampled minibatch to the shortest nonterminal trajectory's real next-state horizon. Longer sampled trajectories then also end at real states and bootstrap without a synthetic terminal; shorter genuinely terminal episodes retain normal termination masks. No target formula or learner code is replaced. Every update records original sampled lengths and the actual training horizon. This is an explicit sampling/cropping choice, not a claim of unchanged stock runner behavior.

Observed final pilot minibatch: original filled lengths `[601, 76, 72, 316]` (including each final next-state frame), cropped horizon 316. Thus the partial trajectory contains 315 real transitions, and the final update is still batch size four. The longer 600-step timeout trajectory is cropped before its future timeout, appropriately retaining a nonterminal bootstrap at the actual 315-step state.

## Checkpoint and independent evaluation

Final, not best-performing, checkpoint selection is fixed in advance. Training saves the existing learner's `agent.th`, `mixer.th`, `opt.th` and metadata/hash manifest. Actor hashes are calculated deterministically over named parameter tensors (name, shape, dtype and bytes), independently of serialization.

**These files support evaluation restoration, not bitwise train resume.** Target-network state, RNG and replay are not saved, and the tool refuses a train-mode `--checkpoint`. The new-process evaluation reconstructs the same NMAC interface and loads the actor; it does not instantiate an optimizer/learner or update weights. The central mixer and optimizer files remain archived, but decentralized greedy evaluation does not use them. File hashes are checked before and after, restored actor hash must match training's saved actor, both PIDs are recorded, `agent.eval()` is explicit and `test_noise=0`. Evaluation seed is independent; four respawn rounds in one fresh game are not four independent training seeds.

## Observed training result

`train-attempt01` completed, exit 0, real version **4.10.0.75689**, base build **75689**, PID 1439835. Exactly **6000** environment transitions, **22** actual optimizer steps; all 22 recorded losses/gradient metrics finite. Loss range was 0.0007285840692929924–0.045276276767253876. Actor parameter hashes changed:

- before: `00a514f7ffb9d79baf47bf74b2938bc750dfedc25d03ff548ef772b83fcf8dbf`
- after: `7ae193a35b26cd2c788e38b841fb7bb8068c4b2c85c39c4ad5ce131eaa7ca114`

There were **18 task failures, 6 task timeouts, 0 successes and 1 external budget truncation**, not 25 task failures. No illegal action or SC2 restart occurred. All 6000 actual returned rewards recombined exactly within the declared tolerance from production battle/phase/terminal/scale components; 6025 complete interface frames were checked. Physical sampled-chain success was zero.

Measured rollout/reset/optimization interval: **20.787096 seconds**, **288.640603 environment steps/second**. Measured runner interval through replay save/SC2 close: **21.525122 seconds** (900-second cap not approached). The shell/tool wall interval was 23.81 seconds including imports/startup and final artifact processing. Raw training artifacts totalled 133,095,976 bytes before any parent-approved compression. Throughput includes synchronous raw input logging and the recorded 22 updates; it is **not** a promise that longer training, a different episode-length distribution or different update cadence will have identical cost.

## Retained first evaluation failure

`eval-attempt01` exited 1 before any SC2 game or environment transition, with `Checkpoint action/state/observation interface mismatch`. Cause: environment `obs_component` contains Python tuples; checkpoint JSON stores equivalent shapes as lists. Direct Python equality falsely rejected the round-tripped interface. The repair canonicalizes the live interface through the same JSON encoding before comparing, preserving all dimensions, action names and feature values. Checkpoint/training data were not changed and training was not repeated. The failed attempt, stderr, exit code, source snapshot and timing remain under their original directories.

## Evidence navigation and limitations

Per-attempt curated summaries, full learning/episode curves, resolved learner args, analysis and artifact indices live under `results/stage6/pilot/`; full raw steps, cumulative replay, exact runner source and model files remain under ignored `runs/stage6/pilot/`. Each replay is cumulative for that SC2 game, not a separate independent game per episode; episode game-loop intervals identify the relevant segments. `tools/analyze_scene.py:analyze_run` consumes the preserved snapshot contract without starting another game.

The pilot's optimization/restore proof is not evidence of convergence, strategy learning, improved success, reward-hacking behavior or a causal benefit from phase features. Positive reward and lower TD loss do not establish task competence. Main alone freezes expanded budgets/model sets after reviewing measured cost and this implementation; this task launches no main expansion or M05 evaluation.

## Observed independent evaluation and final pilot outcome

After the interface serialization repair, `eval-attempt02` completed in a **new process PID 1450290**, exit 0, seed **11101**, actual **4.10.0.75689/Base75689**. All **four greedy episodes timed out at 600 steps**: 2400 real transitions, zero successes, **zero optimizer steps**, zero illegal masked actions and zero technical restarts. The model was in eval mode at load and completion, with `test_noise=0`. Actor hash before and after evaluation exactly matched the training final actor. The interface comparison passed, all **2400** production reward decompositions recombined to actual scalar returns, and **2404** full interface frames passed the shape/finite/mask checks.

All four checkpoint file SHA-256 values were identical before and after evaluation. Actor file `agent.th`: `d06f306fb7c6a23c357e0e6b18330f405ecfaf07a21785db1424e64cecce9634`; exact hashes for mixer, optimizer and metadata are in `eval-attempt02/summary.json`. Evaluation runner wall time was **9.669458 seconds**; shell/tool wall time was 11.12 seconds. The failed first restore consumed 0.074854 runner seconds and **zero** game transitions; it is not a failed task episode or a fifth evaluation episode.

The closed evidence index is `results/stage6/pilot/manifest.json`, covering **all three attempts**, successful and failed logs, exact attempt-specific source snapshots, curves, configuration, raw observations, replays and checkpoint files. Only one training attempt ran; no hyperparameters, map or checkpoint were selected using these four evaluation outcomes. The real rollout–optimization–save–fresh-process greedy restore chain is demonstrated. Task performance remains negative at this bounded pilot budget; no convergence or strategy acquisition is established.
