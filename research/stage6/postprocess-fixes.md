# G6后处理审查修正

原`review-analysis-tools.md`、`review-evaluation-tools.md`均保留incorrect原判。本记录只涉及未冻结后处理工具；没有改动正在运行的main-v3代码、协议、模型或科学比较选择，没有读取中途主实验成绩。

## 验收器与图表

1. 从main-v3独立重建完整35-case次级集合：15留出、15时距、1固定复评、1脚本矩阵、3oracle；执行摘要与生成的protocol必须同时完整且无重复，case的map/model/seed/episode数必须逐字段吻合，不能用case自报的缩水数作标准。
2. 绑定实际报告的map/seed、完整配置、输入与展开配置SHA、命令路径、raw/curated摘要、checkpoint位置/文件/actor；主矩阵与release/protocol身份同时核对。独立seed不得靠挪目录或改标签制造。实际脚本streams、oracle及原始归档也逐项验证，不只是附上控制组标签。
3. 每个实测窗口有显式marker，缺失窗口仍是NaN/空白。首次真实打开PNG看见点，但一行fixture的标题/legend重叠；只调整固定物理header/footer间隔后重渲染相同输入，已再次打开实际PNG，点可见、无标题重叠。

## 次级取消路径

尚未执行的secondary取消ThreadPool预提交队列，改为串行，低于原并发2上限。它直接保有自己启动的Popen句柄，父SIGINT设置停止并转给孩子，给宽限期后按既有自有session/group规则TERM/KILL与reap；后续case不再启动，摘要记录interrupted/130及cancelled_not_started。所有模型、次数、seed和7200秒cap不变；不是为成绩选择更好设置。

该修正仅覆盖secondary。冻结运行中的主编排器没有被修改；不宣称其父进程人工取消路径也被验证或修复。

## 实际窄证据

`python -B tools/check_stage6_postprocess.py --output results/stage6/postprocess-fixes/run01`：exit0、11.007秒，7个完整schedule拒绝case、5个真实旧report身份错配拒绝case通过；只有1/4个真实OS子进程启动，父SIGINT后3个case未启动、无剩余活的自有进程。零训练、零SC2/新M05观察。

身份正例使用真实旧finalization中断报告，只验证身份消费者，**没有把中断run批准为完成实验**。绘图fixture只含真实6000步pilot数据：24个完成回合落在唯一窗口，另23个seed/window组合为空，1个budget截断排除；48000画布与缺失seed只是明确标记的可视化合同fixture，不是新的48k训练。原模型和数据不改。

- 执行/源码/原输入：`results/stage6/postprocess-fixes/run01/`。
- 初次PNG保留：`run01/isolated-bin-plot/learning-curves.png`。
- 布局修订协议及命令：`plot-layout-protocol.json`、`plot-layout02-execution.json`。
- 当前实际可视证明：`plot-layout02/learning-curves.png`。

正式主矩阵、真实M05/时距/复评数据和最终G6仍需实际完成与独立审查；这些合同fixture和图表证明不能替代它们。
