# Q04、Q06、Q10：M01逐层编译与真实产物

内部研究记录，不是阶段⑦正式交付。R1固定`a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`；以下R1路径相对`work/repos/StratagemDSL-RL/src/stratagemdsl/`。输入为冻结`maps/m01_dual_lane.strat`，SHA256 `5cdd02e55b407a1a90738ca9d907e1de79cfbf3f48ce3f0ce52ddce53d0346ec`。生成物根`results/stage4/M01-chain/compiler/`，下文Galaxy行号指其中`m01_dual_lane.galaxy`。

## Q04：实际层级、输入输出和失败出口

执行：`source env/activate-sc2.sh; python tools/research_chain.py --output <新的空目录>`。本次目录为`results/stage4/M01-chain`，解释器`.conda/sc2/bin/python`。`summary.json`记录9.499秒、退出0、五阶段全部passed：80条call/return事件（40对调用），7个源码行产生11次逐行断点命中；不是仅绘制静态调用图，也不是11个不同断点。

| 层/具体入口 | 真实输入→输出 | 证据/失败出口 |
|---|---|---|
| parse，`pipeline.py:34–42,157` | 源文件→`core.model.Strategy`；默认分别Lark/ANTLR解析并比较`to_dict()` | `m01_dual_lane.ast.json`；异常或AST不等终止parse；详细双前端研究另见grammar材料 |
| check，`pipeline.py:45–61,161–163` | Strategy→Validator；符号/类型/计划/pattern、canonical net、strict及能力probe | `diagnostics.txt`为空、`pattern_report.txt`、`m01_dual_lane.net.json`；`has_errors`抛StageError，warning不自动失败 |
| lower，`pipeline.py:64–77,165` | 同一Strategy→GalaxyLowerer；`net.build_net`生成计划网，再生成token程序 | `.galaxy`、`transition_lowering.json`、`.agent_intents.json`；lowering error或transition kind=error失败 |
| compile，`pipeline.py:80–89,167` | Galaxy文本→`compile_galaxy_source`结果、Triggers/PlacedObjects/TriggerText | `.Triggers.xml`/`.PlacedObjects.xml`等；judge失败、XML空或不可解析失败；本机galaxycc，plaxtony未安装明确skip |
| pack，`pipeline.py:92–94,177–178` | 同一Galaxy+XML+固定yqgz_te底图→独立.SC2Map | StormLib写入并读回；`mpq_readback.json`逐字节比较MapScript/Triggers；Objects采用合法合并，不要求原文件逐字节相等 |
| 产物导出，`pipeline.py:188–223` | Run中已完成对象→AST/诊断/意图/网/图/Galaxy/XML/结果 | 失败也保存已到达层；`run()`捕获异常，调用者必须检查`Run.ok`，不能只看进程存活 |
| MARL边界，R2 `tools/strat2sc2te.py:124–219` | Strategy+地图+底图→`stratagemdsl.sc2te-scenario.v1` | 冻结G3 spec包含源码、forces/regions/intent/plan/type stats/hash/limit/step_mul；不是把Galaxy文本传给Python解释器 |
| 游戏/动作边界，R2 `stratagem/env.py` | spec→真实SC2环境；每智能体离散动作→raw命令；raw观测→slots/tracker/奖励/终止 | G3原三局和本轮独立遥测另列RUN-SC2；本编译脚本不启动SC2、不训练 |

`dynamic_calls.json`记录每个被选函数的文件/行/实参类型、长度或标量，以及实际返回类型；`line_breakpoints.json`以Python trace hook在pipeline控制流真实行停点采集阶段与locals。没有借用参考同学的调试截图。该有界采样不是全执行指令日志；前端Transformer/Visitor专项追踪由Q07提供。

本次新打包地图SHA256为`b34c0c33d99f4e704c515b8418155ee19495b10530f6f1667cf49274bf6857f7`，与G3冻结地图相同。此次确定性复现只覆盖这个输入、环境和版本。底图30个成员保留、8个对象加入；路径检查5条（3条air、2条ok）无警告。`_write_routes:226–236`自身捕获异常返回报告，因此“pack通过”不能独立证明任意路线通过；本例实际routes结果另行核对。

## Q06：DSL逐段如何落到Galaxy

