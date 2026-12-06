# 阶段④ runtime 专项独立审查

审查日期：2026-12-06。审查对象为 `tools/research_runtime.py`、`research/stage4/runtime.md`、`results/stage4/runtime/`。本记录是 **runtime 子包的证据审查，不是 G4 整阶段验收，不授权提前进入⑤**。

## 1. 结论与执行边界

**核心运行证据可接受；未发现遥测通道、503/491/12 计数、全网成员判断或原图保护方面的阻断问题。** 有一项需要修正的非阻断时基表述，另有两项应明确保留的证据边界，详见第7节。这里不将有限观测的一致性升级为编译器全语义等价、完整事件轨迹等价或统计可靠性证明。

本次实际执行：

- 阅读新增工具的完整实现、三份派生 Galaxy 的完整触发/状态更新上下文，以及跨模块消费者：地图注册与安装、真实环境启动/step/reset、PlanProgress、PlanTracker、PlanFollower、UnitTracker、奖励和终止判定。
- 读取既有 protocol、build、summary、episodes、console 和比较报告；进行**一次独立的全量存档解析计算**：逐行重新解码503帧、核对统计/重置/尾部边界、独立从冻结 PNML 计算状态集合与分组件状态数、校验地图/spec/Galaxy/回放/冻结输入哈希、只读查看 MPQ 内容与回放元数据。该计算未调用项目 TokenGame、编译器、环境或源码测试。
- 首次 MPQ 比较发现 `Objects` 也变化后，另做一次仅展开该成员内容的只读文本差异查看；没有重复运行上述统计、BFS或成功检查。
- 原始三仓库、冻结目录及相关工作源码的 `git diff` 未显示内容变更；R1/R2 当前提交与所引固定版本相符。运行环境中的六个 MARL 消费者文件（env/plan/tracker/conditions/maps/spec）与工作仓库源文件逐文件比较无差异；编译包的 editable 路径指向固定 R1 工作检出。

**没有**启动SC2、回放播放器、训练、编译、测试、lint或formatter；没有改被审工具、地图、原始结果、五文件、上游源码或 `report/`。唯一写入的项目文件是本审查MD。归档回放的静态读取不等于重新运行回放。环境采用 `source env/activate-sc2.sh` 和 `python -B`。

## 2. 内部 marking 通道：生产端、派发端、消费端闭合

### 2.1 派生与打包

`tools/research_runtime.py:68–109` 的输入来自冻结 manifest：重新 lower 的原始 Galaxy 必须等于 G3 归档，之后才插入仪表；输出目录及 stem 单独命名为 `_telemetry`。本次独立移除派生 Galaxy 中的仪表局部变量、位编码语句和两条资源赋值后，三个文件均精确还原对应 G3 Galaxy 文本。

三个派生 MPQ 中 `MapScript.galaxy`、`Triggers` 分别与旁置 `.galaxy`、`.Triggers.xml` 字节相等，派生 map SHA 与 build、pack、spec 三处一致，spec SHA 与 run summary 一致。派生 spec 相对原 spec 的差异只有 `stem`、`map.path`、`map.file`、`map.sha256`；`strategy_source` 等于冻结DSL，未另外改变游戏目标、单位或计划。

MPQ 成员变化**不只有** MapScript/Triggers，还包括 `Objects`。只读展开确认：每图仅四个编译生成的 `ObjectPoint` 的 `Id` 和 `Name` 内编号变化，坐标、缩放、类型、数量及其他内容不变；没有发现单位或地形改动。例如M01的4个出生点编号由364/379/394/409变为485/500/515/530。其余MPQ成员字节一致。因此不能宣称“整个派生地图除两项资源外逐字节未变”，但现有“未改原图、未改单位/事件/时钟”的语义边界有支撑。

### 2.2 编码覆盖完整 State，而非只读活跃 phase

`schema`、`instrument`、`decoded` 分别位于工具31–65、111–115行。按 canonical place 顺序编码：

- minerals = 各place token数 × mixed-radix位权之和；
- vespene = seen位掩码 + outcome × 2^place数；
- 解码结果包含 `(marking, seen, outcome)`，M03包括两个隐藏join-input库所，M04包括budget/signals及repeatable phase，不只比较可见phase名称。

