# 声东击西：地图、编译器与强化学习

这个课程项目用StratagemDSL设计了五张StarCraft II地图，研究程序中的战术计划怎样变成游戏行为，并用QMIX和VDN做了小规模学习实验。源码分析围绕老师的十一问展开，修改了PNML节点命名和计划观察器的死亡证据传递。

最有意思的结果是，赢得游戏不一定意味着按预想的方式学会了计策。M04的QMIX基线三个种子都赢了32/32局，但主力在守军完整离岗前就已经造成伤害。另有8个模型在198个失败或超时回合中摧毁假目标、获得较高回报，却没有对真实目标造成采样伤害。M05留出评测中，同一条件三个种子的成功数是31、0、0，各32局。

## 看什么

- [交互文章与地图回放](report/maps.html)：下载后用浏览器打开，离线可用。GitHub预览页不执行HTML脚本。
- [中文报告（LaTeX源码）](report/research.tex)：地图设计、十一问、修复方法与实验讨论。
- [开发图结果](results/stage6/main-analysis-v3/per-seed.csv)和[留出、时距及复评结果](results/stage6/evaluation-analysis-v3/per-seed.csv)：按训练种子记录。

## 复现

地图源在`maps/`，工具在`tools/`，配置、环境锁和补丁分别在`configs/`、`env/`、`patches/`。环境安装、评测命令和原始数据位置见[复现说明](research/stage6/reproduce.md)。日志、回放和权重较大，保留在原工作站；仓库中的[模型索引](results/stage6/model-archive-index.json)记录了路径与哈希。

已有环境下，只重建展示页面可运行：

```bash
/bin/bash -lc 'source env/activate-sc2.sh; python tools/build_map_viewer.py'
```

实验只有三个训练种子、每次48,000步和一个留出布局。阶段观测还改变了信息范围和网络宽度，时距实验同时改变了评测随机流与局数，因此结果尚不能支持稳定泛化或单一机制的因果解释。

研究目标与材料由课程参与者提供；地图、代码、实验执行、分析和文档整理使用AI编码助手完成。本地Qwen参与过局部生成，错误候选与原始回复保存在实验记录中。底图、框架和算法来自上游项目。
