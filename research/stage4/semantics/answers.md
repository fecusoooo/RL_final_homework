# Q03 / Q08 / Q09：静态语义、Pattern 与场景检查

## 证据与版本

- R1：`work/repos/StratagemDSL-RL`，`a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`。下文 R1 短路径相对于 `src/stratagemdsl/`。
- R2：`work/repos/StratagemDSL-MARL`，`8a9801f815eda776becd7192e3d1b2bd44073684`。下文 R2 路径相对于该仓库。
- 本轮只写 `tools/research_semantics.py`、`research/stage4/semantics/`、`results/stage4/semantics/`；没有修改编译器/MARL 源码、地图、G1–G3 记录或顶层五文件，没有新 SC2、RL、LLM 推理。
- 已按协议先登记 [protocol.json](../../../results/stage4/semantics/protocol.json)，随后一次研究运行。实际总进程退出0，158份源输入×3检查配置=474次检查，2.077秒；51份 golden 关联源全部存在，classic/net 两套期望均无偏差。其余为101份最小变异/复用角色案例、5份原图以及1份G3坏候选；并非158个互不重复的原创程序。
- 诊断定义全集135个 code（106 error、29 warning），本轮触发113个，22个明确只为 SRC。完整表：[diagnostic-catalog.md](diagnostic-catalog.md)；精确发射点、条件源码、中文条件与建议、全部实际输入索引：[diagnostic-catalog.json](diagnostic-catalog.json)；逐输入/配置矩阵：[trigger-matrix.csv](trigger-matrix.csv)。这是 code 覆盖，不是所有分支覆盖。
- 原始证据：[run01/summary.json](../../../results/stage4/semantics/run01/summary.json)、[matrix.json](../../../results/stage4/semantics/run01/matrix.json)、`run01/cases/<id>/{input.strat,result.json,stdout.txt,stderr.txt,pattern.txt}`；成功且checked的Pattern另有 `fact_graph.json`。
- `api_status` 是根据真实 DiagnosticBag.has_errors 记录的 API 结果，不冒充每个案例独立 CLI 子进程退出码；真实整个进程退出码在 `run01.exit.txt`。

## Q03：Pattern 如何参与计策结构校验？

### 1. 不是把名字当成“计策成立”的标签

调用顺序是 `Validator.validate`（`semantics/validator.py:39–48`）先完成普通静态语义、旧式战略lint，再由 `_pattern_causal_rules`（1020–1023）调用 `PatternChecker` 并合并其 diagnostics。旧式 `Feint/Trap/...` 的动作词存在性提示（951–1017）只是 warning，不能替代角色与因果义务检查。

当前 library 真正有因果定义的仅5种（`patterns/library.py:83–319`）：Feint、Lure、IndirectRelief、CovertBypass、Trap。另6种名称已知但尚无因果定义（325–328）：SacrificeBait、BorrowedWeapon、EscapeConcealment、ForwardDeployment、AssetSubstitution、ApparentStrengthDeception。未知名字还会 C096 提示，但同样不会产生因果证明。

`ontology.py:26–70` 的 Actor/Force/Belief/Defense/... 与 Induce/Redirect/Exploit/... 是引擎无关的解释词汇；`validate_operator_names`（74–76）只返回未知操作子名称。不能把这些战略概念当成已经在SC2内实现的观察器、敌方信念模型或物理定理。

### 2. 实际校验算法

