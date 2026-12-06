# 阶段⑤：跨层消费者修复与实验契约

状态：**G5已完成验收**，门禁`results/stage5/acceptance.json`。PNML及信息/度量切片、观察器真实对照、F1/F2独立followup、R3非作者复核与三仓clean重建均闭合；最终503旧真机输入重放逐行一致。保存后进入⑥真实训练smoke，不进入⑦正式交付。

## 1. 选择了什么，没有声称什么

依据G4实际发现选择两条可闭合的修复，而不是套用参考作业已有方向或追求缺陷数量：

1. **形式化交换身份保真**：修复PNML有损编码导致弧端点错连，以及plain辅助halt覆盖合法用户初态。普通XML和直接IR/SNAKES两条消费者分别验证。
2. **证据感知的计划零计数**：真实死亡tag与已观察的封闭完整roster共同决定“确知全灭”，使真实plan终止消费者能够确认目标销毁；失踪、未见、不完整、动态成员、overflow不被伪造成全灭。区域计数与死亡事件也消费同一依据，重见不凭空创造enter。

贡献是固定版本最小反例、根因与真实消费者修复/验证；不是新QMIX算法，也不声称全球首次发现。原源码顶层目录、五张图、原30局、旧失败与网页均未改。

## 2. 核心结果与对应边界

| 切片 | 修复前证据 | 修复后实际证据 | 不能外推 |
|---|---|---|---|
| PNML身份 | G4 NET-01 read弧错连；NET-02 SNAKES异常/初态覆盖 | 相同字节输入普通/plain结构保真、ID唯一、初值保留；真实SNAKES 6=6和2=2并到done；69项相关回归通过 | SNAKES不读XML；plain仍丢弃时序/动态guard/优先级等；无任意第三方导入器证明 |
| 观察死亡 | G4内部已win而估计未win；原版空enemy返回UNKNOWN | 新6局真实SC2 termination=plan全成功；同503个完整protobuf，原版真实consumer六终帧均None，新版均1；19消费者回归通过 | 原版只是同输入重放，不是其自己控制的一组新游戏；不是RL胜率 |
| 同步边界 | G4 503帧中12不等 | 新数据仍11个内部/估计不等，包括4个估计先于内部poll的终帧 | 不把12→11当修复效果统计；两批输入/控制/尾部不同，旧数据未补death或改写 |
| 五图物理与信号度量 | 原30局及已有首击证据 | 旧180个plan字段不变，CLI/import共用实现；增加明确采样链和最终reward非零频率 | 不是命中瞬间连续状态、原生事件、理解计策或算法无关必要性 |

观察器知识仍以owner/type/位置推断force归属；保留原optimistic_events=True的UNKNOWN事件guard风险。没有通过偷读遥测资源来获得真实token。所有源/参数/输入/回放hash与失败见对应目录。

## 3. 入口

- 总协议：`results/stage5/protocol.json`。
- PNML修复：[pnml/handoff.json](pnml/handoff.json)；`results/stage5/pnml/acceptance.json`及run01/reconstruction。
- 观察器修复：[observer/README.md](observer/README.md)；`results/stage5/observer/summary.json`、三图run/original/modified/comparison、reconstruction。
- 信息与奖励合同：[signal-audit.md](signal-audit.md)；独立度量验收`results/stage5/metrics/acceptance.json`。
- 后续干预定义：[interventions.md](interventions.md)，均为PLAN，包含单信号、单次佯攻的匹配主攻规则和false_target奖励目标错配探针。
- 已到独立审查：[review-pnml.md](review-pnml.md)、[review-signals.md](review-signals.md)；均由独立reviewer完成，Main仅原文代落盘。

## 4. 可区分的源码与干净重建

R1原版`a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`；修改版依次为PNML commit`9600d3f75d17197d9b0da364fb2e45bbf12a9566`及观察证据commit`248b69888b76726b6ae0adbf23da4d926771adc7`。R2原版`8a9801f815eda776becd7192e3d1b2bd44073684`；修改版`19c48063fc735824d7021e95a8c2cad94ed02098`。

根补丁、顺序与依赖见`env/upstreams.json`及`patches/StratagemDSL-{RL,MARL}/README.md`。从两个全新固定基线检出实际apply，而非把当前工作区当干净基线；PNML consumer与69项回归通过，协调观察器当前19项通过，三图503行consumer/state逐行等于先前修改版，并断言导入来自重建源码。共享已锁定依赖，不声称第二次重装整个conda环境。

Main额外将count=0/1测试fixture的DSL绑定与metadata对齐，六个受影响参数通过；未改生产逻辑/断言或旧tests04。清洁重建的19项是当前强化后的测试。原实际执行工具快照留在`results/stage5/observer/executed-runner.py`；当前工具只增加了replay-only --source-root及导入断言，实际重建验证覆盖该新增入口。

## 5. 所有失败与尚未修复项

保留观察器tests01缺intent、tests02缺priority、tests03缺first_wins的fixture失败，以及外层bash缺jq导致的命令编排失败；后者没有启动游戏。它们不是生产修复成功数，不被抹掉。原G4 PNML失败、采集器漏计及后续记账检查同样原样保留。

未选择/未闭合的方向包括：文法词法与非有限/空binding往返问题、H01实际可见性/寻路False世界及消费者实现、H02完整时钟校准、任意原生事件同步、通用force身份精确识别。H05错误目标回报优势目前只是源码/初始HP推导，必须在⑥真实验证，不提前写成RL投机结果。

后续⑥使用现有phase观测/bonus时，明确共享信息优势、估计属性、一次性非终态entered、奖励分项、test_noise=0和独立评测。所有地图/动作/终止/预算按比较协议固定；M05的新数据只能在配置和checkpoint集合冻结后取得。

## 6. 独立审查后的阻断处理

原文审查保留在review-observer-code.md（incorrect，两个P2）与review-observer-evidence.md（限定证据切片可接受）。两者并不矛盾：六局真机不能覆盖部分隐藏和其他provider。F1修正/原反例/clean证据见region-memory.md及results/stage5/observer-followup/regions-*；F2与同类R3 provider按observer-followup/protocol.json继续处理。G5须在这些实际修正和必要验证完整后才关闭，不以已有成功样本提前进入训练。

## 7. 最终门禁

F1闭合见review-region-followup.md，F2闭合见review-simulator-followup.md，R3见review-bridge.md及bridge/reconstruction；原incorrect报告仍保留。最终组合R1/R2再次在clean源重放503个既有真实输入，consumer/state逐行一致（results/stage5/final-replay/summary.json），没有新增游戏。当前生产源码与根补丁顺序全部锁入env/upstreams.json。整体G5已验收；后续真正学习与独立留出实验由⑥另行预登记和执行。
