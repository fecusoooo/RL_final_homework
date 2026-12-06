# 阶段奖励、阶段观测与后续学习接口审计

证据等级：§1–6为**SRC**，§7为对冻结RUN-SC2记录的实际再分析。读取固定R2 `8a9801f815eda776becd7192e3d1b2bd44073684`的`sc2_tactics/stratagem/{env,plan}.py`及既有PyMARL2工作版本`5bbdc24e110349309b2d29fe6568f887604f8309`。这是G5研究契约，不是已经运行RL或完成消融；S5死亡证据修复不会被假定改变这些奖励/观测定义，修改后仍需接口证明。

## 1. 基础信息并非纯局部微操

- env.py:819–859对每个agent的普通敌/友特征按`unit_sight_range`距离过滤；没有在局部视距内的单位行保持0。
- :861–866仍给出所有命名region相对坐标与是否在区内，:875–877提供归一化自身绝对位置。这是所有比较组共同拥有的先验地图语义，不只提供给phase组。
- :342–373的region宏动作对移动单位开放；force宏动作按全队tracker的目标成员/武器类型判可用，而不是按本agent局部视距。:407–414实际把region中心或目标force当前质心变成raw目标点。故基线已经有语义宏动作和非局部目标定位帮助，不能宣传为无先验的原始SMAC动作。
- :908–964的全局state含双方单位HP/位置/类型及默认last_action，供QMIX中央mixer训练；去中心化执行仍用agent obs。对照不改变这个state定义。

## 2. Phase观测的真正来源与泄漏边界

`plan_tracking=on`使一个共享PlanProgress读取玩家raw单位观测（plan.py:77–99），再在自己的TokenGame上重建事件和轮询。它不是读Galaxy内部token，也不是每个agent各自拥有一个只看局部视距的观察器。

`obs_plan_phase=True`在每个agent obs末尾拼接同一个`plan.one_hot()`（env.py:886–887）；`state_plan_phase`是另一个独立开关（949–950）。即使地图fog=false，普通obs仍局部按距离过滤，而phase可间接泄露其他单位已完成远处信号、守军已经撤离等信息。死亡agent的普通字段大多为0，但phase拼接在存活条件块之外，同样可能得到共享向量；其action mask只有noop，不能据此宣称多了可执行动作。

**后续2×2约束**：只切`obs_plan_phase × reward_phase`，固定`state_plan_phase=False`、`plan_tracking=on`、同一动作布局/termination/fog/seed/预算。phase组同时改变输入维度/参数量及信息集合，必须报告，不能把所有差异归因更好的信用分配或算法创新。内部遥测minerals/vespene严禁进入policy/state/reward。

M01与M05原始phase IDs和输入接口已在G3核对匹配；M03/M04 phase数不同，不能直接拿M01 phase网络跨图执行后假称无需表示适配。训练/逐图比较用各图独立模型；M05留出迁移只用接口兼容的M01模型，配置与checkpoint在看M05前冻结。

## 3. 奖励不是只在胜利时非零

env.py:706–740默认稠密battle项：每个敌单位正HP+shield减少计入damage，消失再计剩余HP与`reward_death_value`；默认`reward_only_positive=True`不扣己方伤亡。胜利另加`reward_win`，失败默认额外0（628–640）。因此正回报不等于成功：打假目标或守军也可能拿reward，不必完成real目标。

在默认positive-only、dense、无单位补充的本任务设置，可将该实现写成：

`reward = (positive_enemy_damage + enemy_death_bonus + lambda * newly_entered_nonterminal_phases + terminal_bonus) / (max_reward / reward_scale_rate)`。

其中max_reward在首次初始化用真实敌军HP_max+shield_max加敌人数×death_value及win_reward计算（564–567），后续respawn不重算；不是训练后归一化或按最佳run调尺度。若切`reward_sparse=True`，battle项归零、phase项根本不加，胜负奖励直接取±1；所以稀疏开关不能与phase奖励2×2悄悄同时切换。

`reward_phase=lambda`在step的plan.update后加，乘本次`entered`里非terminal数量（615–617）。PlanProgress用`ever_entered`去重（plan.py:56–66,93–99）：同一phase本回合只奖励一次，M04 repeatable佯攻并非每一圈都给奖励；reset前已有或初始update已经进入的phase不会在首step重复获奖。terminal phase不奖，不能靠这一开关补上主目标终局奖励。

本项目若采用该已有一次性bonus，只称**阶段奖励消融**。它不是`gamma*Phi(s')-Phi(s)`，不具备在此未经证明的策略不变性。不会为了看到提升再事后改变lambda；数值与训练预算在G6真实smoke后、正式比较前预登记。

## 4. 稀疏性与探索指标必须来自运行

“dense实现”与“探索期间几乎无非零学习信号”可同时成立。后续逐run保留：总steps、非零基础reward步比例、phase首次进入数/bonus、首个关键入区率、双信号完成率、M04信号次数/资源耗尽率、守军完整离区率、real首击/毁灭率和时间。计划类计数标estimated；物理首击/守军位置取raw字段，不把estimated phase直接当事实。

成功的计策执行还需检查首击**当时**守军六名存活且coverage内为0、主力存活，而不是只看历史某次曾清空后`clear_step<=hit_step`。也要保留直接突破/消灭守军等其他赢法和无有效事件的失败，不能把成功率强行改成“理解计策率”。

