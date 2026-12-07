# 当前进度与交接

最后维护：2026-12-07。

## 1. 当前状态

- **当前状态：G1–G6已验收，④⑤⑥连续任务与内部综合审查已完成、提交并推送。** G4入口research/stage4/README.md，G5入口research/stage5/README.md，G6入口research/stage6/README.md；原图/30局/查看器不变。
- **授权边界：完成G6综合审查后停止。** 不再追加训练/调参/评测，不进入⑦正式整理；后续阶段需新授权，付费、凭证及原始资料保护约束不变。
- **当前成果分支：根级成果仓库 `main`**，远端 `https://github.com/fecusoooo/RL_final_homework.git`；三份原始检出不变。
- **当前停点：G6已保存推送，停止，不进入⑦。** 成果提交01a645327c，普通SSH push成功。门禁results/stage6/acceptance.json；60训练共288万步/23195更新、1920主评测、M05 480局、时距240局、固定复评32局及全部控制组完成。四份最终独立审查无剩余阻断；结果research/stage6/results.md，综合research/review-456.md。验收不等于稳健学习。

## 2. 首次规划已完成

1. 读取老师十一问及三个 README；梳理编译、MARL、LLM 三条职责和交接文件。
2. 记录三个原始仓库的基线 SHA 与初始干净状态，建立独立根级成果 Git 仓库，避免将成果落入父目录仓库。
3. 读取 DSL 两份文法、核心 AST、编译流水线、静态/执行语义、pattern、网语义/SNAKES、lowerer 组合、可视化入口与 MARL 导出/环境接口的相关源码。
4. 建立 Q01–Q11 的源码调查入口与验收要求；当前是导航与研究计划，不是完成十一问。
5. 只读盘点硬件、当前解释器/包、常见 SC2 路径、工具和远端可访问性；未更改 conda base，也未安装任何依赖。
6. 建立五个持久化文件及七阶段详细计划；默认候选主题为“声东击西 / Feint”，五图机制和实验方案均尚未实现。
7. 设置 `.gitignore`，排除原始仓库、参考资料、密钥、环境与大体积运行产物；保留材料来源和哈希用于溯源。
8. 阅读两篇论文全部可提取正文及附录（48页、37页）和参考 HTML 的正文、内嵌数据及动态章节；分析已合并到 FINDINGS.md。未逐图视觉核验，不声称论文复现。

## 3. 首次规划验收与保存

- 两篇论文和参考 HTML 的分析、来源指纹、源码导航与真实执行记录已整合进五文件。
- DOC-001：五文件、七阶段门禁、十一问、五图规划、边界声明及关键本地路径等6组检查全部通过；只运行文档检查，不执行仓库代码。
- 规划提交 `55f08ec6ea37418ae32033bcf51a85df98fae75d` 已保存并通过现有 SSH 身份推送到课程远端 `main`。本记录随收尾文档提交保存，具体提交号以 Git 历史为准，不将本文件写成自引用哈希。
- 首次选择性提交因缺显式姓名失败，已仅补本仓库 user.name；HTTPS push 超时45秒，后改用现有SSH成功。根仓库 origin 保留HTTPS fetch URL，push URL设为同一远端的SSH地址；未改全局凭据。

## 4. 阶段状态

| 阶段 | 状态 | 已有内容 | 尚缺 |
| --- | --- | --- | --- |
| ① 理解与环境 | 已验收 | 六仓库固定版本、两隔离环境、SC2 4.10、真实本地生成、依赖锁与源码补丁重建 | 无G1阻塞；可选plaxtony未装明确记录 |
| ② 单案例全链路 | 已验收 | 双解析/strict/网/PNML/SNAKES、Galaxy/XML/MPQ、真实MARL三局与feature支路一局、回放回读 | 教程策略未获胜，负结果保留；不是RL训练 |
| ③ 五张原创地图 | 已验收 | 五原创源/设计卡、两类导出、真实最终30局/30回放、局部模型生成与失败、统一manifest与哈希 | 保留M04预期P016警告；未做正式RL或五图LLM-PySC2逐图对局 |
| ④ 十一问探索 | 已验收 | 完整注释、差分/调试/135码目录、M01链路、M03/M04、6局真实遥测和独立审查 | 有限范围/未决问题明确保留；不是无缺陷证明 |
| ⑤ 原创研究/修复 | 已验收 | PNML两命名缺陷、显式死亡/provider/区域历史修复，真实对照、独立review、三仓patch clean重建 | 原有时序/身份/optimistic与未选语法/H01/H02边界保留 |
| ⑥ RL/场景实验 | 已验收、提交并推送，当前停止 | 60真实训练/288万步、QMIX 2×2与VDN、独立主/留出/时距/复评、129脚本/15oracle、原始合同及四份最终审查 | 无当前G6阻断；小预算/三种子、采样与信息边界、负结果及本地归档限制保留 |
| ⑦ 报告/HTML/答辩 | 仅地图展示补充完成；完整G7未授权 | 离线五图HTML及真实浏览器验收 | 最终报告、十一问/训练结果的完整交互整合、答辩与完整G7 |

