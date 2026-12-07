# 阶段⑥：真实学习与场景验证

**G6已验收：主/次级真实实验、原始合同核验和最终四份独立审查均已闭合。** 门禁`results/stage6/acceptance.json`，结果入口[results.md](results.md)，公共完整逐seed投影`results/stage6/main-public.json`、`evaluation-public.json`；原始大包按索引留本地。负结果不阻碍科研验收，不能将验收等同稳健学习。原五图、G3三十局、旧失败与report查看器不改；停止，不进入⑦。

## 1. 执行约束

- 真实SC2 4.10/Base75689、非oracle学习、既有CPU版Torch；每任务最多4 CPU线程/一个SC2实例，总并发最多两个。未安装CUDA或购买资源。
- M01真实QMIX pilot已完成：6000步/22次实际优化、参数改变；新进程seed11101四局greedy均超时，0更新且权重不变。首轮接口序列化比较失败保留，仅重做eval。证据`pilot.md`与`results/stage6/pilot/manifest.json`；不代表收敛。
- 当前执行协议为`configs/stage6/main-v3.json`：M01–M04、QMIX的obs×reward(0/10)四单元及VDN基线、种子11/23/37，共60×48000训练步和每模型32局末端独立评测。v1/v2未执行并保留，版本变化只修工程合同；不按胜率挑预算。
- M05未用于训练/调参；完整15模型与配置真实冻结后，已按官方release执行全部固定留出/脚本/oracle。没有挑模型、改预算或利用留出重训。

## 2. 实现与证据合同

`tools/run_rl.py`使用固定PyMARL2真实组件，不是自造学习算法。独立评测无optimizer、test_noise=0，恢复后校验actor及checkpoint未变化；checkpoint仅声明独立评测恢复，不声明逐位续训。

R2 `last_detail`新增实际`plan_entered`和`reward_components`，定义见`results/stage6/recording-contract.json`。它们不额外输入policy，不修改原奖励数值。budget截断、环境600步超时、真实任务失败、技术重启分开记录。非终态截断保留真实最终下一观测/状态/mask，不能用padding零状态bootstrap。

脚本严格沿用`research/stage5/interventions.md`预定义；四开发图105局与冻结后M05的24局都完成，共129局（33胜/74败/22超时），完整聚合`results/stage6/scene-public.json`。一次佯攻可胜、提前进攻可胜但链不一定成立、错误目标回报更高等反例保留；脚本不是RL或必要性定理。

## 3. 独立oracle机制对照

`tools/run_oracle_control.py`独立导出oracle=true地图，源码字节不变而文件名加`_oracle`，避免覆盖其他进程使用的已安装非oracle地图。驱动器只step/observe，不通过Env.step发送stop或非法live-unit noop。实际controller调用会被计数，要求正的step/observe覆盖及零actions/act/debug；己方控制来自Galaxy。

五图各三个真实oracle观察均完成，15/15物理成功、严格采样链9/15，完整模型release后才跑M05。实际controller正step/observe覆盖而actions/act/debug为0；fresh-game不同于学习respawn，reward是注明来源的诊断重算，不冒称Env.step返回，不纳入学习排名。初四图回放另由独立review解码确认无玩家SCmdEvent。

## 4. 有界磁盘与无损归档

训练逐步记录实际obs/state/mask与raw/slot等字段，不能为节省空间只留均值。新运行完成后可将`steps.jsonl`无损压缩为`steps.jsonl.gz`：保留压缩文件SHA与原始解压字节SHA，确认逐字节一致后仅移除本轮自己创建的未压缩副本；旧数据不动。`tools/analyze_scene.py:analyze_run`兼容两种格式，`input_sha256.steps.jsonl`始终指原始解压字节。

该消费者路径已按`trace-compression-protocol.json`实际验证一次：只在临时目录压缩既有M01三局，所有逐局指标和两项输入SHA均与G5结果完全相等；1,564,514原始字节压成46,191字节，0.026秒。临时目录已删除，没有新增游戏或改旧证据。证明在`results/stage6/trace-compression-proof.json`。

另以真实pilot轨迹测量：131382126原始字节压为6235041字节，2.414秒，解压SHA逐字节相等；原pilot仍保留。main矩阵每次只归档自己新生成的trace，磁盘可用空间低于20GiB即不再启动新run。

冻结main-v3实际60个job全部completed（7717.694秒）；次级35-case也全部completed（1186.144秒）。固定末端模型，不选峰值、无自动重试或M05训练。主曲线实际渲染查看，保存所有seed与缺失规则。完整run verifier检查60 train+91 eval=151个学习运行合同、288万训练步、全部15留出来源模型及控制组通过；最终科学审查另行完成。

## 5. 干净重建与当前门禁

R2诊断补丁独立提交`b3883656cb`并锁入`env/upstreams.json`，从固定基线补丁链重建后，clean R1/R2在真实M01/seed501正phase配置完成109步：obs168/state252、实际返回info分项109次重组通过、一次性非终态bonus合计20。源码/模块hash/回放在`results/stage6/reconstruction/`；不是额外学习结果。

独立原审查与跟进均保留；LR1–LR4已闭合，finally中断有真实诊断证明。正式主矩阵/所有模型留出和时距/固定复评均执行完成。M05有33/480任务成功但强烈跨seed差异；主M04 baseline任务全胜却先首击后离岗，严格链为零。完整负结果和局限见results.md；最终四份独立审查支持有界解释，Main已签发G6，不以单例正结果宣称稳健学习。

## 6. 后处理可靠性

独立`review-analysis-tools.md`与`review-evaluation-tools.md`指出完整case/身份、孤立曲线点与secondary取消问题；修正和实际证据见`postprocess-fixes.md`。验收器不再接受漏case或错seed/model/raw来源，曲线点实际可见，secondary改串行且SIGINT停止后续case并清理自有孩子，仍低于并发2上限。验证用旧数据/明确fixture/OS进程，没有新增游戏，主训练运行源未改。后处理门禁不等于G6科学结果。

## 7. 最终独立审查与停点

- [主数据与统计](review-main-data.md)、[真实学习行为原文](review-learned-behavior-original.md)、[次级数据与复现](review-secondary-data.md)。各自范围明确，不声称每个review都重新解码/重算全部原始产物。
- [④—⑥综合报告](../review-456.md)与[非作者综合审查](../review-456-independent.md)：十一问、两类消费者贡献、真实学习/反事实、未决问题、参考差距和AI作者披露。
- [复现与原始归档获取](reproduce.md)，`results/stage6/model-archive-index.json`列60个checkpoint；模型尚未公开上传，不能把本地索引说成公开下载服务。
- `results/stage6/acceptance.json`为G6总门禁；旧pre-main和post-main-tools门禁保留其历史范围，不改写为最终验收。选择性保存并普通推送后停止，阶段⑦未授权。
