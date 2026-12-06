# 阶段④独立复核：Q01 / Q02 / Q07 文法、AST 与差分证据

## 1. 结论与审查范围

- **本包建议：纠正下述一处证据保存范围声明后验收；不要为此先改编译器或重跑实验。** 文法注释、1414条记录、1200次变异、真实跟踪、反例机制及主要计数均有相互一致的存档支持。没有发现虚构运行次数、篡改差异并集或将双方拒绝冒充合法程序的问题。
- **正式 verdict：incorrect；confidence：0.99。** 此判断仅针对当前研究文档把“三个位置均实际保留前后AST”写成事实，不是否定溢出反例，也不是要求在G4修复已发现的生产编译器缺陷。已有原AST、输出文本和重解析指纹足以支持更精确的结论，所需修正是证据叙述。
- Q01的概念解释/取舍及完整注释满足本包要求；Q02的优先级、结合性、词法与数值边界满足；Q07的动态跟步、打印、差分和机制保持短反例已具备，需修正§2的保存范围表述。整阶段G4是否验收仍由主审综合其余问题决定。
- 固定研究版本：R1 `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`。范围为 `tools/research_grammar.py`、`research/stage4/grammar/`、`results/stage4/grammar/run01/`、`followup01/`，并核读相关frontend/model/pipeline消费者和已知参考材料。
- 本次只用源码阅读和Python标准库解析/计数/字节比较/hash，以及对存档操作序列的重建；**未导入或运行编译器，未运行研究采集器、pytest、build、lint、formatter、SC2、训练或auto/pipeline。** 未更改原始材料、编译器、maps、G3、report、五个状态文件或已有结果；唯一写入为本文。

## 2. 需要修正的发现

### F1 — [P2] 按实际存档修正“三个位置均保留前后AST”的声明

- **file_path：** `research/stage4/grammar/Q01-Q02-Q07.md`
- **line_start / line_end：** 186 / 186
- **priority：** 2
- **confidence：** 1.00
- **问题、触发与影响：** GRA-02在表达式、属性、绑定三类溢出例子后声称“三个位置均实际保留前后AST”，但采集器 `parse_one` 只返回整个AST的hash及 `intent.primary`（`tools/research_grammar.py:73`）；`compare:98–105`未保存 `again` 的完整AST，而 `followup:331–332`的 `asts` 仅是原输入AST。因而 `overflow-property.json:122–150` 和 `overflow-binding.json:116–144` 的重解析记录只有成功状态、hash、`equal=false`与未变的BoolExpr primary，没有重解析后的 `world[0].properties.x` 或 `bindings[0].value` 对象。读者不能按该句从文件直接取出三类“前后完整AST”；这扩大了已有证据的保存范围。
- **最小修正：** 将末句改成：“三个位置均保存原AST、unparse文本及四向重解析结果/AST指纹；表达式另直接保存了重解析primary节点。属性/绑定的float→str类别变化由构造器源码与重解析指纹核对支持，未保存重解析后的完整AST。”本审查§7给出可核验的指纹，不必修改既有存档或重跑成功实验。若未来另立实验需要全树diff，可在新的证据目录保存重解析AST，不能倒填旧运行结果。
- **不推翻的结论：** 309位全9确实在三类原AST中成为inf；表达式变NameExpr、属性/绑定变str的机制也得到源码与既有hash支持。此发现是证据声明错误，不是反例为假。

## 3. 完整文法注释与概念解释

### 3.1 独立保真核对

不是只相信 `comment_removal_exact=true`：直接按字节剥除注释副本中以 `// 中文注释 [原L` 开头的新增行，并与固定工作源码 `frontend/grammar/StratagemDSL.{lark,g4}` 比较；两者完全相同。另独立扫描声明位置，与 `rule_coverage.json` 的规则名、原行号、类别逐项比较；新增注释与coverage中逐条note相符。