## 5. 风险与条件缺口

| 项目 | 当前证据/边界 | 后续处理 |
| --- | --- | --- |
| Python 与依赖 | `.conda/sc2`及`.conda/llm`均为3.10.22，关键导入通过、版本已锁 | 后续命令必须显式选择环境，不混用两套pysc2 |
| SC2 | 官方4.10/Base75689已完成教程、五图和真实回放加载/步进 | 新的运行行为仍需对应窄验证，不把静态通过外推为游戏正确 |
| MARL 训练器 | 固定PyMARL2组件、CPU Torch；真实pilot、60次训练及完整独立评测完成 | 没有CUDA训练/吞吐验证，不由CPU结果外推GPU或大预算表现 |
| 包冲突 | 官方PySC2与LLM-PySC2 fork隔离安装 | 保留实际import路径；工作源码变更时明确重装wheel或更新editable依赖 |
| 磁盘 | 本次盘点分区使用率较高 | 下载游戏/保存回放前做容量预算，不能删除其他项目数据 |
| 语义一致性 | G4/G5已确认并修复所选PNML/显式死亡消费者；H01真实False世界、H02完整时钟及通用身份仍未闭合 | 接受已证明范围，不把阶段验收写成所有语言/游戏语义无缺陷 |
| 真实游戏与替身 | 上游明确声明 fake 只用于流程调试 | 真机门禁不降级，结果按引擎分层 |
| 推送 | HTTPS推送超时；现有SSH身份推送成功 | 本项目已配置SSH push URL，不依赖 gh 登录；后续失败仍须真实记录 |
| 参考材料版本 | 论文、HTML、当前仓库并非自动同一版本 | 来源/页码/源码 SHA 分开记录；参考发现必须重新验证 |

## 6. 本轮连续任务完成与停点

1. 固定材料/SHA、G3地图与旧30局保留，未覆盖历史。
2. Q01–Q11、M01链路、M03并发、M04预算/P016与内部状态证据完成，G4已独立验收。
3. PNML身份与明确死亡证据/provider迁移、同输入反例、必要回归和干净补丁重建完成，G5已独立验收。
4. G6按实测吞吐冻结并完成真实学习、消融、反事实、完整留出及固定复评；所有失败与限制公开，最终独立审查通过限定解释。
5. 综合报告research/review-456.md及G6门禁已完成；选择性保存/推送后停止。不要恢复旧bg任务、重复主矩阵、追加M05调参或进入⑦。

## 7. 维护与保存记录

2026-12-05：整体分析、五文件、DOC-001 验收和规划提交/推送完成；收尾记录随当前文档提交保存。除本项目Git元数据与规划文件外未改任何原始材料；未安装依赖、生成地图、运行项目测试/游戏或训练。当前正式实验为零，阶段G1仍未验收。

2026-12-05 后续授权已记录：连续执行①②③。现进入阶段①，后续实际结果逐项补入，不将规划标为完成。

阶段①完成：G1全部必要证据已齐备，见acceptance.json。环境中途checkpoint `86f26cd2a4` 已推送；G1最终记录随本次阶段提交保存。SC2启动探针、LLM真实CPU生成均成功，但仍未运行任何游戏场景或正式训练，接下来直接开展阶段②。

阶段②完成：完整编译调试证据、两种真实下游接口、三回合重置及真实回放加载/步进通过，见results/stage2/acceptance.json。四个脚本对局结果全部失败，不改教程、不充作训练。G2保存后直接进入五图独立设计与生成。

阶段③完成：M01/M02/M05为v02，M03为v3，M04为v2；最终30局中各计划3/3胜、直攻0/3胜，15个计划胜局首击时6名守军在coverage外且主力4名存活。五图基础运行接口一致，M01/M05连phase IDs也一致。模型错误候选、M04坐标失败及预期P016警告保留。统一验证通过，G3成果随最终提交保存；不进入④。

