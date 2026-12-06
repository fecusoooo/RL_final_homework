# 阶段④独立复核：Q05 / Q11、M03 / M04 与两个交换层反例

## 1. 结论与复核范围

**结论：本切片证据可验收；未发现需要阻断G4的虚构、错误归属或未披露失败。** 两个反例NET-01、NET-02都真实，并已追到实际消费者；它们是固定R1已有缺陷的研究发现，不是要求阶段④先修编译器的理由。本结论只覆盖本切片，不代替主助手对十一问整体G4的验收，也不授权训练。

固定R1：`a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`。以下R1源码简称均相对于 `work/repos/StratagemDSL-RL/src/stratagemdsl/`。审查对象为 `tools/research_net.py`、`results/stage4/net/run01–03/`、`research/stage4/net/{Q05_Q11.md,findings.json,handoff.json}`；审查期间主助手新增的run04仅用于核对采集器记账修订，另列，不扩充机制覆盖分母。

复核方法：阅读源代码、原始DSL/生成物/异常及完整JSON存档；仅以Python标准库解析JSON/XML、逐字段/集合对账、比较存档输入及计算SHA256。没有导入执行TokenGame、GalaxyVM或被审采集器，没有运行build/tests/lint/formatter/SC2，也没有改core、maps、G3、report或顶层五文件。本次唯一写入是本review。LSP未配置，采用已定位的源码与行号。文中的“实跑”均指已归档的原作者或Main执行，本复核不是再次执行实验。

**overall_correctness：correct（研究证据与解释，不是宣称R1没有bug）。confidence：0.98。**

## 2. 独立对账：20例92行属实，失败没有被计成成功

不是只读summary的布尔结论：对每例重新读取 `steps.json`，比较formal与galaxy_vm的完整 `marking / seen / outcome / fired`；逐条对照 `inputs.json` 的预声明marking子集与有序fired预期；重新比较 `pnml_readback.json` 两边结构；从实际XML统计重复ID；把 `snakes.json` 双侧完整marking列表归一成集合比较。结果如下。

| 轮次 | case执行记录 | 已保存配对行 | 其中boot / 外部输入 | 完整配对差异 / 手算不符 | 普通PNML与SNAKES的真实结果 |
|---|---:|---:|---:|---:|---|
| run01 | 20 | 92 | 20 / 72 | 0 / 0 | 20例结构读回相等；其中碰撞例有重复XML ID，不能叫20例PNML完全有效；20例双侧plain集合均相等、未截断、无skip |
| run02 | 1 | 3 | 1 / 2 | 0 / 0 | 普通PNML结构不等，重复ID仍在；直接IR的SNAKES集合6=6 |
| run03 | 1 | 2 | 1 / 1 | 0 / 0 | 普通PNML读回相等；plain覆盖原initial；SNAKES建网抛异常，没有其集合 |
| 合计（原研究） | 22次case执行 | **97** | **22 / 75** | **0 / 0** | 21次实际完成双侧plain集合比较；1次在SNAKES构建中失败 |

22是执行记录数，不是22个互不重复的case名称：run02细化了run01已有的碰撞case，run03增加新case；当前脚本全集为21个case名称。92行不是92个事件，而是20行boot加72步输入。另两张地图的上游 `net_diff` 不混进这92行。

run01逐例复核结果，便于不依赖总表追查（下列目录均在 `results/stage4/net/run01/`）：