1. **绑定角色**：读取 `intent.pattern_bindings`。已定义pattern如果完全没有角色绑定，则 C090并跳过。存在绑定时，检查必需角色、实体存在、名义类型、未知角色及distinct对（`checker.py:69–79,110–130`）。Feint要求 decoy/defenders/main_force 为Force、fake_target/real_target为Asset，只明确要求两个目标不同（`library.py:86–94`）。
2. **抽取事实**：`FactExtractor.extract`（`facts.py:121–208`）从phase/transition的动作抽取 Attack/Relocate/Control/Block/SetMode/Conceal；从支持事件抽取Enter/Leave/UnitDied等（274–309）。不是把任意谓词、initial或guard解释成现实事实。
3. **建立局部边**：sequence中已抽取事实按相邻动作连边；同转移 event→response 为strong边（138–159）。parallel动作没有顺序动作边。这里的sequence是声明/发单顺序，不等于前一动作物理完成。
4. **解释战略事实**：按pattern的InterpretationRule，在同phase或transition内匹配角色、事件、动作，派生新事实并添加语义边（`facts.py:210–272`）。例如Feint：守军在transition中retarget到假目标，解释为真实目标DefenseWeakened；诱饵Enter事件与该retarget同转移，解释为Threat（`library.py:115–135`）。这些是规则解释，不是查询守军是否实际离开/攻击是否成功。
5. **控制流次序边**：非inhibit的输入place→transition→每个输出place；对所有前向可达origin的事实补ordering边（`facts.py:168–206`）。支持通过join和多弧的图次序，但不在这里检查token是否能共同到达、事件是否会发生或guard是否可满足。
6. **检查义务**：角色替换`$role`后，按事实kind/实参数组寻找source与target；对所有候选对BFS，首个可达路径保存为witness，否则发义务自己的code，区分missing source、missing target或两者存在但无路径（`checker.py:81–108,132–135`；`facts.py:50–74`）。

Feint三条义务是 C101 Threat→Relocate、C102 Relocate→DefenseWeakened、C103 DefenseWeakened→Attack（`library.py:95–113`）。M01本轮三条witness分别是同转移的Threat→Relocate、解释边Relocate→DefenseWeakened、以及控制流边DefenseWeakened@induce→Attack@strike。

**精确限制**：`CausalObligation.relation` 虽声明causes/precedes/eventually（`library.py:20–25`），当前checker没有按它分派不同证明算法；`CausalEdge.strength` 虽存strong/semantic/ordering（`facts.py:31–36`），`find_path`（53–74）并不筛选strength。因此witness严格证明的是这个抽取图中的路径，不能升级成强因果干预结论、时序逻辑eventually、真实地形可达或计策必要性。

### 3. checked / passed / witness 的实际边界

`checker.py:20–38,48–108` 的状态组合必须整体读取：

| 本轮案例ID | checked / passed / status | witnesses | 结果意义 |
| --- | --- | --- | --- |
| `minimal_valid` | false / true / NONE | 0 | 未声明pattern，无因果检查 |
| `pattern_legal` | true / true / PASS | 3 | M01已绑定Feint的三条抽取图义务通过 |
| `pattern_missing_role` | true / false / FAIL | 0 | C091；在角色错误处提前返回，尚未搜索义务路径 |
| `pattern_unknown_entity` / `pattern_role_type` / `pattern_unknown_role` / `pattern_distinct` | true / false / FAIL | 0 | 分别实际触发C092/C093/C091+C094/C095 |
| `fixture_027_gmzz_closed_before_commit` | true / false / FAIL | 1 | C141；Commit与Isolated都存在，但封闭先于承诺，所需方向无路径；另一条义务仍有witness |
| `pattern_unbound` | false / true / NOT CHECKED | 0 | C090，角色未绑定 |
| `pattern_undefined` | false / true / NOT CHECKED | 0 | ForwardDeployment已知但无定义，甚至可以没有diagnostic |
| `pattern_unknown` | false / true / NOT CHECKED | 0 | FeintTypo触发C096 warning，但不使passed变false |
| `g3_bad_candidate` | true / true / PASS | 3 | 结构通过，仍不保证事件时序能推进 |

每个ID对应 `results/stage4/semantics/run01/cases/<id>/`。特别是“checked=true”在缺角色时也成立，不能把它翻译为“所有义务均已运行”；“FAIL有一条witness”也不是矛盾，因为每条义务独立记录。

### 4. G3本地LLM坏候选是现成的跨层反例

本轮离线重新检查的原始输入：[g3_bad_candidate/input.strat](../../../results/stage4/semantics/run01/cases/g3_bad_candidate/input.strat)。关键第51–55行：

```text
on enter(decoy, feint_zone);
when alive(main) and count(defenders) == 6
     and count_in(defenders, defense_zone) == 0;
do { retarget(defenders, fake); }
```

guard把希望由retarget产生的“防御区已空”提前作为允许retarget的条件。Pattern不读取guard；strict局部计数检查也不能仅靠`count(defenders)==6`与`count_in(...)=0`推出矛盾，因为六人理论上可以全在区外。完整抽象网把world guard当自由布尔，仍显示8个抽象组合状态。因此本轮loose、strict、pipeline均零diagnostic，Feint三witness PASS。