## 8. 直接使用与复现

- 最终地图/源/spec/LLM bundle/哈希/回放列表：maps/manifest.json。
- 原始实验与失败：EXPERIMENTS.md；最终脚本结果表：results/stage3/summary.csv。
- 环境恢复入口：tools/prepare_sources.py、`/bin/bash tools/setup_sc2_env.sh`、`/bin/bash tools/setup_llm.sh`、`SC2_PROJECT_ROOT="$PWD" /bin/bash tools/setup_sc2.sh`。依赖和原始下载已在本机，不需为了查看成果重复安装。
- 已有环境下独立复现M01（会真实启动SC2，不训练；使用新目录保留历史）：

```bash
source env/activate-sc2.sh
OUT="runs/reproduce-m01-$(date +%Y%m%dT%H%M%S)"
python tools/build_map.py maps/m01_dual_lane.strat --base-map work/repos/StratagemDSL-RL/assets/base_maps/yqgz_te.SC2Map --output "$OUT/build" --limit 600
python tools/run_scene.py "$OUT/build/marl/m01_dual_lane.sc2te.json" --output "$OUT/plan" --policy plan --episodes 3 --seed 11
python tools/run_scene.py "$OUT/build/marl/m01_dual_lane.sc2te.json" --output "$OUT/direct" --policy direct --target real --direct-force main --episodes 3 --seed 11
```

以上是已实际使用工具的复现组合，不代表本轮又执行了一组额外对局。若迁移机器，重新导出任务包以取得新的绝对路径；不要修改归档日志假装原运行发生于新路径。

2026-12-06：追加地图HTML可视化已完成。report/maps.html内嵌五图30回合/1751帧；模板/样式/脚本独立编写，仅借鉴样例的交互用途。Chromium桌面/390px窄屏、全部记录选择、播放/拖动、资源计数、图节点、单位检查、离线和下载均有实际验证；证据results/visualization/acceptance.json。未重跑游戏，不扩展阶段授权。

### 地图HTML查看器

- 打开/分享：report/maps.html（约1.9MB单文件），可直接用现代浏览器本地打开，无需Python服务器、SC2或联网。GitHub源码页不直接运行HTML，下载该文件后打开即可。
- 交互：五图选择、两种脚本与各三回合、播放/暂停/单帧/拖动/关键事件跳转、图层开关、单位坐标与生命、估计计划/预算、PlanGraph/Petri节点说明、源码/数据下载。
- 重建：`/bin/bash -lc 'source env/activate-sc2.sh; python tools/build_map_viewer.py'`。只读取既有证据，输出report/maps.html及results/visualization/build.json；不启动游戏/模型/训练。
- 验收及截图：results/visualization/acceptance.json、desktop.png、mobile.png。已实测Chromium和仿真窄视口，不声称每种浏览器或实体手机均测试。

2026-12-06 G4执行检查点：M01全链路及Q04/Q06/Q10答案完成；新增独立真实遥测6局/503帧，发现12帧内部与估计不等，已保存具体时序/知识边界，未篡改旧证据。文法、语义/Pattern、Petri和材料复核四个独立工作包进行中；⑤⑥尚未启动，等待G4完整独立审查验收。

G4中途保存：M01链路和真实内部遥测检查点已提交`8ceba379a00c7c792729401e1c549bcc7cd40243`，普通SSH push成功（b007355→8ceba37）。其余独立研究/审查仍在进行，不能把此检查点当G4验收。

G4追加：两论文85页可提取全文及参考HTML重读复核完成；Q01/Q02/Q07文法包与真实差分已交付，独立审查已发起。Q04/Q06/Q10的独立ChainReview无阻断发现；其结论仅限该包，不作为整阶段通过。所有本轮源码修改仍仅为研究工具，生产编译器尚未修改。

G4总验收：results/stage4/acceptance.json已建立；阶段独立审查全部到位。真实失败包括PNML错连、plain/SNAKES异常、解析差异，正是G5研究输入，不以删除失败换通过。已保存检查点8ceba379a0、ca1503748b；最终门禁与生成目录/独立审查随收尾选择性提交保存。

G5主助手切片：奖励/观测信息来源审计及五图物理/信号度量已完成并验证，证据results/stage5/metrics/。两个核心修复由PnmlRepair与ObserverRepair分文件实施；原工作树已独立分支，原图/旧数据不改。G5独立审查、补丁导出/干净重建及⑥训练仍待完成，不把源码审计当学习结果。

