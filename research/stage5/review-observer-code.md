> 独立审查作者ObserverCodeReview；Main原文代落盘。原incorrect判断及两个P2问题保留，不改写成已通过。后续修复/窄验证另行登记。

# G5 Observer 逻辑独立审查

## 结论

**overall_correctness：incorrect**  
**confidence：0.96**

明确死亡证据已经贯通主要 R2 真机消费者，闭合 roster 判零、敌军消失不冒充死亡、R2 reset 清证据等核心修改成立。但补丁还引入两个可由源码确定的集成问题：R1 过滤 Snapshot 后，部分可见 force 仍可能产生虚假的离区／重新入区事件；R2 移除敌军数量下降事件后，未迁移的 FakeSC2 provider 无法再驱动原有死亡事件分支。建议在合并前修复这两个 P2 问题；它们不否定既有三图六局的死亡终帧修复证据，也不代表三图已复现这些问题。

本次仅阅读补丁、源码和既有存档，没有运行 pytest、build、lint、formatter、SC2 或消费者重放，没有修改文件。下述预测行为均注明为静态路径推导，不冒充新增运行结果。

文中 R1 指 `work/repos/StratagemDSL-RL`，R2 指 `work/repos/StratagemDSL-MARL`。

## 一、需修复的问题

### F1 — 保留 R1 部分隐藏成员的区域知识，避免 Snapshot 过滤伪造重新入区

- **priority：2**
- **confidence：0.98**
- **file_path：** `/home/dyt/RL_hw/work/repos/StratagemDSL-RL/src/stratagemdsl/play/pysc2_backend.py`
- **line_start：92**
- **line_end：94**
- **是否阻断：** 建议合并前修复；属于新增错误观察知识。

[INFERENCE：静态路径推导] 当同一个非 `asset` force 已匹配两个成员，A 在区域内、B 在区域外，随后只有 A 变为 Snapshot、B 仍然可见时，新增过滤会从 Frame 删除 A；`observe.py:126–132` 仍根据当前可见成员整体重算 `st.regions`，因而生成 `leave` 并清除区域记录。A 在原位置重新可见时又会生成新的 `enter`，尽管没有任何移动证据。补丁前相同 Snapshot 输入仍保留 A 的位置，不会触发这一组新增事件。实际消费链是 `PySC2Backend._frame → ForceTracker.update → runner.run_episode` 的事件切片（`runner.py:46–47`）→ `LLMAgent._user_prompt`（`agents.py:199–204`），虚假离区／入区会作为观察事实进入提示；R1 `PlanTracker.update`（`plantracker.py:108–132`）也会直接分发这种事件，没有额外过滤。应让 R1 在部分隐藏时保留成员最后的区域知识，仅以可见位置更新或明确死亡清除它，而不能只在整个 force 不可见时保留 aggregate membership。

**覆盖缺口：** 当前同区重见测试走的是 R2 `PlanProgress._update` 的逐 tag `_inside` 路径，而且只使用一个成员；它没有覆盖上述 R1 双成员、部分 Snapshot 输入。修复不应撤销 Snapshot 过滤，而应补齐过滤后的区域证据契约。

### F2 — 为 FakeSC2 补传明确死亡事件，避免现有死亡分支失效

- **priority：2**
- **confidence：0.99**
- **file_path：** `/home/dyt/RL_hw/work/repos/StratagemDSL-MARL/sc2_tactics/stratagem/plan.py`
- **line_start：145**
- **line_end：147**
- **是否阻断：** 建议合并前修复；属于仓库已支持 provider 的行为回归，不是三图真机失败。

