> 独立审查作者ObserverEvidenceReview；Main按最终输出原文代落盘。此review只接受实验/重放证据，不抵消逻辑review的两个P2阻断。

# ⑤ Observer 实验与同输入重放独立审查

## 1. 结论

**本切片的核心实验记录与消费者结论可以接受；未发现需要阻断合并的、由本次证据工具引入的缺陷。**

独立读取归档后确认：

- 三次真实 SC2 启动，每次两个 reset 回合，共六个回合；不是六次独立启动或六个独立种子。
- 新归档确有 **503 个完整 ResponseObservation 样本＝497 次真实 `env.step` 后观测＋6 个初始观测**。
- 六个目标死亡终帧均有明确的原始死亡 tag；目标此前可见、随后从 raw units 消失。
- 六个终帧，原版同输入 `_outcome()` 均为 `None`，修改版均为 `1`；真实运行保存的 `env.step` 返回同时为 `terminal=True、battle_won=True`。
- 修改版离线重放的 `state、consumer_outcome、plan_outcome、active`，503 帧全部等于真实采样记录。
- 新数据仍有 **11 帧内部/估计完整状态不相等**，其中四个目标死亡终帧内部 outcome 仍为 0。这不否定明确死亡知识对计划终止消费者的修复，也不构成“必须实现全部时序同步才能通过 G5”的要求。
- 原 G4 的503帧归档及比较文件哈希与既有审查指纹一致，没有给旧记录补造 protobuf 或死亡事件。

本结论限于 Observer 实验与重放证据子包，**不代替整体 G5 验收，不授权进入训练，不证明一般观察器等价或 RL 效果**。

## 2. 审查范围与执行边界

### 2.1 实际检查

阅读了：

- `tools/research_observed_death.py`，以及保留的实际执行版本 `results/stage5/observer/executed-runner.py` 对应实现。
- `research/stage5/observer/README.md`、总协议、各次运行/测试/重放的协议、日志和摘要。
- 三图全部 `frames.jsonl`、原版与修改版 `consumer.json`、比较结果和六份 SC2Replay。
- 原 G4 runtime 研究与独立审查、三图 telemetry 构建元数据及相关 Galaxy 事件处理。
- 原始与工作 R1/R2 的计划观察、死亡事件、终止、重置、地图加载和 PlanFollower 消费路径。
- 审查期间 Main 新增的 fixture 加强记录、源码快照及 clean reconstruction 归档。

完成一次完整的独立存档核对：重新解析 protobuf、计算每帧及整文件哈希、重解码资源遥测、核对消费者记录、重置边界和源码指纹；对最初未支持的 MPQ 格式另补做静态解码。解析过程中的失败详列第8节。

**没有**导入或执行项目观察器、TokenGame、环境、编译器或研究执行器；没有重跑 pytest、项目 replay、SC2、build、lint、formatter 或训练；没有执行 git re-audit；没有写入或修改被审数据、源码、地图、五文件或报告目录。

本审查确认的是既有运行记录及其源码路径，不把本次静态解析称为新发生的真机实验。

### 2.2 工具版本已区分

实际采样及最初 original/modified 重放的工具 SHA-256：

`af55fd44a93f0992c829ef6b3df56df16348e5317e69c40f26ea36d9c193d396`

Main 保存的 `executed-runner.py` 与该指纹相符。增加 replay-only `--source-root` 和 R1 实际导入路径断言后的当前工具指纹为：

`9d76aa8538f76615bc69c14f4d5568a1a58d50e976dc21134e4277fb0521d6cb`

本审查还在内存中移除已观察到的这组入口增量，得到的哈希精确等于原执行指纹。**当前工具与历史运行工具不同不是数据失配；两者已有可区分的来源记录。**

## 3. 真机配置与真实消费者链

### 3.1 配置和地图

实际执行工具 `executed-runner.py:94–109` 创建：

- `engine="sc2"`
- `seed=406`
- `game_version="4.10"`
- `difficulty="1"`
- `step_mul=8`
- `episode_limit=600`
- `termination="plan"`
- `plan_tracking="on"`
- `reward_phase=0`
- `obs_plan_phase=False、state_plan_phase=False`
- `reward_tuple=False`

种子传递链没有停留在实验文档：R2 `env.py:179–184` 将 seed 交给父环境，`sc2te_env/sc2_tactics/sc2_tactics_env.py:237` 保存为 `_seed`，R2 `env.py:450–454` 将其写入真实 `RequestCreateGame.random_seed`。本次核对种子达到“保存工具及真实请求构造路径”层面；没有把回放 gamemetadata 宣称为独立包含 seed 的证据，也未解码 replay.initData 的随机种子字段。