| case | 配对行 | plain本方 / SNAKES集合大小 |
|---|---:|---:|
| M03_decoy_first | 7 | 17 / 17 |
| M03_relay_first | 7 | 17 / 17 |
| M03_duplicate_missing | 4 | 17 / 17 |
| M03_guard_event_loss | 5 | 17 / 17 |
| M04_budget_success | 12 | 28 / 28 |
| M04_spent_failure | 12 | 28 / 28 |
| join_all | 5 | 6 / 6 |
| join_any | 5 | 9 / 9 |
| join_atleast_2 | 5 | 9 / 9 |
| snapshot_chain | 3 | 3 / 3 |
| snapshot_guard | 2 | 4 / 4 |
| priority_10_0 | 2 | 3 / 3 |
| priority_0_0 | 2 | 3 / 3 |
| priority_10_1 | 2 | 3 / 3 |
| settle_cascade | 2 | 4 / 4 |
| phase_once | 3 | 2 / 2 |
| phase_repeatable | 3 | 3 / 3 |
| weighted_capacity | 4 | 3 / 3 |
| weighted_inhibitor | 4 | 6 / 6 |
| pnml_identifier_collision | 3 | 6 / 6 |

所有run01–03的逐例result与summary内记录相符，stdout最后一条JSON也与对应summary顶层相符；三轮stderr均为空，但run03异常在 `exception.txt`、result、summary和stdout中保存，stderr为空不表示没有失败。execution记录依次为exit 0、0、1，均非timeout。

### 2.1 两处历史统计限制已诚实披露

- **run01的顶层PNML失败数漏掉ID唯一性问题。** `run01/summary.json:14`仍是 `pnml_failures=[]`，而该轮碰撞例 `pnml_readback.json:148–152`仍同时保存 `equal=true` 与重复 `p_j_in_ta`。现文稿 `Q05_Q11.md:28,36,202–208`明确区分；现采集器 `tools/research_net.py:312`已把重复ID纳入失败列表。不能用旧summary单独宣布PNML无问题，也不能将其改写成run02的错连结果。
- **run03的顶层配对行数漏计两行。** `run03/summary.json:10`仍为0，实际 `plain_halt_collision/steps.json:1–94`有两行；`run03/failure_classification.json:5–8`明确给出正确分母与原因。当前采集器在 `tools/research_net.py:246–247`写完steps后立即记数，在:275–277先保存本方plain集合，再调用SNAKES；异常在:287–290保留。此修订不会把上游异常变成pass。

Main已单独执行run04验证上述记账路径。本复核只读其存档：`run04/accounting-verification.json:2–11`记 `passed=true`，`run04/summary.json:9–12`记1例、2行、1次异常；其2行steps与run03逐字段相同。`run04/plain_halt_collision/plain_ours_markings.json:1–12`保存唯一标识 `{done^:1}`，不是SNAKES集合；研究exit仍为1。run04协议脚本hash与当前采集器相同。故97行原研究统计保持不变，run04额外2行只证明记账修订，不增加独立机制覆盖或成功SNAKES比较数。当前 `Q05_Q11.md:36`、`handoff.json:24`已同步这个归属。

当前 `tools/research_net.py:318`的exit主要表示采集器异常/手算不符，不是全部语义等价判据；`snakes_mismatches=[]`也不表示所有case都得到SNAKES结果（:313默认忽略尚未取得snakes字段的失败case）。本轮文稿已结合exceptions、独立失败记录、skip与集合文件解释，未滥用这些字段。

## 3. 确认比较的是现有两个执行器，同输入路由没有绕过token规则

`tools/research_net.py:169–185`直接导入现有 `TokenGame`、`GalaxyVM` 与上游状态提取函数；RecordingVM只在 `_call`进入实际fire函数时记日志，随后调用 `super()._call`，未另写使能或发火语义。:197–205保留解析、非strict诊断、guard-oracle与production两份真实lowering输出。

对每步输入，:233–239将未给出的world guard置false，将同一 `NetTransition.trigger` 交给TokenGame，按同一transition的lowering表调用生成Galaxy的整个trigger。标签叫 `transition_trigger`，不是强制让同名transition单独发火。例如snapshot_chain第二次仍注入ab的事件组却实际fire bc；priority低者获胜也不是绕过dispatch直接调用fire。

已核对消费者：