[INFERENCE：静态路径推导] `engine="fake"` 是 R2 的公开入口，但 `fake_sc2.py:219–257` 的 `FakeController.observe` 只导出存活单位，从未填充 `raw_data.event.dead_units`；底层 `PlanSim.advance` 在 `plansim.py:273–284` 已处理真实模拟死亡并移除单位。现在 `env.step → PlanProgress.update → ForceTracker.update` 收到的死亡列表恒为空，而补丁又把数量下降推导限制为己方，导致 fake 下所有敌方 `unit_died` occurrence 消失。一个具体消费者是 R1 `examples/learning/04_petri_sync_counter.strat:41–44` 的 `count_kill`：`kill_watch` 初始即有 token，原先守军从三个减少到两个会驱动该事件计数，修改后不会，进而影响 release 分支、phase one-hot 和阶段 bonus；依赖该分支的 plan termination 也无法按原路径到达。应由模拟器／fake provider 导出其已知的死亡 tag，并处理观察间隔和 reset 生命周期，继续通过同一个显式证据接口消费；不应恢复通用“敌军消失即死亡”的推导。

**覆盖缺口：** 19 项窄回归直接提供 protobuf 单位和死亡 tag，没有经过 FakeController；现有 `test_offline.py` 主要验证形状、回合结束类别与 reset，也不能证明死亡事件计数器正常。这里指出的是源码可确定的 provider 缺口，未运行 fake，也未声称出现新的真机故障。

## 二、核心合同核对

| 项目 | 审查结果 |
|---|---|
| **R2 同响应传递** | `env.py:559–563` 在 reset 后使用当前 `_obs` 的 units、loop、dead_units；`610–614` 在 step 中也使用同一次 observe 响应，没有为死亡证据额外 observe。 |
| **R1 PySC2 同响应传递** | `_frame` 从 `env._obs[0]` 提取死亡事件。已核对当前安装的 PySC2：`sc2_env.py:615–625` 将原始响应及其 `transform_obs` 结果成对保存，返回 timestep 使用对应 `_agent_obs`。在正常同步 reset/step 调用链中配对正确。 |
| **Frame 兼容性** | `dead_tags` 追加在 dataclass 末尾，默认空 tuple，旧的位置参数调用不变。它是可省略字段，不是“空值代表死亡”；未迁移 provider 不会得到新的死亡知识。 |
| **闭合 roster** | `ForceTracker` 直接复用 `capacities_for`，未另建一套静态分析。`confirmed_destroyed` 要求静态容量等于声明 count、count 正数、已知 tag 数恰好等于 count、所有已知 tag 都有死亡证据、当前无存活单位。 |
| **未见／不完整／overflow** | 未匹配死亡 tag 不建立 force 身份；partial、未知 count、overflow 均不能满足完整判据。overflow 使用 `known_tags`，不是只检查当前可见数量。 |
| **dynamic／spawn／adopt** | `capacities_for` 排除动态查询；扫描 phase 和 transition 的 spawn、regroup/ownership/build 类动作；排除 adopt，并处理 setup cargo 影响的 roster。没有以“三图静态”为由跳过通用约束。 |
| **count 与 count_in** | `_ObservedWorld.count` 和 `count_in` 共用 `confirmed_destroyed`。确认全灭后均能得到 0；未确认的空敌军仍返回 UNKNOWN。 |
| **敌军死亡事件** | 两个更新入口均已显式消费 `ForceTracker.events` 中的 `unit_died`，没有新增事件生产后被消费者静默丢弃的问题。仅敌军可见数下降不再生成死亡 occurrence。 |
| **己方损失去重** | R1/R2 均以 `max(0, before - n - explicit)` 避免同一更新中显式死亡与数量下降重复计数；显式证据另外按 tag 去重。不能据此宣称跨任意时序的推导／晚到证据完全去重。 |
| **reset** | R2 `PlanProgress.reset` 重建 ForceTracker 和 PlanTracker，并清空 `_inside`、`_timers`、历史游标及阶段记录，旧 tag 死亡知识不会跨回合沿用。R1 runner 每局新建 ForceTracker；裸 `PlanTracker.reset()` 仍只重置计划状态，这是既有语义，不应作为新增清证据接口宣传。 |
| **Snapshot／幻象** | R2 过滤 raw `display_type != Visible` 与 `is_hallucination`；R1 过滤 transformed `display_type` 与 `hallucination`。这些输入不会经这两个适配器建立可见 roster。区域事件方面仍有 F1。 |
| **R2 同区重见** | `_inside.copy()` 保留隐藏 tag 的最后 membership，可见位置更新、明确死亡删除；同区重见不重复 enter，实际离开后再进入可以重新触发。 |