| 图 | place数 | marking基数乘积 | outcome位权 | step0资源(minerals, vespene) |
|---|---:|---:|---:|---|
| M01 | 6 | 64 | 64 | (17,17) |
| M03 | 11 | 2048 | 2048 | (131,131) |
| M04 | 11 | 8192 | 2048 | (2323,580) |

独立计算验证了每个radix等于capacity+1、位权乘积、once位位置与PNML一致。503个资源值全部在编码域内；重新编码与原始资源整数相等；重新解码的State、具名marking、逐帧相等标志与归档完全一致。没有发现依靠取模将当前样本的越界资源“伪装”为合法State的情况。

### 2.3 写入触发点没有被漏派发

- M01派生 `.galaxy:131–142`，M03 `:216–242`，M04 `:195–208`：仪表在 `gf_net_settle` 末尾；M03的immediate join循环先完成，再输出资源，未跳过汇合。
- 已逐一阅读 MapInit、Reset、region-enter和periodic poll的消费者函数。所有实际改变marking的上述路径最终都调用 `gf_net_settle()`；`!runActions`或条件不符提前返回的分支不改marking，不构成漏发。
- MapInit/Reset均先 `gf_Spawn → gf_net_reset`，再settle；第二回合的资源初值确实恢复，非上一回合资源残留。
- M01的周期注册在派生 `.galaxy:280–282`，M03 `:439–441`，M04 `:383–385`，均为 `TriggerAddEventTimePeriodic(..., 1.0, c_timeGame)`。原报告引用的M01 267–270是冻结原版行号，不是加仪表后的行号，应区分文件版本。

### 2.4 实际读入与策略/奖励隔离

工具 `:140–155` 在 `env.reset/step` 后直接读取 `env._obs.observation.player_common.minerals/vespene`，没有把估计器状态写回内部State。跨边界消费链为：

1. `env.py:435–455,587–612`：真实 raw 接口、controller.step/observe，随后才更新跟踪器；没有从fake引擎取数。
2. `plan.py:77–99`：PlanProgress只收到raw units和game_loop，不收到player_common；`plan.py:101–161`自行派发重建事件与每步poll。
3. `examples/plan_follower.py:34–65`：策略读取**估计器**的orders/expected_events和动作mask；没有读取遥测资源或internal_state。它仍是有计划知识的脚本，不是无计划baseline或学习策略。
4. 工具 `:134–136` 显式关闭phase奖励及phase观测追加；`env.py:612–619,663–697,706–736` 的实际奖励/intent终止使用单位HP、存活和spec谓词，不读取资源。三图目标谓词在此是destroyed(real)/alive(main)，不是资源经济条件。
5. `maps.py:47–60,64–96` 将派生spec注册、复制至独立stem；回放元数据的MapName均指向对应 `_telemetry.SC2Map`，不是原图名。

结论限于本次三图和固定脚本。资源干预对于任意经济策略、资源型guard或其他消费者是否无影响，本实验没有证明，也不应推广。

## 3. 独立重算：503 = 497个环境step + 6个初始观测

episode编号以下均从0开始，行号为对应 `steps.jsonl` 的物理行号。

| 图/episode | JSONL行 | step数 | 样本数 | 完整State相等 | 原始loop区间 | 结束时内部/估计outcome | 终止后tail loop |
|---|---|---:|---:|---:|---|---|---|
| M01/0 | 1–109 | 108 | 109 | 108 | 0–864 | 1 / 0 | 无 |
| M01/1 | 110–219 | 109 | 110 | 109 | 866–1738 | 0 / 0 | 1746 |
| M03/0 | 1–76 | 75 | 76 | 75 | 0–600 | 0 / 0 | 608 |
| M03/1 | 77–153 | 76 | 77 | 73 | 610–1218 | 1 / 0 | 无 |
| M04/0 | 1–65 | 64 | 65 | 62 | 0–512 | 1 / 0 | 无 |
| M04/1 | 66–131 | 65 | 66 | 64 | 514–1034 | 0 / 0 | 1042 |
| 合计 | — | **497** | **503** | **491** | — | — | **3条，不计入503** |