但历史真实运行明确是600步timeout、reward=0，守军仍在coverage，估计转移为空：[G3 review](../../../results/stage3/llm/M01/review.json)、[真实summary](../../../results/stage3/llm/M01/raw_plan/summary.json)、`raw_plan/steps.jsonl`及回放。这里复用的是G3已经发生的RUN-SC2，并没有再启动游戏。限制：只说明这张图、这份原样候选、该PlanFollower/预算失败；不证明所有策略均不可赢，也不是发现一个应当由类型系统完全解决的通用可达性bug。

## Q08：AST静态语义如何检查？报错表如何读？

### 1. 类型/符号及模块职责

- `Validator`为每次输入持有symbol_types、DiagnosticBag、可选net/net_report（28–37）；Diagnostic结构只有code/message/severity（`core/diagnostics.py:7–32`），没有输入源码span。表中源码行号定位的是实现发射点，不能冒充错误输入行号。
- world先建立Force/Asset/Region/Route名义符号表（59–72）；`registry/builtins.py:7–54`定义Entity/Location层级及Int→Float/Number转换，未提供一般隐式truthiness。
- `_type_expr`递归检查常量、名称、调用、unary/binary及操作数（78–172）。registry的函数、事件、动作分别有独立签名集合，先arity再subtype匹配（343–364）。同一个unknown可出现多个连带diagnostic，不能把条数当独立缺陷数。
- derived先声明再建立名字依赖DAG，拒绝shadow/cycle，按拓扑顺序推导标量类型（389–434）。initial和intent各布尔上下文还检查event-context泄漏（458–473）。
- plan检查ID、start、phase元信息、事件/guard/actions、弧kind/weight、竞争优先级、terminal、join阈值、结构可达与环；然后调用网分析。图边从normal/read输入连向输出，inhibit不作为前向可达边（479–825）。一些防御性诊断只可能由程序化AST构造触发，不能伪造为可解析`.strat`反例。
- binding检查world实体是否全部绑定、构造器kind、setup与sides/owner；它并不完整解析所有构造实参、更不读取地形（831–932）。
- memory、filter、词汇表、timer/phase引用、事件上下文属于registry约束与AST上下文的联合检查（174–341,366–378）。
- 最后旧式战略lint及Pattern义务共同加入DiagnosticBag。普通阶段并非遇首个error立即退出，strict才以“没有已有error”为门。

### 2. registry不是“成功执行承诺”

`registry/contracts.py:14–31`对每个API保存namespace、overloads、backend、Galaxy映射、前置条件、发单证据、效果证据、actor与alias。`builtins.py:29–32`从这一所有者生成签名表；包初始化自动加载extensions（`registry/__init__.py:1–7`），扩展在`extensions.py:339–357`发布函数/事件/动作、词汇/上下文/Phase参数，再写入REGISTRY。因此要看加载后的最终catalog，不能只读contracts.py早期_ROWS就断言control/build不支持。

本轮实际导出 [api_contracts.json](../../../results/stage4/semantics/run01/api_contracts.json)：238个(namespace,name)条目，206 lowered、8 unsupported、3 strategic_only、21 special_context。这里只说明catalog内容，不是238个API都已游戏测试。`contracts.py:1–6,77–89`明确区分“order requested”与“arrival/kill/effect observed”；己方order通常为agent intent，不能与敌方Galaxy命令等同。

LLM schema是另一个入口：`schema.py:31–32`禁额外字段，69–85检查name是否属于注册API名称并转为AST；该阶段只检查全命名空间名称集合，不证明调用上下文/类型。`StrategyS.to_model`（332–355）后仍需Validator。JSON schema合法、语法合法、类型合法、strict合法、后端可发射、物理可执行各是不同命题。

### 3. 本轮完整目录与覆盖口径

[诊断表](diagnostic-catalog.md)逐code给severity、全部实现发射点/定义点、中文触发条件、修复建议、代表最小源及实际覆盖。JSON还保留多个同码分支的源条件表达式。**生成源码目录时解析Python AST只为枚举定义，不是用源码字符串断言程序行为；113个RUN-OFFLINE来自真实API发出的Diagnostic。**