G5进展：PNML两问题实现已通过69项窄回归，core commit9600d3f75d与根补丁已生成，并在新固定基线R1检出实际应用/重验成功。PNML与主助手信息/度量切片正在独立review，观察死亡证据修复仍在实施；未通过G5总门禁，未训练。主助手指标检查点9caf2a0fc9已推送。

PNML切片已独立验收：PnmlReview无阻断，原文由Main代落盘research/stage5/review-pnml.md（reviewer无write/edit工具）；clean重建已通过，子门禁results/stage5/pnml/acceptance.json。根补丁/证据提交e328447ce1已普通push成功。整体G5仍待死亡证据修复和其独立审查，不启动⑥。

信息/度量切片也已独立验收（results/stage5/metrics/acceptance.json，review-signals.md）；补充实际entered、奖励分项、test_noise=0及训练记录器需要兼容raw/slot字段的约束。两个反例与修复设计已固定；当前剩余关键依赖为ObserverRepair的修复后窄回归/真机对照、其独立review与R1/R2干净补丁重建。不得因两个子验收完成就进入⑥。

G5干预设计已持久化：random、plan、取消诱敌direct、early_main，M03单信号后继续刺激/有限等待进攻，M04单次佯攻与同物理离区规则控制，以及false_target奖励目标错配探针。均为PLAN，未执行⑥。新增H05只作源码推导，物理可行性/学习影响待实测；不据旧M05工程记录调参。

观察器切片已交付并由Main集成：原版/修改版分别独立进程加载，完整protobuf留存，三个fixture失败与jq编排失败均保留。Main加强count fixture后六参数通过，R1/R2 core均选择性commit并导出根补丁；新固定基线检出应用后当前19项通过、三图503行重放逐行相等，未新增SC2。新增replay-only --source-root已实测，旧执行脚本快照保存；Code/Evidence两个独立review正在进行，整体G5仍未批准。

独立ObserverEvidenceReview接受六局/503完整输入证据；ObserverCodeReview判incorrect并指出两个P2集成回归：R1部分隐藏成员造成假leave/enter，FakeController漏传已知模拟death。报告均原文保存。按相同API的全caller迁移要求，也处理LLM桥接provider；R3工作分支已切course/stages-4-6，原20a8f4de只读基线不动。跟进协议results/stage5/observer-followup/protocol.json；不通过降级或改写旧数据越过G5。

F1当前已实际复现并修正：同输入下重见不再导致虚假第二次进入/提前win，真实移动仍可推进；6项新旧消费者检查通过，core commit c647cdb3ca及根0003补丁已保存。SimulatorEvidence与BridgeEvidence在会话恢复后从parked状态恢复原任务，继续补齐模拟与桥接provider；仍不验收G5或启动⑥。

F2已完成：PlanSim实际可观察死亡账本→Frame/R2 fake protobuf→原lesson04 kills库所，隔离旧transport基线真实0而预期2，修后2；10项窄consumer测试通过，clean两检出应用补丁后同10项再通过。100条旧s2clientprotocol描述符弃用warning完整留存。R1/R2追加0004/0002补丁；RegionReview/SimulatorReview独立跟进进行中。R3的pytest导入失败未运行consumer，失败保留后补齐缺失测试依赖。

R3已完成并commit ec7a707b70，8项确定性/既有bridge回归及clean重建均通过；仅补装独立llm环境缺失的五个测试包，运行依赖不改、旧wheel不重装。F1/F2独立followup已闭合，Main非作者R3复核通过。当前只待最终组合503输入重放结果和G5门禁保存；随后按授权进入⑥。

G5总验收已建立results/stage5/acceptance.json；F1/F2独立followup正确，R3非作者集成review与clean8项通过，最终clean R1/R2三图503 consumer/state逐行等于既有修改版。此处没有新RL结果。按连续授权保存后进入⑥，不向用户再次索取阶段确认。

G6启动：LearningPilot负责薄训练编排/完整诊断记录器及真实优化—checkpoint—新进程greedy闭环；SceneExperiments负责M01–M04随机与指定反事实105局。每切片最多一个SC2进程/4 CPU线程，总并发2。Main新增实际plan_entered与奖励分项只读诊断字段，待上述真实运行验证；不改变原地图、动作、奖励值或终止规则。当前资源实测可用磁盘65GiB、可用内存41GiB，既有torch2.5.1+cpu；不安装CUDA、不付费。protocol在results/stage6/。

