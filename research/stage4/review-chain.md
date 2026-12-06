# M01 编译链独立审查：Q04 / Q06 / Q10

## 审查结论

- **本工作包 overall_correctness：correct。** 在下列实际读取与既有产物核对范围内，未发现可证实、由本次链路材料引入、需要阻断 G4 的问题；findings 为空。
- **不是 G4 总体验收通过。** 本结论只覆盖 `tools/research_chain.py`、`research/stage4/chain.md` 和 `results/stage4/M01-chain/`。其他问题包、完整遥测实验及全阶段门禁不在本审查的通过范围内。
- **confidence：0.96。** 源码、调用记录、输入指纹、生成代码、XML、MPQ、图结构及图像相互一致；没有用摘要中的 `passed` 单独替代证据。
- 没有发现需要本工作包修复的具体阻断项，因此不提出未经证实的故障或要求重跑成功实验。

## 1. 方法、版本与保护边界

审查从目标文件的 `git diff` 开始；当前目标没有未提交差分，随后通过 `git log` / `git show` 定位新增材料所在提交 `8ceba37`（`research: record M01 compilation and real SC2 token telemetry`），读取当前文件及消费者代码。没有修改被审脚本、地图、原始仓库、G3、report、reference 或五个项目文件；本次唯一项目写入是本审查 MD。

实际读取工作仓库 HEAD：

| 来源 | 实际版本 | 本次使用方式 |
| --- | --- | --- |
| R1 `work/repos/StratagemDSL-RL` | `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71` | 读取 pipeline、net、backend、compiler、packaging、views 相关实现；`git diff -- src/stratagemdsl` 无输出 |
| R2 `work/repos/StratagemDSL-MARL` | `8a9801f815eda776becd7192e3d1b2bd44073684` | 读取导出器、spec、动作/重置/终止消费者、计划估计器和 PlanFollower；所查导出器与 stratagem 目录差分无输出 |

本次没有调用 parser/lowerer/compiler/packer 生成新产物，没有启动 SC2、回放播放、训练、build、tests、lint 或 formatter。允许的只读计算在 `env/activate-sc2.sh` 环境下以 `python -B` 运行：标准库读取既有 JSON/XML、计算 SHA-256、核对记录的行号/结构，并通过 `open_archive(..., readonly=True)` 读取既有 MPQ。图像查看使用已保存 SVG 的查看能力，没有重新调用 Graphviz 生成图。以下计算属于 **OBS：既有产物独立复核**，不是新的 RUN-SC2 或新的编译实验。

## 2. 来源与 hash：确为被冻结的 M01

实际重新计算以下既有文件的 SHA-256，全部与 manifest / protocol / summary 一致：

| 对象 | 位置 | SHA-256 |
| --- | --- | --- |
| 当前源与冻结源快照 | `maps/m01_dual_lane.strat`；`results/stage3/M01/build_v02/m01_dual_lane.strat` | `5cdd02e55b407a1a90738ca9d907e1de79cfbf3f48ce3f0ce52ddce53d0346ec` |
| 底图 | `work/repos/StratagemDSL-RL/assets/base_maps/yqgz_te.SC2Map` | `27efd7bfe47d1f2f64c5212d129b303cf1ae99b8777682096c764df15e61a2ff` |
| 本轮与 G3 地图 | `results/stage4/M01-chain/compiler/m01_dual_lane.SC2Map`；manifest 指向的 G3 MARL 地图 | `b34c0c33d99f4e704c515b8418155ee19495b10530f6f1667cf49274bf6857f7` |
| G3 MARL spec | `results/stage3/M01/build_v02/marl/m01_dual_lane.sc2te.json` | `9ff0c5c62d3e877a3db6a2766f19ce7bfa66d360418d5c48b11140a76b9f68b6` |

源文件 3,364 bytes，底图 37,884 bytes，两份已保存的生成地图均为 50,853 bytes。G3 spec 内嵌 `strategy_source` 的 SHA-256 也等于源文件指纹；spec 的 map hash 与本轮地图一致。`protocol.json.source` 与当前 manifest 的 M01 条目逐字段一致，不是仅凭文件名推断来源。