### 实际 guard 与终态消费者

死亡知识并非只写入内部集合，已追到以下消费链：

1. `_ObservedWorld.count/count_in`
2. `worldguards._call` 的 `destroyed/defeated/alive/count/count_in/in_region`
3. `PlanTracker._oracle` / `_oracle_event`
4. `TokenGame.step → dispatch → fire`
5. `PlanProgress.outcome`
6. `StratagemTacticsEnv._outcome`，`env.py:674–677`
7. `Env.step` 的 terminated、battle_won 与终局奖励处理。

`first_wins` 下由 `TokenGame.fire` 锁存 outcome；不是“phase 名字碰巧叫 win”就让 `_outcome` 返回成功。

其他下游也已读取：

- `PlanProgress.one_hot()` 从实际 active phases 生成向量。
- `env.py:889、952` 将该向量接入 observation/state。
- `env.py:618–619` 消费 `plan_info["entered"]`，只对首次进入的非终态 phase 发 bonus。

这些接口接线正确，但本轮 19 项并未实际执行完整 observation/state 拼接或非零 phase bonus 的 Env.step 路径，不能把源码接线核对扩大为这些路径的运行验证。

## 三、19 项回归及 fixture 修正

### 断言是否碰到真实消费者

19 项可分解为：

- 完整目标死亡：1 项；
- fog、未见、partial、unknown、overflow、Snapshot：6 项；
- 敌军消失／明确死亡事件：1 项；
- 重复证据与 reset：1 项；
- R1 PlanTracker 死亡事件入口：1 项；
- PySC2 adapter：1 项；
- `destroyed && count_in == 0` 真实 guard：1 项；
- 动态成员动作：5 项；
- adopt：1 项；
- 隐藏后同区重见：1 项。

这些测试不是源码字符串断言，也没有把期望结果直接写进 plan state。`consumer()` 调用真实 `StratagemTacticsEnv._outcome`，提供空 `player_result`，并关闭与本测试无关的 army-loss fallback，使断言确实检查 plan outcome。正向用例额外检查终态 phase 和 one-hot；重复证据测试也检查事件数量。

需要区分：

- PySC2 adapter 用例使用构造的 timestep/环境对象，只证明取字段和过滤行为，不是真实 SC2Env 集成运行。
- 未直接覆盖：己方显式／推导损失混合去重、幻象输入、动态 query、cargo、全部 regroup 动作、区域／timer reset 后再消费、F1 的 R1 部分隐藏成员，以及 F2 的 fake provider。
- 缺少这些测试本身不逐项列作 bug；只有上面的确定性问题列为 finding。

### 前三次失败是否靠削弱断言解决

读取的失败日志支持交接说明：

1. **tests01：** DSL 在 `plan` 处解析失败，期望 `INTENT/INITIAL`，尚未到达死亡消费者。
2. **tests02：** transition 结束处缺少必需的 `priority`，同样是 fixture 构造失败。
3. **tests03：** 四条真实消费者 `assert consumer(plan) == 1` 失败，记录为 `4 failed, 7 passed`。当前测试仍保留这些成功断言，并未改为接受 `None`。

补上显式 `terminal_policy="first_wins"` 符合 `build_net` 与 `TokenGame.fire` 的实际合同，也与三张 telemetry spec 的配置一致。因此，这一修正不是用放宽终态断言掩盖错误。应保留限制：存档有日志与源码 hash，不是前三版测试及生产代码的完整逐版快照；能够确认可见失败断言仍在，不能仅凭最终通过日志证明每一行历史都完全未变。

### Main 后续加强 count fixture

已读取当前 `test_observed_death.py:47`：DSL binding count 现在随 `make_spec(count)` 同步变化。它修复了原 overflow 用例可能因 `_closed_rosters != ForceSpec.count` 提前返回、未真正约束 overflow 判据的测试质量问题，没有改生产判断或削弱断言。

证据版本应分开记录：