三份运行摘要及三份 console 均对应 SC2 **4.10.0.75689 / Base75689**。回放内部版本信息独立吻合，见第7节。

地图 SHA 已同时与 build、spec、run summary 和安装到 SC2 Maps 目录的文件核对：

| 图 | telemetry 地图 SHA-256 |
|---|---|
| M01 | `2b12ef4c704f1653f7c37f0a5fc0dd40732da9396e390545f4fea9f6eb816ef5` |
| M03 | `1cad67824ba414af78c78809ac905a85f8ab202f4e66893f4ac5541cf494aea1` |
| M04 | `743b35453e830e55c5ddf621523cfee2e79c5c7abaac19b701ec341db623260b` |

三图仍为固定的 G4 派生诊断图，`oracle=false、gameover=false`；Galaxy 明确关闭 fog/mask。三次 run 记录的墙钟分别约5.419705、5.474661、5.619449秒，合计约 **16.513815秒**。实际最长109个环境步，未触及600步上限。

### 3.2 不只是检查观察器内部属性

实际消费链闭合如下。下列 R1/R2 路径分别相对于对应工作仓库：

1. **真实观测生产端**  
   R2 `sc2_tactics/stratagem/env.py:435–454,588–614` 走真实 SC2 controller 的 `actions → step → observe`，不是 fake 分支。`init_units:558–563` 与 `step:611–614` 将同一 `_obs` 的 units、game_loop、`raw_data.event.dead_units` 交给 PlanProgress。

2. **死亡知识接入**  
   R2 `plan.py:77–97` 将死亡 tag 放入 `Frame.dead_tags`；R1 `play/observe.py:92–112` 只给已匹配 force 的 tag 记死亡证据，并按 tag 去重。`confirmed_destroyed:141–153` 要求声明的正数 roster 与封闭上界相符、已知 tag 数完整、全部已知 tag 有死亡证据且没有当前存活单位。

3. **guard 消费**  
   R1 `play/plantracker.py:43–63` 将确知全灭接入 `count/count_in`；`play/worldguards.py:122–130` 据此计算 `destroyed(real)`。R2 PlanProgress 的 poll 使用严格 oracle，而不是把 UNKNOWN 当成 destroyed。

4. **新事件没有停在生产端**  
   R2 `plan.py:121–122,150–160` 显式接收并派发 `unit_died`；R1 `play/plantracker.py:107–112` 也有相应分支。没有发现新增事件被接收循环静默丢弃的情况。

5. **真实终止返回**  
   R2 `env.py:665–679` 在 `termination="plan"` 下消费 `plan.outcome`，`step:628–650` 随后设置 terminated、battle_won 和 episode 计数。采样工具保存的是 `env.step(actions)` 的实际返回值，不是事后把 `view(env)` 伪装成 step 返回。

503个 protobuf 均没有 `player_result`；因此这批成功不是 `_outcome` 的原生 GameOver 分支绕过了计划判定。归档也没有 restart 终止混入成功样本。

原版重放确实使用真实 PlanProgress 和真实环境 `_outcome` 方法，但通过 `object.__new__` 构造只供消费者判定使用的对象，**没有启动原版环境，也没有调用原版 `env.step` 控制新游戏**。这应继续作为比较范围的一部分保留。

### 3.3 控制策略不是学习模型

实际 PlanFollower 与原始仓库的同名策略文件哈希相等：

`3f4c686fb85ec86a60cd7468fceed577025296e5caa44b5f57c20b98753de9f0`

其 `examples/plan_follower.py:34–65` 读取修改版观察器的 `orders_for/expected_events`，结合动作 mask 选择宏动作。这是**原有、有计划知识的脚本策略使用修复后的观察器**，不是新策略算法，也不是学习模型。

关闭 phase observation/state 追加，并不意味着该脚本没有计划信息；它直接读取 `env.plan.pt`。当前 README 第34行已对此作出准确修正。

遥测资源由工具在 step 后读取，用于诊断。PlanProgress 输入不含 player_common，PlanFollower 不读遥测，当前奖励和终止路径也不读取这些资源。因此本实验没有靠把内部 marking 注入策略或消费者来获得表面一致。

## 4. 六个回合与目标死亡证据

以下 JSONL 行号对应各 `Mxx-run/frames.jsonl`，episode 从0开始。