G6实测检查点：真实pilot及fresh-process restore闭环完成，训练18败/6超时/1budget截断/0胜，独立4局均超时；原eval-attempt01在游戏前的tuple/list比较错误保留，只修复并重做eval。记录器实际8400步奖励检查通过，不能据此声称学会计策。

开发图反事实105局已交付：27胜/66败/12超时、17073真实转移、69累计回放，无技术重启；Main原始输入/方法已读，独立SceneReview继续核对。M04一次佯攻可胜、early_main在三图获胜但不满足严格采样链、M01/M04错误目标回报更高等具体反例必须保留，不能继续主张严格物理必要性。

R2诊断core提交b3883656cb及0003补丁保存；clean R1/R2真实M01正phase消费者109步通过，阶段奖励合计20、obs168/state252，非RL。正式main-v1已冻结60×48000=2880000训练步、1920开发评测回合；CPU总并发2、每进程4线程、4小时墙钟上限、磁盘至少留20GiB。M05后续只测试全部15个M01末端模型；预注册M01时距扰动与固定模型复评，不选赢家。

主实验前审查：LearningReview原判incorrect，指出sample_latest在32槽环绕时退回均匀抽样、异常leader退出可能留SC2、release缺实际训练地图/完整job来源、留出种子/回合数未强制。Main已按原意见修正对应生产路径，真实ReplayBuffer/TD-lambda、OS进程组及临时元数据消费者回归进行中。另Main实际SIGINT复现process=-2而summary仍running/exit0，0已观察环境/优化步；修后明确interrupted/130，验证待结果。原review存review-learning.md，不因修复改写原判定。

SceneReview独立解码/核对17178帧、全部69+12回放、所有原始哈希与随机动作，发现一处文字把无序条件共现3/12误写成先后关系；已改为M04真正离岗后首击2/12，原aggregate不重定义。原incorrect报告存review-scenes.md，修正不需要新游戏。

G6修正验证已闭合到指定消费者：review-fixes/run01 exit0/2.779秒；真实SIGINT修后process与summary同为interrupted/130、0已观察环境/优化步。临时fixture已删除，旧pilot全部SHA不变。独立LearningReview已恢复原任务做非作者跟进；Main已建立main-v2来源修订与真实完整模型集评测编排，不把这些代码当已完成主实验。已完成pilot/场景检查点16afe199e7eca3272099861dcc190bbb993d3f8e普通SSH push成功，后续修正另存，不覆盖它。

最终收尾边界修正：finalization-protocol的一次真实M01诊断eval完成4局/2400步后，在分析已生成、摘要已写入的artifact_index处收到SIGINT；实际process130、raw/curated interrupted130、模型未变、无活的自有进程。此前completed摘要原字节另存，精确匹配analysis输入SHA，artifact index显式incomplete。该4局只验证生命周期，不加进pilot或主比较分母。Main门禁results/stage6/pre-main-acceptance.json允许执行v3，不是G6验收。

主矩阵启动前检查点112808156247c1b28356b2151ef13add59307968已普通SSH push成功。实际启动命令为activate-sc2后`python -u -B tools/run_stage6_matrix.py --protocol configs/stage6/main-v3.json --output results/stage6/main-v3 --runs runs/stage6/main-v3`，tee外层日志。作业内部严格4小时/每train1200秒/每eval600秒/并发2/磁盘20GiB floor；本记录只确认编排进程启动，不预报任何学习结果。

运行中后处理审查已回传：AnalysisReview指出完整次级集合/身份绑定两处验收漏洞，以及孤立窗口markerless曲线不可见；EvaluationReview指出并发secondary被中断后仍可能继续queued任务。原incorrect报告分别存review-analysis-tools.md、review-evaluation-tools.md。Main只修改未冻结的验收器/绘图器/secondary：按冻结35-case核对、完整模型/seed/config/raw来源绑定、点marker、保守串行且显式取消自有子进程；窄消费者与实际PNG/OS中断验证在postprocess-fixes/进行中。未读取中途主成绩、未改主训练runtime或比较选择。

后处理窄验证完成：postprocess-fixes/run01 exit0/11.007秒，7个schedule和5个实际报告身份拒绝case通过；真实父SIGINT下仅1/4 OS case启动，3个取消未启动、无活的自有进程。实际PNG确认唯一实测bin点可见，首次标题重叠保留后做布局02窄修，最终PNG已打开且无重叠。仍无新游戏/训练/M05；两位原reviewer已收到跟进请求。正式main-v3继续等待整体结果，不读中途成绩、不重启。

