# 阶段⑥复现与原始产物获取

主矩阵、全部冻结模型集评测、统计、原始合同核验与最终独立科学审查均已完成，G6门禁为`results/stage6/acceptance.json`。具体结果见results.md和各运行索引，不能把下面的手动复现例子当成又执行了一轮实验。所有输出必须新目录，禁止覆盖旧证据或对M05重新调参；本轮已停在G6，不自行执行新的训练/评测或阶段⑦。

## 1. 来源与环境

- 课程源码/配置/补丁/筛选证据远端：`https://github.com/fecusoooo/RL_final_homework.git`。
- 固定上游、工作SHA、补丁顺序：`env/upstreams.json`及`patches/`各README。原始三个顶层检出不修改；源码标准重建入口为`tools/prepare_sources.py`。
- 已有机器使用`/bin/bash`并`source env/activate-sc2.sh`，实际解释器为`.conda/sc2/bin/python`，CPU Torch2.5.1；不要混用`.conda/llm`的同名PySC2 fork，不改conda base。
- SC2为官方Linux4.10/Base75689，来源/版本/哈希与依赖锁在`env/`。本轮没有再次重装整套环境；已实际验证的是独立固定基线源码+有序补丁重建，以及同一锁定环境中的真实消费者。
- 全部运行源SHA由`configs/stage6/main-v3.json`固定；v1/v2保留为未执行的预注册/工程修订历史。方法和预算没有根据测试分数改变。

## 2. 原始日志、回放、模型在哪里

大文件不直接进入Git；保留在原工作站项目目录下：

| 类别 | 本地相对位置 | 公开索引 |
|---|---|---|
| pilot和失败恢复 | `runs/stage6/pilot/` | `results/stage6/pilot/manifest.json` |
| 开发图脚本原始帧/full protobuf/回放 | `runs/stage6/scenes/attempt01/` | `results/stage6/scenes/attempt01/raw-hashes.json` |
| 独立oracle机制对照 | `runs/stage6/oracle/` | `results/stage6/oracle/runs-execution.json`及各run artifacts |
| 生命周期诊断 | `runs/stage6/interruption/` | `results/stage6/interruption/` |
| 正式主训练与末端评测 | `runs/stage6/main-v3/<job>/{train,evaluation}`；完整curated bundle留本机 | `results/stage6/main-archive-index.json`逐文件索引；`model-archive-index.json`列全部60个模型 |
| 已完成的全部次级评测与分析 | `runs/stage6/evaluation-v3/`以及本机`results/stage6/{evaluation-v3,main-analysis-v3,evaluation-analysis-v3}/` | `results/stage6/completed-analysis-archive-index.json`及公共投影记录完整分析源SHA |

获取方式：在原机器`/home/dyt/RL_hw`按索引复制所需相对目录；接收方核对文件SHA与大小。当前没有声称存在公开权重下载URL，也没有上传游戏安装包、论文、参考同学网页或密钥。需要迁移时保留完整配置、replay的game-loop区间、所有失败和checkpoint metadata，不能只拿`agent.th`或一张曲线图。

普通respawn运行每个引擎流只保存一份累计replay；每回合用日志的initial/final_game_loop定位，不把累计录像当作多份独立游戏。脚本的`observations.pbstream.gz`是uint32小端长度+完整ResponseObservation字节序列，与JSON帧顺序一致；RL的输入/动作/奖励和raw/slot快照逐步保留，另有真实游戏回放。

## 3. 无损trace归档

正式新run可只保留`steps.jsonl.gz`。每个`trace-archive.json`记录：原始解压字节SHA/大小、压缩文件SHA/大小、实际解压校验结果与恢复命令。`analyze_scene.analyze_run`直接支持gzip；其`input_sha256.steps.jsonl`仍指原始字节。旧pilot与G3数据未因该规则删除。

如果需要解出文本，写入**新的scratch目录**，不要覆盖归档：

```bash
mkdir -p work/trace-inspection
# 使用对应trace-archive.json给出的确切gzip路径：
# gzip -dc <archive_path> > work/trace-inspection/steps.jsonl
```

