> 独立审查作者SimulatorReview；Main按最终输出原文代为落盘。该correct仅限F2及PlanSim/R2 fake提供者，不是G5总验收。

# F2 与 PlanSim provider 迁移跟进审查

建议保存位置：`research/stage5/review-simulator-followup.md`。本报告由独立 reviewer 完成，供 Main 原文代存；本次未写入或修改文件。

## 一、审查结论

- **findings：无新增、符合报告标准的缺陷。**
- **overall_correctness：correct，仅针对本次 R1 PlanSim／R2 FakeController 跟进切片。**
- **confidence：0.97。**
- **explanation：** 初始 F2 所指出的“模拟器已处理死亡，但 fake provider 未向计划消费者传递明确死亡证据”已闭合。死亡证据不仅出现在字段中，还通过实际 `ForceTracker`、`PlanTracker`／`PlanProgress` 派发进入原 lesson 的 `count_kill`，已有记录确认隔离旧 transport 时计数为 0、修复后为 2；未发现本补丁新增的静默丢弃分支。

**可关闭本切片的 F2 及直接 PlanSim Frame provider 缺口，但不得据此验收整个 G5。** 原 `review-observer-code.md` 的 incorrect 判断和两个 P2 历史记录应保持原样；F1 的独立复核、R3 当前迁移及其验收不属于本报告结论。

## 二、范围与审查方法

审阅对象：

- R1：`d57e06a38d1bf96d8053f056f4b5653501d9e07c`，根补丁 `0004-simulated-death-evidence.patch`。
- R2：`13fe6400b6648f27679065869abe38d79ddbe201`，根补丁 `0002-simulated-death-transport.patch`。
- 新增两份死亡证据测试、R2 README、`tools/research_simulator_evidence.py`、`research/stage5/simulator/summary.json`。
- `results/stage5/simulator/` 中的协议、baseline01、regression01，以及 Main 提供的 reconstruction 记录。

本次进行了源码与消费者路由阅读，以及**一次只读、仅使用 Python 标准库的归档解析**。没有运行 build、pytest、lint、formatter、SC2、训练、模型调用，没有执行 git re-audit，也没有重复 Main 已成功的验证。

下文区分：

- **SRC**：本次源码审阅所得。
- **既有 RUN-OFFLINE**：读取已保存的执行输出，不表示 reviewer 重新执行。
- **OBS**：本次只读归档解析所得。

## 三、死亡证据到实际消费者的链路

### 1. actual death → observed_deaths：成立

**源码证据：** R1 `src/stratagemdsl/play/plansim.py` 的 `advance()`，尤其第 276、285–289 行。

- `observed_deaths` 只在已有实际死亡处理条件 `u.alive and u.hp <= 0` 内追加 tag；随后执行原有 `alive=False`、单位移除与内部死亡事件处理。
- `_fire()` 实际扣减目标护盾和 HP；新增战斗测试通过这一真实模拟战斗路径触发死亡，而不是直接给消费者伪造死亡列表。
- 没有新增“单位消失”“离开视野”或“owner 变化即死亡”的推导。
- 每次 `advance()` 开始记录账本区间起点，账本本身在同回合内持续保留。

**fog 与同时死亡观察者：** 可见性在移动／战斗之后、移除任何濒死单位之前统一取样。`visible_tags()` 按 `alive` 判断观察者，此时本 tick 死亡但尚未移除的己方单位仍能贡献视野；因此不会因死亡循环顺序而漏掉它同时观察到的敌方死亡。隐藏敌人的死亡不会进入可观察账本。

这符合补丁声明的模拟合同，不构成对真实 SC2 死亡可见性规则的等价证明。

### 2. observed_deaths → Frame → PlanTracker：成立

**生产端：** `plansim.py:685` 将本次 advance 的账本切片复制成 `Frame.dead_tags` 元组。`reset()` 原地清空账本并重置区间起点；已有 Frame 的元组不随随后账本变化而改变。

**消费端不是无操作分支：**

1. `play/observe.py:99–107` 的 `ForceTracker.update()` 查找 tag 的已知 force 归属，按 tag 去重，并追加 `unit_died` occurrence。
2. `play/plantracker.py` 的 `PlanTracker.update()` 显式接收该 occurrence，按事件名称及参数匹配计划网事件键，调用 `TokenGame.step()` 更新自身状态。
3. 对己方数量下降的原有推导减去本次显式死亡数，避免同一损失同时经显式与数量路径重复派发。

