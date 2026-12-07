# 复现与原始数据

研究报告见[LaTeX源码](../../report/research.tex)，交互展示见[研究观测台](../../report/maps.html)。以下保留现有工具与实验路径；这些命令不会在阅读文档时自动执行。

## 环境与源码

- 固定版本、开发提交和补丁顺序：[env/upstreams.json](../../env/upstreams.json)。重建工具为`tools/prepare_sources.py`，补丁位于`patches/`。
- 运行环境为Python 3.10.22、CPU Torch 2.5.1、SC2 4.10/Base75689。使用`/bin/bash`及`source env/activate-sc2.sh`，实际解释器为`.conda/sc2/bin/python`。
- 官方PySC2与LLM-PySC2分属`.conda/sc2`和`.conda/llm`；依赖锁、原始下载来源及哈希保存在`env/`。环境安装入口是`tools/setup_sc2_env.sh`、`tools/setup_sc2.sh`、`tools/setup_llm.sh`，不修改conda base。
- 五图源、最终版本和实际运行地图由[maps/manifest.json](../../maps/manifest.json)索引。`tools/build_map.py`负责坐标、路线、编译与打包；现成产物无需重建即可查看。
- 训练配置为`configs/stage6/main-v3.json`。其中v1/v2是保留的未执行配置历史，原始运行配置与指纹不随文档整理改写。

## 数据位置

| 数据 | 本地路径 | 获取索引 |
|---|---|---|
| 五图源码、地图与原30局 | `maps/`、`results/stage3/` | [地图清单](../../maps/manifest.json) |
| 试运行与恢复失败 | `runs/stage6/pilot/` | [试运行清单](../../results/stage6/pilot/manifest.json) |
| 开发图脚本与完整protobuf | `runs/stage6/scenes/attempt01/` | [原始哈希](../../results/stage6/scenes/attempt01/raw-hashes.json) |
| 主训练、末端评测与60模型 | `runs/stage6/main-v3/<job>/{train,evaluation}` | [模型索引](../../results/stage6/model-archive-index.json)、[主实验索引](../../results/stage6/main-archive-index.json) |
| 留出、时距、复评与分析 | `runs/stage6/evaluation-v3/`及对应`results/`目录 | [完整分析索引](../../results/stage6/completed-analysis-archive-index.json) |
| oracle及中断诊断 | `runs/stage6/oracle/`、`runs/stage6/interruption/` | 对应`results/stage6/`内的命令、摘要与artifact记录 |

大日志、回放、权重和依赖留在原工作站`/home/dyt/RL_hw`，未直接上传Git。按索引复制相对目录，再核对SHA-256与大小；保留checkpoint全部文件及metadata，而非只取`agent.th`。主实验完整摘要包共1501文件、271072746字节，仍在本机；Git提供配置、筛选结果和完整获取索引。

`steps.jsonl.gz`的`trace-archive.json`同时记录压缩文件和原始解压字节的身份；分析器直接读取gzip。普通刷兵实验保存累计回放，用每回合的initial/final_game_loop定位。脚本的`observations.pbstream.gz`为uint32小端长度加ResponseObservation字节序列，与JSON帧顺序对应。

## 已执行实验的命令入口

精确逐项命令、退出码、环境、种子和SHA见`results/stage6/main-v3/`及`results/stage6/evaluation-v3/`各执行记录。四开发图、QMIX四条件/VDN、种子11/23/37、每次48000步及最终checkpoint规则已冻结；M05使用全部15个M01模型，保存在`results/stage6/heldout-release.json`。

下例会启动真实SC2进行独立评测，不更新模型；需要已保存的环境、地图和模型，输出采用新目录：

```bash
source env/activate-sc2.sh
STAMP=$(date +%Y%m%dT%H%M%S)
python -B tools/run_rl.py eval \
  --config results/stage6/main-v3/M01-qmix_o0_r0-s11/config.json \
  --checkpoint runs/stage6/main-v3/M01-qmix_o0_r0-s11/train/checkpoint \
  --output "runs/stage6/reproduce-M01-$STAMP" \
  --results "results/stage6/reproduce-M01-$STAMP"
```

既有固定复评已完成32局，结果、步数、回报与原评测相同；它不增加主要比较的样本量。checkpoint支持评测恢复，不包含完整随机数、目标网络和回放状态的精确续训快照。

`tools/analyze_stage6_matrix.py`与`tools/analyze_stage6_evaluation.py`分析原始记录；`tools/plot_stage6_curves.py`生成已有训练曲线。当前交付直接复用保存结果，没有重跑它们。只重建展示时使用`python tools/build_map_viewer.py`，不会启动SC2或学习器。

## 路径与解释

原日志保留原机器绝对路径。迁移机器时采用相同路径挂载，或重新导出场景描述并记录新位置，不改写旧运行日志。尚未完成独立新机器上的整套环境复装。

M05每模型32局，评测seed为`20500+train_seed`；时距每模型16局，seed为`30100+train_seed`，step_mul/limit为12/400；主评测为8/600。时距同时改变随机流和回合数。奖励含各条件的阶段bonus，训练曲线来自探索策略；三个训练种子和同流刷兵回合分别处理，不把回报、任务成功与计策顺序合为一个指标。
