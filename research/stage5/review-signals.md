> 记录归属：以下独立审查由SignalReview完成；其工具无write/edit，Main按最终输出原文代落盘，不改审查结论。

# G5 稳定切片独立审查：度量与信息审计

## 结论

- **findings：无符合“本补丁引入、影响可证明”的阻断缺陷。**
- **overall_correctness：correct**
- **confidence：0.95**
- **explanation：**提交 `9caf2a0fc9fc6659c70e83935803e6b757cd3177` 中的 CLI 复用、新度量及信息审计与冻结记录、实际生产者和消费者一致。结论仅覆盖本次稳定切片，不代表整个 G5 通过，更不代表已经完成强化学习、消融或因果必要性验证。

## 1. 审查范围与方法

审查了：

- `tools/analyze_scene.py`
- `research/stage5/signal-audit.md`
- `results/stage5/metrics/` 的十份输出、stdout/stderr、汇总与协议
- `results/stage5/protocol.json`
- manifest 指向的原 G3 plan/direct 运行记录及五份旧 plan 证据
- 固定 R2 `8a9801f8` 的 `env.py`、`plan.py`、`tracker.py`
- 固定 R1 `a52a4fe7` 的 `play/plantracker.py`
- PyMARL2 工作版本所用配置、环境注册、并行 runner、controller、actor、mixer、learner、动作选择与 TD-lambda 消费路径

先读取提交差异，再检查实现及下游接收路径。仅执行一次标准库只读存档对账；未导入或重新执行 `analyze_scene.py`，未运行 build、lint、tests、formatter、SC2 或训练。

## 2. 原 CLI 与旧度量保持

`analyze_scene.py:103–113` 保留原位置参数、`--output`、输出文件写入及 stdout 中的旧字段；`main()` 直接调用 `analyze_run()`，没有两套分叉的度量逻辑。

五份旧 plan 证据中，每图三个 episode 的 **36 个旧字段全部保留且相等，共 180 个字段值**。守军完整性判断从写死六名改为读取 spec；本批五图的初始守军均为六名，因此未改变其旧指标值。

需保持两个字段的区别：

- `hit_after_intact_clearance`：兼容旧语义，仅比较历史首次完整离区与首次受伤的先后。
- `sampled_feint_chain_success`：新增严格条件，还检查首个受伤采样帧的守军数量、区内数量和主力存活，以及诱敌入区顺序和回合成功。

旧 CLI stdout 仍展示前者。后续报告严格链成功率时，应读取输出 JSON 的后者，不能把旧 stdout 字段改称“首击当时完整守军离区”。

## 3. 冻结存档独立对账

读取 manifest 指定的十条旧运行，共 **30 回合、1751 帧**，其中包括 30 个 step 0；有效环境转移为 **1721 步**，相邻采样均相隔 8 game loops。

| 地图 | plan 非零奖励步/总步 | direct 非零奖励步/总步 | plan/direct 链成功 |
|---|---:|---:|---:|
| M01 | 100/326 | 33/108 | 3/3；0/3 |
| M02 | 100/298 | 29/115 | 3/3；0/3 |
| M03 | 100/226 | 38/79 | 3/3；0/3 |
| M04 | 98/193 | 30/73 | 3/3；0/3 |
| M05 | 97/227 | 28/76 | 3/3；0/3 |

独立核对结果：

- episode 编号与 step 序列完整；step 0 不进入奖励频率分母。
- 新事件计数与逐帧事件累加、原 summary 的 `event_counts` 一致。
- 首次入区、完整守军离区、目标首次受伤及消失、首击状态、损失数、估计 marking 范围和转移序列与输出一致。
- 五图 plan 首击采样帧均为：六个初始守军 tag 仍存活、coverage 内零名、四名 main 存活。
- M03 direct 三局也发生目标首伤，但首伤采样帧六名守军全部仍在 coverage 内；这些回合没有被错误记成链成功。
- M04 plan 共九次 `enter:decoy:feint_zone`，其余每图 plan 各三次。
- 十份输出的分析器 hash、summary/steps 输入 hash 均匹配；spec 文件也匹配原 summary 和 manifest 的指纹。
- 十份 stdout 与对应输出中的旧字段一致，stderr 均为空。
- 最小非零奖励绝对值约为 `0.02747252747`，没有落在 `1e-12` 阈值内的微小非零值。

