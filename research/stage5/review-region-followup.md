> 独立审查作者RegionReview；Main按最终输出原文代落盘。该结论只关闭F1，不代替G5总门禁。

# G5 F1 区域历史修正独立复核

建议由 Main 原文代存：`research/stage5/review-region-followup.md`。本审查未写入文件。

## 一、结论

- **findings：无新增符合报告标准的缺陷。**
- **overall_correctness：correct（仅限本次 F1 修正）。**
- **confidence：0.97。**

**F1 可以闭合。** 源码消费链与现存同输入轨迹共同证明：A 在区内、B 在区外时，A 隐藏而 B 仍可见，以及 A 随后同位置重见，修后均不再生成假 leave/enter，也不会提前发生第二次 transition；A 真正移出、再次进入仍能推进计划。每 tag 的区域历史仅用于事件比较，没有被混入部分可见时的当前区域摘要。

本结论不替代 F2、R3 或 G5 整体验收，不授权启动⑥。

## 二、审查范围与只读方法

审查对象：

- R1 commit：`c647cdb3cae3bef61cc0775eb828319f094d7ef6`。
- 保存补丁：`patches/StratagemDSL-RL/0003-hidden-member-region-history.patch`。
- R1 `src/stratagemdsl/play/observe.py`。
- R1 `tests/play/test_observed_regions.py`。
- `tools/research_region_memory.py`、`research/stage5/region-memory.md`。
- `results/stage5/observer-followup/regions-{before,after,clean,tests}`。
- 为确认真实消费路径，另读 R1 的 `plantracker.py`、`worldguards.py`、`net/semantics.py`、`pysc2_backend.py`、`runner.py`、`agents.py`，以及五个相关既有测试。

下文 R1 路径均相对于 `work/repos/StratagemDSL-RL/`。

方法：

1. 阅读已保存补丁及修改文件完整上下文，没有执行 Git re-audit。
2. 追踪区域事件进入计划分发、终态锁存和提示文本的路径。
3. 阅读已有协议、输入、事件、活动 phase、outcome 与测试日志。
4. 执行**一次 Python 标准库只读归档解析**：重新计算输入及源码哈希、比较 after/clean 轨迹，并在内存中逆向还原补丁前的 `observe.py`，核对 before 协议的源码哈希。

没有导入或运行项目代码，没有重跑 probe、pytest、build、lint、formatter、SC2、模型或训练，没有修改原始仓库、地图、旧数据、报告或五个状态文件。LSP 未配置，源码定位使用只读文件工具。

## 三、F1 的源码修复及消费者证据

### 3.1 修复的是事件依据，不是撤销可见性过滤

`src/stratagemdsl/play/pysc2_backend.py:88–106` 仍过滤非 Visible 单位和幻象，再构造 Frame。因此本次修复没有通过重新接纳 Snapshot 来掩盖问题。

`observe.py:94–130` 先建立当前 `alive` 集合，再对非 asset force 更新区域信息。`observe.py:133–154` 的关键行为是：

- 每个**当前可见成员**按自身坐标与区域中心的距离重新计算 membership。
- 敌方成员暂时缺失时，不删除其最后已知 membership。
- 将各 tag 的最后已知 membership 合并，与上一次事件集合比较，生成 aggregate enter/leave。
- 另行计算仅由当前可见成员组成的 `visible_regions`，在有可见成员时赋给公共 `st.regions`。

这不是仅凭新增字段名作判断：循环实际写入的是逐个可见单位的距离计算结果，事件差分和公开摘要使用的是两个不同集合。

在本例中，A 隐藏时，事件比较仍知道 A 最后位于 zone，因而不生成 leave；但公开摘要只看仍在区外的 B，因此 `regions=[]`。A 同位置重见只会重新写入相同 membership，不能形成第二次 enter。

### 3.2 历史没有伪装成部分可见时的当前位置

`observe.py` 的 `summary()` 使用当前 `alive` 的数量、HP 和 centroid，并输出公共 `st.regions`；`_describe_force()` 在有可见成员时也使用当前 centroid 和这个区域摘要。

