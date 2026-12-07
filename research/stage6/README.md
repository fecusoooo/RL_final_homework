# 阶段⑥：真实学习与场景验证

当前进行中，**G6尚未验收**。G5已保存并推送`a8d496bccd2f5772c7d5cb809196e085876838ed`。全部新实验另存`results/stage6/`和本地`runs/stage6/`，不改原五图、G3三十局、旧失败或`report/`查看器。

## 1. 执行约束

- 真实SC2 4.10/Base75689、非oracle学习、既有CPU版Torch；每任务最多4 CPU线程/一个SC2实例，总并发最多两个。未安装CUDA或购买资源。
- M01真实QMIX pilot已完成：6000步/22次实际优化、参数改变；新进程seed11101四局greedy均超时，0更新且权重不变。首轮接口序列化比较失败保留，仅重做eval。证据`pilot.md`与`results/stage6/pilot/manifest.json`；不代表收敛。
- 当前执行协议为`configs/stage6/main-v3.json`：M01–M04、QMIX的obs×reward(0/10)四单元及VDN基线、种子11/23/37，共60×48000训练步和每模型32局末端独立评测。v1/v2未执行并保留，版本变化只修工程合同；不按胜率挑预算。
- M05仍封存；配置和所有待测checkpoint冻结前，不得新增M05随机、脚本、oracle或学习评测。

## 2. 实现与证据合同

`tools/run_rl.py`使用固定PyMARL2真实组件，不是自造学习算法。独立评测无optimizer、test_noise=0，恢复后校验actor及checkpoint未变化；checkpoint仅声明独立评测恢复，不声明逐位续训。

R2 `last_detail`新增实际`plan_entered`和`reward_components`，定义见`results/stage6/recording-contract.json`。它们不额外输入policy，不修改原奖励数值。budget截断、环境600步超时、真实任务失败、技术重启分开记录。非终态截断保留真实最终下一观测/状态/mask，不能用padding零状态bootstrap。

脚本严格沿用`research/stage5/interventions.md`预定义。开发图105局已完成，27胜/66败/12超时，69累计回放/17073真实转移，数据与方法见`scenes.md`。一次佯攻可胜、提前进攻可胜但严格链不成立、错误目标回报更高等反例都保留；不把它们当RL结果或必要性定理。

## 3. 独立oracle机制对照

`tools/run_oracle_control.py`独立导出oracle=true地图，源码字节不变而文件名加`_oracle`，避免覆盖其他进程使用的已安装非oracle地图。驱动器只step/observe，不通过Env.step发送stop或非法live-unit noop。实际controller调用会被计数，要求正的step/observe覆盖及零actions/act/debug；己方控制来自Galaxy。

四个严格派生build与12局真实oracle观察均完成，每图三个独立seed/fresh-game，12/12成功。实际controller调用覆盖step/observe而actions/act/debug均0，见`results/stage6/oracle/runs-execution.json`。fresh-game重置不同于学习respawn；其reward是明确注明的诊断重算，不冒称Env.step返回，更不纳入公平学习排名。M05 oracle仍未放行。

## 4. 有界磁盘与无损归档

训练逐步记录实际obs/state/mask与raw/slot等字段，不能为节省空间只留均值。新运行完成后可将`steps.jsonl`无损压缩为`steps.jsonl.gz`：保留压缩文件SHA与原始解压字节SHA，确认逐字节一致后仅移除本轮自己创建的未压缩副本；旧数据不动。`tools/analyze_scene.py:analyze_run`兼容两种格式，`input_sha256.steps.jsonl`始终指原始解压字节。

该消费者路径已按`trace-compression-protocol.json`实际验证一次：只在临时目录压缩既有M01三局，所有逐局指标和两项输入SHA均与G5结果完全相等；1,564,514原始字节压成46,191字节，0.026秒。临时目录已删除，没有新增游戏或改旧证据。证明在`results/stage6/trace-compression-proof.json`。

另以真实pilot轨迹测量：131382126原始字节压为6235041字节，2.414秒，解压SHA逐字节相等；原pilot仍保留。main矩阵每次只归档自己新生成的trace，磁盘可用空间低于20GiB即不再启动新run。

`tools/run_stage6_matrix.py`只接受冻结协议，限制并发/墙钟/磁盘；每个训练后另起新进程作末端独立评测。没有最佳checkpoint选择、自动重试或M05训练路径。正式矩阵尚未执行，不能把编排器的存在视为实验完成。

## 5. 干净重建与当前门禁

R2诊断补丁独立提交`b3883656cb`并锁入`env/upstreams.json`，从固定基线补丁链重建后，clean R1/R2在真实M01/seed501正phase配置完成109步：obs168/state252、实际返回info分项109次重组通过、一次性非终态bonus合计20。源码/模块hash/回放在`results/stage6/reconstruction/`；不是额外学习结果。

独立审查原报告与跟进全部保留，LR1–LR4已独立关闭；后续finally中断在真实诊断eval后实测修复。`results/stage6/pre-main-acceptance.json`仅放行v3主矩阵，G6仍未验收。M05只测试全部15个M01末端模型，32局/模型；同模型M01另做12-loop/400-step扰动16局，以及固定baseline seed11的32局复评。真实完整模型集合通过共享门禁后才允许新M05观察；三种子不支持普遍显著性或收敛声明。

## 6. 后处理可靠性

独立`review-analysis-tools.md`与`review-evaluation-tools.md`指出完整case/身份、孤立曲线点与secondary取消问题；修正和实际证据见`postprocess-fixes.md`。验收器不再接受漏case或错seed/model/raw来源，曲线点实际可见，secondary改串行且SIGINT停止后续case并清理自有孩子，仍低于并发2上限。验证用旧数据/明确fixture/OS进程，没有新增游戏，主训练运行源未改。后处理门禁不等于G6科学结果。