- 三图各219/153/131帧，217/148/126帧一致，合计12帧不一致；与 `comparison.json`、`episodes.json`、summary和逐行标志一致。
- 每回合step编号完整连续，相邻主采样恰好增加8 raw loops。三次局间重置均出现14个新单位tag，与上局初始tag无交集；首帧资源和内部初态复原。M04首帧估计已经begin，不表示真实重置失败。
- 这是3次启动、每次2个respawn回合，只有一个seed406；不是6个独立种子。第二回合的全局loop不归零，periodic trigger没有在respawn时重新注册，观察器的回合时间则重置。不能把三个成功重置外推为所有重置路径正确。
- 六个终止主样本均为intent `success`，real存活数0且raw单位中无敌方Pylon；没有把超时或restart混入成功局。对三条tail，存档State均outcome=1且在形式集合内；每条距主终止观测恰好+8 loops，未更新估计器。
- 六份回放文件均存在且SHA匹配。静态元数据均为4.10.0.75689/Base75689和正确派生map名。`Result=Undecided`是gameover=false/外部intent终止的边界，不推翻物理目标完成；第二回合回放包含同一场游戏的前一回合，不能当6份互不重叠的独立游戏。

### 逐个不一致位置

| 图 | episode/step | JSONL行 | 现象 |
|---|---|---|---|
| M01 | 0/108 | 109 | 内部win，估计strike/fail_watch |
| M01 | 1/47 | 157 | 内部observe，估计strike |
| M03 | 0/9、1/9 | 10、86 | 内部rendezvous，估计feint；join-input已消费 |
| M03 | 1/32、1/33 | 109、110 | 内部observe，估计strike |
| M03 | 1/76 | 153 | 内部win，估计strike/fail_watch |
| M04 | 0/0、0/1、1/0、1/1 | 1、2、66、67 | 内部prepare，估计feint；budget=3 |
| M04 | 0/64 | 65 | 内部win，估计仍signals=3/spent/strike/fail_watch |

“完成实验”判据预先允许不一致，协议没有把相等当作成功条件；12条差异均保存，而非事后删掉失败样本。

## 4. 全网BFS与分组件数量：未发现夸大

本次独立解析冻结G3的 `.pnml` 扩展元数据（capacity、once、terminal、dispatch、priority/order、normal/read/inhibitor弧及权重），在一个独立计算实现中枚举事件组的guard布尔子集：先候选快照、按rank重检enabled后触发、再immediate settle，first_wins清空其余token并保留seen。没有调用被审工具或TokenGame来复述其结果。三个图的非空guard均为world条件；M03的immediate join无world guard。

| 图 | 独立全网State集合大小 | 与formal_states逐元素比较 | 分组件数 | 乘积 | 主采样实际覆盖的不同内部State数 |
|---|---:|---|---|---:|---:|
| M01 | 7 | 完全相等 | 4、2 | 8 | 4 |
| M03 | 15 | 完全相等 | 8、2 | 16 | 7 |
| M04 | 18 | 完全相等 | 14、2 | 28 | 10 |

每个可达State/trigger最多仅2个未知guard候选，未触及TokenGame默认subset_limit=10，也远未触及50,000状态上限；工具 `:92–102` 对截断及状态上限有断言。独立BFS亦穷尽工作队列，集合相等不只是计数碰巧相等。

`net/analysis.py:3–13,61–65,187–201` 明确按组件计算且忽略跨组件first_wins耦合；终态会清除另一组件token，故乘积不是全网数。尤其M04的28与18不能作不一致证据。

503帧均属于相应**抽象全网可达集合**。但world guards彼此自由取值，未保留诸如alive与not alive的物理关联、路径/距离动态、时钟、事件发生可能性或事件间真实时序；BFS不是完整SC2状态空间。主采样实际只覆盖4/7/10个不同State，未覆盖全部形式状态，更未观察每一次中间fire。集合成员关系不能证明采样间每个转移都合法，也不能证明两引擎运行轨迹等价。原报告对此总体有明确限缩。

M04耗尽后实际观察到 `signals=3, spent=1, strike=1, fail_watch=1`，其后到win；例如episode0 step32/loop256至step64/loop512。`spent`局部无出边不等于全局死锁。这里没有用P016推出错误的全局结论。

## 5. 两类根因与尾部解释

### 5.1 count=None根因有真实消费者路径支撑

三个主终态差异：M01行109、M03行153、M04行65。遥测资源分别为(8,95)、(64,3839)、(1024,3044)，解码outcome=1；估计器outcome仍0。对应raw样本都不再包含敌方Pylon。