| 图/episode | JSONL 行范围 | 环境步数 | 原始 loop 区间 | 目标 tag | 终帧资源 minerals/vespene | 内部 outcome |
|---|---|---:|---|---:|---|---:|
| M01/0 | 1–109 | 108 | 0–864 | 4298375169 | 8 / 95 | 1 |
| M01/1 | 110–219 | 109 | 866–1738 | 4301783041 | 20 / 23 | 0 |
| M03/0 | 1–76 | 75 | 0–600 | 4298375169 | 160 / 1727 | 0 |
| M03/1 | 77–153 | 76 | 602–1210 | 4301783041 | 160 / 1727 | 0 |
| M04/0 | 1–65 | 64 | 0–512 | 4298375169 | 1024 / 3044 | 1 |
| M04/1 | 66–131 | 65 | 514–1034 | 4301783041 | 2700 / 740 | 0 |

六行终帧均满足：

- 原版 consumer：`None`。
- 修改版 consumer、plan outcome：`1`。
- 真实 step 返回：`terminal=True、battle_won=True、battle_lost=0`。
- `episodes.json` 记为 success。
- 当帧原始 death list 包含表中目标 tag；目标已不在 raw units 中。

每回合的 real 目标均为声明 count=1、owner=2、unit_type=60 的 Pylon。逐帧核对发现：目标在终帧之前持续可见、tag 不变、不是 snapshot 或幻象、health 为正；仅终帧消失并首次报告该目标死亡。最后一个存活观测的 HP/盾依次为 **7/0、7/0、7/0、2/0、12/0、2/0**。因此这里不是仅凭“列表变空”推断物理摧毁。

所有非终帧的原版 consumer 均为 None；所有修改版非终帧也未结束。成功不是挑选中间某个短暂 outcome 后忽略后续结果。

M04 两回合的终帧 `dead_allies=1`，不能将六次成功写成“己方零损失”。该记录不影响本次目标摧毁和计划终止判据。

## 5. 完整输入、源码隔离与逐帧重放

### 5.1 protobuf 与哈希

对503个 base64 payload 均完成：

- protobuf 解码及初始化检查；
- 解码后重新序列化与归档 payload 逐字节相等；
- SHA-256 重新计算，与帧记录及两版 consumer 行中的 input SHA 相等；
- episode/step 身份及次序一致；
- game_loop、death tags、资源原整数与 protobuf 字段一致。

实际保存的字段不仅是单位摘录：503帧有 raw player/map_state/units，497帧带响应 actions，25帧带 raw event；单位记录保存 display_type、hallucination、orders、HP/盾等实际存在的字段。

这里的“完整”准确指**实际取得的 ResponseObservation 消息整体**。它不意味着所有可选字段非空、不意味着完整 SC2 世界状态，更不意味着每个 game loop 都有采样；接口本身使用 raw=True、score=False，主采样间隔仍为8 loops。

| 图 | 新 frames.jsonl SHA-256 |
|---|---|
| M01 | `24bc3e60cc782f0267a61697a51e361c9688fb0d3e899c7a07cf1f3506040fe8` |
| M03 | `49b51b4bedf91f6d34e50363db4c1bb290bf99f0d2478e54a1c2321fc5644f62` |
| M04 | `bdb50bc706b2a0434f07ef40728ab25beacd8f3f3d0276ffbc6557537b8821bb` |

### 5.2 原版与修改版来自不同源码树

每图 original/modified 都有分别记录的 Python CLI 调用、开始/结束时间和输出目录；六次 replay 调用互不重叠。原版从顶层只读 R1/R2 加载，修改版从 `work/repos` 加载，不是在同一调用中改标签或复用一个观察器对象。

逐项核对了各运行所记录的七个模块：

- R2：plan、env、tracker、spec；
- R1：game、observe、plantracker。

实际路径及当前文件哈希均与归档相符。plan/env/game/observe/plantracker 的原版与修改版指纹不同；tracker/spec 相同，符合本次改动范围。例如：

| 模块 | 原版 SHA-256 | 修改版 SHA-256 |
|---|---|---|
| R2 plan.py | `57c9695cb2ef059131581fc6850759ef717f2d5d0a857d891912c049f9bc6d45` | `4bca9fde65083650f86e7f3d486f15739d103d8acd035ae11ed6f47e12795607` |
| R1 observe.py | `48c8424cf6565d581d21130c0bc7c6c1f4d0dc9aa9b2e25f7b0d2cdac74030cc` | `11501a0b5b7f1112636e615e153af3c3c38f81307140fda0e540d3b7e899af57` |

原版因其接口本身没有死亡参数，只取同一 protobuf 中的 units/loop；修改版额外消费原始 death event。这是版本能力差异，不是替换了输入档案。