| 文法 | 原文行数 | parser规则 | 显式lexer/fragment规则 | import/ignore | 新增说明行 | 结果 |
|---|---:|---:|---:|---:|---:|---|
| Lark | 189 | 66（含独有start） | 17 | 6 | 89 | 无漏项；剥离后字节相等 |
| ANTLR g4 | 528 | 65 | 78（含STRING_ESC/HEX） | 0 | 143 | 无漏项；剥离后字节相等 |

原文SHA-256：

- Lark：`02f67c9b6c98cfb92c13b2102b7fff0304e97f496431d407a5dca7d0724fb804`。
- g4：`f06df902afbdffbf48de012d985d840df10172ef9ac089c8c9052f31528994b1`。

两份manifest各15个文件hash均与可读源码/锁文件一致；run01中的工具hash以 `run01/collector.py` 原快照核对，followup01以当前工具核对，均匹配。对两个采集器作Python AST级函数比较，已有函数中仅 `main` 改动，另增加 `followup`；`designed_cases`、`corpus_cases`、`mutate`、`compare`、`norm`、`annotate`、`trace_m01`、`minimize`均未变。没有借当前followup版冒充首轮执行源码。

### 3.2 Q01内容与语义边界

完整阅读两份原文法、`rule_notes.json`、两个AST构造器和 `core/model.py` 后，未发现注释把必选/可选、固定顺序、分支或AST类别写反：

- strategy的world/intent/plan必需，initial/semantics/binding在固定位置可选；plan要求start和至少一个节点，transition在节点之后。
- phase/pure place/join的不同字段与用途、sequence短写和parallel、六类弧、空列表、softId白名单、binding递归数据与普通expr的区别均保留，未以教学精简为名删能力。
- `Phase/Join/Place`进入Lark `plan_section`时有显式分派（`lark_parser.py:243–254`）；ANTLR `visitPlanNode/visitPlanSection:263–272`转交/汇总节点；`unparse.py:212–220`也分别处理三类节点，不存在本文新增类别被消费者静默丢弃的情况。
- 不将语法允许的0容量/0权重、输出读/抑制弧、空start或未绑定名称当作语义通过；不将entry/invariant/exit字段存在当作所有后端已执行。
- M01实际AST为10个world对象、6个Phase、4条Transition、11条Binding。无Join/Place；正文对此留界正确。它不是所有构造的同一次动态覆盖证明。

注释副本没有再被Lark/ANTLR构建；本次也没有做这项检查。验收依据是完整覆盖和字节保真，不伪称新增编译运行。

## 4. Q02表达式、结合性及边界

源码依据：`.lark:130–157`、`.g4:349–410`，Lark `_binary/unary_expr/atom`、ANTLR `_left_op/visitImplication/visitUnaryExpr/visitAtom`。独立抽取存档的 `primary`，核对如下（下列行号均为 `run01/records.jsonl` 的物理行）：

| 行 / case | 存档结果 | 判断 |
|---|---|---|
| 76 / expr-00 | `1+2*3`的右子树为乘法 | product高于sum |
| 77–78 / expr-01、02 | `(8-3)-1`、`(8/4)/2` | 减法、除法左结合 |
| 79 / expr-03 | `a implies (b implies c)` | implies右结合 |
| 80 / expr-04 | `a or (b and c)` | and高于or |
| 81–82 / expr-05、06 | `(not a)==b` 对比 `not(a==b)` | 原文明确不同于Python，未误判成双前端bug |
| 83–90 / expr-07至14 | unary负号、双负号、减去负数、双not等均有实际节点 | 仅证明语法/AST，不承诺类型正确 |
| 91–93 / expr-15至17 | 两种无括号链比较拒绝；括号内比较再比较可解析 | comparison非结合限制准确 |
| 94–97 / expr-18至21 | 空调用/嵌套调用接受，尾逗号/命名实参拒绝 | call_expr合同准确 |
| 98–104 / expr-22至28 | 指数、`.5`、`1.`、`+1`拒绝；01→1.0；1e-11长十进制保持；大整数舍入 | 语法子集与float精度边界被区分 |

