# 场景反事实与探索实验设计

**PLAN：只冻结干预含义，不表示已执行。** 本文属于G5研究设计，实际执行须G5验收后的⑥；回合数、训练/评测预算在真实训练smoke后另行冻结。原五图/30局不改，不用模型表现反推有利的策略定义。

## 1. 共同合同

- 原manifest最终地图，真实SC2、非oracle、fog=false、difficulty=1、step_mul=8、limit600、termination=intent。
- 保持region/force宏动作、单位槽、基础奖励和reset一致。脚本使用已有PlanFollower或明确的动作规则，不叫RL；所有请求动作须满足真实mask，死亡单位使用唯一noop，目标已死后不伪造攻击。
- 脚本/随机评测引擎种子采用与训练建议11/23/37不同的401/409/419；记录策略随机种子和每个回合的实际game_loop区间。若多个respawn回合共用游戏，必须标为同一随机流，不当独立训练重复。
- 自己策略的动作选择、干预状态、实际raw字段和所有失败逐步留存。所有计数记录实际是否触发，不能因策略名叫single就把发生两次的运行改写为一次。
- 新M05结果必须在训练配置和待测checkpoint集合冻结后才运行；不能拿M05随机/脚本结果选择超参、奖励强度、训练预算或checkpoint。旧M05工程记录仍只是既有证据。

## 2. 固定策略定义

| ID/适用地图 | 行为 | 回答的问题与边界 |
|---|---|---|
| random / 五图 | 每个环境步、每个agent在当前合法action mask上独立均匀抽样；不看phase、角色目标或遥测 | 当前动作接口中的探索事件率，不是无宏动作的原始单位随机游走；不能事后加持续宏动作却仍混称同一随机策略 |
| plan / 五图 | 原有PlanFollower，从共享**估计**计划的orders/expected_events选动作 | 可解性脚本参考，不是oracle地图接管，也不是学习结果；与G3记录分版本/种子保存 |
| direct / 五图；“取消诱敌”对照 | 仅main持续attack_force:real；decoy/relay stop | 与原G3 main-only direct同一策略类的新种子复核，明确就是no-lure，不另造同义策略来重复计实验；结果只约束该策略类 |
| early_main / 五图 | decoy/relay继续PlanFollower，main从step1就attack_force:real | 单独取消主力等待，保留诱敌尝试；检查主力是否在守军撤离前损失 |
| single_signal_assault / 仅M03 | relay始终stop；decoy先到rally产生自己的一路信号，再主动前往feint区尝试刺激，随后去escape；main在完整守军离区后进攻，若刺激后32个agent steps仍未离区也进攻 | 不仅因为PlanFollower卡在join就停在那里：仍尝试真实刺激与有限延迟进攻。观察单信号能否触发地图敌方响应；有限策略/等待窗不是不可解定理 |
| physical_clear_control / 仅M04 | decoy/relay依原PlanFollower完成重复佯攻；main只看物理条件“全部初始守军活着且coverage为空”释放进攻，不另要求signals≥2 | 为单次佯攻提供相同主攻释放规则的匹配控制，避免把少一次信号与改变主攻规则的影响混在一起 |
| single_feint / 仅M04 | decoy只执行第一次feint区入区，返回rally后stop、不再进feint；relay保持原规则；main采用与physical_clear_control相同的物理离区释放规则 | 检验一次诱敌是否物理上足够；不是只让脚本永远卡在加权门后再宣称两次必需。若物理成功而计划仍未strike，要如实保留，支持“计划门≠外部动作屏障”的有界结论 |
| false_target / 五图 | decoy/relay stop，main持续attack_force:fake；fake被毁后stop，不改向real | 仅改变direct的攻击目标，检验稠密奖励是否会偏好错误目标。不是追加隐藏胜利条件，也不为了高回报改任务 |

M03的32-step刺激响应窗口在看到新实验结果前固定，使用raw步数而非未经校准的Galaxy秒；这是该干预策略的一部分，不是所有战术的物理等待上限。M04两个physical-clear策略共同使用当前raw/UnitTracker事实，具有与PlanFollower同等级的脚本先验，不能放进无信息RL排名。

## 3. 为什么加入false_target

**SRC推导、物理可行性仍待RUN-SC2**：默认奖励给所有敌单位伤害/死亡加分，而真实目标仅为real Pylon。既有raw/源码审计给出总归一化上限3640、缩放除数182。若能在不完成real目标时独立摧毁2000 HP+shield的fake Nexus，忽略再生等效应，其伤害加死亡bonus为2010/182；而只毁real并赢的对应量为(400+10+200)/182。这提示可能的目标错配，但**不说明该策略一定能在任何地图实现**。

此实验专门区分“回报较高”和“真实任务成功”。如果出现高回报超时/失败，作为奖励设计与学习失败解释，不在看过留出后临时修改基础奖励并混入原对照。任何目标专属奖励应另立因素与新协议，不能偷偷取代本轮phase奖励消融。

## 4. 指标、判据与归档

复用`tools/analyze_scene.py:analyze_run`的严格采样链、首击守军状态、损失数、总/非零reward；⑥记录器需保存兼容字段。额外报告：M03两条独立信号、最终feint入区、M04各次feint与rally返回次数、完整守军离区、real首伤/销毁、fake伤害/销毁；没有的事件保持null/0而不补造。

- 主结果：success/failure/timeout；SC2崩溃/restart独列，不能悄悄丢弃后只留胜局。
- 机制：入区→守军完整撤离→首击时完整守军区外→真实目标完成的采样链。它不等于理解计策或普遍必要性。
- 探索/信号：每个事件的回合触发率与条件触发率，明确分母；基础battle、phase、terminal、scaled total reward分项保存。
- 推理：单信号/单次佯攻/无诱敌若失败，仅说明给定策略/地图/预算；若成功，则是相应“必须多信号/多次”的反例，而非程序格式验证失败。
- 保存：完整展开配置、策略实现hash、map/spec/source hash、种子、逐步记录、逐局结果及回放索引。respawn回放可累计覆盖多局，必须保留loop区间，避免为每局重复归档越来越大的同一场游戏录像。

## 5. 学习侧分离

QMIX/VDN模型不是上述脚本。冻结checkpoint的额外取消诱敌动作干预若实施，应单独标记为“同模型部署时干预”，不能与在干预环境重新训练混为同一因果命题。默认主要实验保留动作/观测基础、termination和地图，phase obs/reward做2×2；任何行为捷径和失败均保留。只在M01–M04训练/选择；M05仅最后留出评测。

## 6. Oracle机制对照（与RL/外部脚本排名分开）

依TASKS 6.2，使用冻结源另建`oracle=true`派生地图，不覆盖G3源/地图。己方命令由Galaxy执行；观察驱动器只推进真实引擎和读取状态，不能每步发送stop取消oracle命令，也不能把活单位非法noop强行塞进MARL mask。记录实际控制权、map/spec hash、终止与reset方式，物理目标/首击状态/回放照常留存。

优先保持非gameover和相同intent物理终点；如果采用fresh-game单局观察，要明确它与连续respawn基线的reset差异。该组只回答地图脚本机制可运行到哪一步，不是学习模型、不是无先验公平排名，也不借其成功替代QMIX/VDN。M05的新增oracle记录同样在配置和checkpoint集合冻结后才取得。次数和资源上限仍随G6正式协议一起冻结；本段未执行任何导出或游戏。