已有 after/clean 轨迹中，loop 8 的实际摘要为：

- 可见成员数：1；
- 位置：`[20.0, 10.0]`，即 B 的位置；
- 区域：空列表；
- 新事件：空列表。

因此没有为了抑制 leave 而把隐藏 A 的 `[10,10]` 或 zone 位置继续声明为当前可见事实。

进一步，`plantracker.py:55–62` 的 `_ObservedWorld.count_in()` 直接遍历当前 `st.alive` 计算区域内数量；`worldguards.py:131–135` 的 `in_region/count_in` 分支消费这一结果，**不读取保留的每 tag 区域历史作为当前位置**。本次修改没有把历史区域知识悄悄变成 guard 的全局位置真值。

### 3.3 事件确实进入真实计划分发，没有被消费者静默丢弃

已核对完整路径：

1. `ForceTracker.update()` 产生 `enter/leave` 字典。
2. `PlanTracker.update()`，`plantracker.py:103–132`：
   - 从事件游标读取增量；
   - 明确将 `enter/leave` 转为含 force、region 的 occurrence；
   - 按事件名称和参数匹配 trigger；
   - 调用 `TokenGame.step()`。
3. `net/semantics.py:200–212` 在当前 marking 上形成候选快照。
4. `net/semantics.py:151–182,192–197` 消费/产生 token，进入终态时按 halting 规则锁存 outcome。

测试没有直接改写 plan state 或伪造消费者返回。`test_observed_regions.py:32–56` 构造真实 Strategy、Scenario、Frame、PlanTracker，通过 `plan.update(frame, update_tracker=True)` 获取活动 phase、outcome 和事件。

两条 transition 都监听同一 enter，但初次 occurrence 的候选快照只包含当时有输入 token 的第一条；不会在一次 dispatch 内再消费刚进入 seen 的 token。因此 loop 0 只到 seen，第二次有效 enter 才能到 win。这与实际存档一致，不是依据 phase 名称或默认值推断正确。

原 F1 的另一条消费路径也仍成立：

- `runner.py:47–64` 将增量事件传给 agent，并把摘要和事件写入记录。
- `agents.py:190–205` 遍历收到的事件生成提示文本。

本次未改变事件结构；修正后的事件继续被这些消费者使用，不存在生产端修正了、消费端却漏接的问题。

## 四、同输入 before／after／clean 对账

### 4.1 输入与实现身份

本次标准库解析确认三份存档的：

- `inputs` 完全相等；
- DSL `source` 完全相等；
- 重新计算的输入 SHA-256 均为  
  `48b49342f3dcb1299045a94716d72345d2ae40e6fb2571d2584e22b3b7dd5ef9`；
- after 与 clean 的**整个 `trace.json` 字节一致**，不只是摘要相同。

源码身份核对结果：

| 对象 | 核对结果 |
|---|---|
| 新区域测试 | before/after/clean 协议均记录 `aa1036cacb297a04c68225844edd302753bd800157370fbf7a4f2ea5ab464361`；当前工作副本及 clean 文件均匹配 |
| PlanTracker | 三份协议均记录 `0f901c56d3198bd206a8f44d1fdec3263d1201ebb8f81d372579ec410dd0d9ca`；当前两处文件均匹配 |
| 修后 observe.py | 工作副本及 clean 均匹配 `ed72f146316f3bd376dad3090075d700df4061fd45a6f72876a6616af5681354` |
| 修前 observe.py | 在内存中逆向应用保存的 0003 补丁，全部上下文匹配，所得 SHA 为 `11501a0b5b7f1112636e615e153af3c3c38f81307140fda0e540d3b7e899af57`，与 before 协议一致 |
| 保存的 0003 补丁 | SHA 为 `27bd15122c774c39c34c1f7db1481d72e4d5ad70306ec036613bb6e4a60ac620`，与研究记录一致 |