**直接 Frame 路由也已检查：**

- `cli.py:181–185` 将 PlanSim 作为公开 dry-run Backend。
- `play/runner.py:37–39,63–65` 在 reset 后建立新的 `ForceTracker`，并在每次 `backend.step()` 后更新它，包括终帧。
- 直接 `PlanTracker` 消费路径在新增测试中采用 `update(frame, update_tracker=True)`；既有 `test_tracker_follows_the_script_from_one_side` 也采用同样方式。

因此，所检查的直接 Backend 路径不会只在较慢的 agent 决策周期读取最后一个 Frame，从而遗漏中间死亡。**Frame 的合同是“最近一次 advance”，不是任意多次 advance 的累计响应；需要跨 advance 聚合的协议 adapter 必须使用账本游标。**

### 3. observed_deaths → R2 protobuf → PlanProgress：成立

**源码证据：** R2 `sc2_tactics/stratagem/fake_sc2.py:252–255`。

- `observe()` 读取自身 `_death_cursor` 之后的全部账本项，而不是只取最后一帧。
- 每个内部 tag 通过现有 `_ext()` 转为 `serial * TAG_STRIDE + sim_tag`，与同一响应中单位的 tag 命名空间一致。
- 输出到真实 `s2clientprotocol` 的 `raw_data.event.dead_units` 后推进游标。
- 因而多个 `step()`／debug kill 后再 observe 不丢事件；无新死亡的重复 observe 不重复发送。

**生产消费者入口：**

- `env.py:613–614` 把同一响应中的单位、game loop 和 `dead_units` 一起传给 `PlanProgress.update()`。
- `plan.py:77–105` 将死亡 tag 转入 Frame。
- `PlanProgress._update()` 在第 118 行之后显式提取 `ForceTracker` 的新 `unit_died` occurrence，并在事件匹配循环中调用 `pt.game.step()`。
- 此路由没有过滤掉新死亡类型或落入无操作分支。`env.step()` 随后消费实际 `plan_info` 和 `plan.outcome`；不过此次新增测试没有执行完整环境奖励、终止与观测拼接流程。

### 4. debug、serial、restart／respawn：成立

**源码证据：** `fake_sc2.py` 的 `_new_round()`、`_ext()`、`_sim_unit()`、`debug()`。

- debug kill 设置模拟单位 HP，再调用 `advance(0)`，复用实际死亡处理，而非另造一套事件推导。
- `_new_round()` 增加 serial，调用 `sim.reset()`，并清零 `_death_cursor`。
- `_sim_unit()` 拒绝 serial 不符的旧外部 tag。
- debug 杀光双方后的自动 respawn 也走 `_new_round()`，因此待发送旧死亡不会附着到新回合单位上。

消费者生命周期同样有对应入口：`PlanProgress.reset()` 重建 `ForceTracker` 和 `PlanTracker`；`env.py:561–563` 在初始化新回合时调用它。新测试分别确认旧 tag 无效、新 tag 不同，以及新回合的死亡仍能驱动计数。

## 四、计数断言与前后对照的可信度

### 1. 不是 echo，也不只是字段测试

R2 新测试的 `deliver()` 实际执行：

`FakeController.observe → response.observation.raw_data → PlanProgress.update`

`count(plan)` 读取的是 **`plan.pt.game.marking_dict(plan.pt.state)["kills"]`**，不是：

- `dead_units` 的长度；
- 测试输入中的预期数字；
- `ctrl.sim` 内部脚本的计数；
- mock 或预填状态。

R1 测试同样读取独立 `PlanTracker` 的真实 marking。战斗测试还检查目标已从 `sim.by_tag` 移除，并验证重复消费同一 Frame 不增加第二次计数。

原消费者是上游 `examples/learning/04_petri_sync_counter.strat:41–44` 的 `count_kill`：初始激活的 repeatable `kill_watch` 收到 `unit_died(guards)` 后，从 `kill_slots` 向 `kills` 转移 token。该消费者明确存在，不是为修复临时替换的无条件计数器。

### 2. baseline01 的比较口径准确

已有记录表明：

| 记录 | 实际输出 | 状态 |
|---|---|---|
| baseline01 | `delivered_deaths=[]`，`kill_counter=0`，预期 2 | 1 failed、4 deselected、100 warnings，0.27 秒；exit 1 |
| regression01 | 两个外部死亡 tag，`kill_counter=2` | 10 passed、100 warnings，0.50 秒；exit 0 |
| reconstruction | 相同两个外部死亡 tag，`kill_counter=2` | 10 passed、100 warnings，0.57 秒；exit 0 |