真实路径：R2 `plan.py:56–64,77–99` 复用R1 PlanTracker且仅传单位/loop；R1 `play/plantracker.py:43–49` 对空敌方force返回None，而非0；`play/worldguards.py:122–130,149–151` 因此令destroyed(real)为UNKNOWN；`PlanTracker._oracle:144–145` 要求严格True，finish的poll不能触发。关闭fog没有通过这条接口消除该知识缺口。

另一路intent终止采用R2 `tracker.py:83–112,220–223` 的已分槽单位消失/存活计数，`conditions.py:148–156` 接受count=0；`env.py:663–681` 在本次termination=intent下因此仍成功。这不是Galaxy终止失败。

这属于被实验暴露的**既有上游消费者行为**，不是本次仪表补丁引入的缺陷；不能作为新补丁bug重复报错。原报告称其为⑤候选是合适的；尚不能声称本次实际运行过termination=plan、修复已完成，或在迷雾下可将敌方失踪直接视为死亡。

### 5.2 poll相位解释成立，但需区分时基

- Galaxy的tick做同组候选快照，再触发/settle，见R1 `backend/galaxy/program.py:247–261` 与各派生 `gt_net_tick_Func`；新产出的token不由同一候选快照继续消费。
- R2 `plan.py:158–161` 每次观测都poll，初始观测亦经 `env.py:561–562` 更新。这直接解释M04 step0估计超前；M03 join完成后仍需下一次poll才做joined，说明它不是join all丢失。
- 存档显示M04 episode0在loop0/8还是prepare，到loop16已feint；M03 episode0在loop72是rendezvous，到loop80为feint；M03 episode1在loop866/874仍observe，loop882才strike。这些是直接观测的区间，不能声称已记录精确触发瞬间。
- 原文“8 loops约0.357游戏秒”来自观察器22.4换算，不应不加区分地与Galaxy `c_timeGame` 的1.0比较；详见RUNTIME-R1。

三条tail仅表明“外部intent停步之后，在下一个+8-loop观测中读到内部win”。它们不属于503的配对比较，未证明估计器经额外poll能够恢复，也未穷尽所有尾部情况。32-loop预算在protocol与工具中均能找到，不是事后不断排空直到成功。

## 6. 来源、哈希与原数据保护

- 固定来源：R1 `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`；R2 `8a9801f815eda776becd7192e3d1b2bd44073684`，与 `env/upstreams.json`、当前提交和被引源码一致。
- 全部五图manifest的source/base_map/map/marl_spec/llm_map/llm_bundle共30个SHA逐一相符，5个source_snapshot亦相符；不是只检查本次三个派生图。
- 原始仓库与冻结目录的只读diff未见变化；当前证据未显示覆盖原图或原30局。工具输出使用新目录，已存在目录直接失败；地图安装使用独立stem。未逐个重新哈希stage1/2、reference、report全部文件，不把有限检查宣称成全盘逐字节证明。
- 编译侧 `build.json.status=passed`、`summary.status=built` 与运行侧 `engine=sc2,status=completed` 分开；console包含Base75689启动、raw接口与Game has started，summary包含ping版本，回放静态元数据独立吻合。因此没有发现将编译pass冒充SC2对局成功。
- 三次build与三次run记录的墙钟合计约20.50秒，与实验记录一致；这不是游戏时长，也不是训练吞吐证据。

### 本次审查输入指纹

| 文件 | SHA-256 |
|---|---|
| `tools/research_runtime.py` | `0e8d72da14d435144db03e4cbbbb89bcdb9c7488311c69d33dea7e7d7a28258a` |
| `research/stage4/runtime.md` | `cd0eb64773d96feac7533727c24579f66ca1c212984a6afa13c721c868847e48` |
| `results/stage4/runtime/comparison.json` | `51e81b339eb44a95cfd0edb8e4a97272a2a59de43221a42c2b30de5921ce63d5` |
| `maps/manifest.json` | `a0c33622c90b6ae125090f27ddd92b711d59a77529f420093af5d31811ca9946` |
| `M01-run/steps.jsonl` | `3a3ac8dd4ee2be4de9ba78b802e40b9208a9672050c045321a10e00f2b205e8a` |
| `M03-run/steps.jsonl` | `08798a03eeada5952a0203187b70361a393ebbf8b64fe2f91b71b7c909aa5d3d` |
| `M04-run/steps.jsonl` | `6e4ad9ff86f51e85cc110b62c35a56923abf8c372a5af53081695074d6aaa84d` |
| `M01-build/formal_states.json` | `09ae094a27a4d9e60410d8f400f705e40e0e516ac13c9df7ad667db57e464de6` |
| `M03-build/formal_states.json` | `f23f7bf486c8697d24fc8d3fe721d66f41f946f3416e23180517f79e556dfaf4` |
| `M04-build/formal_states.json` | `82a9b61f9087de3614506a1985057a26de4c631e41d83522fbfe5859d0fad813` |

