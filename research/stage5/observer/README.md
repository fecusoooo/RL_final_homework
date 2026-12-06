# ⑤ 证据感知的计划死亡判定

实现、实验和本文由AI助手完成；这是既有观察器的证据契约修复，不是新算法。以下保留初版实现/验证记录；后续独立逻辑review发现F1/F2集成回归，当前修正状态见文末及../region-memory.md。六局真机证据仍有效，但不自行批准G5或进入训练。

## 原反例与修复边界

先读 `results/stage5/protocol.json`、`research/stage4/runtime.md`、`review-runtime.md` 及三图运行归档。沿用已有最小反例：M01/0/108、M03/1/76、M04/0/64 的内部 win 对应观察器未终态。原 503 帧只留单位摘录，没有 raw `dead_units`，本轮**未补造、未改写、未重复运行原记录来确认失败**。

原 `_ObservedWorld.count` 空敌军为 UNKNOWN；R2 没有传明确死亡证据。新增的是 `raw_data.event.dead_units → Frame.dead_tags → ForceTracker`：

- R2 `env.init_units` 和 `step` 均传同一响应的真实事件；R1 PySC2 适配器从创建该 timestep 的原始响应取事件，不额外 observe。
- tag 必须曾经匹配到该 force；正数声明 roster 全部见过，全部已知 tag 均有明确死亡且当前无存活单位，才能确认 0。未见、未知 count、不完整/溢出 roster 均不确认。
- 复用上游 `semantics.execution.capacities_for`，要求其封闭 roster 上界与声明 count 相符。spawn、regroup/ownership/build、cargo、adopt、动态 query 等缺少封闭成员保证，保守不确认全灭；不是用“当前三图静态”给通用代码免责。
- `count` 与 `count_in` 共享确知全灭依据。敌军可见数量下降不再伪造 `unit_died`；明确事件按 tag 去重。己方完整观测的既有损失推导保留。
- snapshot/幻象不建立可见 roster。隐藏时保留最后已知 region membership，避免同区重见伪造新的 enter；明确死亡移除该 tag 的 membership。
- R2 reset 重建 tracker，清除成员、死亡、region、timer 和计划状态。R1 正常 runner 每局创建 tracker；本轮未改变 PlanTracker.reset 原先只重置计划状态的语义。

**保持的限制**：force 归属仍由 owner/type/位置匹配估计，不是 Galaxy 内部成员表。原 `optimistic_events=True` 仍允许事件 guard 的 UNKNOWN；因此本修复不宣称所有事件 guard 都保守、所有迷雾输入都绝不提前进入终态。它修复明确死亡的 zero 知识、消失伪造死亡与新增过滤相关的 resighting 风险，而不承诺任意事件同步。22.4-loop 观察器换算不等于 Galaxy `c_timeGame` 校准。

这里的“确认零/全灭”限定为空敌军的死亡知识；仍有可见单位时保留原观察计数语义，count_in也可能因可见单位都在区外而为0。未把局部可见数量升级为真实全组数量，也未修复所有部分可见谓词。完整roster/death条件是新增全灭推断的前提，不是对任意count_in=0的充分物理证明。

## 窄回归与保留失败

`work/repos/StratagemDSL-MARL/tests/test_observed_death.py` 直接从工作 R2 包加载实现，调用真实 `StratagemTacticsEnv._outcome`，还检查终态 phase/one-hot；这批明确标为确定性消费者回归，不冒充真机证据。

最终 `results/stage5/observer/tests04/stdout.log`：**19 passed in 0.20s，exit 0**。覆盖完整目标死亡、迷雾失踪、从未见、partial/unknown/overflow/snapshot roster、重复证据、reset、新旧 tag 隔离、区域零计数真实 guard、动态成员/收编、R1 事件消费者、PySC2 同响应适配、hide→同区重见不重复 enter 且真正离开再进入可推进。

保留 `tests01/02/03`：前三次分别暴露测试 DSL 缺 intent、缺 priority、缺 `first_wins` halting 配置。第三次实际有四个消费者断言失败；修正 fixture 为与真实图一致的显式 first_wins，没有弱化断言或修改生产语义。另保留 `replay-orchestration01.json`：外层 bash 无 jq，未启动任何 replay/SC2；改用 Python 标准库提取 JSON。每次测试/运行目录都有 protocol、命令、时间、stdout/stderr、exit，成功和失败都保留。

## 真机：相同实际输入，原版与修改版真实消费者

工具 `tools/research_observed_death.py`；总协议 `results/stage5/observer/protocol.json`。仅启动三次 SC2，每图两个 reset 回合，始终单进程。seed406、step_mul8、difficulty1、SC2 4.10/Base75689、每局上限600步；三个 run 的墙钟合计 **16.5138 秒**，实际最长109步。未训练、无 GPU/付费调用。

复用固定`results/stage4/runtime/M01|M03|M04-build`独立telemetry图，先检查地图SHA，未改生产图/G3输出。**控制策略是原有PlanFollower读取修改版观察器，策略源码未另行修改，环境termination=plan**；reward_phase=0，obs/state不追加phase。真实env.step六局均返回terminal/battle_won，不是学习模型结果。

新归档 `frames.jsonl` 保留完整实际 ResponseObservation protobuf（base64）及每帧 SHA、原始 death tags、actions/reward、真实 step terminal、估计状态和独立 telemetry 原整数。资源只用于诊断，未输入 policy、reward 或 observer。

