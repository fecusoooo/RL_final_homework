# 当前进度与交接

最后维护：2026-12-06。

## 1. 当前状态

- **当前状态：G4进行中，④⑤⑥已连续授权。** G1–G3、五图及原30局/1751帧与report/maps.html完整保留。
- **授权边界：每阶段独立审查、修复、验收保存后自动继续，完成G6综合审查后停止。** 允许受控真实训练，不允许付费、凭证变更、无关破坏性操作或阶段⑦正式整理。
- **当前成果分支：根级成果仓库 `main`**，远端 `https://github.com/fecusoooo/RL_final_homework.git`；三份原始检出不变。
- **当前步骤：恢复五文件和参考材料，登记研究协议并开展十一问深挖。** 新内部材料放research/，新证据放results/stage4至stage6，不覆写前三阶段数据。

## 2. 首次规划已完成

1. 读取老师十一问及三个 README；梳理编译、MARL、LLM 三条职责和交接文件。
2. 记录三个原始仓库的基线 SHA 与初始干净状态，建立独立根级成果 Git 仓库，避免将成果落入父目录仓库。
3. 读取 DSL 两份文法、核心 AST、编译流水线、静态/执行语义、pattern、网语义/SNAKES、lowerer 组合、可视化入口与 MARL 导出/环境接口的相关源码。
4. 建立 Q01–Q11 的源码调查入口与验收要求；当前是导航与研究计划，不是完成十一问。
5. 只读盘点硬件、当前解释器/包、常见 SC2 路径、工具和远端可访问性；未更改 conda base，也未安装任何依赖。
6. 建立五个持久化文件及七阶段详细计划；默认候选主题为“声东击西 / Feint”，五图机制和实验方案均尚未实现。
7. 设置 `.gitignore`，排除原始仓库、参考资料、密钥、环境与大体积运行产物；保留材料来源和哈希用于溯源。
8. 阅读两篇论文全部可提取正文及附录（48页、37页）和参考 HTML 的正文、内嵌数据及动态章节；分析已合并到 FINDINGS.md。未逐图视觉核验，不声称论文复现。

## 3. 首次规划验收与保存

- 两篇论文和参考 HTML 的分析、来源指纹、源码导航与真实执行记录已整合进五文件。
- DOC-001：五文件、七阶段门禁、十一问、五图规划、边界声明及关键本地路径等6组检查全部通过；只运行文档检查，不执行仓库代码。
- 规划提交 `55f08ec6ea37418ae32033bcf51a85df98fae75d` 已保存并通过现有 SSH 身份推送到课程远端 `main`。本记录随收尾文档提交保存，具体提交号以 Git 历史为准，不将本文件写成自引用哈希。
- 首次选择性提交因缺显式姓名失败，已仅补本仓库 user.name；HTTPS push 超时45秒，后改用现有SSH成功。根仓库 origin 保留HTTPS fetch URL，push URL设为同一远端的SSH地址；未改全局凭据。

## 4. 阶段状态

| 阶段 | 状态 | 已有内容 | 尚缺 |
| --- | --- | --- | --- |
| ① 理解与环境 | 已验收 | 六仓库固定版本、两隔离环境、SC2 4.10、真实本地生成、依赖锁与源码补丁重建 | 无G1阻塞；可选plaxtony未装明确记录 |
| ② 单案例全链路 | 已验收 | 双解析/strict/网/PNML/SNAKES、Galaxy/XML/MPQ、真实MARL三局与feature支路一局、回放回读 | 教程策略未获胜，负结果保留；不是RL训练 |
| ③ 五张原创地图 | 已验收 | 五原创源/设计卡、两类导出、真实最终30局/30回放、局部模型生成与失败、统一manifest与哈希 | 保留M04预期P016警告；未做正式RL或五图LLM-PySC2逐图对局 |
| ④ 十一问探索 | 进行中、已授权 | Q01–Q11源码入口及既有证据 | M01链路、注释文法/差分、报错表、M03/M04及三方一致性、独立审查 |
| ⑤ 原创研究/修复 | 已授权、待G4 | 候选跨层语义问题 | 真实反例选择、根因、修复/同输入对照/回归、独立审查 |
| ⑥ RL/场景实验 | 已授权、待G5 | 固定真实SC2及CPU训练栈 | 随机/反事实、吞吐smoke、预算冻结、真实训练/消融/留出评测、独立审查 |
| ⑦ 报告/HTML/答辩 | 仅地图展示补充完成；完整G7未验收 | 离线五图HTML及真实浏览器验收 | 最终报告、十一问整合、训练结果、答辩与完整G7 |

## 5. 风险与条件缺口

| 项目 | 当前证据/边界 | 后续处理 |
| --- | --- | --- |
| Python 与依赖 | `.conda/sc2`及`.conda/llm`均为3.10.22，关键导入通过、版本已锁 | 后续命令必须显式选择环境，不混用两套pysc2 |
| SC2 | 官方4.10/Base75689已完成教程、五图和真实回放加载/步进 | 新的运行行为仍需对应窄验证，不把静态通过外推为游戏正确 |
| MARL 训练器 | SMAC/sc2te_env/pymarl2已固定；配置加载通过，当前Torch为CPU版 | 正式学习及CUDA环境/吞吐验证留待授权的阶段⑥ |
| 包冲突 | 官方PySC2与LLM-PySC2 fork隔离安装 | 保留实际import路径；工作源码变更时明确重装wheel或更新editable依赖 |
| 磁盘 | 本次盘点分区使用率较高 | 下载游戏/保存回放前做容量预算，不能删除其他项目数据 |
| 语义一致性 | 谓词判定与计时的源码候选问题，不是本轮复现的 bug | 第④/⑤阶段最小反例；不能预填修复效果 |
| 真实游戏与替身 | 上游明确声明 fake 只用于流程调试 | 真机门禁不降级，结果按引擎分层 |
| 推送 | HTTPS推送超时；现有SSH身份推送成功 | 本项目已配置SSH push URL，不依赖 gh 登录；后续失败仍须真实记录 |
| 参考材料版本 | 论文、HTML、当前仓库并非自动同一版本 | 来源/页码/源码 SHA 分开记录；参考发现必须重新验证 |

