> 记录归属：以下审查由独立子Agent PnmlReview完成；其工具无write/edit，Main按最终输出原文代为落盘，未改审查结论。Main的clean重建实跑证据另见results/stage5/pnml/reconstruction/。

# G5 独立审查：NET-01 / NET-02 PNML 修复

## 1. 结论与范围

**overall_correctness：correct。confidence：0.98。findings：无。**

已独立阅读修复后的 `net/pnml.py`、`tests/l3_net/test_interchange.py`、`docs/COMMANDS.md`、根目录 `tools/research_pnml_fix.py`，对照顶层只读原版及 G4 的 `review-net.md`、两个原始反例和失败存档，并追踪修改值进入真实消费者的路径。未发现本补丁新增、能够以具体输入和消费者证明的 correctness/security 阻断问题，也没有发现必须修复的调用迁移或可维护性问题。

结论**仅覆盖已经完成的 NET-01/02 稳定切片**，不表示整个 G5 通过。Main 的独立 clean-baseline/补丁重建与 replay 仍是后续验收门槛，本审查未代为执行。

未运行 build、lint、tests、formatter、SC2 或被审 runner，未用 git diff 验证。完成了一次成功的只读 Python 标准库对账，仅解析现存 JSON/XML、比较字节、计算指纹和定位文本变化；此前一次对账命令在 Python 语法解析阶段退出，未执行被审代码。LSP 返回未配置服务器，因此使用源码定位和消费者阅读。

## 2. NET-01：文档 ID 与端点映射已完整切换

### 2.1 生产者与消费者证据

`src/stratagemdsl/net/pnml.py:55–96`：

- 在一次导出中建立 `place_ids`、`transition_ids`，不再对名字进行有损清洗。
- 文档对象采用互不相交的命名空间：`n0`、`page0`、`pN`、`tN`、`aN`。
- 节点声明和输入、输出弧端点都使用这两张映射；弧序号在整个文档内连续分配。
- 原显示名仍写入 `<name><text>`；`plain=True` 先展开，再进入同一套 ID 分配路径，没有遗留第二套端点编码规则。

真实读回消费者 `from_pnml` 在 `pnml.py:108–142` 先建立 XML ID→显示名映射，再用它解释弧端点。新增的重复 ID 检查发生在覆盖映射之前，遍历整个文档，而非只检查 place；同类节点显示名重复也在写入 name-keyed 结果前明确拒绝。

新存档中：

- `j_in_ta` 的 XML ID 为 `p2`；
- `j.in.ta` 的 XML ID 为 `p5`；
- 原来错连的 read 弧现为 `p2 -> t0`，实际读回为 `j_in_ta -> ta, weight=1, kind=read`。

G4 原 XML 仍保留两个 `p_j_in_ta`，其存档实际读回确为 `j.in.ta -> ta`。新 runner 对**该旧文件**调用实际 `from_pnml`，记录：

`Duplicate PNML id: 'p_j_in_ta'`

这不是仅凭 XML 字符串断言“已经修好”，也不是通过 SNAKES 绕过 XML 消费者验证 NET-01。

### 2.2 拒绝范围

同类显示名重复采用 `(tag, name)` 检查；place 与 transition 可以保留各自同名的显示名，不把它们误判为同类节点重复。

本函数仍是本项目的结构读回工具，不是通用 PNML schema 验证器或完整可执行 PetriNet 重建器。此次新增明确拒绝重复 ID/同类名称，符合原输出结构的表达能力；未把未承诺的通用导入器能力算作新缺陷。

## 3. NET-02：辅助节点与变体分配已贯通消费者

`pnml.py:45–52,145–205` 的实现不是对当前 `halt` 反例特判：

1. 首先预留全部原 place 和 transition 名称。
2. once、capacity、halting 辅助节点共用 `_fresh_name`。
3. 首选名已占用时，使用第一个空闲 `#N` 后缀，并立即预留。
4. `once_places`、`capacity_places` 和实际分配的 `halt` 变量保存对应关系。
5. capacity 补偿弧、fresh/stale 的 once 输入弧、全体转移的 halt inhibitor、终态的 halt 输出均使用实际分配结果。
6. fresh/stale 转移变体也使用同一保留集合，避开原节点、原转移及已经生成的对象。

预留发生在复制原节点之前，因此后来复制的原节点不会覆盖先生成的辅助节点。`expand_plain` 创建新的 place、transition、arc 对象；本路径不改写原对象。既有 `derived` 引用共享没有在此路径中发生写入。