三个配置有意区分：

1. loose：`Validator(strategy, strict_sc2=False)`；
2. strict：`Validator(strategy, strict_sc2=True)`，不注入backend_probe；
3. pipeline：`pipeline.validate(strategy, strict=True)`，注入真实Galaxy capability probe。

51份golden关联源逐一跑前两个配置，与上游classic及N0xx分开的golden比较；无缺源skip、无差异。对全部158输入还跑pipeline配置。新反例的预期code全部实际出现；没有捕获器运行异常。作者写fixture阶段曾根据真实文法修正repeatable/phase字段顺序/弧语法，尚未运行；catalog渲染增加时编辑器指出缺少方括号，执行前修正。没有把未运行的中间编辑伪装成失败实验，也没有覆盖运行失败日志。

22个未触发码完整列于run01/summary.json；其中8个为其他pattern义务，I001/P001/P008/T098/T099/T999通常需要程序化AST，N002需分析规模边界，N020/N040及部分join/start规则未在本轮触发。它们在全集中保留SRC，不伪称穷尽测试。C100_CAUSAL_OBLIGATION仅是dataclass默认code；当前5定义均显式覆盖，不计入135个可发射code。

## Q09：场景语义检查核心流程，和“第2步”如何衔接？

### 1. 对原题歧义的明确解释

原文 `reference/questons.md:15`写“跟第2步的检查怎么衔接”，但没有给某个编号流水线。“十一问第2题”实际在第7行讨论表达式/优先级，不能凭空等同执行检查。这里把“第2步”解释为**解析生成AST之后的前置静态语义检查，即Q08内容**，并额外说明如果老师指Q02，那么Q02决定AST结构与运算结合方式，其结果仍经Q08类型/上下文检查再进入strict。这是本项目的显式解释，不声称原题明确指定了哪种含义。

### 2. 源码实际顺序

```text
parse_source / pipeline.parse -> Strategy AST
  -> Validator: world -> derived -> initial/intent -> plan(+net)
                 -> bindings -> strategic lint -> Pattern
  -> [strict_sc2 && !has_errors] check_execution_semantics
       -> local SC2 rules / bounded guard proofs / API-context rules
       -> [backend_probe supplied && !has_errors] capability_probe
            -> GalaxyLowerer.emit(), return reason or None
  -> 独立 lower -> Galaxy compiler -> pack
```

对应`validator.py:39–48`、`execution.py:183–287`、`pipeline.py:34–61,64–94`、`backend/galaxy/lowerer.py:47–57`。strict默认不是“启动SC2试跑”。capability_probe内部实际尝试lowering，但不编译Galaxy、不打包、不执行游戏。`pipeline.validate`是把Probe注入语义层的依赖反转；Validator本身不导入backend。

**实际区别的最小输入**：[capability_probe_only/input.strat](../../../results/stage4/semantics/run01/cases/capability_probe_only/input.strat)将合法world Region绑定为`region_id(1)`。普通binding允许这个构造kind（validator:861），loose与未注入Probe的strict均零diagnostic；pipeline则实际得到E010，指出该backend只支持circle/attached/rect/union/whole_map。这是分层能力门的工作示例，不是“strict都等价”的口头说明。

### 3. strict能证明/警告什么，不能证明什么

- E001 first_wins，E002 phase合约仅注解，E003终态不能start。
- E004对guard作derived展开、最多64支DNF；检测同原子正反矛盾及count/count_in/killed_in区间矛盾（execution:30–95,197–204）。静态roster上界会因dynamic、spawn、regroup、adopt、cargo等保守取消，killed_in为累计量不套出生上界（98–130）。超过预算为W101，不能伪造“已证明不可满足”。
- E005要求距离/方位 guard有明确alive合取；E006 dynamic死亡事件不可靠；E007/E008要求进入success同一guard显式包含intent.success及not intent.failure；E011限制elapsed作用域（205–222）。
- 无fog可见性warning、同dispatch无条件分支遮蔽、parallel敌方订单覆盖、owner匹配、window与timer配对、rewrite到success禁令、reveal作用域等（135–181,223–282）。这些检查不推导实际路径、动作完成、战斗结果、敌人信念或学习可行性。
- 静态已有error会跳过整个strict；strict内部已有error又会跳过最终backend_probe。因此某个error输入没有E010，不代表后端已验证成功。原始profiles保留完整诊断，不将后续未执行写成通过。