`summary.json.pipeline`、`pipeline.json.summary`、`compiler/result.json` 和 `console.log` 最后一行的 pipeline 对象一致。`console.log` 还保留从 R1 vendored galaxy compiler 读取 symbol cache 的输出。9.498874 秒、退出 0 是已保存运行记录中的值；审查没有重新计时或再次执行该命令。

## 3. 动态 trace 的真实性与范围

读取完整 `dynamic_calls.json` 和 `line_breakpoints.json`，并与脚本 `tools/research_chain.py:53–93` 及 R1 `pipeline.py:146–185` 对照：

- **80 条记录 = 40 次 call + 40 次 return**，不是 80 次函数调用。选中调用按文件/函数嵌套配对无残留；所有 call 的行号都落在对应现存函数定义处。
- 第一层 parse 实参是 `/home/dyt/RL_hw/maps/m01_dual_lane.strat`；Lark、ANTLR 都收到长度 3,364 的 M01 源文本，返回名为 `DualLanePowerRaid` 的 Strategy。`check_agreement=true`。
- `pipeline.validate` 实参为 `strict=true, oracle=false`；lower 实参为 `oracle=false, gameover=false`。所有 11 条行采样均记录相同源路径及上述模式。
- 编译实参的 Galaxy 长度为 8,959，与已保存 `.galaxy` 一致；pack 的输出路径明确在 **本次** `results/stage4/M01-chain/compiler/`，底图为所核对的 yqgz_te。不是教程 trace 的路径或对象名。
- 11 条行采样覆盖 7 个不同源码行：157、161、165、167、177、179、184；179 命中 4 次，177 命中 2 次。它们是 trace hook 的行事件，不表示 11 个不同断点或人工单步截图。
- `emit` 共采到 11 次：包含 8 次 PointRef.emit 和 3 次完整 ProgramAssembly.emit；后者分别处于 strict capability probe、正式 lower 和图模型构造。不能把这些当成 11 次地图编译。
- `render_svg` 有两组真实 call/return，分别接收 PlanGraph / PetriNet DOT，返回非空 SVG；routes SVG 是另一类视图，不冒充第三次 Graphviz 调用。

脚本按函数名筛选，且每个 `(file, firstlineno)` 最多采 8 次；记录的是类型、名字、标量、长度和预览，不是对象身份日志或全过程指令记录。`chain.md:20` 已作有界采样说明。结合源 hash、输入文本特征、输出路径及具体产物一致性，本包足以支持“本次 M01 动态编译过程”的有界陈述；不能据此宣称覆盖所有内部调用或独立证明历史执行无法被伪造。

## 4. Q04：输入/输出及错误出口

以下 R1 路径以 `work/repos/StratagemDSL-RL/src/stratagemdsl/` 为根。

