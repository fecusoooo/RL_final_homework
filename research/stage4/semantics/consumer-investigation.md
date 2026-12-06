# H01 / H02：真实消费者的最小调查证据（不做阶段⑤修复）

版本：R1 `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`；R2 `8a9801f815eda776becd7192e3d1b2bd44073684`。R1源码短路径相对`src/stratagemdsl/`；R2相对仓库根。实测文件：[consumer_probes.json](../../../results/stage4/semantics/run01/consumer_probes.json)。执行者为实际R2 `conditions`与`UnitTracker`，不是重写求值器、测试源码文本或假SC2；没有启动游戏、没有对工作源码打补丁。

## H01：可见性/通行性在intent消费者中被无条件判真

### 已确认的最小事实

R2 `conditions.py:34–37`把`visible_to/path_passable/center_passable/path_connected`列入SUPPORTED；`_call:137–140`直接返回True，未读取world、参数对应实际观察或fog。`World`协议（40–55）甚至没有visibility/pathing查询接口。

本轮用真实`ScenarioSpec.load`读G3保存的spec，构造真实`UnitTracker`，`reset(2240)`后`observe([],2262)`。这只是公开确定性的空观察/时钟输入，不是物理世界反例、不是SC2回放。针对真实M01名称的四个调用均返回True，且`unsupported_calls`均为空：

| 调用 | 实际Python值 | 实际生成的Galaxy表达式 |
| --- | --- | --- |
| `visible_to("ally",real)` | True | `gf_StratAnyVisible(gv_real, 1)` |
| `path_passable(defense_zone)` | True | `PointPathingPassable(Point(55, 47))` |
| `center_passable(defense_zone)` | True | `PointPathingPassable(Point(55, 47))` |
| `path_connected(feint_zone,defense_zone)` | True | `PointPathingIsConnected(Point(21.5, 20.5), Point(55, 47))` |

右列由真实`GalaxyLowerer.emit_expr`生成，不是执行结果。它证明两端实现路径不同：R1 `backend/galaxy/expressions.py:153–158,203–211`发出游戏查询，R2并不查询。没有实测右列真假，所以本轮不声称“四次与SC2结果不同”。空观察不等同“目标确实不可见”，路径真假也不能由空观察推出。

### 为什么是真实consumer候选，而非无人调用的死代码

1. `env.py:239–244`创建UnitTracker，检查success/failure的unsupported_calls。四函数已标SUPPORTED，不会得到“unknown never ends episode”提醒。
2. `env.py:611–618`以SC2 raw units更新tracker，随后调用`_outcome`。
3. `env.py:663–698`：有真实player_result时优先取游戏终局；否则`termination="intent"`于677–678调用`conditions.truth(success/failure, tracker, derived)`；真值根据failure_first判胜负。plan/army终止是另外支路，不能混称都由conditions判定。
4. `env.py:628–640`将该outcome用于terminated、battle_won/battle_lost和win/defeat reward。因此若配置把这些谓词用作success/failure（或其derived依赖），错误的确定True可能提前终局/错误发奖励。这是**SRC推导的影响通道**，并非本轮已在真实SC2测到奖励污染或已证实五图全部受影响。
5. `conditions.py:192–211`递归跟随derived查调用集合，所以包在derived里不会自动被拦截；truth（187–189）只要求结果是bool。

### 最小复现与下一阶段决策入口

运行`tools/research_semantics.py --output <新目录>`的`consumers()`路径即可复现四个实际True和生成表达式；原始spec路径/sha、实际import文件、输入AST都已保存。最小逻辑是：用同一真实tracker对象，给`conditions.evaluate`输入例如`{"kind":"call","name":"center_passable","args":[{"kind":"name","name":"defense_zone"}]}`，结果True且无读取通行性。

第五阶段如选此题，应先锁定语义契约与可取得的raw/地形/可见性信息，再做明确False/Unknown/True的真实消费者对照，并保留合法不可知状态；不能把全部谓词改成常量UNKNOWN当成完整实现，也不能关闭检查或用静态格网伪装动态寻路。特别注意center_passable仅中心格，path_connected仅中心间地面连通（R1 registry/contracts.py:54–56），不能统一替换为“全队单位均可达”。本轮只给线索，不实施这些修改。

### 附带的观察层风险（仅SRC，未复现）

`tracker.py:99–106`发现之前alive的slot在当前raw单位列表缺失就调用`_died`，117–123据最后位置增加死亡计数；未检查“离开视野”或显式死亡事件。若真实某配置raw输入会因fog/观测策略省略尚存活敌人，这条路径可能把不可见误记死亡，影响count/destroyed/killed_in。当前只读到条件分支，未验证具体SC2 raw visibility契约，不把它升格为已确认真机bug，也不默认G3 fog=false记录有这个问题。

## H02：mission_time/after消费的时钟与Galaxy不同

### 源码契约

- R1 `registry/contracts.py:64–65`定义mission-time为整局开始以来的秒数；`backend/galaxy/expressions.py:130–133`发出`GameGetMissionTime()`与绝对阈值`>=`。
- R2 `conditions.py:20–21,141–145`明确将mission_time/after委托`world.seconds()`。
- R2 `tracker.py:69–80`reset保存loop0，297–298用`(loop-loop0)/22.4`；真实环境在`env.py:557–562`取重刷后当前loop作为tracker和plan的loop0。
- R2 `plan.py:56–66,77–99`新建抽象PlanTracker并把帧时间改成`game_loop-loop0`；`elapsed`（175–177）再按phase进入时间计算。计划进度只是估计（模块注释1–16），不是从Galaxy直接读内部marking。

### 实际离线结果与可作结论

受控输入`loop0=2240, loop=2262, loops_per_second=22.4`：

- 实际`conditions.evaluate(mission_time())` = **0.9821428571428572**；
- 实际`conditions.evaluate(after(5))` = **False**；
- 生成Galaxy文本仍是`GameGetMissionTime()`与`(GameGetMissionTime() >= 5)`；
- 纯算术绝对loop/22.4 = **100.98214285714286**，证据专门标为`absolute_clock_arithmetic_not_engine_measurement`。

因此本轮确认R2 episode-relative公式确实用于真实求值器；若同一游戏已超过100秒，Galaxy绝对after(5)理论上早已满足，而重刷后的consumer会继续等5秒。后一句是结合源码时钟契约的推导，**不是本轮执行Galaxy或SC2所得的真假差分**。

`termination="intent"`含after的程序可能改变终止时点；计划估计中的计时也需分别审查，不宜把所有elapsed/time API一概同名替换。刷兵reset保留整局时间，而gameover重建游戏能消除跨回合积累的主要差异，但初始setup步数仍可能导致小偏移。此限制在上游R2 README原已说明，项目FINDINGS.md H02也已登记，不能声称首次发现。

### 当前缺口，不作越界承诺

本轮没有运行双回合SC2时钟对照，没有读取Galaxy当前mission clock，没有计算此差异对QMIX学习的效应，没有修复任何计时源。第五阶段需要先定义到底保持mission绝对语义还是另加episode语义，再在同一真实reset协议对照消费者、估计计划与Galaxy，不能用本次空观察probe替代真机门禁。

## 调查结论

H01已有确定的“SUPPORTED但无条件True”消费者证据和完整终止/奖励调用路径，适合作为阶段⑤优先候选；实际物理反例及修复效果仍未验证。H02已有真实消费者数值证据与已知跨回合契约差异，适合配套reset研究但非原创发现。本任务没有新增SC2运行，也没有把抽象TokenGame、空观察或生成代码当成游戏执行。
