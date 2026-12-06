# 阶段④内部成果入口：十一问与跨层一致性

状态：**G4已完成独立审查并验收**，门禁记录`results/stage4/acceptance.json`。此页是内部研究入口，不是阶段⑦正式课程报告；G4保存后按授权继续⑤修复，⑥训练须待G5验收。原五图、30局脚本数据和已有查看器不变。

## 十一问逐项入口

| 问题 | 答案位置 | 对应实际证据 |
|---|---|---|
| Q01 文法分块、概念与增删取舍 | [grammar/Q01-Q02-Q07.md](grammar/Q01-Q02-Q07.md)，Q01 | 两份完整注释文法、rule_coverage.json；Lark66/g4 65 parser规则及所有显式词法/指令说明 |
| Q02 操作符优先级、结合性、完备性 | 同上，Q02 | 40表达式边界、数字/字符串/关键字；not高于比较、implies右结合，规范选择不冒充bug |
| Q03 Pattern结构校验与边界 | [semantics/answers.md](semantics/answers.md)，Q03 | 角色/事实/次序/BFS witness；合法、缺角色、断路径、三种NOT CHECKED与G3坏候选 |
| Q04 M01各层输入输出 | [chain.md](chain.md)，Q04 | M01五阶段实际执行、80调用事件/11行命中、AST/诊断/Galaxy/XML/MPQ与MARL接口 |
| Q05 PNML与SNAKES在算什么 | [net/Q05_Q11.md](net/Q05_Q11.md)，§5 | PNML结构读回、plain补库所、完整有限集合、SNAKES skip边界与两个实际命名反例 |
| Q06 M01到Galaxy逐段映射 | [chain.md](chain.md)，Q06 | dsl_net_galaxy_mapping.json与真实生成行号；绑定、派生式、事件/轮询、动作控制、终态和reset |
| Q07 AST构造/跟步/差分/全规则注释 | [grammar/Q01-Q02-Q07.md](grammar/Q01-Q02-Q07.md)，Q07 | M01 Lark2592/ANTLR2157跟踪事件；1414输入含1200变异及12短反例；完整AST |
| Q08 静态语义报错表 | [semantics/diagnostic-catalog.md](semantics/diagnostic-catalog.md)及answers Q08 | 135-code目录，113实际触发/22标SRC；全部474 profile结果和触发矩阵 |
| Q09 场景语义与前置检查衔接 | [semantics/answers.md](semantics/answers.md)，Q09 | region_id能力probe反例；strict/terrain/route/真实SC2边界；原题“第2步”歧义明确说明 |
| Q10 PlanGraph/PetriNet可视化 | [chain.md](chain.md)，Q10 | 同canonical net的JSON/DOT/Mermaid/PNML，Graphviz真实SVG，两张图已打开检查 |
| Q11 join/on/when/do、并发/优先级/阶段转换 | [net/Q05_Q11.md](net/Q05_Q11.md)，§2–4 | M03相反到达顺序、缺信号/重复；M04带权read/inhibit/容量/耗尽；同事件快照和once/repeatable |

源码均以R1 `a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`、R2 `8a9801f815eda776becd7192e3d1b2bd44073684`为基线，各文附确切位置。老师原文仍在`reference/questons.md`，未改写问题以迁就结果。

## M04 P016与三层状态

- P016只是非终态phase的消费出口警告；spent驻留时strike/fail_watch仍能推进，局部死端≠全局死锁。静态28是分组件乘积，完整halting网为18；都不是SC2物理状态总数。
- [runtime.md](runtime.md)解释真实内部State的独立遥测通道与边界。M01/M03/M04共6个诊断回合、503采样，491相等/12不等；全部内部采样属于形式可达集合，不构成完整执行等价证明。
- Galaxy周期poll、观察器每step求值、敌方消失的未知值和外部intent终止分别讨论。原始loop、观察器22.4换算与Galaxy c_timeGame不混成同一时基。
- 诊断地图的资源通道不进入训练；其六回合另存，不能混进原30局或未来RL成绩。

## 实验与审查文件

原始结果在`results/stage4/`下：`M01-chain/`、`runtime/`、`grammar/`、`semantics/`、`net/`、`references/`。每个执行包包含协议、命令/解释器、输入/固定版本、结果/异常与有限预算；参考材料只留指纹/分析，不上传论文或同学HTML。

- [review-chain.md](review-chain.md)：独立审查Q04/Q06/Q10，无阻断。
- [review-runtime.md](review-runtime.md)：独立重解码/集合/来源复核；时基和摘录边界修正已并入runtime.md，旧审查快照保留。
- [review-semantics.md](review-semantics.md)：非该包实现作者Main对158输入/474结果/catalog及源码路径的独立复核，无阻断。
- [review-grammar.md](review-grammar.md)：独立核对全文法、差分输入/计数及跟踪；指出的后AST保存范围过述已按实际存档修正。
- [review-net.md](review-net.md)：独立核对97行配对、两个真实导出缺陷及run04记账修订，无阻断。全部切片审查和修正已纳入G4门禁。

## 确认问题与未决边界

[candidates.md](candidates.md)按真实消费者风险排序。PNML非单射ID和plain辅助halt覆盖都有实际错误输出；Lark/ANTLR词法边界、数值/空binding往返也有反例；H01只有常量返回与调用链、H02有已知时基差异，尚无对应真实False世界或双回合计时对照。错误、失败、局限都保留，未为了“创新”虚构游戏问题。

[references/source_review.md](references/source_review.md)重读两论文85页可提取文字和参考作业，给出已知方向与差距基线；未逐图视觉阅读，也未认证其训练曲线。G5需在G4独立审查完成后选择问题和冻结协议，G6另按真实训练smoke吞吐冻结规模，M05继续留出。