## 6. 本轮连续执行入口

1. 恢复全部材料与固定SHA；以maps/manifest.json锁定G3成果，不覆盖历史。
2. 逐问完成Q01–Q11；M01全链路、M03并发、M04预算/P016，证据区分SRC/RUN-OFFLINE/RUN-SC2。
3. G4独立审查验收后，从确认发现选择⑤研究；保留原版与修改版，补丁可重放，不削弱检查。
4. G5审查验收后，⑥先实测吞吐再冻结预算；M05不调参，保留全部训练/评测失败。
5. G6审查及内部综合报告完成后提交推送并停止；阶段⑦未授权。

## 7. 维护与保存记录

2026-12-05：整体分析、五文件、DOC-001 验收和规划提交/推送完成；收尾记录随当前文档提交保存。除本项目Git元数据与规划文件外未改任何原始材料；未安装依赖、生成地图、运行项目测试/游戏或训练。当前正式实验为零，阶段G1仍未验收。

2026-12-05 后续授权已记录：连续执行①②③。现进入阶段①，后续实际结果逐项补入，不将规划标为完成。

阶段①完成：G1全部必要证据已齐备，见acceptance.json。环境中途checkpoint `86f26cd2a4` 已推送；G1最终记录随本次阶段提交保存。SC2启动探针、LLM真实CPU生成均成功，但仍未运行任何游戏场景或正式训练，接下来直接开展阶段②。

阶段②完成：完整编译调试证据、两种真实下游接口、三回合重置及真实回放加载/步进通过，见results/stage2/acceptance.json。四个脚本对局结果全部失败，不改教程、不充作训练。G2保存后直接进入五图独立设计与生成。

阶段③完成：M01/M02/M05为v02，M03为v3，M04为v2；最终30局中各计划3/3胜、直攻0/3胜，15个计划胜局首击时6名守军在coverage外且主力4名存活。五图基础运行接口一致，M01/M05连phase IDs也一致。模型错误候选、M04坐标失败及预期P016警告保留。统一验证通过，G3成果随最终提交保存；不进入④。

## 8. 直接使用与复现

- 最终地图/源/spec/LLM bundle/哈希/回放列表：maps/manifest.json。
- 原始实验与失败：EXPERIMENTS.md；最终脚本结果表：results/stage3/summary.csv。
- 环境恢复入口：tools/prepare_sources.py、`/bin/bash tools/setup_sc2_env.sh`、`/bin/bash tools/setup_llm.sh`、`SC2_PROJECT_ROOT="$PWD" /bin/bash tools/setup_sc2.sh`。依赖和原始下载已在本机，不需为了查看成果重复安装。
- 已有环境下独立复现M01（会真实启动SC2，不训练；使用新目录保留历史）：

```bash
source env/activate-sc2.sh
OUT="runs/reproduce-m01-$(date +%Y%m%dT%H%M%S)"
python tools/build_map.py maps/m01_dual_lane.strat --base-map work/repos/StratagemDSL-RL/assets/base_maps/yqgz_te.SC2Map --output "$OUT/build" --limit 600
python tools/run_scene.py "$OUT/build/marl/m01_dual_lane.sc2te.json" --output "$OUT/plan" --policy plan --episodes 3 --seed 11
python tools/run_scene.py "$OUT/build/marl/m01_dual_lane.sc2te.json" --output "$OUT/direct" --policy direct --target real --direct-force main --episodes 3 --seed 11
```

以上是已实际使用工具的复现组合，不代表本轮又执行了一组额外对局。若迁移机器，重新导出任务包以取得新的绝对路径；不要修改归档日志假装原运行发生于新路径。

2026-12-06：追加地图HTML可视化已完成。report/maps.html内嵌五图30回合/1751帧；模板/样式/脚本独立编写，仅借鉴样例的交互用途。Chromium桌面/390px窄屏、全部记录选择、播放/拖动、资源计数、图节点、单位检查、离线和下载均有实际验证；证据results/visualization/acceptance.json。未重跑游戏，不扩展阶段授权。

### 地图HTML查看器

- 打开/分享：report/maps.html（约1.9MB单文件），可直接用现代浏览器本地打开，无需Python服务器、SC2或联网。GitHub源码页不直接运行HTML，下载该文件后打开即可。
- 交互：五图选择、两种脚本与各三回合、播放/暂停/单帧/拖动/关键事件跳转、图层开关、单位坐标与生命、估计计划/预算、PlanGraph/Petri节点说明、源码/数据下载。
- 重建：`/bin/bash -lc 'source env/activate-sc2.sh; python tools/build_map_viewer.py'`。只读取既有证据，输出report/maps.html及results/visualization/build.json；不启动游戏/模型/训练。
- 验收及截图：results/visualization/acceptance.json、desktop.png、mobile.png。已实测Chromium和仿真窄视口，不声称每种浏览器或实体手机均测试。

2026-12-06 G4执行检查点：M01全链路及Q04/Q06/Q10答案完成；新增独立真实遥测6局/503帧，发现12帧内部与估计不等，已保存具体时序/知识边界，未篡改旧证据。文法、语义/Pattern、Petri和材料复核四个独立工作包进行中；⑤⑥尚未启动，等待G4完整独立审查验收。