- `net/semantics.py:85–88,192–212`按trigger接收EVENT/POLLED，快照候选后按rank依次检查结构enabled、fire，再settle。
- `backend/galaxy/program.py:388–411`对EVENT按trigger分组、POLLED共用tick，填入 `transition_kinds`；:247–261生成相同快照/结构复查/settle；:201–223实际消费IMMEDIATE，包括join的silent sync。
- `debug/galaxy_vm.py:141–157`实际解释生成函数；:292–298执行boot和trigger。`debug/net_diff.py:49–59`提取双方全marking/once/outcome；本采集器:217–226又比较有序fired，未只比较最终胜负。

重要边界：VM默认 `run_trigger(test_conds=False)`，原生身份过滤被手动事件组注入替代；未知native在 `galaxy_vm.py:145–146`返回OPAQUE。`guard_oracle`替换world guard，不是 `oracle`接管己方命令（`state.py:23–39`）。所以这些97行证明**显式同事件组/同guard布尔输入下的token程序一致**，不证明SC2单位到达、原生事件注册、游戏动作/计时或world guard lowering正确。`Q05_Q11.md:5–11,54–62,170–176,230–236`守住了这个界限。

两张图另有上游差分：M03的143步、M04的145步，各6次reset，mismatches均空，见对应 `upstream_net_diff.json`。按 `debug/net_diff.py:75–145`，每图120个seed循环步包括reset，其余为见证回放；`fired=19/10`是随机阶段State发生改变的dispatch次数，不是转移总发火数；`covered`是见证覆盖集合，不能与92行显式逐步fired日志混算。

## 4. Q11 / M03 / M04覆盖核对

| 要求 | 已读实际证据与关键源码 | 复核判断 |
|---|---|---|
| phase/transition、normal/read/inhibit、多入/多出 | `net/model.py:39–79`，`build.py:83–96,140–159`，`semantics.py:116–180`；M04 induce同次消费feint+budget、产生return_leg+signals；join小网同次输出自环phase与join输入 | 有实际AND消费/多输出及权重轨迹，不是仅画示意图 |
| M03相反到达顺序 | `M03_decoy_first/steps.tsv:2–8`、`M03_relay_first/steps.tsv:2–8`；`build.py:98–125` | 两者各自保留首个独立输入，第二路到达才fire sync；joined仍等poll，不能把sync与feint进入合并 |
| M03重复/缺一路 | `M03_duplicate_missing/steps.tsv:3–5`，`join_all/steps.tsv:3–6` | 前者源once已耗尽，重复first不发火，缺second不能join；后者用repeatable源独立证明重复同边不累积第二路证据 |
| on与when丢失事件 | `M03_guard_event_loss/steps.tsv:3–6` | 假guard的enter不排队；仅把guard改真并poll不补发，需要再注入enter |
| any / atleast来源身份与armed | `join_any/steps.tsv:3–6`、`join_atleast_2/steps.tsv:3–6`；`build.py:126–138` | atleast(2)可由同一路两次满足；armed只用一次，之后arrival可满并反压。源码与轨迹一致，是设计边界而非伪造bug |
| 优先级/声明顺序/终态竞争 | 三个 `priority_*/steps.tsv:3`；`semantics.py:81–88,151–177` | 小数字优先；同数先声明；首终态锁存。未把未运行的单transition多终态输出冒充实测 |
| 同事件快照/settle | `snapshot_chain/steps.tsv:3–4`、`snapshot_guard/steps.tsv:3`、`settle_cascade/steps.tsv:3` | 新使能transition不进旧事件快照；guard仅快照一次，结构enabled逐次复查；immediate尾链在同次settle执行 |
| M04预算耗尽与read门 | `M04_budget_success/steps.tsv:2–13`，`maps/m04_bounded_retry.strat:29–30,63–79` | 三次induce使budget 3→2→1→0、signals 0→1→2→3；exploit读2而不扣；多余induce无效；budget+signals=3只到终态清空之前 |
| 加权容量/抑制 | `weighted_capacity/steps.tsv:3–5`、`weighted_inhibitor/steps.tsv:3–5` | 第二次put因signals将超3而原子阻塞，budget不被预扣；!q*2在q=1允许、q=2阻止，不等于一律要求q=0 |
| once / repeatable | `phase_once/steps.tsv:3–4`、`phase_repeatable/steps.tsv:3–4` | once自环消费后重复输出丢弃；repeatable继续扣credit到0；不是“repeatable自动重启” |
| 局部spent / 全局死锁 | 两个M04目录 `steps.tsv:11–13`，`phase_once/steps.tsv:3`；`semantics.py:257–264` | spent仍与strike/fail_watch共存，abstract_stuck=false，之后可finish或lose；once反例为真正abstract_stuck=true，终态不算死锁 |
| do的边界 | `program.py:86–95,147–191`，`actions.py:22–31,49–95,152–165`；生成production文件保留 | phase进入/transition发火时发命令，不是动作完成屏障；默认己方命令为agent-controlled，敌方动作由环境发出；VM未验证游戏原生动作效果 |