属性/绑定 `-3` 与表达式 `- 1` 不属于同一语法类别：Lark PROP_NUMBER负号紧邻数字，ANTLR在 `propertyValue/bindingExpr` 的语义谓词检查邻接；不应把属性 `- 3` 的双方拒绝报成空白回归。F10/F11/R05及Petri已有覆盖也与 `tests/l1_frontend/test_control_flow.py:166–217`、`test_review_v15.py:110–131`、`test_petri_syntax.py:26–91` 相符；本次只阅读测试源码，没有执行pytest或把参数化测试总数计入1414。

## 5. 1414、1200、216、16与往返分母

### 5.1 输入池、种子与来源

逐条读取JSONL，但只输出聚合矩阵和代表叶子/反例，未倾倒1414份完整AST。校核结果：

- 1414个不同ID，1411个不同source hash；确有三组重复文本，各2条。正文正确地只承诺执行次数，不宣称全部唯一。
- base为214条：58个磁盘strat + 17个前端测试字符串常量 + 139个设计边界；139再分40表达式、13属性、17绑定、24保留字、12词法、15空块/节点、16transition/arc、2空section。
- 独立枚举四个目录的 `.strat`、使用标准库 `ast` 抽取7个测试文件的字符串，ID/原文与存档逐项相同。17项中的helper片段在物理行59，ID为 `.../test_antlr_parser_visitors.py:23`；它确非完整程序，双拒绝已经单列，没有混为有效语料回归。
- 以 `random.Random(406)` 和214项池按记录算法重建1200次文本操作（不解析DSL）：每次的父ID、1–3步操作类型/位置/长度/片段、最终文本和 `mutation/0000`—`1199` 顺序全部匹配。不是只核对summary里的seed字段。
- 所有1414条source hash正确；`inputs.json`正好是ID/hash投影；`discrepancies.json`正好是JSONL中issues非空的16条，无删改/重复拼接差异。
- run01/followup01退出码文件均为0、stderr均0字节；首轮summary记录完成全部计划输入、耗时21.53876017779112秒。该耗时来自原运行，不是本次重测。

### 5.2 成功矩阵与有效分母

| 度量 | 重计结果 |
|---|---:|
| Lark语法成功 / AST成功 | 228 / 220 |
| ANTLR语法成功 / AST成功 | 219 / 217 |
| 双语法成功 / 仅Lark语法成功 / 仅ANTLR语法成功 / 双语法失败 | 218 / 10 / 1 / 1185 |
| 双AST成功 / 仅Lark AST成功 / 仅ANTLR AST成功 / 双AST失败 | 216 / 4 / 1 / 1193 |
| 至少一方有AST的输入 | 221 |
| 可供unparse的origin AST数 | 220+217 = 437 |
| 实际origin→target重解析次数 | 437×2 = 874 |
| 往返不等的组合数 / 涉及输入 | 20 / 5 |
| 双AST规范化不一致输入 | 0 / 216 |

**“5构造差异”不是“只有5次构造异常”。** Lark有8/228个语法已过但AST失败，ANTLR有2/219个；两方AST成功性不同的输入才是5/1414。其5条全部属于11条语法接受性差异。双方共同成功的216条中，所有记录的完整AST指纹逐对相同；collector也实际比较了带节点类型的norm对象。普通无差异案例未保存全树，因此本审查对216项的独立核对是“存档指纹+采集器比较逻辑”，不是重新运行或取得216对原始全树。

**“5往返失真”不是5/1414个合法语义程序。** 本轮221个至少一方可构造AST的输入提供437个origin，重解析874次；5个失真输入均双方原AST成功，每个4个组合均不等，共20/874。若只在双AST成功组内谈输入比例，就是5/216。语义是否合法从未纳入该分母。

差异并集为11个syntax差异 ∪ 5个roundtrip输入 = 16，两集合此轮不相交；5个AST成功性差异是11的子集，不再相加。16个原件分组如下：