索引中原`steps.jsonl`路径不再存在时，应按同目录trace-archive映射解析，不能直接判丢数据；也不能只比较gzip大小就声称原始内容一致。失败中断可产生显式incomplete索引，必须与完整run区分。

## 4. 固定主模型的独立评测

主模型存在并通过完整性校验后，固定baseline M01/QMIX/no-phase/seed11示例为：

```bash
source env/activate-sc2.sh
STAMP=$(date +%Y%m%dT%H%M%S)
python -B tools/run_rl.py eval \
  --config results/stage6/main-v3/M01-qmix_o0_r0-s11/config.json \
  --checkpoint runs/stage6/main-v3/M01-qmix_o0_r0-s11/train/checkpoint \
  --output "runs/stage6/reproduce-M01-$STAMP" \
  --results "results/stage6/reproduce-M01-$STAMP"
```

该命令只加载actor作新进程greedy评测，实际test_noise必须为0，不构造optimizer；记录前后actor/file哈希和不同PID。它不是继续训练。主合同不保存完整target/RNG/replay，**不承诺逐位训练续跑**。

预注册的32局复评由`tools/run_stage6_evaluation.py`自动作为`fixed-reproduction`执行，不把这32局再池化进primary评测。主矩阵/secondary CLI均拒绝覆盖已有输出目录，没有自动重试或选优逻辑。

## 5. M05不是任意命令行开关

`tools/run_stage6_evaluation.py`从完成的主矩阵收集**全部15个M01末端模型**，先验证候选release的protocol、完整job、实际训练地图/源/spec、完整配置、checkpoint路径和文件SHA，再发布正式release。随后才执行M05学习策略、24局固定脚本和三个fresh-game oracle。

正式消费者强制M05每模型32局、seed`20500+training_seed`，时距每模型16局、seed`30100+training_seed`。时距使用step_mul12/limit400，主评测为8/600；虽保留4800 raw-loop上限和特征/模型，seed流与回合数也改变，故不是配对随机流下的单因素试验。旧`--allow-held-out`布尔绕过已删除；已销毁的临时合同fixture不能充作正式release。

## 6. 分析与科学解释

- `tools/analyze_stage6_matrix.py`：逐训练种子结果、配对因素差、原始训练曲线、真实目标错配和奖励分项。
- `tools/plot_stage6_curves.py`：按实际环境步的6000步窗口展示训练探索策略；缺失窗口为空，阴影是种子范围，不是95%置信带。
- `tools/analyze_stage6_evaluation.py`：M05、时距扰动、固定复评分开；从原始存档重新构建预选模型primary物理指标。
- `tools/verify_stage6_runs.py`：只验证真实run合同和原始/无损归档身份，不代替独立科学审查或G6总门禁。

奖励曲线含本条件的phase bonus，不能跨奖励定义把更高均值直接称为更好任务能力。三训练种子、同流respawn、固定四开发图/一留出图都限制推断。预算截断不当作任务失败；失败/超时/技术崩溃分别报告。

## 7. 迁移边界

日志忠实保留原机器绝对路径；不能修改旧归档冒充原运行在新路径发生。当前严谨复评入口适用于原项目根或同路径挂载的归档。换根路径/新机器需重新导出任务包、记录新的路径/manifest及依赖来源，而不是关闭哈希/接口检查；本轮不声称已完成独立新机器的全环境复装或GPU复现。完整跨机器交付、最终HTML和答辩仍属于未授权的⑦。

## 8. 正式主矩阵的大体积证据

主批次完成后实测`results/stage6/main-v3/`为1501文件、271072746 bytes，主要是逐run完整摘要/逐episode/学习日志的重复保存。完整内容原地保留本机，没有删除或改写；每文件大小/SHA与获取方式见`results/stage6/main-archive-index.json`。

Git只纳入完成的matrix索引、精确config与命令/退出记录、筛选统计/曲线及完整归档索引；逐run train/evaluation bundles与command原stdout/stderr不直接上传271MB。原始trace/replay/model继续按`runs/`索引保留。远端缺少这些大文件不表示它们被删除，也不能把公开均值当作唯一证据；实际复核需按索引从原工作站取得完整目录。