### 实际 halt 消费路径

新 `plain_halt_collision/plain_net.json` 中：

- 原用户 `halt` 仍是 phase，`initial=1`。
- 新控制节点是 `halt#1`，`initial=0`。
- `go#f` 消费用户 `halt` 和 `done^`，由 `halt#1` 抑制，输出 `done` 与 `halt#1`。
- `go#s` 同样引用分配后的控制节点，没有退回硬编码 `"halt"`。

真实消费者 `net/snakes_bridge.py:31–53` 遍历这些 ID，创建 place/transition，并将 normal/read/inhibit 分别交给正常弧、`Test`、`Inhibitor`。它不按旧辅助名称筛选节点，也没有忽略冲突的新增旁路。`plain_reachability` 同样以实际 place ID 建索引并消费弧。

因此，G4 中同一 `halt` 同时作为 normal 与 inhibitor 输入造成的重复连接已从生产的 IR 中消除，而不是通过修改 SNAKES 或吞掉异常掩盖。

## 4. 存档独立对账

以下来自对现存文件的解析和集合比较，不是重新执行测试或实验。

| 项目 | NET-01 | NET-02 |
|---|---:|---:|
| G5 输入与 G4 原输入逐字节一致 | 是，802 字节 | 是，627 字节 |
| canonical `net.json` 与 G4 完整相等 | 是 | 是 |
| plain 保留全部原库所 initial | 是 | 是 |
| 普通 PNML：place / transition / arc 数 | 7 / 4 / 10 | 2 / 1 / 2 |
| plain PNML：place / transition / arc 数 | 15 / 8 / 33 | 5 / 2 / 8 |
| 两类文档所有 XML ID 唯一 | 是 | 是 |
| XML→结构、IR→结构、保存的 expected/actual 全部相等 | 是 | 是 |
| 全部弧端点存在且连接不同节点类别 | 是 | 是 |
| 本方 / SNAKES 完整 marking 集合 | 6 / 6，相等 | 2 / 2，相等 |
| 双侧均低于限额 100 | 是 | 是 |
| 实际 SNAKES 集合包含 done | 是 | 是 |

输入 SHA256：

- NET-01：`54f5b0cc9cbdfadf51529c1553a6a1979c6c6061d35e7ba9be69d372d18c850d`
- NET-02：`cb59b72f3cada72ed61d8c86608c10e8db4c9d8efa9e8ba25e4741e7239102fc`

NET-01 的终态 marking 为 `{done:1, halt:1, j_in_ta:1}`；新 SNAKES 集合也与 G4 直接 IR 的集合相等。该相等不能替代 PNML 端点检查，但与仅修复 XML 身份的预期一致。

NET-02 的两个完整 marking 恰为：

- `{done^:1, halt:1}`
- `{done:1, halt#1:1}`

G4 此例是实际 `ConstraintError`，没有成功生成的 SNAKES 集合；这里没有把旧失败改称“旧版也通过”。

另外已核对：

- 两个逐例 result 与 summary 对应记录相等；
- evidence stdout 的 JSON 与 summary 相等；
- evidence/tests 均记录 exit 0、非 timeout，stderr 均为空；
- 两个 G4 反例目录现存文件的 SHA256 均符合 run01 协议记录；
- `original_net_unchanged` 是 runner 在展开前后比较完整 `asdict(net)`，不是默认置真的字段；源码也支持其不改写原网的结论。

## 5. 69 passed 与新增测试覆盖

保存的 `tests.stdout.txt` 明确为：

**69 passed, 1 warning in 0.55s**

警告来自 SNAKES 的 `imp` 弃用；没有 skipped 项。计数与源码相符：

- 25 个既有语料，每个执行普通 PNML 读回和 SNAKES cross-check：50 项；
- 既有 once/capacity 回归：2 项；
- 新增回归：17 项；
- 合计：69 项。

25 个语料的当前文件字节也与顶层只读原版一致。

新增测试覆盖真实消费者：

- 两个反例计划：普通/plain 的实际 `to_pnml → from_pnml`，再调用实际 `snakes_reachability`；检查完整集合、准确状态数和终态。
- 文档命名空间边界：net 名称取 `plan/n0/page0/p0/t0/a1` 和 Unicode/标点形式；同时构造容易有损碰撞的节点名。
- 重复 XML ID：跨 net/page/place/transition/arc 的实际读回拒绝。
- 重复同类显示名：place 和 transition 的实际读回拒绝。
- 直接 IR 边界：原节点及 transition 占用辅助首选名和 `#1`，验证 `p~#2`、`done^#2`、`halt#2`、`go#f#2`；随后仍通过实际读回与 SNAKES 建网、到达终态。