后处理独立跟进收齐：AnalysisReview确认完整次级集合、实际证据身份和孤立窗口三个finding全部closed/correct；EvaluationReview确认串行取消闭合/correct，并明确OS probe只实际用了TERM（child=-15），不是SIGKILL或SC2取消证明。原报告及跟进全部保存，post-main-tools-acceptance.json仅接受工具就绪。主矩阵整批结果尚未回传，M05 release未签发。后处理检查点42ee6d82dafea0d533e308d4e68517241f8763b9已普通push成功。

主矩阵完成通知已收到：60个job全部completed，外层7717.74秒，脚本记录7717.694秒。随后按既定协议启动`tools/run_stage6_evaluation.py --protocol configs/stage6/main-v3.json --matrix results/stage6/main-v3 --output results/stage6/evaluation-v3 --runs runs/stage6/evaluation-v3 --release results/stage6/heldout-release.json`（bg_20，串行上限7200秒），同时启动main-analysis-v3及curves-v3生成（bg_21）。不要重复启动；当前未读取/选择主成绩以改变后续设置。

主数据归档：完整curated run bundles共271072746 bytes/1501文件，原地保留并逐文件索引；为遵守大文件规则，Git仅公开筛选证据/config/命令与完整SHA获取清单，不上传重复的271MB全部run包。主原始trace/模型仍在runs/，次级和主分析作业继续，不把归档动作当新实验。

完整结果检查点：main-public.json保留60逐seed条目，evaluation-public.json保留31条并分协议，scene-public.json保存129新脚本/15oracle；60模型获取索引model-archive-index.json、完整500文件次级/分析归档索引已生成。完整主包271MB与全文逐episode分析仍留本地，公开可核验投影/CSV/曲线不替代原始数据。

真实主结果并非全胜：M02/M03所有条件0/32；M04无phase QMIX各seed32/32但严格链0；M01仅5胜。198个错误目标指标回合已按raw聚合，具体行为独立复核中。M05 both为31/0/0，跨seed差异大；时距另seed流/回合数，不能作纯步长因果归因。固定复评原始指标精确重建且结局/步数/回报一致。

MainDataReview已返回限定correct：60个唯一完整job、288万步/23195优化、1920新进程greedy评测、逐seed均值/SD/Wilson和12配对对照、480真实曲线bin均对齐。主数据无具体记账/来源/分母缺陷；不等于G6或M05批准。完整原文review-main-data.md，尾部因agent读取默认截断而补读raw范围恢复，原判定未改。行为、次级与综合审查继续等待。

G6最终科学审查已收齐：主数据与次级数据均限定correct，学习行为支持预登记病例及统计事实，综合审查无新增阻断。M04 baseline全部96胜都有decoy入区，但首击早于离岗；全M04共225胜也具有该先后违例，不是“没有诱敌”。四个错误目标病例经raw订单/HP/终点复核，198回合分类不代表主观投机意图；M01第18局真实成功等非典型均保留。

次级独立核对完整35-case、release早于执行、31个评测case的冻结权重和分离分母；31不是另训31模型。M05 early_main三局首击/离岗同在step25，只满足≤采样定义。固定复评指标/decoded输入相同，replay容器SHA不同。reader对203.8MB M05选定trace有64MB提取限制，未把该次审查说成全量raw解码；已有归档/合同证据与范围均保留。

最终入口：results/stage6/acceptance.json、research/stage6/results.md、research/stage6/reproduce.md、research/review-456.md。待本轮选择性提交/普通push结果后补记保存状态；不再执行实验或⑦。

收尾核验通过：results/stage6/closure-document-check.json记录五组文档/门禁合同检查，exit0；它不是重跑151-run验收器或新增实验。当前完整G6门禁与公开逐seed结果可交付，最终commit/push结果将在实际完成后记录。

G6最终保存：选择性成果提交01a645327c（555个路径）已实际推送，返回a2eada8→01a6453、exit0、5.735秒。证据results/stage6/g6-final-push-execution.json；未force-push，未纳入工具标示的无关剩余路径。本文保存状态与推送记录随最后收尾文档提交保存，其普通push结果以最终命令输出为准。

G6原文绑定已补充保存：在已保存的01a645327c成果上，选择性提交0a59541ebb仅更新acceptance.json的行为审查原文路径及最终文档指纹；普通SSH push返回01a6453→0a59541、exit0、5.24秒。回执results/stage6/gate-original-delivery.json。其他并行保存内容不重置、不重新暂存；当前仍停止在G6，未新增实验或进入⑦。