P016的精确消费者条件还读到了 `semantics/validator.py:522–541,619–623`：outgoing只记录normal消费边；非terminal phase没有这种边才warning，不把read/inhibit当消费出口。M04实际仅 `P016_NONTERMINAL_DEAD_END: spent`（`M04_budget_success/diagnostics.json:1–7`）。这不是全State死锁证明。`abstract_stuck=false`同样不保证现实世界最终提供finish/lose所需事实，也不证明公平性。

## 5. Q05：交换表示、抽象层与预算边界没有混用

### 5.1 三条不同计算链

1. **战略分析**：`analysis.py:194–278`调用TokenGame的State/dispatch/settle。`semantics.py:228–255`将未知world guard视为每次发生时的自由布尔，物理相关性不被保存。共享库所及marking引用连接组件（`analysis.py:126–154`），世界谓词相同不自动连接组件。
2. **普通PNML结构读回**：`pnml.py:41–81`输出XML；`from_pnml:84–114`只读places初始token、transition名字和arcs。它不恢复Strategy、actions、derived、halting或调度语义。采集器:254–269比较的正是这份结构，XML合法性/ID唯一性另外检查，非完整语言round-trip。
3. **plain / SNAKES**：`pnml.py:117–168`编码capacity补库所、once fresh/stale及halt；:185–216枚举单transition交错marking。`snakes_bridge.py:31–53`直接从plain IR创建SNAKES网，normal权重用MultiArc，read用Test，inhibit用Inhibitor；:56–65才跑其StateGraph。**没有读取net.pnml或plain.pnml。** 所以SNAKES通过不能充当PNML导出正确性检查，两边还共享expand_plain，本方与SNAKES相等也不能独立证明这个共享变换保持战略语义。

plain刻意排除事件时序、优先级、maximal progress及非静态guard；保留静态false排除。halt只禁后续发火，不像first_wins战略State那样清空其余库所。它仍含read/inhibit扩展，不应声称任意纯P/T阅读器都可无损执行。

小网手算可直接核验：`run01/snapshot_chain/snakes.json:10–84`双方集合恰为 `{a:1,b^:1,c^:1}`、`{b:1,c^:1}`、`{c:1,halt:1}`，与 `Q05_Q11.md:180–187`一致。不是只拿两个数字都为3当证明。

### 5.2 分组件、free guard、truncated、skip