| 机制 | JSONL物理行 / ID | 输入数 |
|---|---|---:|
| 溢出往返 | 105 expr-29；140 property-12；141 binding-12；738 mutation/0523 | 4 |
| 空binding往返 | 178 binding-special-0 | 1 |
| 字符串语法/构造阶段差异 | 110 expr-34；112 expr-36；114 expr-38；272 mutation/0057；1246 mutation/1031；1334 mutation/1119 | 6 |
| FF接受差异 | 175 lexical-09；423 mutation/0208；1038 mutation/0823 | 3 |
| 裸CR注释 | 172 lexical-06 | 1 |
| 关键字前缀切分 | 1300 mutation/1085 | 1 |

变异1200项进一步拆分为：68项双AST/往返成功；1项双AST但往返失真；3项仅Lark AST成功；3项Lark语法过但构造失败、ANTLR语法失败；1124项双语法拒绝；1项双语法成功但双JSON构造失败（物理行1356 `mutation/1141`）。正文的“1125项双方拒绝”在端到端AST口径下成立，不应改写为“1125项双语法拒绝”。

**额外保留的相等性边界：** `norm`对普通float仍使用Python数值相等。物理行126/127的属性/绑定 `-0` 往返为0，8个组合的字节hash变化而 `equal=true`；正文247行已明确不计较 `-0.0` 符号语义。审查初始将hash相等误当作所有往返equal的必要条件时定位到的恰是这8项；这是更强判据与已公开合同不同，不是summary错算，也未把它另加进16。216组两前端原AST的指纹比较不受此问题影响。

## 6. 真实trace与AST打印

`trace_m01`确实使用 `sys.settrace`，只采两个frontend模块的call/return及选定函数line事件，最后 `finally`清除trace。不是伪造交互式DAP会话；被选中的局部变量有repr截断，不能宣称整个Python运行状态均完整保存。

| 检查项 | Lark | ANTLR |
|---|---:|---:|
| 事件数 | 2592 | 2157 |
| call / return / line | 1058 / 1058 / 476 | 765 / 765 / 627 |
| phase / transition构造调用 | 6 / 4 | 6 / 4 |
| expression call / binding call | 19 / 21 | 19 / 21 |
| parallel块 | 1 | 1 |
| feint返回事件index / JSONL物理行 | 861 / 862 | 819 / 820 |
| induce返回事件index / JSONL物理行 | 1527 / 1528 | 1425 / 1426 |
| 根Strategy返回所在JSONL物理行 | 2589 | 2155 |

所有index连续，call计数与summary一致，trace文本是JSONL事件/局部变量的正确投影，事件源行在实际文件范围内。两个根返回对象分别等于自己的完整AST JSON，且两份完整AST JSON结构相等。feint的parallel三调用、induce的event/guard/priority10/普通输入输出弧均与正文示例一致。M01 AST规范化hash为 `27ee1208c030478d82a2a8b82b7f312a50ec5c221b51b8d32d132876463f1ba2`，输入字节hash为 `5cdd02e55b407a1a90738ca9d907e1de79cfbf3f48ce3f0ce52ddce53d0346ec`，两者均与存档摘要相符。

`pretty.py`的dataclass递归打印与最终AST输出属于同一对象，不混用CST；括号、标点、注释及语法链中间节点不在AST中。ANTLR的根visitor先访问子项再返回Strategy，Lark自底向上transform；两者共用 `lark_parser.make_transition` 的事实正确披露，因此双前端相等不是对该共享helper的独立正确性证明。

## 7. 短反例、ddmin、坏字符串与inf

### 7.1 缩减与机制保持

9份 `counterexample-*.json/.strat` 的原ID/hash/长度均能回指JSONL，缩减文本hash及原始字节一致，issues列表确与各原件相同；每份都用尽160次上限。这不是全局最小，也不是全部充分缩短：例如counterexample-05仍431字符，-07仍450字符，-08为4572字符。

`counterexample-01`从物理行175的FF输入缩到110字符，已无FF，却出现 `primarye; successe;` 的关键字前缀拆分。`minimize`仅检查issue列表，不保持异常根因；正文164行及followup协议对此说明准确，没有继续把它当FF最小证据。

