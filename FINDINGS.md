# 研究发现、来源与证据索引

最后维护：2026-12-07。G1–G6已验收，原五图/数据/查看器冻结；④⑤⑥综合审查完成后停止。发现按SRC/REF/OBS/RUN分级，既有脚本/模拟不升级为学习事实；真实学习、负结果与独立审查见F32–F40及research/stage6/。

## 1. 固定来源

### 1.1 三个原始仓库基线

| 编号 | 本地目录 / 初始分支 | 固定 commit | 角色与上游 |
| --- | --- | --- | --- |
| R1 | `StratagemDSL-RL/` / main | `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71` | DSL 编译和地图生成；[上游固定树](https://github.com/rlcourse-2026-sc2/StratagemDSL-RL/tree/a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71) |
| R2 | `StratagemDSL-MARL/` / main | `8a9801f815eda776becd7192e3d1b2bd44073684` | sc2te/SMAC 环境适配；[上游固定树](https://github.com/rlcourse-2026-sc2/StratagemDSL-MARL/tree/8a9801f815eda776becd7192e3d1b2bd44073684) |
| R3 | `LLM-PySC2/` / master | `20a8f4debb2cf7b977f0f9340db97da9abce56f1` | LLM/脚本智能体运行及任务桥；[上游固定树](https://github.com/rlcourse-2026-sc2/LLM-PySC2/tree/20a8f4debb2cf7b977f0f9340db97da9abce56f1) |

OBS：三仓库初始 `git status --short --branch` 均只有分支行，无工作树改动行（ENV-001）。本轮未向它们写入。后续源码引用默认相对于上表固定版本；独立工作区的变化必须另记 commit/patch，不覆盖基线。

### 1.2 原始参考材料指纹

| 编号 | 本地文件 | SHA-256 |
| --- | --- | --- |
| P1 | `reference/SMAC-AST论文（参考文献）.pdf` | `a9e26f75bda4c6068c8a54aecad82c317ea22575d2a6d3740df4c9b617b60135` |
| P2 | `reference/HLSMAC论文（参考文献）(1).pdf` | `a46c3bda25c19fe6a92faf84dc69d8f71b572c8d54f685bfbcdceba3b91489f3` |
| H1 | `reference/探索分享(2).html` | `679c560777eb621c9ef0737cf0607124a9cf743a51e3e997368bdcf513438070` |
| Q | `reference/questons.md`（保留原始拼写） | `34ab8b5a1df3c1d3c6755dffbd2ece6c37287807d4556dbb6fdf2c5325ad1d0a` |

来源均为用户提供本地材料；不自动上传论文和同学作品。P1 共 48 页，P2 共 37 页，页码以下按 PDF 物理页计。`pdfinfo` 的作者/日期和首页书目信息不同用途，不能用 PDF metadata 推断录用状态。

引用约定：R1 的 `semantics/`、`net/`、`frontend/`、`backend/`、`views/`、`core/`、`registry/`、`packaging/`、`compiler/` 简写均以 `StratagemDSL-RL/src/stratagemdsl/` 为根；R2/R3 路径相对于各自仓库根。页码、函数名与行号用于定位，不表示对应函数已被完整执行验证。

## 2. 项目架构与可复现边界

```mermaid
flowchart TD
    A[原创 strat 源程序] --> B[R1 双前端与 Strategy AST]
    B --> C[静态语义 / pattern / 严格执行能力检查]
    C --> D[PlanGraph 与 Strategic Petri Net]
    D --> E[Galaxy lowering]
    E --> F[Galaxy compiler / XML]
    F --> G[底图副本 + MPQ 读回校验]
    G --> H[SC2Map]
    H --> I[R2 sc2te 场景 JSON / MARL 环境]
    H --> J[R3 LLM-PySC2 任务包 / 智能体]
    I --> K[外部训练框架 + 真实 SC2]
    J --> L[脚本或模型 + 真实 SC2]
```

这是一张责任/依赖图，不表示所有模块只读取前一层的产物：源码中多个步骤共同读取 Strategy AST，net 是核心计划语义表示。`pipeline.STAGES` 实际公开阶段为 parse/check/lower/compile/pack，不能把老师的教学层级与 CLI 阶段编号强行一一对应。

### F01：编译与真实游戏是两个验收层次（SRC / REF）

- R1 `src/stratagemdsl/pipeline.py:24,34–94,146–223`：parse 默认比较两前端 AST；validate 的 strict 路线注入 backend capability probe；lower 生成 Galaxy；compile 检查 judge 与 XML；pack 调用 MPQ 写入/读回。
- 同文件 `write_artifacts()` 实际列出 AST、diagnostics、pattern_report、agent_intents、net report、Galaxy、transition lowering、图、XML 和 `result.json` 的写入条件。
- `run()` 捕获异常并写入失败阶段/traceback；调用者必须查看结果，不能只凭 Python 进程未崩溃判断每层成功。
- R1 README:258 明确说编译/地图格式通过不代表部队照计划行动或计策有效。
- 本轮仅阅读，没有执行任何流水线命令。

### F02：己方控制不能与环境脚本混淆（SRC）

R1 `src/stratagemdsl/backend/galaxy/lowerer.py` 的 `GalaxyLowerer` 说明及 `pipeline.py:64–73`：默认己方动作是交给智能体的意图，敌方动作由 Galaxy 执行；`oracle=True` 才发出己方脚本命令。`gameover=True` 与普通刷兵 reset 是不同回合协议。研究中的脚本基线、oracle、RL 必须分开。

### F03：Pattern “未报错”可能是未检查（SRC）

R1 `semantics/patterns/checker.py:20–38,48–108`：报告独立保存 `passed`、`checked` 与 `reason`；没有 pattern、未定义因果模式或未绑定角色可以出现 `passed=True` 但 `checked=False`。有绑定时才进行角色检查、事实抽取与 obligation path 搜索。验收必须核对 witness 与 checked，不能只读 passed。

### F04：严格场景执行检查不是完整游戏证明（SRC）

R1 `semantics/validator.py:39–49`：依次检查 world、derived、initial/intent、plan、bindings、strategic、pattern；仅当无 error 且 strict 时调用 `check_execution_semantics`。

R1 `semantics/execution.py:183–287`：处理 first_wins、未实现的 phase 合约注解、矛盾守卫、空部队距离、成功/失败竞争、fog、遮蔽分支、动作/后端能力等；布尔展开有 proof limit。地形坐标与路线检查另见 `packaging/terrain.py`、`views/routes.py`，不是只运行 Validator 就得到真实可通行性证明。

### F05：Petri 网与 SNAKES 的验证范围（SRC）

- R1 `net/build.py:1–30,72–183` 描述 phase/place/join 到网的展开；`join all` 每入边独立库所，`any/atleast` 使用 arrivals 与 armed；事件、立即、轮询三类 dispatch。
- `net/semantics.py:1–28` 给出消费、输出、进入/退出、settle、同一事件候选快照及 `(priority, declaration order)` 排序契约；这属于源码声明，仍需后续运行证据。
- `net/snakes_bridge.py:cross_check()` 将网转为 plain skeleton 再比较可达 marking 集；超预算返回 `skipped`。因此“ok”必须与 skipped 一起解释，不能升级成完整 guard/事件/游戏行为等价证明。
- `views/plangraph.py:367–408` 使用实际 Graphviz `dot` 生成 SVG，找不到时不输出 SVG；其余 DOT/Mermaid/JSON/PNML 仍有不同输出路径。本机尚未找到 dot，未尝试渲染。

### F06：R2 是适配器，不是完整算法训练仓库（SRC / REF）

- R2 `tools/strat2sc2te.py:46,124–219,232–262` 提供 `stratagemdsl.sc2te-scenario.v1` 导出接口。
- `sc2_tactics/stratagem/env.py:1–31,81–168` 继承 sc2te 的 SC2TacticsEnv；己方 force 是 agents，己方 asset 另列；reward 默认四元组，原版 PyMARL 需要显式标量；支持 intent/plan/army 终止及 fake/sc2 两种引擎。
- R2 `install.py` 会覆盖目标 `smac/env` 内文件/目录；必须在隔离环境执行，不能盲目装进用户 base。
- R2 README:68–90,149–171 给出外部 SMAC、sc2te_env、PyMARL 接入。R2 不自带完整 QMIX/VDN 训练器，本轮未获取这些额外仓库。
- README:303–310 的真机/离线验证与胜率是**上游报告**，不是本项目复现。

### F07：R3 与 MARL 路线有包与语义隔离需要（SRC / REF）

- R3 同时含 `pysc2/` 与 `llm_pysc2/`；`setup.py:75–104` 限定 protobuf 范围并引入模型 SDK。R2 使用官方 SMAC/PySC2 路线，不能未经核对混装。
- R3 `docs/STRATAGEM_BRIDGE.md:44–55,74–84` 列出 bundle/config/runtime/agent/prompt/runner，说明 `offline_client` 是脚本、fake 只是替身；计划进度是估计值，内置 AI 可能抢敌方控制权。
- R1 README:175 称 LLM 辅助生成“必做”，命令表:220 又写“可选”。规划保守保留本地无付费辅助生成与完整记录，阶段①需核对课程口径；不能把 `--replay` 当真实模型生成满足要求。

## 3. 两篇论文的研究启发（REF）

### P1：SMAC-AST

准确标题：*SMAC-AST: Automated and Scalable Testbed Generation for the StarCraft Multi-Agent Challenge*。本地首页署 Anonymous Author(s)，AAMAS 2027 格式；这是用户提供的匿名稿，**未验证其发表/录用状态**，不凭排版将其称为已发表论文。

主线（PDF pp.1–3，§§1–3）：把场景构建表述为程序综合，选择 Galaxy 作为中间表示，逆向语法/静态语义，结合 LLM 生成与编译基础设施，从 Galaxy 重建可编辑的 Triggers 等资源，再与 PyMARL 对接。与本项目的联系：R1 `vendor/README.md:3–9` 明确将 vendor Galaxy 编译器描述为 smac-ast 项目快照；“vendor 有此说明”不等于已核实它与论文实验的完整版本一致。

本项目可借鉴：分层失败归因、固定底图/脚本/生成器版本、将构建可用性与下游学习结果分别报告。不能把论文规模、模型成功率或算法结果直接移植到五张计策图。

阅读覆盖：48 页可提取文本全部阅读，含 9 页主文/参考文献和 39 页附录；附录首页（p.10）带 Submission Id:39。逐页文本非空不等于逐图视觉核验，双栏顺序和代码换行存在提取损失，未据曲线像素测量结果。

方法与评测边界：

- pp.3–5、附录 B–F：Galaxy CST→AST→静态语义→Triggers/Points/XML→MPQ；free-form 用 API 检索，schema-guided 用结构化输出约束。它讨论的是 Galaxy 及以下，不证明 StratagemDSL 的 pattern、Petri、join/phase 语义。
- p.29 附录 G 对主实验限定为直接战斗，禁止巡逻、撤退、条件响应和增援等高阶敌策；不能把这批结果外推为复杂计策已学会。
- pp.6–8：600 次主生成尝试中，论文报告 548 次编译打包通过、523 次三回合 smoke 通过、499 次有界训练兼容通过。后者预算为 2,000 环境步或 5 分钟先到者；**499/600 不是学习成功率**。各指标有各自判据，不能只按严格嵌套漏斗解读。
- pp.7–8、p.39 表20：从可训练子集中取 120 场景，QMIX/LICA 各训练 2M 环境步、三个种子；每 run 末五次评测均值再跨种子汇总。该筛选和预算限制了结论范围，本文不复述其胜率作为本项目目标。
- pp.35–36 的 beyond-SMAC 是另 600 次生成，不能与主实验分母混用；论文不生成地形（p.8 limitations）。
- 本地全文未找到完整奖励函数与完整可执行训练配置；p.36 的算法超参数表不足以替代版本、seed、评测间隔等缺失信息。不能猜填 SMAC 默认奖励，必须以本项目环境源码为准。
- p.7 对训练兼容失败的初步归因强调 reset 偏离；可作为跨 Python/Galaxy 重置握手调查动机，不能据此指控当前仓库有同样 bug。

研究启发：本项目采用小规模逐层证据链、跨回合控制权/全局状态不变量、构建与学习两套判据，而不是购买模型调用去追论文生成规模。

### P2：HLSMAC

准确标题：*HLSMAC: A New StarCraft Multi-Agent Challenge for High-Level Strategic Decision-Making*。首页引用作者为 Xingxing Hong、Yungong Wang、Dexin Jin、Ye Yuan、Ximing Huang、Zijian Wu、Yirui Rao、Wenxin Li；AAMAS 2026，DOI [10.65109/ELYZ1330](https://doi.org/10.65109/ELYZ1330)。以本地 PDF 为阅读版本，不自动假定所有在线版本内容相同。

主线（PDF pp.1–5，§§1–4）：以十二个经典计策场景研究高层战略决策，扩展地形、技能、敌方触发行为和终止条件；区分 PyMARL 训练与 LLM-PySC2 推理路线。其人类设计/验证流程提示本项目地图不能只做数值替换，且胜率不足以描述是否执行了计策。

本项目可借鉴：计策角色与对手反应设计、回合终止的任务化定义、胜率之外的行为指标和独立评测。不能把“成功通关”直接解读为高层战略理解，也不能未经动作空间核对就套用论文的技能场景。

阅读覆盖：37 页可提取正文/附录全部阅读；物理页 1–10 为署名主文，11–37 为仍署 Anonymous Author(s)、Submission Id:46 的附录（p.11）。因此该文件有混合版本迹象，不能当作版本完全统一的最终稿。第28页图内字体提取乱码，未逐图视觉核验。

训练与指标审阅：

- pp.14、18–22：训练叙述为 2M steps，通用表 `t_max=2005000`；每 10,000 steps 评测 32 回合。先做 21 算法单种子筛查，再对九个较优方法用三个种子，不能将筛选后结果当所有算法同等重复的公平排名。
- p.14 附录环境表给 `step_mul=8`、`difficulty=7`、`game_version=None`，以及胜利/死亡/奖励缩放等参数。这些不直接定义每步奖励计算；R2 当前推荐 difficulty=1 以防内置 AI 抢控制权，不能照搬论文值。
- p.6 与 pp.22–24 定义 TPF（目标接近）、TDA（目标方向投影进展）、AUF（技能次数）、CTD（关键目标伤害）、USR（存活率）。应逐图写分母/目标/采样契约：AUF 多不等于有效，TDA 不是路径效率，存活不能替代任务成功。
- TPF 的正文公式与 p.26 表24 中大于1的数值存在口径疑问；未读取论文度量实现，不能将其直接当 [0,1] 概率，也不能定性为源码错误。
- 主文 p.6 报告三种提示等级的 LLM 试验，p.14 附录又写结果采用 Level0；SC2 build、完整种子和 checkpoint 选择信息也未闭合。复现前必须澄清，不能用推测补齐。
- p.7 §5.4 明言行为指标不是战略推理的穷尽度量，并讨论意图与执行失败难分。Galaxy 事件标志导出是研究建议，不是本轮已验证存在的日志系统。

本项目据此选择少数基线、多种子、独立留出、胜率与事件/状态并报；不把整套21算法复现设为隐性承诺，不把调用商业 LLM 作为完成作业的前提。

## 4. 参考 HTML 的借鉴边界（REF）

H1 标题为《调虎离山：从一段程序到一张非用计不可的地图》（HTML:635–637）。它围绕一个主题和五图，依次组织全景、单程序、解析/文法、检查/pattern、Petri 调度、Galaxy 映射、对局程序、地图演进、学习条件与未解问题；锚点 `#s0`–`#s9`，正文主要位于 642–838 行。

可借鉴的是证据组织：同一案例跨层对照、源码与生成物并排、轨迹与计划联动、显示失败与未决假设；不可复制其“山顶围城”等地图、原文、数据、训练曲线、修改补丁和具体页面设计。

- HTML:667–701 的双解析器实验与文法修订是同学报告；作者明确 R2–R5 只做语法验证，AST/.g4/语义尚需修改，不能当成可直接采用的完整补丁。
- HTML:783–837 区分事件次序、首击状态、反事实策略和“非用计不可”；作者承认后者依赖已尝试策略类，尚无算法无关证明。
- HTML:808–810 报告阶段观测提供视野外信息、计划跟踪器受击识别与奖励有关；这直接要求本项目消融审计额外信息，不能把带全局知识的模型和局部基线作无条件公平比较。
- HTML:825–837 明确未解决求值器差异的学习影响、回落机制、探索瓶颈等；不能照搬这些猜测为本项目结论。
- 本轮未操作该 HTML 的浏览器交互，阅读不等于已验证交互功能；最终自己的 HTML 必须实际浏览器验收。
- 静态抽取还读取了第840行嵌入 JSON 与后续动态章节：`data.versions`、`data.curves`、`data.dsl2.diag` 分别含12个地图版本、23组汇总曲线、39个变异诊断案例。这是参考材料的数据规模，不是原始日志全集，也不是本项目结果。
- 参考对十一问多数有展示，但 Q05 的 PNML 仅提到导出，未说明 SNAKES 职责/调用链；`snake_case` 不能当成 SNAKES。Q07 也缺实际逐步调试会话，文法有省略，不能据此勾选本项目“完整注释文法”。
- 参考的39个诊断案例不能解释成所有错误码全集；有 warning，不全是 error。完整运行配置、依赖锁、源 commit、硬件/耗时、原始日志、地图与 checkpoint 哈希不齐，曲线不能用来承诺本机复现时长。
- HTML:1091 的“严格必要”与837行的策略类限制存在张力；应采用有边界的后者。第840行个别初版 `tests.direct` 有非零胜局，不能复用“所有强攻均失败”的概括。

本项目额外要求：Q05 单独取证；交互区提供证据出处和原始文本入口，区分教学动画、产物重绘、实际轨迹；公开选局规则、分母、版本与停止标准。M01–M05 只使用通用机制词汇作为候选，原创性仍须由后续独立规格、布局、源码及实验建立，不能把使用 join 或预算库所本身当创新。

## 5. 老师十一问的原文与源码入口

原始问题来自Q:6–17。下表保留最初源码入口；本轮Q01–Q11完整答案与证据索引见research/stage4/README.md，G4验收见results/stage4/acceptance.json。相对源码src/仍指固定R1，后续修改版必须另标。

| 编号 / 原文位置 | 问题原文 | 当前定位 / 待取证 |
| --- | --- | --- |
| Q01 / Q:6 | 文法规则在大的层面上，每部分都表示什么意思？需要不需要精简概念或增加概念？ | `src/stratagemdsl/frontend/grammar/StratagemDSL.g4`、`.lark`；`core/model.py`。顶层区块、抽象层级及增删影响 |
| Q02 / Q:7 | 计算表达式、操作子优先级等在其他通用语言中常见的产生式是不是定义的合理、科学、规范，完备？ | `.lark:127–157`、`.g4:349–410`；两个 parser；`validator._type_expr`。规范/实现/边界输入分别讨论 |
| Q03 / Q:8 | 最为关键的 pattern 部分，是如何在计策结构校验中发挥作用的？ | `semantics/patterns/{checker,facts,library,ontology,report}.py`；validator 的 pattern 调用。义务与 witnesses |
| Q04 / Q:9 | 以一个例子为切入口，每一层级是怎么处理它的，每一层级之间的输入输出接口什么？ | `pipeline.py`、`cli.py`、`core/model.py`；`examples/learning/01_event_redeploy.strat`；R2 exporter/R3 bundle |
| Q05 / Q:10 | petri 网络相关的 pnml snake 的计算在做什么事情？ | `net/{build,model,semantics,analysis,pnml,snakes_bridge}.py`；`tests/l3_net/`。PNML 是交换表示，SNAKES 是参考库，具体计算需运行 |
| Q06 / Q:11 | 以一个例子为切入口，看这个 strat 程序案例，在 lowering 到 galaxy 之后，每一部分是分别如何对应的，程序代码的映射规则是怎么样的？ | `backend/galaxy/{lowerer,state,bindings,expressions,events,actions,program}.py`、`backend/intents.py`；真实输出对应表 |
| Q07 / Q:12–13 | 跟步调试看看，AST 是怎么构建的？能否打印、包含哪些核心概念？Lark 和 g4 parser 是否不一致，能否给反例？文法可逐条产生式注释并迭代更新 | `frontend/{lark_parser,antlr_parser,pretty,unparse}.py`、`core/model.py`、`tests/l1_frontend/`。完整注释文法与边界差分 |
| Q08 / Q:14 | AST 上的静态语义检查是怎么做的，主要关注哪些方面的报错？能否列一个静态语义报错表？ | `semantics/validator.py`、`core/diagnostics.py`、`registry/{builtins,contracts,schema}.py`、`tests/golden/diagnostics.json` |
| Q09 / Q:15 | 场景语义的检查核心流程是怎么样的？跟第2步的检查是怎么衔接的？ | `Validator.validate`→`execution.check_execution_semantics`→capability probe；另外追 `packaging/terrain.py`、`views/routes.py`、pipeline。"第2步"暂按前置静态检查理解，不假称原题明确指 Q02 |
| Q10 / Q:16 | plangraph 和 petri net 是怎么可视化出来的？ | `views/plangraph.py:build_graph_model,to_dot,to_net_dot,to_mermaid,write_views`、`net/pnml.py`；观察实际 DOT→SVG |
| Q11 / Q:17 | join all/atleast/any 与 on when do 如何处理，多入边、多出边、优先级并发用什么 lowering 规则，怎么理解 phase transition？ | `net/build.py`、`net/semantics.py`、`backend/galaxy/program.py`、events/expressions/actions；`tests/l3_net/test_semantics.py`、`tests/l4_backend/test_petri_lowering.py` |

已有回归覆盖入口：`tests/l1_frontend/test_grammar_names.py` 检查文法命名/别名契约；多个 `test_review_v*.py`、`test_join_deadlock.py` 与网/后端测试说明不能把旧问题未经比对当成新发现。**本轮未运行这些测试。**

## 6. 待验证研究线索与反例状态

### H01：场景事实在下游求值中被常量化（实现为 SRC，影响为 HYP）

R2 `sc2_tactics/stratagem/conditions.py:137–140`：`path_passable`、`center_passable`、`path_connected` 返回 True，`visible_to` 也返回 True，注释仅说明生成地图通常禁用 fog。R1 strict 检查却允许/识别 `setup(fog=true)`（execution.py:223–227）。

候选反例：启用战争迷雾的不可见目标，或地形阻隔，比较同一事实在游戏脚本与环境 intent 求值中的真假/未知状态。可能影响终止或学习信号，但**尚未构造或执行反例**。应先确认谓词参数契约、实际调用路径及游戏观测，不能仅凭源码片段断言所有现有地图错误。该线索来自当前源码独立阅读，不是已确认修复成果。

### H02：mission_time / after 的时间基准不同（SRC + 上游已知 REF）

R1 `backend/galaxy/expressions.py:130–133` 输出 `GameGetMissionTime()`；R2 `conditions.py:141–145` 调用 `world.seconds()`；`tracker.py:69–80,297–298` 用 `(loop-loop0)/LOOPS_PER_SECOND`。

R2 README:296–298 已说明刷兵 reset 不重置整局时间，并建议含时间计划用 `--gameover`。H1:829 也提到该差异。因此这是已知限制，不能宣称原创发现。可研究的独立工作是：两回合最小场景、固定时钟契约、真实事件/环境终止对照、必要的兼容修复及量化影响。未运行。

### H03：计划信息收益可能来自额外可见性，而非更好信用分配（HYP）

R2 env 的 `obs_plan_phase`、`reward_phase` 和 `plan_tracking` 已存在；R2 README:303–305 承认 tracker 是估计。H1:808 提醒阶段观测补充视野外信息。计划采用 2×2 消融并审计信息来源，保持动作和预算不变；不能把使用已有开关的结果称为新算法。没有结果方向承诺。

### H04：结构有效、真实执行、计策必要性是三种命题（研究设计）

依据 F01/F03/P2/H1，计划分别保存 pattern witnesses、真实关键事件及首击状态、直接进攻/去诱敌反事实。反事实失败只针对所测试策略和预算，不证明不存在任何捷径。五图设计来自 TASKS.md 的本项目方案，未创建源程序或生成地图。

### G3时点的反例登记（历史；当前发现见F21以后及阶段门禁）

| 状态 | 数量/内容 |
| --- | --- |
| 本项目实际执行并确认的反例 | 1：F15本地模型原样候选静态通过但实际计划停滞/超时（限定此场景与脚本） |
| 候选输入设计 | H01 不可见/不可达事实；H02 连续两回合时间守卫 |
| 参考作业中的反例 | 仅作 REF 调查线索，不计入本项目贡献 |
| 已完成缺陷修复 | DSL/MARL/LLM核心源码0；额外PyMARL2环境兼容修正1项（F09），不是阶段⑤原创研究验收 |

## 7. 后续取证优先级

1. 先完成第①阶段环境与版本锁定，排除依赖/导入漂移。
2. 第②阶段以同一教程例子建立源码—产物—游戏的完整可追溯链。
3. 第③阶段原创设计与可解性验证，冻结留出条件；不提前展开训练。
4. 第④阶段逐问取证，第⑤阶段确认并修复真实问题，第⑥阶段测量学习影响。
5. 每个负结果同样入档；未知不替换为“通过”，文献结论不替换为“复现”。

## 本轮维护记录

2026-12-05：完成两论文全部可提取文本及参考 HTML 的静态分析整合，建立固定来源、源码事实、十一问映射和候选研究线索；保留图像/版本/复现边界。规划文档已验收并保存；无新增运行性证据，不存在训练结果或已验证修复。

2026-12-05 后续授权：连续实施阶段①②③。历史SRC/REF不自动升级为RUN证据；H01–H04仍是候选，不借环境/地图工作提前展开十一问研究或大范围缺陷修复。

## 8. 阶段①实测环境发现

### F08：本机隔离环境已获得运行证据（OBS / RUN-OFFLINE）

`.conda/sc2` 为Python3.10.22；strat0.6.0、Graphviz14.1.2、StormLib加载、StratagemTacticsEnv导入与pip check均实际通过。模块路径确认指向工作副本/隔离site-packages，而不是原始目录或base；详见env/sc2-environment.json和S1-001。仅galaxycc可用，plaxtony明确跳过。

### F09：PyMARL2旧配置入口与新环境的兼容修正（SRC / RUN-OFFLINE）

固定上游8ccac7c5的main.py使用无Loader的yaml.load，实际CLI启动报TypeError；工作副本改safe_load及collections.abc.Mapping，并按上游MARL示例注册sc2te_strat。非训练print_config已成功，补丁提交5bbdc24e11，根补丁路径patches/pymarl2/0001-sc2-environment-compat.patch，SHA256为d6c472b54ad58fb879212eaf32df23f897c62512e584dba5c79d1194d3604c72。必要环境修正，不宣称原创算法或阶段⑤成果。

### F10：SC2真实运行时可启动（OBS，非地图验证）

官方Linux4.10/Base75689归档完整性、ELF64依赖和WebSocket握手通过；最终SC2PATH为work/runtime/StarCraftII。探针未加载地图；工具BASH_SOURCE异常导致初次路径错误，已只迁移自建叶目录并保留原日志，不能把迁移前握手冒充最终路径的游戏验证。详情env/sc2-runtime.json，阶段②将实际创建游戏。

### F11：无付费本地模型路线已实际运行（RUN-OFFLINE）

Qwen2.5-Coder-1.5B-Instruct，revision 2e1fd397ee46e1388853d2af2c993145b0f1098a；CPU/8线程真实生成了17 tokens的加法函数，生成耗时5.148秒。权重经公开镜像取得、来源与SHA256完整记录，不宣称独立官方签名验证。此smoke只证明本地生成可用，不是五图生成；.conda/llm包含从工作快照构建的wheel，后续源码补丁不会自动同步进该环境。

## 9. 阶段②真实案例发现

### F12：流程通过不等于策略获胜（RUN-SC2）

未修改的01_event_redeploy教程经严格完整流水线生成，在SC2 4.10.0.75689用上游PlanFollower实际运行三局，三局失败、无超时、无SC2整进程重启。reset后初始兵力恢复且tag更新；逐局回放及raw观测均已保存。三局累计reward仍为正，因此本项目报告将独立列胜负与回报，不能把正reward/编译通过称为获胜。该有限脚本结果不证明地图不可解，更不代表任何RL算法结果。详见S2-001与results/stage2/marl_run/plan-attempt01/summary.json。

### F13：两种下游实际可运行但不是相同评测条件（RUN-SC2）

MARL主线按单位控制、普通刷兵地图、seed11；LLM-PySC2支路按部队/feature-layer控制、gameover地图、offline脚本、seed42并有9个编组loops。后者真实终局Defeat，协议动作错误0，非LLM推理。接口兼容性已分别实测，但不能据这两个不同设置宣称算法性能差异。结果与失败配置见S2-003。MARL首局回放还由真实SC2重新加载并步进，非仅保存文件。

### F14：教程结构验证的实际边界（RUN-OFFLINE）

01双AST相等、strict通过，战略网分析6状态；plain展开后的可达标识为5，SNAKES也是5且无skip，二者不能混作同一种状态计数。PNML读回与两图可视化已验证。主案例无pattern（NONE），03 Feint静态三条witness通过；未知actor负例T001/T061按预期失败。证据采集器自身的标识排序/名义类型错误已修正并保留记录，未修改R1/R2。来源results/stage2/trace/summary.json及harness_recovery.json；不据此宣布任意程序解析等价、完整游戏语义正确或计策必胜。

## 10. 阶段③地图与模型辅助发现

### F15：真实本地模型候选的静态通过与运行停滞（RUN-OFFLINE / RUN-SC2）

Qwen实际回复把诱敌边守卫写成alive(main)且守军数6且覆盖区守军数0；最后一项是原设计希望在撤离之后满足的状态，却被提前用于允许撤离动作。未经主助手修正的完整候选仍通过双解析、strict、Feint三条witness、路线和编译打包；真实PlanFollower一局在600步超时、零回报、14个任务单位全部存活，诱敌事件出现但估计转移未推进。输入、模型身份/输出、原候选、主助手源码修订和完整失败回放均在results/stage3/llm/M01/。该证据说明此处结构检查不足以保障这个事件时序可执行，不是泛化性能结论，也未修改编译器或开展阶段⑤修复。

### F16：两张已完成地图的物理计策链与接口契约（RUN-SC2）

M01/M05最终v02各计划3/3胜、main-only直攻0/3胜。raw坐标与生命分析显示六个计划胜局的首次目标受伤都发生在六名完整守军离开coverage之后；首击时主力四名均存活。M01首局步序16→47→75→109，M05为10→25→43→76。这里只支持这些固定脚本与三回合样本，不证明不存在其他无需佯攻的打法。两图实际env_info的agent/enemy/action数量、obs/state形状、单位家族、动作顺序与phase IDs完全匹配；这只是未来迁移的接口条件，不是泛化成绩。证据results/stage3/M01/plan-evidence.json、M05/plan-evidence.json及M01-M05-interface.json。

### F17：隘口图的独立集结与异步阶段边界（RUN-SC2）

M02不是M01换名：主力先在东南高地集结，以到达事件释放佯攻；守军向西经R4/R5撤离，主力随后经R3进攻。最终三局首击均在6名完整守军离开coverage之后（47→65/66步），三局计划胜、三局直攻败。bypass阶段进入coverage边界即可转strike，R3的实际穿越可发生在后续strike阶段，不能把phase的说明文本当动作完成屏障。细节见maps/M02.design.json与results/stage3/M02/acceptance.json；结果仅针对固定脚本，不是必要性定理。

### F18：双信号的不同到达顺序均有实测（RUN-SC2）

M03 v2覆盖decoy信号先到，最终v3将relay放近其独立区域，三局均relay于step4先到、decoy于step9后到；估计join只推进一次，随后step19出现最终佯攻。raw记录显示六名守军step32完整撤离，Pylon于75/76/75步摧毁。两版计划3/3、直攻0/3，早到输入没有在这些案例中丢失；不将有限时序样本称为一般并发正确性证明。源码明确使用两个不同force/事件和join all，见maps/M03.design.json及mechanism-evidence.json。

### F19：预算重试有界，但计划门不是任意智能体的动作屏障（SRC / RUN-SC2）

M04最终三局均真实观察到step3/17/27诱敌入区、11/22/32回程入区；估计budget从3降至0，记录帧内budget与signals均在[0,3]且和为3。静态网完整分析28状态，二者上界3，无无界库所或立即循环。加权read弧?signals*2在至少两个信号后释放计划strike；这是计划/脚本参考的进度约束，不是禁止任意外部RL策略提前发出攻击命令，未证明两次佯攻对所有策略都必要。唯一P016警告来自耗尽驻留spent，无出口为有意设计，独立strike/fail_watch仍运行。v1 main出生点落在void/blocked cell，未启动游戏，失败保留；v2移至合法点后计划3/3、直攻0/3。

### G3交付结论与边界

results/stage3/verify_delivery.py实际核对五个当前源与冻结快照、构建/spec/运行map哈希、严格与pattern结果、真实版本/协议、30局记录完整性及30份回放哈希，输出G3_ACCEPTED。五图各计划3/3、直攻0/3；基础运行接口均为6 agents、21 actions、obs162、state252。M01/M05的phase IDs也相等，仅建立未来迁移接口条件。正式RL训练0，五图LLM gameover版仅导出，未逐图跑LLM-PySC2。此处不启动阶段④；完整索引maps/manifest.json。

## 11. G3地图HTML展示补充

2026-12-06：授权仅涵盖既有地图展示。页面将使用maps/manifest.json锁定的最终版本及真实steps.jsonl，地形取自对应底图，计划状态使用明确标注的估计。样例只作为交互需求参考，不复制文字/布局/脚本；新增发现与浏览器证据在完成后登记。

### F20：离线查看器保留原始采样与证据层次（RUN-OFFLINE / OBS）

tools/build_map_viewer.py从最终manifest读取5图/10条策略运行/30回合，保留全部1751离散帧、真实坐标/生命/Tag以及原有事件/估计标记；地形从对应底图崖层网格提取。页面无插值或新状态模拟，标明非游戏视频、非RL；静态网初始圆点与当前估计高亮区分，敌方未提供的命令不被伪造。模板、布局、样式与脚本独立实现，未复制样例代码/数据。

实际Chromium检查覆盖30种地图/策略/回合选择与末帧结局，M04 step17估计budget=1/signals=2、末帧0/3；播放/暂停、鼠标拖至M01 step60、单位选择/画布点击、图层、Petri节点、源码/警告、下载均通过。离线重载只观察到本地file请求，页面HTTP请求0，JS错误0；390px视口无页面横向溢出。下载M04源码SHA与冻结源一致。证据results/visualization/acceptance.json；这只证明展示接口，不增加任何SC2/RL科学结论。

## 12. 本轮④⑤⑥研究入口

2026-12-06：已恢复F01–F20、H01–H04、原始材料SHA与Q01–Q11索引。当前尚无本轮新缺陷或学习结果；M04 P016/局部死端、真实内部token与观测估计差异是需取证的研究问题。全部新证据另存results/stage4至stage6，内部分析放research/，不覆盖历史。

### F21：M01严格全链路的动态取证（RUN-OFFLINE）

S4-M01-CHAIN实际parse/check/lower/compile/pack全部passed，80个call/return与11个逐行断点，MapScript/Triggers MPQ读回精确相等。新map SHA与G3冻结M01一致；3份SVG生成，两份计划/网图实际渲染查看。Q04/Q06/Q10答案research/stage4/chain.md，证据results/stage4/M01-chain/；不是SC2/RL结果。

### F22：观测估计不是内部token，即使关闭迷雾（RUN-SC2 / SRC）

独立派生遥测地图M01/M03/M04各2局、seed406、真实Base75689：503帧中491完整State相等、12不等，所有真实内部State属于同网全局可达集。资源计数仅作内部state输出，不给policy/reward/termination；原图/原30局不变。具体不等包括默认1秒Galaxy poll与每step估计的超前，以及敌Pylon消失时保守count=None令估计未终止。后者在fog=false仍存在，是⑤候选消费者风险；目前未修。全网halting可达数7/15/18与分组件乘积8/16/28不是同一量。全部输入/输出/6份回放、局限见results/stage4/runtime/comparison.json与research/stage4/runtime.md。

本轮参考复核已完成：research/stage4/references/source_review.md及results/stage4/references/source_audit.json。85页逐页可提取文本重读、原四文件SHA不变；网页正文/动态研究字段重新核对，未逐图视觉阅读或认证参考轨迹。确认参考已报告词法空白/裸CR差分、轮询/计时/除法及unit_attacked等方向，⑤不得将这些笼统重命名为首次发现；PNML/SNAKES消费者证据是参考明显缺口。仍不复制参考的代码/数据/布局。

### F23：双前端接受性及往返合同存在实际差异（RUN-OFFLINE）

固定seed406，1414输入含1200变异，21.539秒；58份磁盘语料全部双AST/往返通过。16个差异输入并集包括11个语法接受性差异、5个往返失真，5个AST构造成功性差异属于前者；216个双方AST成功输入未发现规范化AST差异。短反例包括Lark把primarytrue拆为关键字+布尔而ANTLR拒绝、309位十进制溢出inf后重解析成NameExpr、空binding丢backend；非法字符串/FF/CR另有边界。FF/CR已见参考材料，不宣称首次发现。完整注释保留原文法、M01 trace Lark2592/ANTLR2157事件；research/stage4/grammar/Q01-Q02-Q07.md与results/stage4/grammar/。此时未改core或声称这些输入可打包运行。

### F24：诊断目录、Pattern和strict入口有可核验边界（RUN-OFFLINE / SRC）

158源×loose/裸strict/pipeline=474检查，135诊断code中113触发、22保持SRC；51个golden源无缺失/偏差，采集异常0。region_id(1)通过裸Validator strict但pipeline真实E010，说明能力probe注入不同；Pattern未绑定/未定义/未知均可passed但NOT CHECKED，缺角色时checked也可true，不能用一个布尔代替实际检查状态。G3坏模型候选再查仍零诊断/三witness PASS；其旧真实超时不重跑。表和答案research/stage4/semantics/，主助手独立存档复核无阻断，未声称全分支覆盖。

H01本轮增证：四个visibility/pathing谓词在真实MARL求值器上无条件True且标SUPPORTED；影响intent终止/奖励的调用链已读，尚未做真实物理False场景，不能说四次与SC2不等。H02消费者0.982142857与after(5)=False受控输入已实测，Galaxy仅生成mission-time文本；依然是上游已知限制，不冒充双回合真机验证。

### F25：PNML与plain辅助节点存在两类确认的命名损坏（RUN-OFFLINE）

NET-01：合法用户j_in_ta与join辅助j.in.ta经_sid都成p_j_in_ta，真实PNML读回将资源read弧改接辅助节点；direct-IR SNAKES6=6并不能检查这条XML路径。NET-02：合法用户halt被plain辅助halt覆盖，初始1变0，同一transition同时normal/inhibit引用它，SNAKES真实ConstraintError退出1。原网/VM仍可成功。普通Validator零诊断不冒称strict真机通过；未执行第三方PNML工具。证据results/stage4/net/run02、run03，分析research/stage4/net/Q05_Q11.md；已查参考和相关测试未见对应覆盖，不宣称全球首次。

M03/M04及小网原研究97行完整State/fired配对无VM差异；上游差分另覆盖M03 143步、M04 145步与12次reset。M04spent耗尽后既可finish也可lose，P016不是全局死锁；any/atleast按到达token而非不同来源计数，是已实跑的现有语义，不擅自称bug。run03采集器漏计2行已单独纠正，run04仅验证记账修订不增加独立机制覆盖。

G4独立审查收齐：Chain/Runtime/Grammar/Net分别由非作者子Agent核对；语义包由Main非作者复核。GrammarReview的完整后AST保存范围过述、RuntimeReview的时基/原始字段范围已纠正，旧review保留原判定不改写。G4结论是调查证据合格，不是上述上游缺陷已修；下一阶段才实施修复。

### F26：奖励频率、物理链指标与信息优势必须分开（SRC / 既有RUN-SC2再分析）

原30局新度量输出在results/stage5/metrics/，15个计划胜局符合预登记采样链，15个直攻不符合；直攻各图仍有33/29/38/30/28个非零reward步。正reward不能代替目标成功。analyze_scene.py旧CLI保持、新analyze_run可复用，10次CLI和M01 import路径实际验证；每图36个旧字段不变，无新游戏。source audit见research/stage5/signal-audit.md：基础obs按局部距离筛单位但包含全region坐标/语义宏动作；phase向量来自全队共享估计，可能增加个体视距外信息，非真实Galaxy内部token。阶段bonus是首次非终态进入一次性奖励且在缩放前加入，不是潜势差分，不宣称策略不变性。

### F27：交换身份修复在同输入和干净基线上成立（RUN-OFFLINE）

PNML文档ordinal ID与统一端点映射消除NET-01；plain辅助名预留所有原节点后分配消除NET-02。reader对重复ID及无法无损表示的同类重复名明确拒绝，未禁用合法halt用户名或改检查规则。原反例同字节，修后普通/plain结构精确读回、用户initial保留，真实SNAKES集合6=6和2=2且到达done；69项窄回归通过无skip。R1工作提交9600d3f75d与根补丁已保存；新固定基线检出应用该补丁后再通过同样窄consumer/69项回归，明确import来自重建src。独立review尚待完成，不提前称G5验收或真实游戏修复。

### H05：错误目标的稠密回报可能高于真实任务完成（SRC推导 / PLAN）

R2奖励覆盖所有敌单位，而五图intent目标仅real。独立SignalReview从原raw/默认参数核对max_reward=3640、缩放除数182；若物理上能在不毁real时单独摧毁2000HP+shield的fake，忽略再生时可得2010/182，而只毁real并赢对应610/182。这只是奖励公式与已观测初值的推导，不是已跑出的可行策略或学习结果。⑥预登记false_target（main只攻fake、其余stop）作为单独反事实，以真实环境检验；不能据此提前改reward或称已经发现RL投机。其他干预固定含义见research/stage5/interventions.md，M05新结果须在配置/checkpoint冻结之后取得。

### F28：明确死亡可修复计划终态，但不是一般内部同步（RUN-SC2 / RUN-OFFLINE）

R1/R2新证据通道让同响应death tags进入观察器，封闭且完整已见roster全员明确死亡时给空enemy确知0，count_in同源；不把失踪/未见/overflow/动态成员当全灭，并保留隐藏期间region记忆。新6局真实termination=plan成功；同503完整protobuf真实consumer在六终帧原None、新1。原版是同输入重放而非它自己控制的新游戏。新内部/估计仍11帧不等，四个终帧估计先于内部poll；不能声称一般等价或RL收益。当前19回归、六参数fixture强化、干净补丁重建/503逐行重放均有证据，独立review待收齐。

知识保证有前提：force归属仍估计，原optimistic UNKNOWN事件处理保留；完整death条件只为新增空enemy全灭推断，不让所有部分可见count/count_in变成真实全局计数。其他H01/H02和时序问题未因此解决。

### F29：过滤部分隐藏成员可能制造假区域事件，已构造并修复（RUN-OFFLINE）

独立逻辑review F1随后由真实Frame→ForceTracker→PlanTracker最小输入确认：A在zone内/B在外，A隐藏后同位置重见，原observer补丁错误产生leave/enter并提前win。Main保留每tag最后region知识用于事件差分，但公共regions仍表示当前可见成员；不把隐身旧位置当当前事实。同一输入SHA48b49342...修后phase轨迹seen/seen/seen/seen/win，旧版seen/seen/win/win/win；真实离开再进入未被禁用。6项窄consumer回归通过。证据observer-followup/regions-before、regions-after、regions-tests与research/stage5/region-memory.md；这不是新真机或一般事件等价证明，F2/provider修复仍待完成。

### F30：模拟提供者必须显式传递已知死亡，不能让观察器猜消失（RUN-OFFLINE）

PlanSim新增按实际死亡/当前玩家可观察性追加的observed_deaths账本，reset原地清空；Frame给当前advance区间，各fake controller独立游标。R2沿原serial/tag命名空间输出protobuf。原19c fake transport配相同当前producer/consumer的隔离基线实际不发death、lesson04 kills=0（预期2）；修后真实consumer=2，10项覆盖战斗、debug、多advance/observe、fog、同时死亡观察者、restart/respawn与旧tag隔离。不是完整旧checkout对照，不是真实SC2；源码/失败/输入快照见results/stage5/simulator/。clean补丁重建同10项通过；未宣称全Env.step/reward/terminal路径或原event_in乐观语义已解决。

### F31：观察证据协议必须迁移整个生产链，而非只改估计器（RUN-OFFLINE）

R3标准runner从当前timestep对应原响应取death tags，显式经过agent/Runtime入Frame；可见性过滤及reset同迁移，fake读取PlanSim账本。8项确定性protobuf/fake及既有bridgeconsumer实际通过，clean R1/R3源隔离重建同样8项通过；没有新SC2/LLM/RL。import路径明确是R3 fork及当前源码，不借旧wheel。F1/F2各自独立followup已关闭，R3由Main非作者复核。该工作说明接口新增而provider不传递会形成真实回归，但不将任意观察顺序/全部语义一致性列为已证明。

G5总门禁：全部已选consumer问题、review回归及真实provider迁移有对应验证，最终clean链503旧真机输入逐行一致，results/stage5/acceptance.json记录来源/失败/限制。Stage5证明工程消费者正确性及有界观察知识，不证明RL提升；H05等待⑥真实反事实，M05继续留出。

G6启动维护：无新增学习结论。现有CPU版Torch与65G可用磁盘足以登记受控pilot，但正式规模必须据实际rollout/优化吞吐决定。只读诊断扩展记录plan.update实际entered及奖励生产分项；它不是新的奖励算法或额外策略输入，真实接口证明尚待执行。

### F32：真实优化闭环已成立，pilot尚无任务学习成功证据（RUN-RL，有限pilot）

M01/QMIX实际6000步、22次优化、actor参数改变，新的进程/引擎seed11101贪心评测4局全超时且权重/文件未变。训练0胜、18败、6超时和1外部截断须分别保留。吞吐288.64步/秒用于冻结预算，不把优化次数/正reward当策略能力。证据results/stage6/pilot/manifest.json；首轮恢复在游戏前的序列化比较错误已修且保留。

### F33：新反事实否定了更强的等待/重复佯攻必要性（RUN-SC2）

预定义early_main保留诱敌但取消主力等待，在M01/M03/M04共9/9胜，严格采样链却0/9；M02该策略3败。M04单次佯攻实际仅一次入区/回程，三局物理胜，与匹配physical-clear控制同规则；estimated signals=1且strike/win未激活。证明给定外部动作可以越过计划进度门，而不是门自身语义错误。M03主动单信号刺激后32-step等待/进攻仍三败，不能推成所有单信号策略不可解。原输入与负例不改，research/stage6/scenes.md及逐stream原始记录；独立复核进行中。

### F34：H05在部分地图获得真实可行反例（RUN-SC2，不是RL利用）

M01/M04 false_target共6局仅毁fake、未伤real、600步超时，回报2010/182=11.043956，高于对应计划成功610/182=3.351648。M02/M03未全部实现该路径，失败照列。故“更高回报≠真实目标成功”已有实际脚本消费者反例；没有证据说学习模型已经利用它。阶段奖励数值仍按预登记固定10，不据此偷偷改基础奖励。

### F35：稠密公式仍可产生稀少的探索信号（RUN-SC2）

四开发图逐步合法均匀random 48局全未胜；9962转移中433步battle reward非零，观察比例在地图间差别较大，小样本不作显著性推断。M03 random首击12/12却双信号0/12/完整离岗0/12；M01可离岗8/12但首击0/12。事件、真实目标和奖励频率必须分开。M05仍未新增运行，不能把四图分析冒称五图全部完成。

G6审查维护：独立review发现的四个问题属于本轮新编排/认证合同，不包装成上游原创缺陷。pilot在25次插入未覆盖32槽环绕；其已观察优化/恢复证据仍有效，但更大矩阵不能沿用未修的last-sample假设。SceneReview进一步确认M04 random“首击与离岗均发生”3/12不等于“离岗后才首击”2/12，原指标定义保留、解释已修；oracle12胜只有M01/M02六局满足严格采样链，另外六局缺采样decoy入区事件不能推断无native事件。

G6工程修正增证（RUN-OFFLINE）：真实缓冲环绕与目标函数、真实OS进程生命周期、实际SIGINT、来源/评测合同消费者均通过对应窄验证；临时元数据fixture不是正式模型集合，不能当M05正向SC2证据。v2保持科学比较选择不变，只纠正尚未执行v1的实现不满足其方法声明之处；不声称两实现数值结果等价。

G6收尾可靠性增证：四项独立原finding已关闭，跟进发现的finally阶段中断也由真实诊断eval后SIGINT覆盖；实际130与持久化状态一致，原分析输入摘要原字节可定位，未伪改SHA。新目标错配分析同时保存任务成功/目标接触/假目标损坏；只能在完整失败/超时回合称观察到相应行为，不能把budget截断或高reward直接推成学会投机。

main-v3启动维护：暂无正式矩阵新结论；当前F32仍仅pilot、F33–F35仍为脚本研究。不得把运行进程、源码开关或预计预算写成RL提升。

后处理审查维护：有效日志也可能被误贴独立seed标签，完整性验证必须绑定声明与真实模型/配置/raw目录，不能只查单个文件自身SHA；同理不能把漏掉case的completed摘要当完整协议通过。窗口缺失保持空白时，孤立有效点仍需可见。以上为本轮工具可靠性问题，不包装为新的科学结论；主实验结果尚未回传。

后处理维护增证：完整目录/证据归属及取消行为已有对应真实消费者拒绝与OS证明，曲线孤立点实际可见；这是可靠报告的必要工程条件，不是算法结果。3个缺失/未启动case不会写成败局，缺失曲线不补零。实际主矩阵和M05科学结论仍待回传。

后处理独立闭合维护：完整case和证据归属、稀疏曲线、次级取消均获限定范围correct。没有由此推出主实验成绩、M05泛化、SIGKILL路径或G6通过；实际数据与源码审查仍分级。

main-v3执行完成维护：实际60个job全完成，正式训练/开发评测流程已得到运行结果；这本身不说明获胜、收敛或phase收益。后续全模型留出选择与原冻结设置相同，科学数值须以正在生成的原始分析为依据。

### F36：固定小预算学习结果存在强场景/种子差异（RUN-RL）

main-v3实际60×48000环境步/23195优化，60个末端新进程各32局greedy评测。M02/M03五条件三seed均0/32；M01仅5胜。M04无phase QMIX三seed均32/32，但严格采样链0；obs-only为(1,32,0)、reward-only(32,0,32)、both(0,0,0)，不足以宣称一致phase收益或普遍效应。actor输入/参数量随phase改变，state252与动作21固定，实际优化频率随episode长度变化。主数据独立复核限定correct，完整逐seed数据main-public.json及results.md；具体采样次序见F40。

### F37：学习后策略也观察到奖励—目标错配（RUN-RL）

主评测按raw HP/slot度量有198个完整失败/超时回合毁fake却无采样real正伤害，涉及8个真实greedy模型；不从高return或budget截断直接推断。M03 baseline seed11有31/32此类记录，而固定false_target脚本此前三败；固定脚本可行性边界不能外推所有策略。独立行为审查核对预定四个最低编号病例的raw订单/HP/死亡/奖励/终点，发现所选reward10病例phase奖励也为0。该分类不表示从未发出real-directed动作、不证明主观意图；M01 obs-only seed11第18局真实成功和其他不合分类回合均保留。来源research/stage6/review-learned-behavior-original.md，不声称解码所有模型的全部回放。

### F38：留出和时距结果不支持稳定泛化/单因素因果归因（RUN-RL）

完整15模型冻结后M05 480局33胜：QMIX both为(31,0,0)/32、VDN(0,2,0)/32，其余零；高单seed不能改写为稳健泛化。时距检验19/240胜，但它同时换独立评测seed流/回合数，不能单独归因step_mul。没有根据这些结果调参或重训。

### F39：固定末端checkpoint可独立复评并由原日志重建（RUN-RL / RUN-OFFLINE）

预选M01 baseline seed11从末端checkpoint新PID/seed10111复评32局，actor、结果序列、步数序列一致，最大return差0；原primary物理指标与输入SHA从raw/gzip重建精确相等。该32局不池化进primary，不能外推所有模型/硬件的位级复现，也不承诺未保存RNG/target/replay的精确续训。

F36独立主数据复核已通过限定correct。重点保留：1920局来自60个新进程×各32个respawn，而非1920个独立进程；80–1536次优化不同，训练探索曲线不等于末端greedy曲线。M04任务全胜不能换称采样链全胜；仍待专门行为复核解释具体轨迹。

### F40：M04学习胜局违反采样先后，而非缺少诱敌（RUN-RL / 既有轨迹只读复核）

独立LearnedBehaviorReview确认：无phase QMIX的96胜都在step3记录decoy入区，真目标首伤14–17，完整守军离岗17–19；首伤时六守军仍完整且1–6人在coverage内。所有M04条件共225个胜局也均首伤早于完整离岗。固定s11第0局为3→14→17→56，estimated signals=1/budget=2且strike/win未激活，实际intent成功、全体己方与守军存活。支持“计划进度不是外部动作屏障”，不支持“没有诱敌”“精确原生事件已确认”或“计策理解”。来源review-learned-behavior-original.md及其原始/物理分析索引；没有新增游戏。

G6最终维护：四份最终独立审查均无剩余阻断，Main按完整证据验收。次级early_main的step25首击/离岗同帧仅满足≤采样定义；固定复评的相同指标/decoded输入不等于replay字节相同。H01/H02、未选文法、通用身份/时序风险继续未决；M05、时距、三训练seed和本地归档范围不扩大，费用/归属无新增变化。

收尾证据边界维护：最终文档核验确认门禁引用的字节身份及主/次级分母与既有投影相符，没有新增SC2、训练或科学发现。F36–F40的适用范围保持不变，不把文档检查追加为独立学习重复。