- run01全部case的组件 `complete=true`、`truncated_choices=false`、`unbounded=[]`，已逐例从analysis文件读取，不仅依赖summary。M03组件8×2=16、M04为14×2=28；`analysis.py:62–66`确实做乘积。跨组件first_wins只减少可行行为，这个乘积不是全网精确状态数。
- Main既有 `runtime/{M01,M03,M04}-build/formal_states.json`分别包含7/15/18个全网State；M03 plain17、M04 plain28和战略组件乘积不是同一对象。现文稿:166,189,236正确分列，没有把M04的两个28相等解释为语义等价。
- `semantics.py:228–255`在超过10个未知候选时缩减组合并标 `truncated_choices`；`analysis.py:58–59`的complete不包含这个标志。`analysis.py:234–255`对无容量计数>64停止延伸；不能由complete单独推出无限状态空间被穷尽。
- `run01/budget_boundaries.json:14–16,30–37`保存state limit=1时complete=false，以及 `ok=true / snakes=0 / skipped='more than 1 plain markings'`。这个skip不是一致性通过。
- `snakes_bridge.py:68–77`的cross_check在本方>=limit时直接skip，正常分支却未把limit传给SNAKES，后者默认200,000；采集器:275–282另存显式20,000限额的完整双方集合。本轮实际集合最大28，全部远小于限额；文稿:193–196明确披露，未宣称双侧一般性同预算证明。

## 6. 两个真实消费者反例：影响与⑤修复建议

以下为**已确认的R1研究发现，不是本轮证据交付的新阻断项**。

### NET-01：为PNML对象及弧端点分配不会冲突的ID

- **证据锚点**：`run02/pnml_identifier_collision/input.strat:7–8`；R1 `net/pnml.py:37–38,49,70,77,97,113`。
- **完整producer→consumer链**：用户资源 `j_in_ta(initial=1)` 与 `build.py:114–125`生成的 `j.in.ta(initial=0)` 是两个合法不同IR库所。`_sid`却把二者都编码成 `p_j_in_ta`。实际 `run02/.../net.pnml:30–40,57–64`有两个同ID节点，:82–84的a2为read弧。读回消费者 `from_pnml:97`后写的XML-id→name覆盖前者；:113据该表解释弧，故 `pnml_readback.json:25–30`实际读入 `j.in.ta -> ta, read`，而:104–109期望 `j_in_ta -> ta, read`。不是只观察到命名不好看，而是实际端点已错。
- **影响**：需要初始有token的resource的ta，被错误结构描述为读取初始空的join输入；该输入又要由ta产生，原可发生行为被改变。已观测的是本项目读回函数错连；没有运行第三方PNML导入器，不推测它究竟拒绝还是采用某一重复节点。影响是普通/展开PNML及其后续分析，不是已证明五张图的Galaxy运行错误。
- **旁路对照**：静态诊断空、三行TokenGame/VM全相等、直接IR SNAKES 6=6都真实，但都不走上述XML解析端点映射，因此不能否定NET-01。
- **别名范围**：普通XML被别名引用的弧为a2/a3/a8，其中只有a2相对原IR错连；plain另有 `j_in_ta~` 与 `j.in.ta^`都编码成 `p_j_in_ta_`，涉及a2/a3/a5/a7/a8/a25/a30。已从实际XML独立提取，和 `findings.json`吻合。
- **⑤修复建议**：在一次完整PNML文档内为全部对象统一分配唯一ID，所有弧端点使用同一映射，不各自重复有损清洗；覆盖用户名、join内部名、capacity/once补库所、fresh/stale转移以及文档级ID命名空间。读回遇到重复ID至少不能静默覆盖。回归应同时断言普通/plain的ID唯一性和实际端点保真，而非只检查place显示名或总状态数。

**run01历史没有被run02结论替换。** 两份归档输入唯一文本差异是第8行 `a -> j`变为 `a, ?j_in_ta -> j`，其余不变。更精确地说，run01的resource是**未被任何弧引用**，不是“只要没有normal消费就不会错”：run02仅新增不消费的read弧就足以暴露。run01实际读回仍equal=true、仍有重复ID、9条弧；run02为equal=false、10条弧；`run01/followup_decision.json:3–5`明确预告该强化。当前保留了旧summary、stdout和旧输入/读回，不是用修改后的输入冒充原轮结果。仅凭工作区未签名快照不能法证式证明更早历史从未写入，本复核确认的是现存原轮与续轮的独立存档、内部一致性和没有混用结论。