其中直接 IR 的占位 transition 使用静态 false，是为构造名称占用边界；真正发火的修复后变体仍进入 SNAKES。没有以源码文本搜索、单纯默认值或伪消费者替代回归。

同字节历史输入的证明来自 runner 保存的原文件副本和 SHA256；单元测试使用相同计划的重新排版字符串，未将它们混称逐字节原输入。

## 6. 调用迁移与 `--repo` 隔离

已阅读以下生产/研究调用端：

- `src/stratagemdsl/cli.py::cmd_net`
- `src/stratagemdsl/net/__main__.py::main`
- `src/stratagemdsl/views/plangraph.py::write_views`
- `src/stratagemdsl/net/snakes_bridge.py`
- `tools/research_net.py`
- `tools/trace_case.py`
- 新 runner 与 interchange 测试

这些调用使用既有 API 和返回值，没有发现依赖旧 `_sid`、旧 XML ID 或固定辅助名的未迁移消费者。函数签名未变，移除 `_sid` 不需要兼容 shim。

`tools/research_pnml_fix.py` 的 `--repo` 不只是记账字段：

- 父进程在启动子进程前只导入标准库。
- evidence worker 将所选 `repo/src` 放在 `sys.path` 首位，再导入项目包。
- 子进程环境把 `PYTHONPATH` 替换为所选 `repo/src`，不是保留激活脚本中的旧仓库路径。
- worker 检查实际 `pnml.__file__` 位于所选 repo。
- pytest 以所选 repo 为 cwd，执行该 checkout 的 `tests/l3_net/test_interchange.py`，沿用同一 `PYTHONPATH`。
- 包是正常包，没有发现把子模块路径拼回工作副本的初始化逻辑；`paths.REPO_ROOT` 从自身文件定位，Lark grammar 也从所选 parser 文件相邻目录读取。
- 根目录 G4 文件仅作为冻结输入/历史证据，不参与项目模块导入。
- 输出目录要求不存在；失败和非零退出不被转换为 pass。

**静态审查支持 Main 用该入口进行独立 checkout replay。** 此处不是声称已经做过第二次独立环境实跑，也不是将该研究 runner 宣称为恶意环境下的通用 Python 沙箱。

## 7. 被审版本指纹

以下四个当前文件 SHA256 均与 run01 协议一致：

| 文件 | SHA256 |
|---|---|
| `src/stratagemdsl/net/pnml.py` | `0d130ef07b571df41b6fed2d2b5fc90ff2c59279b7060d8d5fbc64231cc7fffd` |
| `tests/l3_net/test_interchange.py` | `bbe02a172f1af198f8689e3c1f10322f4351fa2504f1933c7f83036499f3c0a9` |
| `docs/COMMANDS.md` | `3c2e6c5789018622974c64ad95dc0915aa66c9dbcd186e419e356989a66ff6a9` |
| 根目录 `tools/research_pnml_fix.py` | `3fc55e446cb29f1ee202e82746cda57b1f957bffd3f637db9d8c60427461beaf` |

另外核对的 build/model/SNAKES bridge、paths、frontend 初始化文件均与顶层原版相同，且符合 run01 协议指纹。

## 8. 不外推的边界

- 原有 plain 的事件时序、动态 guard、优先级、最大进展和终态不清空其他库所等抽象边界不是此次修复的新 bug，不要求借命名修复无限扩展。
- SNAKES 消费 plain IR，不消费 PNML；两条验证链已经分别检查。
- 两个执行器共享 `expand_plain`，集合相等不构成对战略语义的普遍保持证明。
- 没有声称使用任意第三方 PNML importer、通过两个历史输入的 strict_sc2 检查，或验证真实游戏行为。
- ID 对相同 IR 迭代顺序确定，不保证编辑或重排后的跨版本持久身份；文档已说明。
- 本次未发现值得报告的补丁新增安全或可维护性缺陷；这不是全仓库安全审计。

**建议：NET-01/02 稳定切片可通过本轮独立源码与存档审查，进入 Main 预定的 clean replay 门槛；不得据此宣布整个 G5 已验收。**