- `tests04`：旧测试版本，19 passed；存档测试 SHA 为 `7f2141ee6d78e14153d32f3d74e259ed6eb3247c55cbb60ed8672e5413b4070a`。
- `tests05`：加强 fixture 后的六参数检查，日志为 `6 passed, 13 deselected`，exit 0。
- 不应把 tests04 的旧 hash 改写成当前测试，也不能把 tests05 称为当前完整 19 项全部通过。本审查没有运行额外验证。

## 四、真实知识保证的前提与边界

### 可以成立的有限保证

在以下前提下，新的敌军零计数有明确证据基础：

- 声明 roster 为正数，且 `capacities_for` 给出相同的闭合上界；
- force 身份匹配有效，tag 在本回合内保持身份；
- 完整 roster 的成员都曾被适配器作为可见、非幻象单位交给 tracker；
- 每个已知成员都收到明确死亡事件；
- 当前没有未死亡的可见成员；
- 回合间按现有 reset 生命周期重建 tracker。

这保证的是**已匹配的声明 force roster 全灭**，不是敌方玩家的全部生产能力或地图上所有潜在单位均已消失。

### 不应扩大为的结论

- force 归属仍是 owner/type/位置的估计，不是 Galaxy 的权威成员表。
- 有敌军可见时，`count` 和 `count_in` 仍沿用既有可见集合计算；本补丁没有把所有部分观测都改为可靠区间。
- `optimistic_events=True` 仍接受 UNKNOWN event guard。因此不能宣称所有事件导致的终态均严格保守。
- 任意事件顺序、跨帧晚到证据、采样遗漏和 Galaxy poll 同步不在本次保证内。
- 22.4 loops 换算不是 `c_timeGame` 校准。
- R2 `termination="intent"`、`"army"` 和普通战斗奖励仍有独立 UnitTracker 路径；本次没有把这些路径全部改为新的明确死亡知识体系。

### Providers 的覆盖情况

| Provider | 当前情况 |
|---|---|
| R2 真实 RawController | 已迁移，同响应证据接入；六局既有真机归档覆盖此入口。 |
| R1 PySC2Backend | 已迁移；有构造输入 adapter 回归，读取安装版 PySC2 源码确认响应配对，但本次归档不等于真实启动过这一 adapter。 |
| R2 FakeController | 未生产 death tags；存在 F2 所述回归。 |
| R1 PlanSim Frame | `_frame` 仍使用默认空 death tags；不能宣称其观察器获得新判零保证。 |
| R1 ToySim | 默认空 death tags；本身没有战斗，属于无死亡证据 provider。 |
| LLM-PySC2 `StratagemRuntime.frame_of` | 仍使用旧 Frame 构造方式，没有迁移 death tags，也没有本补丁这两个适配器的 Snapshot／幻象过滤。它不是本次已验证的死亡证据入口，不能将 R1 PySC2Backend 的结果外推给它。 |

## 五、与既有真机存档的关系

读取的 comparison summary 与交接摘要一致：

| 图 | 新采样帧 | 目标终帧的原／新版 consumer | 内部／估计完整状态不等帧数 |
|---|---:|---|---:|
| M01 | 219 | 两局均为 None → 1 | 2 |
| M03 | 153 | 两局均为 None → 1 | 4 |
| M04 | 131 | 两局均为 None → 1 | 5 |

这是修改版策略控制下、原版与修改版独立进程消费相同归档输入的比较，不是原策略独立控制的反事实对局。仍有 **11 帧**完整状态不等，其中四个终帧 observer 已确认死亡、内部采样尚未写入 win；不能写成“全同步”。历史 G4 记录没有因此被补齐死亡字段或获得重新解释。

上述数字引用已读取的既有归档；本审查没有重新执行消费者或独立复算全部 protobuf。

## 最终合并建议

保留现有明确死亡／闭合 roster 实现和已经加强的 fixture。修复 **F1 的 R1 部分隐藏区域知识**与 **F2 的 fake provider 死亡证据生产**，分别补到真实消费入口的窄回归；不需要借此重写身份估计、optimistic guard 或通用时序模型。

当前结论为：**三图目标死亡修复证据有效，但补丁尚不宜无条件合并。**