### NET-02：在plain IR中给辅助halt分配独立标识

- **证据锚点**：`run03/plain_halt_collision/input.strat:6–8`；R1 `net/pnml.py:125–126,160–163`。
- **producer→consumer链**：合法普通phase `halt`初始1，在TokenGame/生成VM中正常boot，并在一次go后done=1/outcome=1（`steps.json:2–39,40–93`）。`expand_plain:126`却用同字典键写入辅助control halt(initial=0)，原用户token与属性丢失。`plain_net.json:4–13`直接保存覆盖，:47–65、:106–124显示go#f/go#s均同时要求halt≥1和halt<1。
- **实际失败消费者**：`snakes_bridge.py:43–50`遍历normal及inhibit两条输入，对同一个place-transition两次调用 `n.add_input`；已读真实依赖 `.conda/sc2/lib/python3.10/site-packages/snakes/nets.py:3718,2328–2329`，它明确在同一place重复连接时抛ConstraintError。`run03/.../exception.txt:1–12`与这条调用链逐项一致；并非VM主动造出的异常或缺依赖skip。
- **影响**：在first_wins网中合法用户halt可能被plain辅助项覆盖，影响 `to_pnml(plain=True)`、本方plain枚举与SNAKES建网。消费者入口已读 `net/__main__.py:35–39`，cross-check和plain PNML会真正调用这些路径。普通PNML仍用原canonical网，因此本例普通结构读回相等不矛盾。没有SNAKES集合，不能写“1=1通过”；Main run04本方保存的单标识 `{done^:1}`也不证明语义正确。
- **⑤修复建议**：在expand_plain构建IR时给所有辅助库所分配与用户/其他辅助对象不冲突的名字，并让初始标识、inhibitor及终态输出一致引用该名字。只修 `_sid`来不及恢复已经被覆盖的IR，忽略重复SNAKES弧也只会掩盖错误。回归保留合法用户halt及其initial，并检查go可达done和SNAKES构建成功；不宜禁止这个原本合法用户输入或特判当前最小例。

## 7. 历史、源码、真机证据的归属检查

- 四个M03输入归档的SHA256全部等于固定 `maps/m03_two_signals.strat` 的 `47ed635b7d63d57ac36d55e0ced021bc47b9425788b6a944b85a380ef1bd4a16`；两个M04输入等于固定地图的 `b1e850d86b6bce742b806ccd34e3665b3450c6f96368880db14f82f08917e324`。三轮协议记录一致，没有把改过地图混进M03/M04比较。
- 三轮 `g3_observation_evidence.json`中三个来源的文件hash和完整record均与指定G3原件一致。首局M03 v2为decoy:rally=9、relay:escape=12，v3反为relay=4、decoy=9；M04诱导3/17/27、返回11/22、耗尽32，均与存档相符。其字段明确叫estimated_marking/estimated_transitions，文稿:222–226没有把它们冒充内部token遥测。
- 已从Main runtime三份summary重新相加：219+153+131=503采样，2+5+5=12不等，6局，unreachable_steps均空。它们是Main的既有SC2执行，不是本切片或VM发起。503是含boot/episode边界的采样数，不是97行离线配对的扩展。
- 审查中Main已修正原文时基混称；当前 `Q05_Q11.md:232`明确区分8 raw loops、观察器22.4换算和未校准的 `c_timeGame`，没有继续把0.357 observer秒直接等同于Galaxy秒。本review认可已修改的表述；更深的时钟/observer消费者影响由 `review-runtime.md`负责，不从这次离线一致性推出修复或RL收益。
- 参考HTML SHA256与文稿一致（`679c560777eb621c9ef0737cf0607124a9cf743a51e3e997368bdcf513438070`）；本复核关键词搜索PNML/碰撞/collision只见:1804–1805的导出说明。已读固定版 `tests/l3_net/test_interchange.py:15–50`，确为语料结构读回、直接IR SNAKES、once及capacity自环测试，没把这些测试当成已经验证本次命名反例。没有运行这些测试，亦不认可“全球首次发现”的无边界主张；现文稿本就未提出该主张。