随后为每图分别启动两个独立 Python 进程，原版读根目录只读 R1/R2，修改版读 work/repos；二者消费**完全相同的已留存 protobuf**，调用真实 `PlanProgress` 与 `StratagemTacticsEnv._outcome`。原版因接口本身缺失，不接 death 参数；不是偷换输入。每份 replay summary 记录实际 import 路径及源码 SHA。此比较不是原策略独立控制的反事实对局，也不声称原版已经实际跑满600步超时。

|图|新采样帧|两局步数|原版同输入 plan consumer 成功|修改版真实 step / 同输入 consumer 成功|修改版与内部完整状态仍不等|
|---|---:|---|---:|---:|---:|
|M01|219|108 / 109|0/2|2/2|2|
|M03|153|75 / 76|0/2|2/2|4|
|M04|131|64 / 65|0/2|2/2|5|

合计503个新输入配对；**六个目标死亡终帧：原版 consumer None，修改版 consumer 1**，每个都保留当帧真实死亡tag。并验证修改版离线输入重放逐帧等于真实运行中的状态和 consumer；不是只比较内部属性。每图两份回放及 SHA 在各 run 的 `episodes.json`/`summary.json`。

### 源码区分示例（M01；其余图各自保留）

|模块|原始只读源码 SHA256|修改版源码 SHA256|
|---|---|---|
|R2 plan.py|`57c9695cb2ef059131581fc6850759ef717f2d5d0a857d891912c049f9bc6d45`|`4bca9fde65083650f86e7f3d486f15739d103d8acd035ae11ed6f47e12795607`|
|R1 observe.py|`48c8424cf6565d581d21130c0bc7c6c1f4d0dc9aa9b2e25f7b0d2cdac74030cc`|`11501a0b5b7f1112636e615e153af3c3c38f81307140fda0e540d3b7e899af57`|

完整路径分别以 `/home/dyt/RL_hw/StratagemDSL-*` 与 `/home/dyt/RL_hw/work/repos/StratagemDSL-*` 开头；原版使用原始只读 checkout，不临时回滚工作树，不使用 Main 新的 PNML HEAD 充当 R1 基线。

## 不能抹掉的差异

新503帧中仍有**11帧**内部/估计完整状态不等：M01 `(1,47),(1,109)`；M03 `(0,9),(0,75),(1,32),(1,76)`；M04 `(0,0),(0,1),(1,0),(1,1),(1,65)`。其中四个终帧修改版 consumer 已确知目标死亡，内部 poll 尚未写 win；这正说明物理证据足以结束该消费者不等于内部采样同步。本轮不追加 tail、不校准时钟。

原 G4 的12帧差异及除死亡问题外的另外9帧历史争议原样保留；新数据不是在旧记录上补造 death 后声称一致率改善。三图只有一个seed、每图两次 reset，不构成跨种子可靠性、一般形式等价或 RL 胜率证据。

## 交接文件与重现入口

- R1：`src/stratagemdsl/play/{game,observe,plantracker,pysc2_backend}.py`。
- R2：`sc2_tactics/stratagem/{plan,env}.py`、`tests/test_observed_death.py`、已有 `README.md`。
- 根：`tools/research_observed_death.py`、本目录、`results/stage5/observer/`。
- 命令均先 `source env/activate-sc2.sh`；原运行命令完整留在各 protocol。成功实验不要重复跑。独立审查/补丁重建可用已归档 `frames.jsonl` 的 `replay` 子命令，不需再启动 SC2。
- Python LSP references 请求返回无可用服务器；按精确已知调用链迁移真实 reset/step 和 PySC2 适配器。未改原版源码、PNML实现/测试、环境base、五文件或 report。

## Main集成补记

R1四文件已选择性提交`248b69888b76726b6ae0adbf23da4d926771adc7`，R2四文件提交`19c48063fc735824d7021e95a8c2cad94ed02098`，根补丁及顺序见env/upstreams.json。Main发现count=0/1 fixture只改metadata却仍保留DSL count=2，已将二者对齐、不改断言或生产代码；tests05只跑六个受影响参数，6 passed/13 deselected，旧tests01–04不改。

随后在新固定基线R1/R2检出按顺序apply，实际当前19项通过；以replay-only `--source-root work/repos/stage5-clean`重放三图503个已归档完整protobuf，consumer/state逐行等于先前modified结果，模块路径确认来自clean。证据results/stage5/observer/reconstruction/；没有新增SC2。新增入口前执行工具快照保留在executed-runner.py（af55fd44a93f0992c829ef6b3df56df16348e5317e69c40f26ea36d9c193d396），不可拿当前工具hash冒充旧执行版本。独立审查仍待收齐，整体G5未验收。

## 独立审查后的当前状态

ObserverEvidenceReview接受本目录真实输入/consumer证据；ObserverCodeReview要求补齐R1部分隐藏区域历史和模拟provider明确死亡。Main已按F1构造并确认旧实现会提前win的最小consumer反例，完成每成员历史修复、6项窄检查和clean重建（c647cdb3ca，根0003补丁）；F2及R3同类provider迁移仍进行中。旧review、此前测试与原六局不改写，整体G5继续等待完整闭合。