随机策略将在每一步、每个agent的合法动作集合中均匀采样，若采用其他持续宏动作随机协议须另列；不允许在随机策略中偷看计划。脚本PlanFollower为有计划知识的参考，干预只说明该策略类，不证明所有策略必须用计。

## 5. 真实训练器接入的已读合同与风险

PyMARL2 `config/algs/qmix.yaml`与`vdn.yaml`均使用`n_mac/n_rnn/NQLearner`、Adam、lr0.001、TD-lambda0.6，主要区别是QMIX与VDN mixer；不是原始论文算法配置的逐参数复现。其上游8环境/5000缓存/128 batch/10M步默认值不是本机已获许可的预算，G6必须显式覆盖为受控pilot再据吞吐冻结。

实际学习路径：`NQLearner.train`计算masked Double-Q目标、TD-lambda、loss.backward、grad clip、optimiser.step（54–139）。只看到print_config或产生rollout不足以证明训练，必须保存参数变化/优化次数与真实loss、checkpoint。

现有`run/run.py`在完整episode后递增t_env、可能超出名义t_max；定期保存不保证精确末端checkpoint。`NQLearner.save_models`仅存actor/mixer/optimizer；load_models明确未保存完整target状态，不能宣称原接口可以逐位恢复训练。后续复现工具应使用真实框架组件并补完整实验元数据/RNG/必要状态，或明确只支持独立评测而不声称精确续训。

独立评测必须关闭epsilon探索和optimizer更新，模型eval模式，并用独立SC2 seed及进程/环境；不能让主训练夹带的同seed测试充当独立评测。固定末端checkpoint规则优于事后选峰值。若在训练预算边界截断episode，必须单列budget truncation与环境600-step超时，明确bootstrap掩码；不得把它们和败局混为一个0/1字段。

## 6. 本阶段边界

上述均为源码审计与后续协议约束，不是实际训练吞吐、学习曲线、信息收益或消融结果。S5已选修复限于明确的交换身份和死亡证据消费者；其他语法/H01/H02问题保留在未决清单，不因为采用原功能开关就宣称它们已解决。

## 7. 五图冻结30局的实际指标重建

预登记及输出：`results/stage5/metrics/{protocol,summary}.json`。`tools/analyze_scene.py`仍保留原CLI，新增可导入`analyze_run`，后续脚本/学习结果共用同一度量实现。运行方式为`.conda/sc2/bin/python tools/analyze_scene.py <manifest对应plan/direct的run目录> --output <新文件>`；本次10个输出命名为`results/stage5/metrics/Mxx-plan.json`与`Mxx-direct.json`，每次stdout/stderr另存。

所有30回合的记录步数/回报与原summary相等；每图plan旧证据36个共有episode字段不变；M01的CLI/import结果相等。此为实际0.275秒的分析验证，不是新SC2运行。M05仅重读既有工程证据，不根据它选择超参数或checkpoint。

| 地图 | 计划脚本非零奖励步/全部步 | 直攻非零奖励步/全部步 | 计划/直攻采样链成功局 |
|---|---:|---:|---|
| M01 | 100/326 | 33/108 | 3/3；0/3 |
| M02 | 100/298 | 29/115 | 3/3；0/3 |
| M03 | 100/226 | 38/79 | 3/3；0/3 |
| M04 | 98/193 | 30/73 | 3/3；0/3 |
| M05 | 97/227 | 28/76 | 3/3；0/3 |

`sampled_feint_chain_success`要求：该回合success；采样的decoy入feint区≤六名完整守军清空coverage≤real首次受伤；首击当时全部初始守军仍活且coverage内为0、至少一名main活。主力损失另报，不把“四名主力无损”强加为计策理解定义。M04三个旧计划回合共记录9次feint入区，其他图各3；这些是tracker推导事件，非Galaxy原生事件计数。

所有直攻都失败却都有非零奖励，因此后续必须同时报告成功/链条/目标伤害与reward，不能只看曲线回报。这里没有随机策略或RL数据，不据脚本信号频率推断学习一定容易或难。

## 8. 独立审查补充的⑥接入条件

SignalReview已完成源码和存档独立复核，判本切片correct/no blockers；原文由Main代落盘research/stage5/review-signals.md。以下限制必须随训练协议保留：

- 当前nonzero_reward_fraction统计的是最终标量reward；旧数据phase=0可分析基础信号，新增bonus后必须另存battle/phase/terminal分项及缩放因子，不能把总reward频率继续叫基础稀疏性。
- PlanProgress的entered是更新结束时仍active且未ever_entered的phase，不是本step所有瞬时进入历史；bonus需要记录实际entered，不能用plan_fired条数替代。
- UnitTracker的region事件按force是否有任一成员在区内产生，PlanProgress是逐unit重建；两者都不是Galaxy原生事件。snapshot还省略初始step0事件，事件分母不能任意换粒度。
- 现有默认PyMARL2 worker不转发raw/slot/force等诊断字段；⑥新记录器必须留与analyze_run兼容的输入，并额外留obs/state/avail-action mask、奖励分项/entered/优化与checkpoint证据。源码接口可用不等于旧30局已有这些字段。
- epsilon-greedy评测的实际探索率由test_noise给出；必须显式test_noise=0并禁止优化，不能只看test_greedy名字。
- 采样指标只在当前fog=false、完整逐步日志约定下使用；不直接外推到迷雾/缺帧或命中瞬间。独立审查对原记录的浮点求和与purpose对象比较曾使用更强判据，已在review正文说明，不把该对账过程笼统写成errors=[]。