| M01源码 | 生成规则/真实Galaxy位置 | 运行含义 |
|---|---|---|
| world 5–14，binding 68–77 | `state.LoweringState`绑定/命名；Galaxy23–32声明unitgroup/region，54–57建立圆区，156–175创建单位并保存group | world语义名不等于游戏已有单位；binding指定owner/type/count/坐标，spawn后group对应实际单位 |
| intent 17–26 | Feint绑定用于结构检查；`.agent_intents.json`/MARL spec用于外部策略与终止；显式win/loss phase落入terminal latch | 不能认为`primary`本身每帧自动驱动己方；本图物理毁掉real与保住main由动作/环境实现 |
| derive exposed 29 | `expressions`展开`count(defenders)==6 and count_in(...)=0`，Galaxy252 | 派生式不是独立可变变量；每次poll调用UnitGroupCount/FilterRegion计算当前游戏事实 |
| start 32 | Galaxy131–147 `gf_net_reset`把feint/fail_watch token置1、once seen置true | 两条并行活动支线：诱敌推进与失败监控，不是Python线程 |
| phase feint.do 36 | Galaxy186–190：敌方hold是真正UnitGroupIssueOrder；己方move仅agent-controlled注释 | `oracle=false`只决定不让地图接管己方；外部PlanFollower仍是知晓计划的脚本，并非RL |
| transition induce 51–56 | `gf_net_en_induce`60–62；fire76–86；事件trigger221–242 | region-enter事件先检查EventUnit属于decoy，再检查当前marking与alive/count守卫；消费feint、敌方retarget、产出observe |
| retarget(defenders,fake) 54 | Galaxy78为对fake坐标的`move`命令 | 守军移动去自己的假目标处，不是攻击己方Nexus；必须看真实lowering而非按英文动词想象行为 |
| observe/strike动作41/46 | Galaxy83–84、94是agent-controlled；外部intent提供move/hold/attack | 到达phase≠己方已完成动作，阶段进度不是全体外部智能体的硬动作屏障 |
| exploit 57–59 | Galaxy244–270周期trigger，252为world guard；88–96消费observe并进入strike | 默认1.0游戏秒poll，条件刚成立不一定立即执行；观测跟踪器每step评估可能提前 |
| finish/lose 60–65 | poll候选251–253先全部快照；按priority排序，lose=0早于finish=10；98–126置outcome并清空其他token | first_wins使首终态锁定，后续使能失败；实际候选判定时刻与外部intent终止不保证同一采样点 |
| setup 78；重置 | MapInit178–197禁fog/mask；Reset199–219等双方全清空再Spawn并重新初始化网 | MARL刷兵reset重置计划标识但不重置全局GameGetMissionTime；不是GameOver重开 |

机器可查的完整对应表为`dsl_net_galaxy_mapping.json`：所有实体/库所/转移的生成符号、行号、NetTransition原始字段、dispatch分类，以及每个动作`environment_issues`实际函数返回。表中只列关键教学映射，不删其余生成部分。

M01的结构网为6 places/4 transitions/8 arcs，1个event、3个polled，没有immediate转移，所以生成的`gf_net_settle`128–129为空是本例的合法结果，不是未实现。原脚本参考入区→撤防→首击→摧毁证据见G3 `results/stage3/M01/plan-evidence.json`；本轮内部状态对照见`results/stage4/runtime/M01-run/`。两种证据不混用：前者是冻结原图采样，后者为带资源遥测的派生图。

## Q10：PlanGraph与PetriNet如何产生

`views/plangraph.py:103–155`把同一canonical net装为GraphModel，附加诊断、capacity/bounds、never-marked/dead、lowering分类；不是读取截图或手工再建第二张计划网。

- `to_dot`：compact投影，保留DSL phase/join/resource；一般转移是边，多入/出转移用小bar；silent join的内部结构投影折叠。
- `to_net_dot`：二部图，place圆、transition条；initial token小圆点；read虚线、inhibitor圆端、weight标签。图上的初始token并非当前真实游戏状态。
- `to_mermaid:307–363`：同模型的紧凑图；颜色区分event/immediate/polled/error，不构成额外语义证明。
- `write_views:381–408`写DOT/Mermaid/JSON/PNML；PNML另从同Strategy调用build_net。`render_svg:367–378`实际运行`dot -Tsvg`，缺dot/非零退出返回None，不伪造SVG。

本次确实产出PlanGraph、PetriNet及routes三份SVG；`svg_inventory.json`保存hash和标签，`dynamic_calls.json`包含真实render调用。已实际打开渲染后的PlanGraph/PetriNet图像：能看到独立fail_watch→loss与feint→observe→strike→win，初始点在feint和fail_watch；没有把宽图中文字截短当成DSL被删除。DOT/JSON保留完整结构，视觉图不是其唯一证据。图的静态正确性不等于SC2时序正确。

## 结论边界

本节证明固定M01的对象/文件契约、真实编译动态过程、逐段lowering及图渲染。它不证明任意语法等价、任意策略可赢、因果Pattern完备、观测估计等于内部网，亦不产生学习结果。后两点需独立实验，已分别交给Q03/Q07/Q11及真实状态遥测证据回答。