| 边界 | 实际读到的生产者与消费者 | 审查结果 |
| --- | --- | --- |
| 源 → AST | `pipeline.py:34–42,157` → `frontend.parse_file` / 两个 parse_source；返回 Strategy | 两前端在保存 trace 中均到达；pipeline 的 to_dict 比较不等会抛 StageError。AST 中 10 个 world 实体、6 个 phase、4 个 transition 与 M01 对应 |
| AST → 检查 | `pipeline.py:45–61,161–163`；`semantics/validator.py:28–49`；`semantics/execution.py:183–287` | Validator 自身返回 DiagnosticBag，pipeline 包装层返回 Validator；strict 执行规则最后确实消费 backend_probe 的返回理由并形成 E010。`has_errors` 阻断；warning 不自动失败 |
| AST / canonical net → Galaxy | `backend/galaxy/state.py:24–80`；`program.py`；`pipeline.py:64–77` | build_net 的 event / polled 分别被 program 的分组 dispatch 和周期 trigger 消费；没有在 M01 的四个转移上发现无分支丢弃。lowering 异常或 error classification 会阻断 |
| Galaxy → 编译结果/XML | `pipeline.py:80–89`；`compiler/__init__.py:35–78`；`compiler/galaxycc_adapter.py:36–95` | 输入真实 Galaxy；galaxycc parse → transform → judge → convert_xml/generate_xml。judge 失败、XML 缺失、XML 解析异常均阻断；不是将 `checker` 名称直接当成成功 |
| Galaxy + XML → MPQ | `pipeline.py:92–94,177–178`；`packaging/mpq.py:149–189` | 按 tag/Id 合并 Objects，碰撞/缺 Point ID/读回不同/无关成员改变均抛错；地图不是以空壳文件占位 |
| Run → 留证/脚本退出 | `pipeline.py:180–236`；`tools/research_chain.py:89–104,127–141` | 阶段异常记录入 Run；调用方检查 Run.ok，失败不进入成功 summary。write_artifacts 的 I/O 异常在阶段 try 外，可能直接抛出，但外层研究脚本会捕获并写失败 summary；不把“run 捕获异常”扩张为任何导出错误都必有完整 Run |
| R1 / 场景 → R2 spec | R2 `tools/strat2sc2te.py:124–219` → `sc2_tactics/stratagem/spec.py:129–173` | 消费者检查 `stratagemdsl.sc2te-scenario.v1`，读取 map、forces、regions、intent、derived、plan、strategy_source；不是 Python 解释 Galaxy。现存 G3 spec 为 6 agents / 8 enemies、limit 600、step_mul 8、非 oracle / 非 gameover |
| 动作/观测 → 游戏与回合 | R2 `env.py:391–432,435–469,587–696` | 离散动作明确分发到 raw command；raw units 进入 UnitTracker / PlanProgress，再独立做奖励与终止。已追到消费者，没有仅停在 exporter |

`compiler/diagnostics.txt` 实际只有一个换行，`galaxy_check.json` 为 galaxycc、空 diagnostics、`skipped=[plaxtony]`。因此这不是双 Galaxy checker 都通过；`chain.md` 已明确 plaxtony 未运行。`pattern_report.txt` 有 Feint 的 C101/C102/C103 三条静态 witness，同时明确“issued order / inferred fact 不证明 runtime effect”；正文没有把它升级成游戏因果证明。

`_write_routes` 捕获异常并返回 error，不影响 Run.ok。该边界在正文已指出；本次 routes JSON 的 5 条为 3 air / 2 ok、warnings 为空，且文件自身标注为 cliff/doodad 近似、不是引擎寻路。

## 5. MPQ / XML 的只读独立核对

不是只看 `mpq_readback.json.exact_equal`：实际打开既有底图与本轮地图，只读取得成员并比较。

- MapScript.galaxy：8,959 bytes，与 `.galaxy` 逐字节相同；SHA-256 为 `745fccd118088c6ed0b00dde51a2b3d68cd32a8eb5e890c5925335e963fde5ae`，与 readback 记录一致。
- Triggers：145,318 bytes，与 `.Triggers.xml` 逐字节相同；SHA-256 为 `7ac2908a7f288f27e2dec36b02c6b4875900240f38cc8ddb58915beeec58e8ae`，与 readback 一致；XML 根为 TriggerData。
- `.PlacedObjects.xml` 可解析，8 个直接子对象；底图 Objects 原有 3 个，本轮打包后 11 个，tag/Id 唯一。按元素、属性及子树结构核对，原 3 个全部保留，生成 8 个全部存在。
- 除被替换的三个成员及 MPQ 系统成员外，**30 个原成员逐字节不变**。

所以 `objects_preserved_exactly=false` 是合法合并后的结果，不是底图损坏；反过来，仅“Objects 能解析”也不够，本审查额外核对了原对象与新增对象的实际内容。上述仍只证明离线产物一致，不证明运行时的每个 native 调用行为。

## 6. Q06：逐段映射、控制权、终止与重置