**对账过程中的差异说明：**一次性对账使用 `sum(rewards)`，其结果与历史逐次 `+=` 的保存结果在部分回合出现末位浮点差异，例如 `3.3516483516483517` 与 `3.3516483516483513`。随后只读查看全部 30 对存档字段，确认新 `observed_return` 与旧 summary 的 `reward` 字面值逐局完全相同；没有重跑分析器。另一个过强比较是要求 M01/M05 整个 phase 对象列表相等；实际不同的是场景专属 `purpose`，有序 phase IDs 相同，完整存档 `env_info` 也相同。这两项不是补丁缺陷，不能将该对账输出不加解释地称为 `errors=[]`。

## 4. 物理链生产者→消费者

证据链为：

`R2 raw_units / UnitTracker`
→ `run_scene.snapshot()` 保存 raw 坐标、HP/shield、slot tag、alive 与 force 摘要  
→ `analyze_run()` 逐帧定位 real 和初始守军  
→ 首次 HP+shield 降低时保存 `first_damage_guard_state`  
→ `analyze_scene.py:87–90` 检查首击帧条件  
→ `main()` 完整序列化返回字典。

新链指标没有仅依赖 `clear <= hit`：它明确要求首伤采样帧仍有完整守军、coverage 内为零且 main 存活；没有发现新字段在输出边界被遗漏。

但它证明的是**首次观测到伤害的采样帧状态**，不是攻击命中瞬间的连续时间状态。8 loops 内的事件先后无法从这些帧恢复；不得去掉指标名和协议中的 sampled 限定。

## 5. 信息、奖励与学习消费路径

### 动作与观测

- `env.py:342–373,407–414`：region 宏动作直接定位命名区域；force 宏动作按共享 tracker 的目标成员和攻击能力开放，并转为当前质心目标点。基础接口已经包含语义动作及非局部定位帮助。
- `env.py:819–877`：普通敌友特征按个体 sight 距离过滤，但同时提供命名 region 相对位置和自身绝对位置。
- `plan.py:77–99` → `env.py:886–887`：共享玩家 raw 观测进入一个 PlanProgress，再将同一 phase 向量拼给各 agent；它不是每个 agent 的局部观察器，也不是 Galaxy 内部 token。
- 死亡 agent 仍可能收到 phase 向量，但其 mask 只有 noop，审计对此的限定正确。

PyMARL2 的实际消费不是只看配置：

`parallel_runner.env_worker`
→ 返回 `obs/state/avail_actions/reward`
→ runner 写入 EpisodeBatch  
→ `NMAC`/`BasicMAC._build_inputs()` 消费 obs，并按配置追加自身上一动作和 agent ID  
→ `NRNNAgent.fc1` 接受完整输入。

因此 phase 拼接确实会改变 actor 输入维度及参数量。另一方面，`NQLearner` 将 state 交给 QMIX mixer；actor 输入路径没有直接拼入全局 state。固定 `state_plan_phase=False`、动作布局和其余条件的要求合理。

### 奖励

`env.py:706–740` 的 battle 项  
→ `plan.update()` 返回 `entered`  
→ `env.py:615–617` 加非终态 phase bonus  
→ `628–640` 加终局奖励  
→ `653–654` 缩放  
→ 标量 reward 经 runner 进入 `NQLearner` 的 TD-lambda 目标及优化路径。

审计对稠密伤害、死亡奖励、默认不扣己方伤亡、胜利奖励、一次性 bonus、缩放和 sparse 边界的说明与源码一致。