本审查的独立计算直接比较了全部503行的四项输出：`state、consumer_outcome、plan_outcome、active`。它们均与真实采样相等，不只依赖工具 compare 中的两个断言或 summary 的布尔结论。

### 5.3 clean reconstruction 补充证据

审查期间 Main 完成源码提交及 clean 重建，并保留：

- R1 observer commit：`248b69888b76726b6ae0adbf23da4d926771adc7`
- R2 commit：`19c48063fc735824d7021e95a8c2cad94ed02098`
- `reconstruction-protocol.json`
- `reconstruction/execution.json`
- clean tests 日志和三图重放产物

本审查没有重新 apply 补丁或执行测试，但独立读取并比较了 clean 的503行 consumer 输出：**全部等于先前 modified 输出**。七个模块的实际记录路径均落在 `work/repos/stage5-clean`，相应文件 SHA 与已审修改版一致。

clean 测试日志记录 **19 passed in 0.25s，exit 0**。这与历史 tests04 的19 passed、以及 tests05 的六个受影响参数检查是不同运行，不能合并成一次执行。

## 6. 重置、11帧差异与旧数据保护

### 6.1 三次局间 reset 有真实观测支持

每个初始观测均有14个双方单位；第二回合的14个 tag 与前一回合出现过的 tag 没有交集。三个第二回合的起始 loop 都比前回合终帧增加2，说明是同一场游戏中的 respawn，而非全局时钟归零。

一个特别有价值的边界是：第二回合初始 protobuf **仍带有上一回合被清理单位的死亡事件**，M01/M03 各13个、M04为12个；它们与新一轮14个 tag 无交集。真实 runner 在 reset 后检查 tracker 没有残留 death evidence，第二轮完整轨迹与离线重放也吻合。

生产路径上，R2 `plan.py:56–66` 重建 ForceTracker、PlanTracker、region membership、timer 和 history 相关状态。故这里有依据支持本次 R2 reset 路径不会把旧 tag 死亡套到新成员上。不能据此扩大成“所有上游 reset API 都被修改并验证”：R1 `PlanTracker.reset` 自身仍不是清空外部 ForceTracker 的 API。

### 6.2 11帧差异完整保留

独立重解码资源后，内部状态与修改版状态不同的位置为：

- M01：`(1,47)、(1,109)`；
- M03：`(0,9)、(0,75)、(1,32)、(1,76)`；
- M04：`(0,0)、(0,1)、(1,0)、(1,1)、(1,65)`。

合计11帧，与 README、aggregate 和 comparison 记录一致。

其中四个终帧为 **M01/1、M03/0、M03/1、M04/1**。直接观察到的事实是：目标已明确死亡、修改版 consumer 已成功，但该主采样帧的内部 outcome 仍为0。Galaxy 的 finish 候选只在 periodic poll 路径更新，源码与这一现象相容。

本轮没有追加 tail，因此没有测得这四次新轨迹随后具体在哪一个 loop 写入内部 win。不能给它们补写“再过8 loops 必然成功”的观测；也不能因为它们尚未同步，就把有明确物理证据的消费者成功判为本切片失败。

### 6.3 原503帧没有被补造

以下旧文件 SHA 与 G4 独立审查所保留的指纹完全一致：

| 旧 `steps.jsonl` | SHA-256 |
|---|---|
| M01-run | `3a3ac8dd4ee2be4de9ba78b802e40b9208a9672050c045321a10e00f2b205e8a` |
| M03-run | `08798a03eeada5952a0203187b70361a393ebbf8b64fe2f91b71b7c909aa5d3d` |
| M04-run | `6e4ad9ff86f51e85cc110b62c35a56923abf8c372a5af53081695074d6aaa84d` |

旧 `comparison.json` 也与既有指纹一致，仍记录503/491/12。旧记录没有新增 `response_pb_base64` 或 `dead_tags`。

相关三图的 G3 source、map、MARL spec，以及 G4 telemetry Galaxy/map 也通过各自已保存指纹核对。这是对本任务相关输入的保护核对，不宣称已经重新审计整个仓库或全部历史产物。

新数据恰好也有503帧，**不能据此把旧12帧与新11帧直接写成同一轨迹上的一致率提升**。例如 M03 第二回合新采样从loop602开始，旧 G4 记录从610开始；旧实验另有 tail，二者并非同一个输入序列。

## 7. 六份 SC2Replay

六份文件均存在，哈希与 episodes/summary 一致：