完整读取 M01 源、生成 Galaxy、映射 JSON、agent-intents、lowerer/actions/events/expressions/program 相关实现。对映射 JSON 的 **24 组行号数组**（10 个实体、6 个 marking、4 个 enabling、4 个 firing）重新从现存 Galaxy 计算，全部一致；映射中的四个 NetTransition 的输入/输出弧、priority、event、guard、actions 与保存 AST 一致，classification 与 `transition_lowering.json` 一致。

| 本文结论 | 实际证据 | 判定 |
| --- | --- | --- |
| binding 创建真实单位并记录稳定 group | Galaxy 156–175；state 的 BindingResolver/命名与 program 的 spawn 组装 | 正确，不是只声明 world 就已有单位 |
| 己方不由本图自动发 move/attack | `actions.py:22–31,49–56`；Galaxy 187–190、83–84、94；control 表 2 true / 5 false | 正确；true 是 hold(defenders)、retarget(defenders,fake)，其余五条是 advisory。并未把 oracle=false 等同 RL |
| retarget 守军到 fake 为移动，不是攻击己方建筑 | `actions.py:66–80`；Galaxy 78 | 同 side 判断进入 move 分支，目标为 Point(21.5,20.5)，正文解释准确 |
| exposed 是展开的观测表达式 | `expressions.py:77–83,110–118`；Galaxy 252 | 使用实时 UnitGroupCount / FilterRegion，没有独立赋值给 exposed 的状态变量 |
| induce 先约束事件主体，再判 marking/guard | `events.py:15–34`；`program.py:388–414`；Galaxy 221–242 | 注册 region-enter 后，消费者以 EventUnit 在 decoy group 中为身份条件；不是任意进入区域的单位都推进计划 |
| exploit / finish / lose 在周期 dispatch 中消费 | `program.py:245–263,415–421`；Galaxy 244–270 | 全部候选先快照、按 rank 顺序、fire 前再检查使能；poll_period 默认 1.0。本图 finish 与 lose 的存活条件互斥，不需要假设它们在该输入上曾真正同时触发 |
| first_wins 锁定内部网，不等于环境立即结束 | `program.py:98–109`；Galaxy 98–126；R2 `env.py:663–696` | 正确；内部 outcome 与外部 intent 是不同消费者，时刻可能不一致 |
| 非 GameOver reset 是清兵再 Spawn | Galaxy 199–219、131–147；R2 `env.py:501–535,539–563` | 正确；env 主动杀残留并等待新 tags，Galaxy 重设 marking / once / outcome，不重开全局任务时钟。PlanProgress 另以 loop0 重置估计时间，不能混称所有时钟归零 |

R2 `examples/plan_follower.py` 的真实消费者通过 `orders_for` / `expected_events` 选择宏动作，未识别的指令可能落入默认攻击/stop。正文只承诺输出 advisory intent 并强调“到达 phase ≠ 己方已完成动作”，没有承诺该脚本完整实现每一种 DSL 动作；不将这种边界误报成新增缺陷。

既有事件证据读取 `results/stage3/M01/plan-evidence.json`：三局 decoy 首次入区都是 step 16，完整守军撤防为 47/46/46，首次伤害为 75/75/74，目标销毁为 109/109/108，首击时均为 6 名守军在 coverage 外且 4 名主力存活。文件明确 marking / transition 为估计值，三局估计 win token 最大值都是 0；正文没有据此伪称抓到了原图内部终态。

另外只读取了 `results/stage4/runtime/M01-run/{protocol,summary}.json` 作为交叉引用边界：其 seed 406、派生 build、两局数据及 mismatch 均与 G3 三局分开。没有据两份摘要为整个遥测工作包背书。

## 7. Q10：图的生成边界与已保存图像

完整读取 `views/plangraph.py:1–408`，对照 GraphModel JSON、DOT、Mermaid、PNML 和 SVG：