`tools/research_region_memory.py:23–38` 记录源码哈希、从指定 repo 加载测试，并断言实际 `observe` 模块位于所选 repo。clean 摘要的模块路径指向 `work/repos/stage5-clean/StratagemDSL-RL/`。上述检查支持存档所声明的修前、修后和 clean 身份；本审查没有重新应用补丁到磁盘或执行 clean probe。

### 4.2 实际事件与状态轨迹

区域为中心 `(10,10)`、半径 3；A 为 tag 10，B 为 tag 11。B 始终位于 `(20,10)`，己方 tag 1 始终存在。五帧均没有死亡 tag。

| loop／输入 | 修前事件；phase／outcome | 修后及 clean 事件；phase／outcome |
|---|---|---|
| 0：A 在 `(10,10)`，B 在区外 | enter；seen／0 | enter；seen／0 |
| 8：A 隐藏，B 仍在区外 | **假 leave**；seen／0 | 无事件；seen／0 |
| 16：A 在原位置重见 | **假 enter**；**win／1** | 无事件；seen／0 |
| 24：A 真正移动到 `(20,10)` | leave；win／1，已提前锁存 | leave；seen／0 |
| 32：A 真正再次进入 | enter；win／1 | enter；**win／1** |

证据来自三份 `trace.json` 的逐行 `rows`，不是只引用 `summary.json` 的成功布尔值。

两个解释边界：

- before 的 exit 0 表示成功捕捉到了预期回归，**不表示旧实现正确**。
- before 的 `genuine_movement_still_reaches_terminal=true` 只是末帧仍为终态，不能证明真实移动才触发终态；它在 loop 16 已经提前 win。修后闭合的依据是 loop 16、24 均仍为 outcome 0，而 loop 32 才变为 1。

已有运行摘要记录 after 约 0.171 秒、clean 约 0.193 秒，均 exit 0。本审查仅核对这些存档，没有再次运行。

## 五、死亡、己方缺失与全不可见的清理语义

以下结论属于 **SRC／静态路径推导**，不冒充本次五帧实验覆盖了死亡或己方消失。

| 情况 | 具体源码行为及边界 |
|---|---|
| 已匹配成员收到明确死亡 tag | `observe.py:98–106` 先删除该 tag 的区域历史，并按既有逻辑登记死亡事件；`110–114` 不再把已死亡 tag 放回 alive。随后重新计算事件集合，死亡成员不会继续占据历史区域。 |
| 死亡后仍有可见同队成员 | 区域历史并集与当前可见摘要都重算；如果死亡成员是最后一个历史区内成员，可以产生 aggregate leave。这沿用集合变化的事件粒度，不等同新增逐单位移动证明。 |
| 死亡后没有可见同队成员 | 区域历史及事件集合仍会更新，但 `if st.alive` 分支不会发送区域 enter/leave。`unit_died` 仍独立产生；符合完整闭合 roster 条件时，既有 destroyed 路径仍可执行。 |
| 己方成员缺失 | `observe.py:136–139` 将历史 tag 集合减去当前可见 tag 集合，删除缺失者历史；这是沿用己方完整观察假设。`plantracker.py:116–124` 仍在扣除显式死亡事件后推导己方数量下降事件。 |
| 敌方暂时缺失 | 不清除其最后区域知识；只有可见位置更新或明确死亡才改变相应历史，避免把失踪解释成移动。 |
| 全队不可见 | 公共 `st.regions` 仍保留既有 last-seen 值，因为只在 `st.alive` 非空时赋值；这不是本次新增的“当前可见区域”保证。`summary()` 此时位置为 None，而 `_describe_force()` 使用“不再可见／最后看到”或 destroyed 分支，不把隐藏坐标显示成当前位置。 |

因此，“公共 regions 仅反映当前可见成员”必须保留 **有可见成员时** 这个限定，不能扩大到全不可见、全灭时也总为空。研究文档已经保留这一边界。

回合生命周期方面，`runner.run_episode()` 每局创建新的 ForceTracker，新的成员历史不会沿用上一局；裸 `PlanTracker.reset()` 仍不是 tracker 重建接口，这是既有合同，本次不将其误报为新增缺陷。

## 六、六项窄回归核对

`regions-tests/stdout.log` 保存：