后三类相对路径均基于 `results/stage4/runtime/`。实际完整解析输出由本次工具记录保留；以上核心统计、差异位置和输入指纹已经写入本MD，不依赖临时工具输出作为唯一证据。

## 7. 具体问题、严重性与修复建议

### RUNTIME-R1 — 区分观察器秒与Galaxy定时器秒

- **严重性：P2，非阻断的研究解释修正；confidence：0.97。** 不影响503/491/12、成员检查、实际差异存在或六回合物理目标完成的结论。
- **位置：`research/stage4/runtime.md:31`（line_start=31，line_end=31）。**

该行将8/22.4写成“0.357游戏秒”，紧接Galaxy `c_timeGame` 的1秒poll，容易将两个时基直接视同并据此解释或设计同步修复。实际存档M04在loop16已执行仅由periodic tick驱动的begin；回放元数据也分别以864loops/Duration54、512loops/Duration32呈现16loops每秒的尺度，而观察器 `game.py:11`、R2 `tracker.py:26,297–298` 明确使用22.4换算。这足以否定未经区分的同一“游戏秒”表述，但稀疏采样并没有记录全部tick，不能反过来声称已完整校准所有SC2计时API。建议将该句改成“采样间隔为8 raw game loops；观察器seconds按22.4换算，Galaxy注册periodic(1.0,c_timeGame)，本节用loop区间比较，不将两者的秒直接等同”，并列出M04 0/8/16和M03 866/874/882的原始loop证据。无需重跑游戏即可修正；不要改写既有episode_seconds原始字段。

### 非阻断证据边界A — tail未归档资源原值

**级别：证据缺口，不判定为真实运行故障。** 工具 `:179–180` 的tail只存game_loop、解码State和成员标志，没有像主样本 `:147–150` 那样保存minerals/vespene；因此本次能独立验证三条tail的集合成员和+8-loop时差，但不能仅从episodes.json重新做tail解码。运行代码、console和回放支持该观察链，现有报告也已将tail排除于503之外，故不阻断核心结果。建议将“tail资源未单独归档，不能由该JSON独立重解码”写入边界；未来若有获授权的新运行，可连同raw资源保存。**不得给旧tail补造资源值并伪称原始观测。**

### 非阻断证据边界B — raw_units不是完整ResponseObservation

**级别：P3，措辞精确化。** `runtime.md:23` 的“完整raw单位、事件”应明确是结构化采样摘录：`tools/run_scene.py:44–70` 仅保存双方单位的tag/owner/type/二维位置/HP/盾/订单等字段，过滤中立单位；events来自UnitTracker，不是Galaxy触发器逐事件原始日志。工具额外保留两项player_common资源，但没有归档完整protobuf、原始dead_units、display_type、全部可见性字段或tick时间戳。这不妨碍本次资源解码和无雾三处终态差异的判断；却不足以事后无损重建所有SC2观测/触发事件。建议改称“双方raw单位字段摘录、UnitTracker事件及两项原始资源”；不要将这批文件宣称为全量rawobservations。

## 8. 审查判定

- `overall_correctness`: **correct**（限于本runtime工具及已归档核心运行结论；不把非阻断文档修订计作代码失效）。
- `explanation`: 真实资源遥测的生成、触发、读取和消费者隔离有闭合证据，独立计算确认503/491/12及7/15/18、8/16/28，未发现原图或冻结输入被覆写。需修正时基混用并保留tail/raw摘录边界；不据此判定整个G4通过，也不声称有限采样证明全语义等价。
- `confidence`: **0.97**。