| 回合 | 回放 SHA-256 |
|---|---|
| M01/0 | `31f98e55836176dcc4f69c8638189e3f1d40bd74a2eea2e7c44c73940994ed0d` |
| M01/1 | `82c09dd1be9b874d73152f0999cae2f3e9661a183e7d7b0449d550b4a4dc84d2` |
| M03/0 | `f43b398551132683e279ad0033a7922918aa90b28f6e904f08163ac2e83e8496` |
| M03/1 | `91f7eb35bf2c68cad0525d2389310564ced9f508f35fb9dcb4f16c6e6472250c` |
| M04/0 | `6db54298a02bc38c06d12c71ba5372c90e39790781a4281e6297f283246564f2` |
| M04/1 | `d7588ec3055f30bab961ede40f98621351e4fdca26db36d09c9fc043b55d871e` |

使用标准库静态解码 MPQ 后确认：

- 六份均为 MPQ format version 3。
- GameVersion 均为 `4.10.0.75689`，BaseBuild 为 `Base75689`。
- DataVersion 均为 `B89B5D6FA7CBF6452E721311BFBC6CB2`。
- MapName 分别指向 `Stratagem_Maps/` 下对应的三份 `_telemetry.SC2Map`。
- 回放 header 的结束 loop 分别为 **864、1738、600、1210、512、1034**，逐一等于归档终帧。
- 回放玩家 Result 为 **Undecided**，不是原生游戏 Victory。这与 `gameover=false`、由外部环境 `termination=plan` 结束回合相符。

第二份回放是同一场游戏保存到第二回合终点的累计记录，包含第一回合，**不能把六份文件当成六场互不重叠的独立游戏**。本次仅静态读取，未播放或重新执行回放。

## 8. 失败、工具问题及证据边界

### 8.1 被审切片保留的失败

| 记录 | 实际结果 | 解释与边界 |
|---|---|---|
| tests01 | 10 failed、1 passed；exit 1 | fixture 缺 intent，失败发生在 DSL 构造/解析；不是10次真机失败。 |
| tests02 | 10 failed、1 passed；exit 1 | fixture 缺 transition priority。 |
| tests03 | 4 failed、7 passed；exit 1 | 四个真实 consumer 断言得到 None 而非1；不能称“只是没跑到断言”。fixture 缺显式 first_wins。 |
| tests04 | 19 passed in 0.20s；exit 0 | 历史完整回归结果。 |
| replay-orchestration01 | exit 127 | 外层 shell 缺 jq，记录显示未启动 replay/SC2；精确墙钟未保存。 |
| tests05 | 6 passed、13 deselected；exit 0 | Main 对齐 DSL count 与 metadata，防止 overflow 用例仅因 count 契约不一致而通过；未改生产代码。 |
| clean reconstruction | 19 passed in 0.25s；exit 0 | 当前 fixture 的独立 clean 来源回归，另有503行重放记录。 |

三份 SC2 console 都在 `RequestQuit command received` 之后出现：

`DataHandler: unable to parse websocket frame.`

随后进程关闭并记录 completed/exit 0。应保留这一退出阶段日志；现有记录没有显示它导致样本缺失、restart 或失败终止，也没有理由据此宣称发生了真机观察器故障。

Python LSP 无可用服务器是协议/交接中已经披露的工具限制。本审查使用精确源码导航，没有重试 LSP 或把缺失服务器算作实现失败。

### 8.2 本审查自身的解析问题

本审查没有隐去以下问题：

1. 首次全量解析脚本错误地把运行时 `ScenarioSpec.type_ids` 当成 JSON 已保存字段，遇到 `KeyError: 'type_ids'` 后以 exit 1 退出。重新阅读 schema 后，改为只读解析现有单位枚举取得 Pylon=60，再完成全量核对。未导入项目 spec 执行器。
2. 初版静态 MPQ 解码器仅接受 version 0，因此六份 version 3 回放均报告 `unsupported MPQ header`。随后只补解这一未完成的回放元数据部分，成功取得上述版本、地图和结束 loop；没有重跑成功的 protobuf/consumer 核对。
3. 全量核对脚本用浮点严格相等比较墙钟和，得到 `16.513814827427268`，而 aggregate 为 `16.51381482742727`，相差约 \(3.6\times10^{-15}\) 秒。这是该审查断言过严，不是实验耗时数据缺陷。

这些都是审查工具问题，不是被审补丁的真机故障。没有据此修改任何被审记录。

### 8.3 尚未证明的事项

- 原版没有控制自己的新游戏；0/6 是固定新输入上的消费者成功次数，不是原版独立策略胜率。
…

…
- **confidence：0.97。**