- `6 passed in 0.68s`；
- `exit-code.txt` 为 0；
- `stderr.log` 为 0 字节；
- 没有 skip 记录。

新用例及五个相关既有消费者的源码断言如下：

| 用例 | 实际约束 |
|---|---|
| `test_observed_regions.py::test_partial_hidden_member_does_not_reenter_plan` | 隐藏及同位置重见无新事件；部分可见摘要为空区域；重见仍 seen/outcome 0；真实移出为 leave，再进入为 enter，并到 win/outcome 1。 |
| `test_play.py::test_tracker_matches_units_to_forces` | 实际匹配数量、校准结果和观察描述。 |
| `test_play.py::test_calibration_flags_a_flipped_frame` | 错误坐标框架触发实际校准警告。 |
| `test_play.py::test_orders_target_regions_structures_and_forces` | 区域、建筑、force 等目标转换成实际 order 的坐标、tag 和类型。 |
| `test_play.py::test_episode_loop_logs_and_scores` | 两回合真实 ToySim episode loop、结果、事件字段与日志输出。 |
| `test_llm_pysc2.py::test_tracker_follows_the_script_from_one_side` | 实际 PlanSim→PlanTracker 路径中，前两个已观察 transition 与脚本历史一致。 |

五个既有用例的明确清单位于 `results/stage5/observer/upstream-regressions/protocol.json`；其源码分别见 `test_play.py:47–67,80–93,119–141` 与 `test_llm_pysc2.py:134–147`。

证据精度需区分：F1 的研究记录说明本轮为“新增一项加上述五项”，六项日志确认总计通过，但 `regions-tests/` 自身未保存逐 node-id 输出及完整命令，不能仅凭六个点独立还原测试选择。这是存档粒度限制，不是生产修复失败，也没有据此要求重复运行。

## 七、原始错误记录保留情况

已确认现存记录没有把旧结论改写为成功：

- `research/stage5/review-observer-code.md` 仍保留 **overall_correctness：incorrect**、原 F1 与 F2 两个 P2。
- `regions-before/trace.json` 仍保留 loop 8 假 leave、loop 16 假 enter 和提前 outcome 1。
- before 协议仍记录修前源码哈希；内存还原结果与之匹配。
- before、after、clean 分目录保存，after/clean 没有覆盖 before 的错误轨迹。

本次读取的 before 轨迹 SHA 为  
`d30cbe85c7d2863d10a2f753d5d1ab692c2e977a4bb69ef94ad0c62558072306`。

这是对当前保留内容、协议和补丁关系的只读核对；没有独立历史冻结哈希可用于证明旧 review 文件从创建起绝无任何字节变化，因此不将其宣传为不可篡改审计。本审查自身没有执行任何写入。

## 八、剩余边界与合并建议

**F1 范围内没有剩余阻断。** 保留以下非阻断边界：

1. **仍是 force/region aggregate 事件，不是逐成员事件。** 历史并集中已有 zone 时，另一成员进入同一区域不保证新增 enter；不能把这项既有粒度差异误报成本补丁新 bug。
2. **隐藏期间没有移动真值。** 未观察到的离开再进入不能被还原；保留历史是在避免虚构事件，不是一般位置追踪正确性证明。
3. **本次五帧从可见性过滤后的 Frame 开始。** 没有重新启动 PySC2 adapter 或真实 SC2，不能称为新增真机验证。
4. **死亡及己方缺失清理已由源码核对，但不在这五帧中实际执行。** 不把六项窄回归扩大为所有生命周期组合覆盖。
5. **身份匹配、部分可见 count/count_in、optimistic guard 和一般时序同步未改变。** 本例的两次有效 enter 均有可见区内成员及存活己方支持，不需要靠 UNKNOWN 的乐观接受来解释成功。

**最终建议：接受 commit `c647cdb3cae3bef61cc0775eb828319f094d7ef6` 对初始 review F1 的闭合，保留原 incorrect review 和 before 反例，不重写历史。F2、R3 与 G5 总门禁继续由各自证据和独立审查决定。**