followup01的12份JSON/strat原始字节、source hash和summary投影全部匹配，长度91–417：

| 输入 | 已存结果 / 保持机制 |
|---|---|
| control | 双语法/AST/往返成功，紧凑对照 |
| keyword-primary / keyword-strategy / keyword-failure | 三者仅Lark语法/AST成功；显式保留primarytrue、strategys、failurenot x，不借FF达成差异 |
| whitespace-ff | 单个U+000C；仅Lark成功 |
| comment-cr | 单个裸CR分隔行注释与world；仅ANTLR成功 |
| string-invalid-escape | 原文保留 `"\q"`；Lark语法过而JSON构造失败，ANTLR语法拒绝 |
| string-raw-tab | 原始TAB；两语法都过、两AST都失败；issues为空不是程序有效 |
| empty-backend | 显式 `binding sc2{}`；双原ASTbackend=sc2，往返文本无binding，重解析hash对应backend=None |
| overflow-expr / property / binding | 各309位全9；双原AST出现inf，四向往返均失真 |

`mutation/1085`的原句确含 `failurenot lse`。primary/strategy变体是该词法机制的推广，不是声称原变异就在这两个位置，也没有“全局最小”声明。

### 7.2 字符串的表示与失败阶段

- `string-invalid-escape.json:13–34`分别记录ANTLR `SyntaxError` 与Lark（包装异常根因）`JSONDecodeError`；两方 `asts` 均为null，不能描述成Lark成功得到一个非法StringExpr。
- `string-raw-tab.json:11–32`双 `syntax_ok=true`、双 `ast_ok=false`，根因都是JSONDecodeError。ANTLR STRING只排除原始CR/LF而未排除TAB，Lark ESCAPED_STRING也比JSON宽；两者最终 `_unquote=json.loads` 才失败。源码依据为 `.g4:502–512`、安装的Lark1.2.2 `grammars/common.lark:26–29`。
- run01物理行108–115还区分合法转义换行、合法Unicode、非法转义、原始TAB/CR/LF、非法Unicode escape与未配对代理项。原始CR为Lark语法过/构造失败而ANTLR语法拒绝；原始LF则双语法拒绝，不能把两者一概而论。
- `expr-39`真实存档是 `StringExpr("\ud800")` 且往返保持；使用ASCII转义保存JSON不等于证明所有文件编码、诊断、Galaxy或其他消费者都能处理孤立代理项。正文保留了此限制。

### 7.3 inf和空backend：证据支持到哪里

三类溢出原AST的 `{"__float__":"inf"}` 是采集器JSON表示，不是生产AST里的dict；生产值由两个构造器的float转换产生。unparse `_num:30–47`对非有限值输出裸 `inf`，随后表达式由atom/ID转NameExpr；属性/绑定由softId/name分支转Python str。所有这些消费者分支均已读，不只检查产生端。

表达式重解析的NameExpr已直接在 `overflow-expr.json:109–127` 保存。属性/绑定只保存重解析指纹，故有F1；但对原规范化AST只替换相应字段、按collector相同的排序JSON规则做hash，得到以下指纹，均与四个存档重解析hash逐一一致：

| 原件 | 唯一表示变化 | 对应重解析规范化SHA-256 |
|---|---|---|
| overflow-expr | NumberExpr(inf) → NameExpr('inf') | `c0976736fd35053f33acfa86e4e03015e59c1e826a265e42aa5c55bfa4b1e086` |
| overflow-property | world[0].properties.x：inf标记 → str 'inf' | `f5c915cb42d55557f4985cdba144e38f319745267006db70fffdea9711a49e1c` |
| overflow-binding | bindings[0].value：inf标记 → str 'inf' | `9144f6bb79296cfa4387623630fb3c55433dcead3361ca3a2baae19dfa0083bf` |
| empty-backend | backend：'sc2' → None（bindings仍空） | `d89724195a8bed6b284171eb11afd759715c0e52d7d139ccf0e09f3d5d4f209c` |