### 4. terrain / route是额外的检查维度

`packaging/terrain.py:1–13,385–425`从底图MapInfo/t3SyncCliffLevel/Objects构建近似profile，检查每个point_xy、边界/地面、建筑footprint、spawn周围空间，并给nearest-valid建议。`views/routes.py:1–24,353–408`从计划动作推导legs，再做8邻域A*、坡道/悬崖/障碍检查；飞行单位直线。它明确忽略真实runtime单位阻挡、尺寸等，地图归档没有完整引擎pathing网格。

本项目G3工具`tools/build_map.py:50–55`显式先运行mapinfo坐标检查、route --strict，再调用pipeline strict/pack；这并非Validator暗中已做了terrain。基础pipeline的stage顺序中没有一个独立的terrain验收stage。地图坐标合法或近似路线连通不证明真实SC2路径/碰撞/技能有效；更不能把Pattern的PlanGraph路径称为地理路径。

本轮未重跑terrain/route；引用G3已有坏候选构建/路线通过而真实失败的记录作为层间边界。M04 v1出生坐标错误也已有G3独立地形失败记录，不在本轮计为新诊断code。

## M04的P016到底在诊断什么？

`validator.py:619–623`只问“这个非terminal Phase有没有消费它的outgoing transition”；读弧/抑制弧不计消费出口。故`spent`驻留会触发warning P016，即使全局还有其他并发分支工作。它没有查询global marking，也不声称整个计划deadlock。

M04源`maps/m04_bounded_retry.strat:28,48–61,70–79`有并发prepare/wait_strike/fail_watch；预算耗尽后return_leg进入spent并hold(decoy)，而wait_strike→strike/finish以及fail_watch→loss仍是独立机制。不能为了消除warning把spent改为terminal，否则first_wins可能错误地提前终局。

本轮实际三配置均只发P016、无error，Feint三witness PASS；net_report.complete=true、states=28，见 [M04 result](../../../results/stage4/semantics/run01/cases/m04_bounded_retry/result.json)。`states`在`net/analysis.py:62–66`是各独立分量抽象状态数乘积，不是SC2状态总数。

N040则由`validator.py:818–822`调用`NetReport.global_stuck`（`net/analysis.py:88–94`），要求所有分量都存在无terminal的stuck候选；N050另问完整抽象分析能否到达success。分析把world guard当自由布尔（analysis:1–13）：没有N040不意味着物理世界永不等待/永不超时；有N040也首先是抽象可能性。P016与N040应同时保留而不是互相替代。本任务没有扩大为M04形式网细步/真实内部Galaxy取证；那部分由主助手另行集成，不能用这里28个抽象状态冒充内部token实测。

## H01 / H02 消费者最小调查线索

详见 [consumer-investigation.md](consumer-investigation.md)。本轮只确认真实Python消费者的常量返回与时钟输入行为、记录真实生成表达式，未运行Galaxy表达式或SC2。没有进行⑤修复。高价值线索是：`conditions.SUPPORTED`把四个可见性/路径谓词列为支持，但_evaluate直接True；因此真实intent终止调用链不会把这些不具备观察依据的结果标成UNKNOWN。H02为上游已说明的mission-time/episode-time限制，不声称首次发现。

## 复核与交接

复现新的行为研究应使用新空目录（脚本拒绝覆盖）：

```bash
/bin/bash -lc 'source env/activate-sc2.sh; python tools/research_semantics.py --output results/stage4/semantics/reproduce-new'
```

先按项目规范为新运行登记协议，保留stdout/stderr/退出码。已有目录渲染命令为`--catalog-from results/stage4/semantics/run01`；本轮已渲染，脚本拒绝覆盖现有diagnostic-catalog.md。它只读取记录、不重新执行编译器API。独立审查可抽查角色缺失、断次序、region_id capability gap、M04 P016与坏候选；不需要再跑广泛测试或游戏来确认本轮已保存的输出。未覆盖的22个code、真实可见性/路径差异、跨回合SC2时钟影响和M04游戏内部token仍明确不在本任务的RUN证明范围内。