baseline01 保存了取得 `19c48063fc735824d7021e95a8c2cad94ed02098:sc2_tactics/stratagem/fake_sc2.py` 的命令、成功退出码和原文件。测试通过 `F2_BASELINE_PROVIDER` 加载这份旧 transport，继续使用相同当前 producer、consumer 和输入。

因此它证明的是：**在同一当前生产／消费链下，缺少 transport 时原计数消费者确实停在 0，补传后达到 2。** 它不是完整旧 checkout 对照，更不是两个真实 SC2 系统的对局比较。`summary.json` 对此限定正确。

### 3. 归档与来源核对

本次标准库解析确认：

- baseline01 清单列出的 **25 项**、regression01 的 **24 项**归档均存在，SHA-256 全部匹配。
- 两批 **24 个共享输入的清单哈希完全一致**；baseline 唯一额外项为保存的旧 `baseline_fake_sc2.py`。
- 两批 lesson04 快照均与原始 R1 检出的文件逐字节一致，SHA-256 为  
  `f5b94d070cbe60368d7d5a9d8cd961ee9d99b662271670c4a7ced0c1b1effea6`。
- 两批 stderr、baseline 的源码提取 stderr，以及 reconstruction stderr 均为空。
- 测试源码确有 R1 五项、R2 五项对应案例；日志中的计数是断言前读取的实际消费者结果。

归属因此明确：**lesson04 是未改动的上游教学输入，不是本项目原创地图或原创计划网。** 本切片贡献在于 provider 修复、消费者回归及证据组织。

## 五、Main clean 重建记录

已读取 `results/stage5/simulator/reconstruction/` 的协议、stdout、stderr 和 exit-code，并结合 Main 提供的补丁应用记录：

- clean R1／R2 已分别应用本次 `0004`／`0002`。
- 已保存输出为 **10 passed、100 warnings、0.57 秒**，exit 0。
- 实际 `count_kill` 输出仍为 2。
- 完整 warning 内容是旧 `s2clientprotocol` 生成代码直接构造 descriptor 引起的弃用警告，不是失败或 skip。

本 reviewer **没有重新 apply、运行测试或重新认证导入环境**；这里接受的是 Main 已完成并保存的重建执行记录。该结果也不等于重装并验证了全部运行环境。

## 六、可接受限界与未作出的结论

1. **`event_in(gate)` 的精确空间语义仍未证明。**  
   `play/worldguards.py` 对未实现调用返回 UNKNOWN；`PlanTracker._oracle_event()` 的既有默认策略接受“非 False”的事件守卫。故 lesson04 测试证明死亡 occurrence 能驱动原计数消费者，不能证明每个被计数的死亡都发生在 gate 内，也不能证明模拟器内部网与观察器状态完全相等。这不是本补丁新增缺陷。

2. **明确死亡 tag 不自动提供未知单位的 force 身份。**  
   `ForceTracker.update()` 只为已有归属的 tag 派发 force 死亡事件。测试先建立身份观察；未观察完整 roster 时，不据此承诺全灭知识。这符合现有保守合同。

3. **reset 必须配合消费者生命周期。**  
   R1 裸 `PlanTracker.reset()` 本身不会重建外部 `ForceTracker`；直接 runner 会新建 tracker，R2 `PlanProgress.reset()` 也会重建。新增直接测试在模拟器 reset 后建立新 consumer，未声称复用任意旧 tracker 都安全。

4. **本次是离线 provider／consumer 验证。**  
   R2 fake 仍为 `fog=False`；fog 与同时死亡观察者覆盖来自底层 PlanSim 的 Frame 测试。近似战斗、寻路、视野、原有全局时钟问题不在本次修复范围，不能升级为真实 API 验收。

5. **未验收完整 Env.step、奖励／state／终态 bonus，也未验收当前 R3 迁移。**  
   前者仅完成必要的源码路由检查，后者由其 owner 独立完成。两者都不能因本报告而被标记为已通过。

**最终判断：本切片 F2 修复可接受；直接 PlanSim Frame 与 R2 protobuf 到实际计划网死亡消费者的迁移已闭合。维持 G5 尚未总验收、不启动⑥的门禁。**