这是**源码推导的候选后AST与实际已存hash相吻合**，不是运行parser生成了一套新的观测，也不是说完整后AST已经在原件中。它足以让正文保留“类别变化/后端丢失”结论并准确缩窄保存范围。是否能通过Validator、作为真实坐标/奖励值、或造成游戏行为损坏，均未测，不作外推。

## 8. CR接口边界、auto/pipeline与已知归属

### 8.1 CR文件读取边界正确

`followup01/comment-cr.strat`字节与JSON source完全一致，有1个裸CR。独立标准库读取确认，普通 `Path.read_text(encoding='utf-8')`所得字符串不等于该source，因通用换行把CR转为LF；`read_bytes().decode()`及JSON source保留CR。frontend `__init__.py:33–34`、两个parser的parse_file均使用read_text，pipeline.parse又调用parse_file。因此裸CR反例的既有运行证明限于直接字符串接口，不能按相同文件路径外推。正文211行已正确警示；FF不受该转换影响。

### 8.2 消费者影响仅为SRC

已读 `frontend/__init__.py:19–30` 的实际分派：auto先ANTLR，仅捕获RuntimeError/SyntaxError后才进入Lark，并非所有AST构造异常都回退。对于关键字前缀例，ANTLR的SyntaxError使该路径可达。已读 `pipeline.py:34–42`：默认frontend=lark且check_agreement=True，再调用另一frontend；这一路遇到ANTLR拒绝会失败，而不是因只看Lark成功就放行。

正文178行明确标注“调用链影响为SRC推导，尚未额外运行auto/pipeline”。这与证据吻合。本审查也没运行这些消费者；不能把源代码分析变成“已实测所有CLI/编辑器/LLM pipeline后果”，更不能套用参考旧版CLI矩阵。

### 8.3 FF/CR是先前已知机制，应具体标注来源

参考 `reference/探索分享(2).html:667–671,1975–1983` 已明确报告FF空白和裸CR行注释的双parser差异；`research/stage4/references/source_review.md:130`也已登记。参考CR例中ANTLR拒绝、Lark接受，本包恰相反，不是相互矛盾：参考CR后是原本应属注释的非法代码；本包CR后是必须保留的合法world代码，同一注释终止差异可产生相反接受方向。

`Q01-Q02-Q07.md:222–224`已有一般先前工作/非首次发现声明，因此**没有依据指控本包复制数据或冒领首次发现，不另列阻断finding**。但建议在 `:206–211` 的GRA-05结尾具体补一句：“FF/裸CR机制在参考HTML上述位置已报告；本项目贡献是固定R1下独立短反例、完整字节/失败阶段证据及read_text接口边界复核，不是首次发现该机制。”只说“前端回归未见对应检查”不能代替具体已知来源归属。

## 9. 不应越界的验收解释

1. 生产编译器GRA-01至05的缺陷存在不阻断研究G4；本次只要求F1的证据声明与实际存档一致。修编译器、制定数值合同、改变词法/序列化及增加消费者回归均属于之后获准的阶段⑤，不在此执行。
2. 1414是单seed、固定语料池的有限解析/序列化检查，不是语言等价证明；大多数随机输入语法无效。未穷尽递归深度、资源耗尽、全部字符集或浮点边界。
3. AST“相等”以本collector的nominal dataclass类型、所有字段/列表顺序及Python数值相等为准；不保留源span、空块显式存在、注释或负零符号等语法信息。双方AST通过更不意味着静态/执行语义通过。
4. M01真实trace不覆盖Join/Place；其他输入覆盖这些语法，不补出M01中不存在的动态事件。
5. AST打印、JSON保存、unparse往返、auto接收、严格pipeline接收、Galaxy/SC2执行是不同命题；只有前面已保存的实验及本文明确标SRC的调用链在此获支持。
6. 没有新增实验或修改原档；主审可直接按F1收窄正文并利用本文的hash核对依据，不需为通过G4重跑已成功的1200变异、build/tests或游戏。