### 7.1 本次读取时的关键文件指纹

用于将本review绑定到明确内容，不把现在的hash冒充更早的可信签名。

| 文件 | SHA256 |
|---|---|
| `results/stage4/net/run01/summary.json` | `b830e91628f83df40f7bfac25a6c58bedf216cba8cf452ccb296627551a79ee6` |
| `results/stage4/net/run01/stdout.txt` | `72229fb66e30429acdada64c0a63b8a9c5ea429533cb253400ef9e640806b297` |
| `results/stage4/net/run01/pnml_identifier_collision/input.strat` | `7796440a3ee42d4d9f40e9b810b2fc4b18b52ccfe74a38439cc3ffcde3fc222a` |
| `results/stage4/net/run02/pnml_identifier_collision/input.strat` | `54f5b0cc9cbdfadf51529c1553a6a1979c6c6061d35e7ba9be69d372d18c850d` |
| `results/stage4/net/run01/pnml_identifier_collision/pnml_readback.json` | `213ee001313795e1bd6ef0b7281bc70ca7b4880a77a3ac3f4ef6025ce23f5cf3` |
| `results/stage4/net/run02/pnml_identifier_collision/pnml_readback.json` | `8544616b5402813262ab643b95ec726c422ee4a11476919de4e974e9ee19eff4` |
| `results/stage4/net/run03/summary.json` | `29f165f74c6737a23059f4af387f6404051dde56fbc7390f4568e7d44a84be89` |
| `results/stage4/net/run03/plain_halt_collision/plain_net.json` | `7962c456f544c5b4b00ee8e0d070e068c4736d031a2144d9454c73c25a304fa5` |
| `results/stage4/net/run03/plain_halt_collision/exception.txt` | `704658f14bdd30f0c6bc3296308b17dc4fd6411915c67732be6c09ad473d5c41` |
| 当前 `tools/research_net.py`，亦为Main run04协议所记 | `4c92179de998ea8a2de8c0086c6ad8c89934f0cea268c1de2e169f6e5920755d` |

历史三轮的脚本hash依次为 `dda4f5044dec4c69d78cb97a7d3294cf743d3f862bb86c8aab728858118084bd`、`dd62309aeaa7997f2454c2cedc20df502d1f1f2359b3e81d70651b527e0391f2`、`6f612ce03bb7d76a6165b3192789601ee869389aa7700fa089517b1298e8e3eb`。它们与现工具不同是已披露的case强化/记账迭代，不能称现脚本逐字节等于run01执行版本；历史结论由各自已保存输入、输出和协议支撑。

## 8. 验收建议及不外推的范围

按 `TASKS.md:103,109,125`的单项要求，Q05的小网手算/实际集合、PNML→读回及plain→SNAKES两条不同链、capacity/once/halting与截断/skip均有源码和存档；Q11的三类join、phase/transition、on/when/do、同事件快照、优先级/同优先级、分叉/汇合、重复到达、资源权重/容量及局部死端均有可定位证据。**本切片未见必须补跑才能验收的缺口。**

未执行并未冒充执行的内容包括：任意程序语义等价证明、真正SC2的同原生事件逐指令差分、第三方PNML importer、两个最小例的strict_sc2/打包/真机、超10 unknown候选与Zeno动态实验、无界网的完整遍历、任何训练收益。它们不是本切片已承诺但隐瞒的成功结果。run03的真实失败和原统计缺陷已披露、Main的新记账验证已单列；不因发现研究bug而提前修改编译器，也不因异常被保存就把整包说成虚构成功。

建议Main据此验收Q05/Q11切片；NET-01和NET-02的修复及回归留在整体G4验收之后的⑤处理。本review不要求重跑20例、既有SC2或成功测试。
