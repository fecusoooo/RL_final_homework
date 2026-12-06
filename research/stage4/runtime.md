# Galaxy内部、形式网与观测估计：真实三方对照

内部研究；固定R1 a52a4fe7、R2 8a9801f8、SC2 4.10.0/Base75689。实验`S4-INTERNAL-STATE`，命令/时间/预算各在`results/stage4/runtime/<Mxx>-build|run/protocol.json`。工具`tools/research_runtime.py`先build再run，M01/M03/M04每图2局，seed406，step_mul8、difficulty1、fog=false、非oracle、无学习。

## 如何真的读到内部token

原SC2 API并不直接暴露Galaxy全局变量。本次没有伪称从G3日志读出了它们：另外生成三个**派生诊断地图**，只在生成的`gf_net_settle`末写两项未被本脚本策略使用的玩家资源。所有place的有限capacity决定mixed-radix编码，minerals对应完整marking，vespene对应once-seen bitmask和outcome。每个库所及位权写入`encoding.json`；编码小于1,000,000；实际读取`Observation.player_common`解码，不通过Python估计回填游戏状态。

原Galaxy必须逐字节等于冻结G3产物才允许加仪表；MapScript、Triggers、派生map/spec独立编译打包且保存SHA。未改原源、原地图、guards/actions/单位/事件/时钟，派生stem带`_telemetry`。此手段只适用于不依赖资源的固定诊断脚本；不对任意经济策略宣称无干预性。遥测不输入policy、reward、termination，绝不混入后续学习观测。

另外对同一canonical网用TokenGame全网BFS（含first_wins和seen）枚举状态，world guards取所有布尔组合；无截断、上限50,000。逐采样核对：(1)真实内部State与MARL PlanProgress估计的State是否完全相等；(2)真实State是否属于形式可达集合。第二项只是允许行为检查，不是完整时序等价证明。

## 实际结果

| 图 | 采样帧 | 完整State一致 | 不一致 | 全网可达状态数 | 分组件报告状态乘积 |
|---|---:|---:|---:|---:|---:|
| M01 | 219 | 217 | 2 | 7 | 8 |
| M03 | 153 | 148 | 5 | 15 | 16 |
| M04 | 131 | 126 | 5 | 18 | 28 |

共503帧，12帧不一致；503个真实内部State均在全网可达集合内。六局脚本全部完成物理目标，6份回放与hash保存；这不是RL结果，也不是原30局的替代。分组件`analysis`忽略跨组件first_wins剪枝，状态乘积不是完整全网可达数；不能拿8/16/28与7/15/18的差直接指控模型不一致。

`comparison.json`列出每一不一致episode/step；每图`steps.jsonl`保存双方raw单位字段摘录（tag/owner/type/位置/HP/盾/订单等）、UnitTracker推导的events、两项原始资源及internal/estimated State。不是完整ResponseObservation，也不是Galaxy逐事件日志；没有归档原始dead_units/display_type等全部字段。

### 1. 轮询相位导致观测估计超前

- M04两局step0/1：实际仍`prepare=1`，估计已`feint=1`，budget均3。
- M03两局step9：实际`rendezvous=1`，估计已`feint=1`。join all汇合本身完成，但后继`joined`的world guard需要poll。
- M01第二局step47、M03第二局step32/33：估计已strike，实际仍observe。

对应源码：R1 `backend/galaxy/program.py:247–261`候选快照/settle；冻结原版M01 `.galaxy:267–270`注册`periodic(1.0, c_timeGame)`；R2 `sc2_tactics/stratagem/plan.py:158–161`每次观测都做poll，包括初始update。采样间隔是8 raw game loops；观察器seconds按22.4换算，不将其与Galaxy c_timeGame的秒直接等同。本节使用原始loop区间：M04首局0/8仍prepare、16已feint；M03第二局866/874仍observe、882已strike。稀疏采样只定位区间，不给出精确触发时刻。region-enter触发与采样重建也不是同一事件流，单改poll频率不能据此保证任意游戏完全同步。

### 2. 敌方完全消失不等于观察器确认摧毁

M01第一局step108、M03第二局step76、M04第一局step64：真实Galaxy已win，估计仍strike/fail_watch（M04还保留spent/signals），raw观测中Pylon已不存在。源码根源为R1 `play/plantracker.py:_ObservedWorld.count:43–49`：己方无单位返回0，敌方无可见单位返回None；`_oracle:144–145`只接受真值True。该保守规则面向迷雾设计，但MARL PlanProgress（R2 `plan.py:56–64,77–99`）即使本图fog=false仍直接复用，因此`destroyed(real)`无法确认真。这不是Galaxy的终止规则失败。

实际环境默认`termination=intent`用另一套UnitTracker判断物理摧毁，所以这些局仍成功。风险针对`termination=plan`、终态观测和依赖计划状态的消费者：即使全可见仍可能无法得到终态。当前这是有真实路径证据的第五阶段候选；尚未在此节声称修复，也不把有迷雾时敌方失踪擅自改成死亡。

### 3. 外部intent终止也可能先于内部poll终止

M01第二局、M03第一局、M04第二局在外部intent结束时，两种计划状态都尚未win；停止发送动作后，额外8 raw game loops观察到真实内部win。tail另存`episodes.json`，不计入503帧、不更新已停止的估计器。tail只留解码State和loop，未单独保存资源原整数，不能仅靠该JSON独立重解码；保留此限制，不补造旧观测。最多32 loops的预注册排空仅用于理解周期边界，不算学习环境步。

## 关于M04局部死端

耗尽后`spent`在真实标识中与独立`strike`/`fail_watch`共存，最终还能进入win。P016针对一个非终态phase没有出边，不能据此推出所有transition永远不可发生。`net.analysis.global_stuck`与`TokenGame.stuck`讨论的是全局可使能性，世界条件永远不满足造成的实际等待又是另一命题。具体预算/抑制弧推导与小网轨迹见net专项分析。

## 对后续研究的约束

1. 学习中的phase观测/奖励明确为估计且可能带全局信息；不能给它贴“真实计划状态”标签。
2. 选择修复应区分可修的已知死亡/可见性信息接入，与无法从离散采样完整恢复的任意内部事件。
3. 保留原版与修改版相同输入对照；不得把遥测硬塞进生产policy来获得虚假的一致率或胜率。
4. SNAKES/VM通过不能替代以上RUN-SC2；反过来503帧也不能证明全部guard、事件、重置情况正确。

独立审查：research/stage4/review-runtime.md确认核心通道及计数；本稿已按RUNTIME-R1区分时基，并明确tail/原始观测摘录范围。审查引用的旧稿SHA和行号保留为当时快照，不改历史审查记录。