存档中的原运行明确使用 `reward_phase=0`。依初始 raw HP/shield 和固定默认参数，五图的 `max_reward` 均为 3640，缩放除数为 182；逐步默认奖励重建在 `1e-12` 容差内与记录一致。

补充语义限定：`PlanProgress.entered` 是更新结束时 active phases 相对 `ever_entered` 的新增集合，并非完整内部转移历史中所有瞬时进入阶段。后续 bonus 记录应保存实际返回的 `entered`，不能用 `plan_fired` 条数替代。

PyMARL2 关于真正优化路径、整回合预算超出、非精确末端 checkpoint 和不完整训练恢复的审计也有对应源码支持。评测还应明确 `test_noise=0`；该 epsilon-greedy 实现的测试探索率来自 `test_noise`，不能仅依赖 `test_greedy` 的名称。

## 6. 已知记录边界及⑥复用要求

以下属于记录边界或后续接入条件，不是本补丁引入的缺陷：

1. **当前奖励频率是最终标量 reward 的频率。**  
   对现有 `reward_phase=0` 数据可用于基础环境信号分析；加入 phase bonus 后，它不再单独表示基础奖励稀疏性。应分存 battle、phase、terminal、缩放因子及最终 reward。

2. **事件不是统一粒度的原生事件流。**  
   `UnitTracker._region_events()` 按 force 是否有任一成员在区内产生 enter/leave，而 `PlanProgress._update()` 按单位 crossing 分派事件。snapshot 还主动省略 step 0 初始化事件。故这些计数不能当成每个单位的完整 crossing 次数，更不能当作 Galaxy trigger 次数。

3. **原日志没有策略实际输入张量及完整训练证据。**  
   存有 actions、raw 摘录、估计 marking/phases/fired 等；没有逐步 actor obs、state、avail-action mask、实际 `entered`、奖励分项、内部 token、优化次数、loss、参数变化或 RNG/checkpoint 状态。源码证明接口如何构造，不等于历史运行已保存这些值。

4. **现有 PyMARL2 worker 不转发原始诊断轨迹。**  
   它明确转发训练所需字段，但没有 raw_units、slots、force 摘要及这些分析器需要的估计字段。因此 `analyze_run()` 是可复用实现，不意味着当前默认训练日志已能直接喂给它；⑥记录器需保存兼容输入，同时禁止将诊断遥测并入策略、state 或 reward。

5. **保持 fully observed、完整逐步记录的适用范围。**  
   当前实现没有把缺失目标、迷雾消失和损坏/缺帧日志统一建模为 unknown；不能原样扩大到 fog 实验后继续解释为物理死亡。首击也仅为采样 HP+shield 变化证据。

6. **部分执行声明只能作为作者既有记录引用。**  
   `m01_cli_import_equal=true` 和 `wall_seconds=0.2752312757074833` 保存在汇总中，但未见单独的 import 结果、对应比较命令及逐命令退出码档案。本审查确认了共享源码路径和现存输出内容，没有重新计时或重新执行 CLI/import 比较。

7. **没有学习效果或必要性证据。**  
   原 30 局是 seed11 的脚本工程记录，不能作为独立训练种子重复；15 个计划胜局和15个直攻败局不证明所有策略必须用计。当前没有随机策略、RL 或阶段信息消融结果。

## 7. M05 与阶段门禁

本批 M05 输出来自 manifest 指向的旧 `plan_v02`/`direct_v02` 记录，输入指纹匹配；没有新增实验、checkpoint 或超参数选择路径。可确认本切片只重读冻结工程数据，不能把这扩展成对所有未来操作“绝未看测试集”的保证。

M01/M05 的有序 phase IDs 为 `feint, observe, strike, win, fail_watch, loss`，存档接口匹配；场景目的文字不同不影响该接口结论。⑥仍须在新 M05 评测前冻结配置和 checkpoint，不能依据留出结果修改它们。

**本切片可接受；整个 G5 的修复、独立重建和门禁不在本结论内。**