- `build_graph_model` **重新**创建普通 `Validator(strategy)`，取其 canonical net，再用默认 GalaxyLowerer 获取分类；它不是直接复用严格 pipeline 中同一个 Python net 实例。这里“同一 canonical net”应理解为同一 Strategy 经共同构造规则得到的网，不是对象身份相同。本 M01 的参数为 oracle=false/gameover=false，结构及分类已与正式 lower 产物逐项一致。
- `to_dot` 是 compact 视图；`to_net_dot` 是二部图；`to_mermaid` 使用同一 GraphModel。实际 PNML 有 6 places / 4 transitions / 8 arcs，其弧端点与 GraphModel 完全一致，初始 marking 也一致：feint 与 fail_watch 各 1。
- M01 没有 immediate / silent join，空 `gf_net_settle` 正常；不能以此证明 join 折叠或多入/多出例子已经被 M01 运行覆盖。
- `write_views` 的 PNML 单独调用 build_net；`render_svg` 缺 dot 或 dot 非零退出会返回 None，并不伪造文件。本次两张目标 SVG 都存在、XML 正常、含对应节点/边标签；第三张为 routes。
- 实际打开保存的 PlanGraph 与 PetriNet 图像：feint→observe→strike→win 与 fail_watch→loss 两条支线可见；PetriNet 的初始点在 feint/fail_watch；没有缺失整条支线。长 purpose 在 compact 视图按上游规则截短，完整文本仍在 AST / GraphModel；这不是 DSL 丢失。

三份 SVG 实际 hash 及 text 标签均与 `svg_inventory.json` 相同：

| 文件 | SHA-256 |
| --- | --- |
| PetriNet | `3dd9cb75785e3bfcf877299ca79876c92ee9acc2175f263f5482ddf217cdb901` |
| PlanGraph | `d99134da20f00a3f05c10c1771b32ccd6a92c3b2fe6320cc482f45ee36dd62f6` |
| routes | `3504c78cbdb2b244b3070c00ae15dfdf8576a69e5a77e701710acf43bb3cf9c1` |

没有将图上的初始 token 当成实时游戏状态，也没有从 SVG 可画出推导游戏语义正确。

## 8. 尚未覆盖与非阻断边界

1. **未重跑成功检查。** 五阶段 passed、9.499 秒、历史游戏表现来自保留证据；本次独立执行的是只读 hash/结构/MPQ 核对，不是编译再现或新游戏。
2. **未做故障注入。** parser 异常、strict error、编译失败、Graphviz 缺失、打包失败等错误出口是 SRC 核对，并非本次运行的负例。`tools/research_chain.py:127` 只按 SVG 总数至少 2 设门槛，不是逐文件名门槛；本次逐名核对确认两张所需图实际齐全，因此不能据这个较弱门槛宣布现有包虚构通过。
3. **版本记录不是自动完整证明。** `tools/research_chain.py:130` 的 compiler_revision 是常量，底图 hash 是记录而非与 manifest 的独立入口断言。本审查实际核对当前 HEAD、相关差分、源/底图/地图指纹后确认当前包一致；不把这个脚本推广为任意修改工作树下都能自动正确锁版的通用工具。
4. **源码行号映射是固定文件的符号出现位置。** 没有 AST source span / 字符级 sourcemap，不证明任意改名、符号前缀碰撞、其他地图或未来版本的映射完整性。
5. **图/形式边界。** 未在此包重新计算 PNML/SNAKES 可达集、全时序等价、guard 物理可满足性或其他地图 join/资源/并发语义；states=8 是保留的该静态分析报告，不等同实际游戏状态全集。
6. **游戏边界。** 未重新播放 G3 回放、逐帧重算全部 G3 原始数据，也未独立验收遥测编码、503 帧全量对照或其他 Q 包。未覆盖五图的 LLM-PySC2 真机支路，也没有 RL 学习结论。
7. **故障不存在的结论只限已查输入。** 未发现本次 M01 边界存在 silent drop / 缺接口，不能外推为上游所有 event、action、binding、intent 均受支持。

**最终判定：该链路工作包现有结论有相应证据支撑，无本审查可证实的 G4 阻断发现；全阶段仍需等待其余独立审查与门禁汇总，不进入⑤。**
