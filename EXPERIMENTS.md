# 实验与执行记录

最后维护：2026-12-07。原五图/30局及所有历史失败冻结保留；G4/G5/G6及内部综合审查已验收，保存推送收尾后停止。脚本、模拟、输入重放和真实RL分开计数；不追加实验，不进入⑦正式整理。

计划中的实验方案见 TASKS.md；本文件只把实际执行的操作写入“已执行”，预注册模板不代表运行成功。

## 1. ENV-001：原始仓库与目录盘点

- 类型：OBS，只读检查；不是算法实验。
- 时间：2026-12-05，本轮首个命令显示 `2026-12-05T16:07:24+08:00`。
- cwd：`/home/dyt/RL_hw`。
- 实际命令：

```bash
pwd
date -Iseconds
ls -la
for repo in StratagemDSL-RL StratagemDSL-MARL LLM-PySC2; do
  git -C "$repo" status --short --branch
  git -C "$repo" rev-parse HEAD
  git -C "$repo" remote -v
done
git rev-parse --show-toplevel
command -v python python3 uv conda pip nvidia-smi gh pdftotext
uname -a
git ls-remote https://github.com/fecusoooo/RL_final_homework.git
```

结果：三个原始仓库初始均无已修改/未跟踪文件输出；分支与 SHA 见 FINDINGS.md 的基线表。最初工作目录受父级 `/home/dyt` 仓库覆盖，因此后续单独建立本项目根级 `.git`。远端 `ls-remote` 成功但未返回 refs，不能据此证明写权限。命令组退出码 0；组内各查询未单独捕获退出码，不把最终码泛化为所有子命令的状态。

## 2. ENV-002：活动环境与硬件只读盘点

类型：OBS。cwd 同 ENV-001；未导入第三方项目、未占用 GPU 做计算、未安装包。

实际命令包括：

```bash
python --version
conda env list --json
python - <<'PY'
import importlib.metadata as m
import json
packages = ['lark', 'antlr4-python3-runtime', 'pydantic', 'pytest', 'snakes',
            'pysc2', 's2clientprotocol', 'protobuf', 'smac', 'torch', 'numpy',
            'openai', 'anthropic', 'stratagemdsl']
for p in packages:
    try:
        print(p + '==' + m.version(p))
    except m.PackageNotFoundError:
        print(p + ': not installed in active Python')
PY
lscpu
free -h
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
df -h .
du -sh StratagemDSL-RL StratagemDSL-MARL LLM-PySC2 reference
printf 'SC2PATH=%s\n' "${SC2PATH:-<unset>}"
for p in "${SC2PATH:-/nonexistent-sc2-path}" "$HOME/StarCraftII" /opt/StarCraftII /usr/local/StarCraftII; do
  if [ -e "$p" ]; then ls -ld "$p"; ls "$p"; else printf 'not found: %s\n' "$p"; fi
done
command -v dot java antlr4
gh auth status
git var GIT_AUTHOR_IDENT
```

### 观察结果

| 项目 | 本次实际输出/观察 |
| --- | --- |
| OS / 架构 | Linux 6.5.0-45-generic，x86_64 |
| CPU | Intel Core i7-13700K，24 逻辑 CPU、16 核 |
| 内存 | 62 GiB 总量，约 45 GiB available（瞬时值） |
| GPU | NVIDIA GeForce RTX 4090；24564 MiB；驱动 535.183.01 |
| 当前 Python | `/home/dyt/miniconda3/bin/python`，3.13.13；conda base 活动 |
| 被查询且存在的包 | pydantic 2.13.2；numpy 2.5.3 |
| 当前 Python 未安装的被查询包 | lark、antlr4-python3-runtime、pytest、snakes、pysc2、s2clientprotocol、protobuf、smac、torch、openai、anthropic、stratagemdsl |
| 文件系统 | 763 G 总量，679 G 已用，81 G 可用，90% 使用率（df -h 原始显示） |
| 四个材料目录占用 | StratagemDSL-RL 54 M；StratagemDSL-MARL 368 K；LLM-PySC2 127 M；reference 32 M |
| 工具 | Python、conda、pip、nvidia-smi、gh、pdftotext 可定位；java 为 `/usr/bin/java`；未定位 dot、antlr4、uv |
| SC2 | `SC2PATH` 未设置；`~/StarCraftII`、`/opt/StarCraftII`、`/usr/local/StarCraftII` 未找到 |
| GitHub CLI | `You are not logged into any GitHub hosts. Run gh auth login to authenticate.` |
| Git 作者配置 | 能取得有效作者标识；未修改身份配置 |

边界：没有测试 CUDA/PyTorch 可用性或 GPU 吞吐；没有逐个激活其他 conda 环境；没有全盘搜索 SC2；没有验证任何 dependency resolution。`gh` 未登录与 Git 凭据是不同机制。命令组退出码 0 来自最后命令，不能掩盖 `gh auth status` 的失败/未登录输出。公开记录省略其他项目环境的路径与作者邮件，不包含凭据。

## 3. ENV-003：资料完整性与资产计数

类型：OBS。实际命令：

```bash
sha256sum reference/*
find StratagemDSL-RL/assets/base_maps -maxdepth 1 -type f -name '*.SC2Map' | wc -l
ls StratagemDSL-RL/examples/learning
ls StratagemDSL-RL/vendor
pdfinfo 'reference/SMAC-AST论文（参考文献）.pdf'
pdfinfo 'reference/HLSMAC论文（参考文献）(1).pdf'
```

结果：39 张底图文件；学习样例 01–05；vendor 中有 galaxy_compiler、galaxy_checker 和 README。SMAC-AST PDF 为 48 页、6,577,513 bytes；HLSMAC PDF 为 37 页、25,372,323 bytes；均未加密。哈希和材料版本在 FINDINGS.md，避免重复维护。PDF 元数据不等于正式发表/录用证据。命令组退出码 0；仅计数、元数据读取，没有加载地图或执行 vendor 编译器。

## 4. ENV-004：源码导航服务检查

- 实际操作：向 `xd://lsp` 提交 `{"action":"status"}`。
- 结果：`No language servers configured for this project`。
- 影响：本轮只读源码导航使用目录、文件与精确文本定位；未启动服务器、安装插件或执行源码检查。

### READ-001：论文与参考 HTML 静态阅读

实际操作：文件阅读工具抽取两篇 PDF 正文；系统 `pdfinfo`、`pdftotext -layout` 及逐页 `pdftotext -f n -l n -layout` 核对页数/文本覆盖；Python 标准库 HTMLParser 与 JSON 解析参考 HTML 的正文、第840行内嵌数据，静态阅读后续渲染文本。只读子任务无仓库代码/页面脚本执行，无安装、联网模型调用或游戏运行。

结果：SMAC-AST 48页均有非空可提取文本，HLSMAC 37页逐页均非空。HLSMAC 全文按换页符初次分段得到67段，逐页核对发现第28页自身带额外换页符，故以PDF物理页37页为准；第28页图中文字还有编码损坏。两文全部可提取文本与参考HTML的实质内容已读，未做逐图视觉核验。研究摘要、章节/页码及版本差异已归入 FINDINGS.md，不保留机器抽取错误作为论文结论。

原始论文/HTML未改动；页数验证和静态材料解析不是项目测试，不增加正式实验计数。

## 5. VCS-001：建立独立成果仓库

实际命令：

```bash
git init -b main /home/dyt/RL_hw
git -C /home/dyt/RL_hw remote add origin https://github.com/fecusoooo/RL_final_homework.git
```

结果：`Initialized empty Git repository in /home/dyt/RL_hw/.git/`，退出码 0。原始三个嵌套仓库未改动。通过文件写入工具创建根 `.gitignore`，排除上游检出、参考作品、秘密配置和大型本地运行目录。

这是保存规划成果所需的版本管理，不是完成第①阶段环境配置；本轮 commit/push 的真实结果见 VCS-002。

## 6. 本轮失败、限制与未执行项

| 编号 | 已观察情况 | 状态/处理 |
| --- | --- | --- |
| LIMIT-01 | 活动 Python 缺项目主要依赖 | 只记录；当前授权不允许安装 |
| LIMIT-02 | 常用 SC2 路径不存在且 SC2PATH 未设 | 只记录；不升级为整机绝无游戏的断言 |
| LIMIT-03 | Graphviz dot 未在 PATH 定位 | 未生成任何 SVG；后续环境阶段处理 |
| LIMIT-04 | GitHub CLI未登录；HTTPS push超时45秒 | 未改用户凭据；现有SSH push成功，见VCS-002 |
| LIMIT-05 | LSP 未配置 | 已采用只读源码读取，不冒充语义导航结果 |

没有本项目编译失败、训练失败或胜率记录，因为本轮没有执行这些操作。参考材料里的失败必须记为 REF，不能混入本表。

## 7. 后续单次运行记录模板（未执行）

```text
ID / 状态 / 阶段授权：
开始/结束时间、cwd、解释器/环境：
目标/假设/预注册成功和失败标准：
完整命令（去密钥）：
引擎：offline / fake / sc2；oracle：
源码 SHA、补丁 SHA、地图/spec SHA、SC2 build：
训练框架/算法/配置、动作/观测、reward、termination、reset、fog、step_mul：
训练种子 / 独立评测种子 / checkpoint 选择规则：
设备、预算（环境步/墙钟/磁盘）、实际耗时与步数：
退出码、stderr、异常/超时/中断：
日志、逐局结果、回放、checkpoint 路径及 SHA-256：
原始结果 / 聚合命令 / 不确定性：
结论与边界、关联 FINDINGS 编号：
```

## 8. DOC-001：本轮规划文件验收

类型：文档一致性检查；不属于 RL/游戏/编译实验。cwd 为项目根目录，使用现有 Python 标准库，通过 stdin 执行一次，未创建测试文件、未安装工具、未运行任何仓库代码。

实际命令：

```bash
python - <<'PY'
from pathlib import Path
import re
root = Path('.')
names = ['AGENTS.md', 'TASKS.md', 'PROGRESS.md', 'FINDINGS.md', 'EXPERIMENTS.md']
docs = {name: (root / name).read_text(encoding='utf-8') for name in names}
for name, text in docs.items():
    assert text.startswith('# '), name
    assert '2026-12-05' in text, name
    assert sum(line.startswith('```') for line in text.splitlines()) % 2 == 0, name
    for target in re.findall(r'\]\(([^)]+\.md)\)', text):
        assert (root / target).is_file(), (name, target)
print('PASS: five UTF-8 project files, maintenance dates, fences and local document links')
plan = docs['TASKS.md']
assert len(re.findall(r'^## [2-8]\. 阶段', plan, re.M)) == 7
assert all(f'### G{i} 验收' in plan for i in range(1, 8))
assert '所有 G1–G7 当前均**未验收**' in plan
assert not re.search(r'^- \[x\] [2-7]\.\d', plan, re.M)
print('PASS: seven stage gates; no implementation task marked complete')
questions = {f'Q{i:02}' for i in range(1, 12)}
for name in ['TASKS.md', 'FINDINGS.md']:
    assert set(re.findall(r'^\| (Q\d{2})(?: | /)', docs[name], re.M)) == questions, name
assert set(re.findall(r'^\| (M\d{2}) ', plan, re.M)) == {f'M{i:02}' for i in range(1, 6)}
print('PASS: Q01-Q11 mapped in plan and findings; M01-M05 planned')
assert '正式实验数：0' in docs['EXPERIMENTS.md']
assert '未经用户明确授权购买 GPU 算力或调用付费 API' in docs['AGENTS.md']
assert '等待用户明确授权下一阶段' in docs['AGENTS.md']
assert '尚未构造或执行反例' in docs['FINDINGS.md']
assert 'G1 未验收' in docs['PROGRESS.md']
print('PASS: zero-experiment, no-paid-service and authorization boundaries retained')
paths = [
 'StratagemDSL-RL/src/stratagemdsl/pipeline.py',
 'StratagemDSL-RL/src/stratagemdsl/frontend/grammar/StratagemDSL.g4',
 'StratagemDSL-RL/src/stratagemdsl/frontend/grammar/StratagemDSL.lark',
 'StratagemDSL-RL/src/stratagemdsl/semantics/patterns/checker.py',
 'StratagemDSL-RL/src/stratagemdsl/net/snakes_bridge.py',
 'StratagemDSL-MARL/tools/strat2sc2te.py',
 'StratagemDSL-MARL/sc2_tactics/stratagem/conditions.py',
 'LLM-PySC2/docs/STRATAGEM_BRIDGE.md',
 'reference/questons.md',
 'reference/SMAC-AST论文（参考文献）.pdf',
 'reference/HLSMAC论文（参考文献）(1).pdf',
 'reference/探索分享(2).html',
]
assert all((root / path).is_file() for path in paths)
print('PASS: twelve key source and reference paths resolve')
ignored = (root / '.gitignore').read_text().splitlines()
assert all(f'/{p}/' in ignored for p in ['StratagemDSL-RL', 'StratagemDSL-MARL', 'LLM-PySC2', 'reference'])
assert set(p.name for p in root.iterdir() if p.is_file()) == set(names + ['.gitignore'])
print('PASS: only five requested documents plus .gitignore at project root')
print('DOCUMENT_ACCEPTANCE: 6/6 groups passed; no repository code or experiment executed')
PY
```

实际输出六行 PASS，最终为 `DOCUMENT_ACCEPTANCE: 6/6 groups passed; no repository code or experiment executed`；退出码0。该检查验证文档契约和引用路径，不验证论文数字、源码运行正确性或 Git 写权限。后续仅补记验收与版本保存状态，未重跑项目检查。

## 9. VCS-002：本轮选择性提交与推送

首次通过 `commit.draft(repo='/home/dyt/RL_hw')` 选择五文件和 `.gitignore`，再调用 `draft.commit(...)`，返回 `git commit: committer identity is not configured`，未生成提交。诊断命令为 `git config --show-origin --get-regexp '^(user|author|committer)\.(name|email)$'` 并只读取四个 GIT_AUTHOR/COMMITTER 身份环境变量：全局仅设 email，四变量均未设。ENV-002 的 `git var GIT_AUTHOR_IDENT` 能给出作者，不等于选择性提交工具认可完整身份配置。

使用 ENV-002 已解析出的姓名 `Yutong Ding`，仅在本项目 `.git/config` 增加 `[user] name`，沿用已有全局 email；未更改用户全局配置，未虚构身份、读取令牌或设置认证。

重新通过选择性提交工具提交成功：`55f08ec6ea37418ae32033bcf51a85df98fae75d`，主题 `docs: establish reproducible RL coursework plan`。仅六个文件：五份项目文档和 `.gitignore`；工具返回没有剩余已选改动，也没有用户文件被纳入。

实际 HTTPS 推送：

```bash
GIT_TERMINAL_PROMPT=0 git -c credential.interactive=false push -u origin main
```

结果：45秒超时，无认证/网络诊断输出；不能断言一定是凭据错误，也不能声称这次推送成功。未重复无条件重试，改试同一GitHub仓库的现有SSH身份：

```bash
GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ConnectionAttempts=1' git push git@github.com:fecusoooo/RL_final_homework.git main:main
```

结果：6.41秒成功，返回 `To github.com:fecusoooo/RL_final_homework.git` 和 `* [new branch] main -> main`。未交互登录、未读取/打印密钥、未放宽主机校验、未 force-push。后续仅在本项目 `.git/config` 设置 origin 的 SSH pushurl 及 main 的远端跟踪关系，HTTPS fetch URL不变。

本节与五文件维护状态随收尾文档提交保存；首份规划提交的远端成功已有上述输出证据，收尾提交号由Git历史给出，最终推送结果以本轮终端交付记录为准。

## 本轮维护记录

2026-12-05：完成 ENV-001–004、READ-001、VCS-001–002 和 DOC-001；文档验收6/6检查组通过，规划提交已通过SSH推送。首次提交失败与HTTPS超时均保留。正式实验为零；本轮停止，不进入环境配置或实现。

## 10. 执行批次 S123：授权与预注册

用户明确授权连续完成阶段①②③，中间不等待命令，阶段③后停止。本批次先配置独立检出/隔离环境及官方SC2；环境/游戏工具日志保留 `results/stage1/`，单案例证据保留 `results/stage2/`，五图及场景证据保留 `results/stage3/`。重型游戏/模型/依赖留本地忽略目录。禁止付费服务，不运行正式RL训练。

S1-SETUP（进行中）：固定三仓库基线，在 `work/repos/` 克隆独立分支；独立Python3.10环境；免费官方SC2与原生库；锁定额外SMAC/sc2te/训练框架来源。成功标准为实际CLI/import/原生库/SC2最小启动，并保存可复现配置；失败保留日志，不能用已有base冒充新环境。

### S1-001：独立源码和Python环境（已执行）

- `git clone --no-hardlinks --no-checkout <原始目录> work/repos/<仓库>`，再切到 `course/stages-1-3 <固定SHA>`：三个核心仓库成功；另获取SMAC、sc2te_env、pymarl2并固定SHA，见 `env/upstreams.json` 和 `results/stage1/{source-checkouts,external-checkouts}.log`。未写原始仓库。
- `conda create -y -p "$PWD/.conda/sc2" --override-channels -c conda-forge python=3.10 pip 'setuptools<81' graphviz`：成功，实际Python3.10.22；日志 `results/stage1/conda-sc2.log`。
- `source env/activate-sc2.sh` 后执行 `python -m pip install --report env/sc2-install-report.json -r env/sc2-requirements.in -e './work/repos/StratagemDSL-RL[net]' ./work/repos/smac`，接着运行MARL安装器 `--sc2te ./work/repos/sc2te_env --link`，以及CPU版 `torch==2.5.1+cpu` 安装：成功，完整日志 `results/stage1/pip-sc2.log`。未使用GPU训练或修改base。
- 最小环境验证：`strat --version` 返回0.6.0；`dot -V` 返回14.1.2；`pip check` 无冲突；StormLib经ctypes实际加载；StratagemTacticsEnv成功导入；Graphviz真实输出SVG。实际解释器、各包版本和模块路径保存在 `env/sc2-environment.json`，日志 `results/stage1/environment-smoke.log`。
- Galaxy后端当前实际可用galaxycc；plaxtony未安装，不将其计入双后端验证。两DSL解析器已安装，案例解析在阶段②执行。

### S1-002：PyMARL2命令行兼容性（初次失败）

命令 `python work/repos/pymarl2/src/main.py --config=qmix --env-config=sc2 --help` 退出1：`TypeError: load() missing 1 required positional argument: 'Loader'`，源码main.py:90，日志 `results/stage1/pymarl-help-initial.log`。此命令不训练。源码还使用Python3.10已移除的collections.Mapping；仅在独立工作副本改为safe_load与collections.abc.Mapping，并接入已有MARL环境注册。修复验证待后续实际输出记录；这是必要环境兼容改动，不属于已完成阶段⑤原创研究。

本轮启动时GPU已有较高利用率，因此环境验证和本地模型优先CPU；S1阶段不安装CUDA训练栈、不抢占现有GPU任务。SC2运行时及独立LLM环境由并行安装任务处理中。

S1-002后续：修复后首次命令把 `--help` 与 Sacred 的 `with` 混用，退出1并给出Usage，见 `results/stage1/pymarl-help-fixed.log`；这是命令参数错误，未当成成功。改用合法非训练命令 `python work/repos/pymarl2/src/main.py --config=qmix --env-config=sc2te_strat print_config with env_args.map_name=stage1_validation use_cuda=False` 后退出0，确认配置组合、sc2te_strat注册、scalar reward、SC2 4.10与CPU设置；日志 `results/stage1/pymarl-config-fixed.log`。该输出里的t_max仅是未执行的算法默认值，未启动任何训练。

随后成功导出 `env/sc2-requirements.lock.txt`、`env/sc2-conda-explicit.txt`，并执行 `python tools/prepare_sources.py`，六个现有固定基线均以KEEP保留，未改其已有工作内容；日志 `results/stage1/source-reconstruction-keep.log`。

S1-003重建验证：向临时目录再次从GitHub克隆pymarl2的尝试在120秒超时，仅输出Cloning，日志 `results/stage1/clean-reconstruction.log`。保留网络失败，不将其计为重建通过；改用已下载的同一Git对象缓存，在新的临时检出中切回固定上游SHA再应用根补丁，仍需实际配置命令成功和第二次幂等调用后才验收。

S1-003后续已通过：新临时检出使用本地Git对象缓存，但明确切回未修改上游 `8ccac7c5aa` 后应用已保存补丁，实际print_config退出0；第二次调用输出KEEP PATCH，确认幂等。日志 `results/stage1/clean-reconstruction-local.log` 末行为 `CLEAN_RECONSTRUCTION_OK`。这证明固定源码+补丁的本地重建，不把此前网络克隆失败改写为成功；临时目录已清理。

### S1-004：官方SC2与本地LLM环境（已执行）

官方SC2 4.10归档4,115,224,017字节，完整ZIP CRC通过；Base75689动态库无缺失，唯一无游戏WebSocket探针1.403秒成功，随后SIGTERM清理（-15不是失败）。完整来源、命令、哈希及最终路径见env/sc2-runtime.json；原探针路径因工具BASH_SOURCE问题误落父目录，已按记录迁回，未重复握手。游戏/地图仍未验证。

LLM环境最终为项目`.conda/llm`，10项imports均成功且路径隔离；本地Qwen真实smoke输入49 tokens、输出17 tokens，生成5.148秒、总计7.057秒，CPU8线程，无GPU和远端推理。原始响应在results/stage1/llm-smoke.json，模型与环境锁见env/llm-*。保留HF直连超时、镜像429和环境路径恢复记录；不把离线脚本当LLM。

### S1-005：阶段①验收

G1通过，七项证据条目见results/stage1/acceptance.json。主环境从新隔离prefix实际安装，源码补丁另在干净临时检出验证；未声称再完整重装第二套主环境。可选plaxtony未安装；所有库/CLI/模型/启动检查均有真实输出。`/bin/bash -n`检查主环境安装/激活脚本通过。环境checkpoint86f26cd2a4已推送，阶段最终成果按选择性提交保存；按用户授权直接进入②。

### S2预注册（尚未执行）

主案例为原始01_event_redeploy.strat的明确标注教程副本，底图sdjx_te；保存双AST、strict诊断、Petri/PNML/SNAKES、Galaxy/XML/MPQ读回与接口导出。真实SC2使用step_mul=8、difficulty=1、seed=11、非oracle计划基线，连续3局并保存回放/逐步事件/新tag。另用LLM-PySC2的offline脚本验证任务包，明确非LLM推理。无训练；每次失败保留，不能关闭strict或改用fake来通过真机验收。

### S2-001：教程编译与真实MARL三局（已执行）

教程副本来源/哈希见cases/tutorial/source.json，非原创图。主链产物位于results/stage2/compiler/，parse/check/lower/compile/pack全部passed，零diagnostics；galaxycc与StormLib实际执行，map SHA256为54ccc4f4ca7eb07a967f08e6db6777ef088785ccb95fafddec1112b2c603bb1d。父侧并行导出到marl_input也实际成功，保留为独立重复构建记录，不覆盖主链。

实际命令：`source env/activate-sc2.sh; python tools/run_scene.py results/stage2/marl/01_event_redeploy/01_event_redeploy.sc2te.json --output results/stage2/marl_run/plan-attempt01 --policy plan --episodes 3 --seed 11`。

实际SC2为4.10.0.75689；4个智能体、13动作、obs73、state108；三局均failure，步数57/57/58，timeout0、restarts0；回合起点game_loop为0/458/916，后两次初始tag与前局无交集，初始槽位每次恢复4 Marines、3 Zealots、1 Nexus。共保存3份SC2Replay、steps/episodes JSONL及真实raw观测位置图。正总回报分别约1.130/1.561/1.123，不代表胜利；未改教程制造胜局。summary状态completed、进程退出0说明流程完成，不表示策略有效。

日志results/stage2/marl-plan-attempt01.log；结构化证据results/stage2/marl_run/plan-attempt01/summary.json。计划标识/转移是adapter估计，原始单位和订单来自真实SC2；常规刷兵模式的每份回放累计包含保存前整局游戏，用记录的game_loop范围区分回合。关闭时SC2输出了WebSocket清理消息，未出现Python运行失败；原日志保留。

### S2-002：保存回放的真实引擎回读

首次独立Python回读脚本在SC2启动前报absl.flags.UnparsedFlagAccessError（尚未初始化FLAGS），见results/stage2/replay-playback.log。阅读run_configs.get前置条件后明确flags.FLAGS初始化，第二次真实SC2成功加载首局已保存回放并从loop0步进到8，观测8个raw单位；回放记录总长456 loops、版本4.10.0.75689。证据results/stage2/replay-playback.json及replay-playback-fixed.log，退出0。它证明保存回放可被真实引擎加载/步进，不等于又跑了一个策略回合，原始失败未覆盖。

运行时可观测性边界：本次玩家1的raw观测中敌方orders字段为空，不能由此推断敌军没有执行指令。保留位置/血量/入区轨迹；estimated_plan_fired不是读取游戏内部marking。后续计策验证以实际事件与状态为依据，不伪称已直接观测敌方内部命令。

### S2-003：LLM-PySC2真实支路（已执行）

非oracle的gameover任务包实际导出并通过契约检查；真实SC2 4.10/Base75689、offline脚本客户端、intents、step_mul8，最终一局由SC2 player_result明确给出Defeat，loop465（20.8游戏秒），非timeout/fake。保存67帧、Move_minimap/Attack_screen等真实动作、0个协议动作错误、回放与完整日志；脚本客户端查询15次不等于15次真实LLM调用，网络模型及付费调用均为0。

首次运行遗漏STORMLIB_PATH，在真实游戏join后失败，保留real-attempt-01；第二次使用现有激活脚本，real-attempt-02完成且finally关闭SC2，未改R1/R2/R3源码或依赖。契约、精确命令和路径见results/stage2/llm_bridge/acceptance.json、bundle-contract.json、environment-after.json。

协议区别明确记录：该独立支路使用seed42和9个fast-setup loops；MARL主线使用seed11且为刷兵模式。因此此处只验证两种接口，不将二者时长/输赢当成配对的算法性能比较。G2尚待编译动态跟踪/网与pattern证据整合，不因单个支路完成提前进入③。

### S2-004：编译动态追踪与阶段验收

CaseTrace已完成双AST、strict、五阶段动态断点与调用类型、完整编译打包、PNML读回、SNAKES5对5、SVG实际查看及oracle-only-lower对照；主索引results/stage2/trace/summary.json。03 Feint三条witness通过，独立ghost actor负例实际exit1/T001/T061。采集器两次自身错误（标识顺序未规范化、把force当Force）及正确修复、续跑边界保留在harness_recovery.json；未重复打包或修改上游源码。

G2验收通过，汇总results/stage2/acceptance.json。四个真实脚本对局、一次真实回放回读；0场训练、0次付费调用。Bridge公开证据的56个文本文件做过凭据字段检查，未发现命中的待审值；此检查不是全仓库安全审计。保存后按授权进入③，不等待用户。

## 11. 阶段③：原创地图执行批次

S3设计与工程验证契约在首个原创地图运行前写入maps/designs.json。统一6个己方单位（两Medivac+四Marine）、6 Stalker守军、假Nexus/真Pylon、四个命名区域；成功为真目标物理摧毁、失败为主力全灭。非oracle、fog=false、seed11、step_mul8、limit600。每图计划脚本3局和仅main直攻real的3局对照；不是训练、不是算法无关必要性证明。M05仅做工程可用性检查并留作未来M01迁移，不进行学习或超参选择。

S3-001：实际mapinfo测量yqgz/gmzz/wwjz/adcc/dhls五个底图，profiles在results/stage3/terrain/。M01/M05锚点的地面/建筑footprint、spawn邻域和主力/守军目标连通性全部通过，结果anchor-candidates.json；这不替代真实寻路/碰撞验证。

S3-002（进行中）：主编码助手独立编写M01/M05，其他机制图由委派编码任务按共同接口独立设计。tools/build_map.py保留每版源快照与所有失败；M01 build_v01实际通过全部坐标/路线/strict/pattern/编译/打包及两类导出。为M01发起实际本地Qwen守卫变体生成，prompt和输入SHA在results/stage3/llm/M01/；输出经主助手审阅才可能采用，采用后必须新版本重建/真机验证。

S3-002初版实测：M01计划3/3胜、直攻0/3胜，M05计划3/3胜、直攻0/3胜，均真实SC2且restarts=0。M05真Pylon实际生成于(21,61)，与初始请求(22,60)有偏差；后续将源/coverage中心对齐实际位置并重验，原因只记实际差异，不猜测引擎内部根因。

S3-003实际模型回复：Qwen读取1064输入tokens，生成71 tokens，20.426秒；却额外要求诱敌前`count_in(defenders, defense_zone)==0`，违反允许谓词限制并形成“先撤离才下达撤离”的循环条件。原回答已拒绝原样采用；保存raw_candidate并发起独立真实运行验证。主助手只采纳count(defenders)==6，移除错误后置条件；M01/M05进入v02，其他最终图同步该正确子项。该过程是局部本地LLM辅助与编码助手修正，不是模型独立生成五张完整地图，也没有用户逐行人工审核。

S3-003坏候选已实测：raw_build的双解析、strict、Feint三witness、路线、编译/打包全部通过；raw_plan真实SC2一局600步timeout、reward0、所有14个任务单位仍存活，guard仍在defense_zone，估计转移列表为空。它是本模型输出/本场景/本脚本的实际反例，不据此证明所有策略不可赢。主助手修正版M01/M05的build_v02均通过，后续完整3+3真机结果见S3-004。

S3-004修正版真机通过：M01 v02计划3/3胜（109/109/108步）、直攻0/3胜；M05 v02计划3/3胜（76/76/75步）、直攻0/3胜。各条件连续三局正常重刷、无进程重启。新版本的两类地图/任务包均已重新生成，旧v01与坏模型候选完整保留；不拿旧版胜率替代新版验证。局部模型建议与主助手修订完成记录见llm/M01/review.json。

S3-005原始轨迹分析：`tools/analyze_scene.py`对M01/M05最终plan/direct四份日志执行，六个计划胜局均满足“六守军完整离开coverage后目标才首次受伤”，首击时主力4名存活；三个直攻对照各自均不满足且失败。M01首局入区/清空/首击/摧毁为16/47/75/109步，M05为10/25/43/76步，全部来自保存的raw坐标/生命而非内部marking。两图actual env_info关键字段及phase IDs精确相等，证据M01-M05-interface.json；不宣称迁移学习表现。源快照与当前源、构建与运行map SHA已匹配并生成各自acceptance.json。

S3-006 M02已交付：独立gmzz_te布局采用先集结再佯攻、分离R3主攻与R4/R5撤退路线；v01保留，最终v02严格构建及两类导出通过。实际计划3/3胜，直攻0/3胜；三局完整撤离/首击/摧毁步序为47/65/99、47/66/100、47/66/99，首击均六守军存活且coverage内为0、主力四名存活。保留Pylon请求55.5,55.5与实际56,56的偏差及完整轨迹，未用隐藏token胜负条件。source SHA405e87302d341634ca6b5210387d270f5370b6acf7ae1930759b366096743159；全部证据路径见maps/M02.design.json与M02/acceptance.json。

S3-007 M03最终v3已交付：两个不同Medivac分别提供独立入区信号；v2与v3覆盖相反顺序，最终三局relay step4先到、decoy step9后到，估计join仅推进一次；step19最终佯攻，step32完整撤离，Pylon于75/76/75步摧毁。v3计划3/3、直攻0/3，v2成功对照和全部构建版本保留，未训练。证据M03/acceptance.json、mechanism-evidence.json和maps/M03.design.json。

S3-008 M04最终v2已交付：v1坐标检查明确报main.spawn(73.5,48.5)位于void/blocked cell并退出，未启动游戏；v2使用(68.5,47.5)。计划3/3、直攻0/3，实际诱敌入区3/17/27、回程11/22/32；估计预算0..3，静态完整28状态、预算/信号上界3。保留P016_NONTERMINAL_DEAD_END（spent有意停留），不抑制警告。预算约束是计划进度与地图敌方响应约束，不作为任意智能体动作屏障或隐藏胜利判据。

S3-009最终统一验收：执行 `source env/activate-sc2.sh; python results/stage3/verify_delivery.py`，日志results/stage3/final-verification.log，退出0，输出 `G3_ACCEPTED`、maps=5、final_scripted_episodes=30、replays=30、interface=6/21/162/252。核对源快照、严格/已绑定pattern/net、两类导出、运行map/spec哈希、协议、逐步日志完整性、每份回放哈希与原始首击状态；不重新跑游戏或广泛测试。生成maps/manifest.json、results/stage3/summary.csv和acceptance.json。最终版本各计划3/3胜、直攻0/3胜；所有开发/失败样本另外保留，不混入最终30局。

## 12. 本轮最终停点

G1/G2/G3全部验收。三份原始仓库与参考材料保留；独立工作分支、环境锁、PyMARL2补丁、五图最终源/两类产物、真实日志/回放和局部模型原始输出均已保存。源码设计/审核由AI编码助手与委派任务执行，未声称用户人工逐行审阅。阶段性提交已多次推送，最终G3记录随本轮收尾提交保存；提交号以Git历史/交付消息为准，避免自引用。停止，不进入④–⑦，不运行正式训练或付费服务。

## 13. VIS-001：已有五图的HTML可视化（预登记）

目标：从G3最终manifest、对应地形和30局真实采样数据重建原创离线HTML查看器。成功判据：五图/plan-direct/三个回合可选择；播放、暂停、拖动与事件定位实际可用；原始位置/HP与估计计划状态明确区分，源码/证据可追溯；无远端脚本/CDN依赖；桌面及窄屏实际浏览器查看。不修改原始仓库、地图、G3原始数据，不运行游戏/训练/模型推理。输出、命令、数据摘要和浏览器证据完成后补记。

VIS-001执行完成：以`/bin/bash -lc 'source env/activate-sc2.sh; python tools/build_map_viewer.py'`构建，首版后仅调整窄屏标题换行与标注偏移并重建。最终report/maps.html为1,857,893 bytes，SHA256 599ba53610089d20eaca09094537ca07990c93b1e06541bda291203c87023acd；5图、10条策略运行、30回合、1751帧，10个原始trace输入SHA在results/visualization/build.json。

浏览器：使用独立headless Chromium打开file://页面，不借用用户现有标签。真实点击/选择/键盘操作覆盖全部30记录组合的终局；验证M04预算变化、播放/暂停/单步重绘、图节点/源码/警告。显示微调后，对最终包补验离线重载、390×844窄屏（scrollWidth=390）、实际鼠标拖动至M01 step60、图层开关、单位下拉和画布Pylon点击；桌面1440×1000和窄屏截图已保存。下载源码与冻结M04源的SHA均为b1e850d86b6bce742b806ccd34e3665b3450c6f96368880db14f82f08917e324；下载数据JSON含5图/30回合/1751帧。页面HTTP请求0、JS错误0。完整结果results/visualization/acceptance.json。

工具使用失败保留：检查参考页面时曾误把函数传给只接受选择器的browser.waitFor，得到“Browser selector must be a string; got a function”；随后先读取实际页面状态，再使用控件及tab.run内page.waitForFunction检查。未改参考页面或应用状态来伪造通过。参考仅用于了解播放/拖动用途，不作为本项目实验数据。

本轮没有新SC2、RL或模型推理调用，未修改任何G3源/原始轨迹/验收。只新增展示源、可重建工具、单文件HTML及浏览器证据；完成后保存并停止，不启动完整阶段⑦或其他后续阶段。

## 14. S456连续授权与预登记

2026-12-06：④源码探索→⑤基于真实发现修复→⑥真实RL及场景实验连续获授权；每阶段独立审查、验收、保存后自动继续，综合审查后停G6。原五图/30局/失败日志/查看器不覆盖，参考材料不上传。内部研究放research/，原始新结果放results/stage4至stage6。

S4预登记：固定R1/R2/R3和G3地图；M01编译动态追踪、双前端系统差分/边界/随机变异、Pattern与诊断负例、M03/M04形式网和生成Galaxy执行比较。小实验各自先保存协议/命令/seed；不以抽象VM替代SC2。必要新增仪表地图使用独立派生包，不改原始图。通过标准为Q01–Q11有源码和可复现证据、实际差异/未覆盖范围如实公开，独立复核；失败全部保留。

S5/S6此时尚未执行。训练规模待真实smoke吞吐后冻结，M05不进入训练/选择；禁止付费和无界任务。

### S4-001：M01链路与图产物（已执行）

`/bin/bash -lc 'source env/activate-sc2.sh; python tools/research_chain.py --output results/stage4/M01-chain'`，实际9.499秒、退出0；五阶段passed、80调用事件/11行断点；完整协议、stdout、MPQ读回及SVG在输出目录。Map SHA等于原G3 M01；没有覆盖原输出。PlanGraph/PetriNet SVG实际渲染查看；详见F21。

### S4-002：真实内部状态与估计对照（已执行）

逐图M01/M03/M04：`python tools/research_runtime.py build --map <Mxx> --output results/stage4/runtime/<Mxx>-build`，再`python tools/research_runtime.py run --build results/stage4/runtime/<Mxx>-build --output results/stage4/runtime/<Mxx>-run --episodes 2 --seed 406`；均在activate-sc2环境。每步先写protocol.json；6进程总墙钟20.50秒，所有退出0。三个派生map严格编译打包，6局真SC2，6份回放哈希可定位。

完整state比较503帧，491相等/12不等；内部状态在形式可达集合外0帧。每一不等保留，不以完成实验冒称完全等价。M01/M03/M04全网可达状态为7/15/18，脚本结果各2局success，非训练。外部intent结束后最多32loops观察尾部，另存且不计入503；原始图/30局/网页不改，详见F22。

S4中途VCS：通过选择性commit保存M01与遥测证据，提交8ceba379a0；`GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ConnectionAttempts=1' git push origin main`实际5.44秒成功。只选主助手已完成范围，未将其他进行中的研究或用户无关文件纳入。

S4-READ：独立材料任务重新读取P1全部48页、P2全部37页和H1正文/动态字段；85次逐页提取均退出0，四原文件SHA与冻结指纹相同。协议/命令/逐页stdout哈希与长度/stderr见results/stage4/references/；没有新增游戏/训练，图形未视觉核验。中文引用与阶段⑥12项协议约束见research/stage4/references/source_review.md。

### S4-003：双前端系统差分与中文注释（已执行）

`source env/activate-sc2.sh; python tools/research_grammar.py --seed 406 --mutations 1200 --budget-seconds 540 --output results/stage4/grammar/run01`，实际1414输入/1200变异、21.539秒、退出0。另`--followup --output results/stage4/grammar/followup01`完成12例机制保持的短反例，退出0；protocol、命令、stdout/stderr/exit-code、全部input/错误/AST均保存。首轮collector快照保留；ddmin可改变根因的限制及17个提取字符串中1个未完成helper片段明确登记，未删失败或作假样本。两份注释文法剥离新增注释后逐字节等于源；没有替换或重新生成compiler。

### S4-004：语义/Pattern/消费者研究（已执行）

`source env/activate-sc2.sh; python tools/research_semantics.py --output results/stage4/semantics/run01`，2.077秒、退出0，158输入/474 profiles、135诊断码/113触发，golden偏差0、采集异常0；全部案例输入hash、诊断、Pattern文本、部分fact graph与22个SRC码保留。目录渲染仅读已有记录，没有重复行为运行。主助手随后对全部已存结果做独立hash/矩阵/catalog计数核对，errors=[]；只读复核不是新增compiler或SC2实验。入口results/stage4/semantics/acceptance.json。

runtime独立审查已完成，无核心阻断；按RUNTIME-R1仅修改研究解释，将8 raw loops/step、观察器22.4换算与Galaxy c_timeGame明确分开，补明raw字段摘录及tail缺原资源整数，不补造旧数据、不重复成功游戏。

### S4-005：形式网/生成VM/PNML/SNAKES（已执行）

`python tools/research_net.py --output results/stage4/net/run01`执行当时20例/92配对行，exit0；地图额外随机/见证差分M03 143步、M04 145步，12次reset，差异0。随后run02仅`--case pnml_identifier_collision`，3行、exit0但真实PNML读弧错连；run03仅`--case plain_halt_collision`，2行、exit1，真实SNAKES ConstraintError。普通静态非strict检查无诊断；各轮协议/完整命令/输出/异常/源码hash在各目录，不用exit0替代语义一致性。

run03的旧summary漏计已写2行，保留原值与failure_classification；最后采集器修订后，主助手预登记并只执行run04相同单例验证改动过的记账路径（非重确认上游缺陷）：0.265秒，研究exit1符合预期，summary/文件都2行，本方plain集合已保存，上游异常仍1，wrapper验收exit0/passed=true。未重跑20例或原始SC2。原研究配对行97，记账复核另2行。

GrammarReview发现属性/绑定溢出未存重解析完整AST，已收窄文句为原AST+unparse+重解析指纹/primary，并具体注明参考FF/CR归属；不补造旧快照、不重跑差分。原审查incorrect结论作为历史保留，G4接受须依据修正后的证据声明。

### G4验收保存

全部十一问已交付；独立ChainReview、RuntimeReview、GrammarReview、NetReview及Main语义复核完成。文法保存范围、时基/原始摘录说明已修，net采集器记账仅作单例窄验证，未额外重跑成功实验。results/stage4/acceptance.json记录每问入口、审查处理、实际计数、失败和限制；G4通过后按连续授权进入⑤，正式RL仍0。

G4保存已执行：完整研究检查点ca1503748b及门禁/目录/审查提交34ce87b702通过选择性工具保存；普通SSH push返回8ceba37→34ce87b main成功。

## 15. S5研究协议（执行前登记）

results/stage5/protocol.json锁定两切片：PNML/辅助库所身份保真、明确死亡证据的计划观测。主终点是同输入consumer正确性，不预设学习收益；H01物理反例、H02完整时钟校准和其余语法合同另列未决，不冒称已修。SC2仅M01/M03/M04、seed406、最多12诊断回合/600秒/单进程，不碰M05或付费资源。`git -C work/repos/<R1,R2> switch -c course/stages-4-6`实际成功；原始顶层仓库不改。

### S5-METRICS：原30局的可复现物理/信号度量（已执行）

先登记results/stage5/metrics/protocol.json，随后将tools/analyze_scene.py原有CLI逻辑提取为可复用analyze_run，并增加非零reward频率、tracker事件计数、首击当时守军/主力状态约束的sampled_feint_chain_success、损失数与输入hash；不修改任何原日志。实际10次CLI输出到新metrics目录，M01 CLI/import结果相等，30局步数/回报逐局与原summary一致，五份plan证据各36个旧字段精确匹配，总耗时0.275秒。工具输出是已有RUN-SC2记录再分析，无新游戏/训练；M05仅重读已冻结工程记录，不用于选模型或调参。全部15个旧计划胜局满足明确定义采样链，15个直攻均不满足；直攻也分别有33/29/38/30/28个非零奖励步，不能把正奖励当成功。results/stage5/metrics/summary.json保留计数。

### S5-PNML：两命名缺陷修复与干净基线重建（已执行）

PnmlRepair在R1工作分支修复文档唯一ID/端点映射、重复ID明确拒绝、plain辅助状态/变体名避让全部原节点；旧合法用户名保留，不改Validator/五图/Galaxy。`python tools/research_pnml_fix.py --repo work/repos/StratagemDSL-RL --output results/stage5/pnml/run01 --pytest`实际消费者证据及pytest退出0，69 passed、SNAKES一条弃用warning无skip；NET-01普通/plain结构保真且6=6，NET-02保留halt.initial=1且2=2/可达done。原G4反例相同字节输入，旧失败未覆盖。

Main选择性提交R1三文件为9600d3f75d，导出patches/StratagemDSL-RL/0001-pnml-node-identity.patch。预登记后已从原始本地对象建立两个新固定基线检出（reconstruction-preparation.log）；对clean R1实际apply --check/apply，再用研究脚本--repo指向clean检出执行同一窄consumer/回归，二子进程均退出0，源路径由脚本断言。证据results/stage5/pnml/reconstruction/。这是patch重建要求的独立检出验证，不重复普通工作树测试；ObserverRepair其他未提交文件未纳入该commit或重建。

PNML切片独立审查完成：PnmlReview基于源码、精确输入/弧/状态集合、69项日志与--repo导入路径证据判correct/no blockers；它未重跑测试。因reviewer没有write/edit，Main按其最终输出原文代存research/stage5/review-pnml.md，独立作者归属不变。子验收results/stage5/pnml/acceptance.json；根检查点e328447ce1已推送，整体G5仍未验收。

SignalReview独立复核原30局/1751帧（1721环境步）和180个旧plan字段、R2→PyMARL真实消费链，判本切片correct/no blockers。reviewer工具无write/edit，Main原文代存research/stage5/review-signals.md。其只读对账的浮点sum末位与完整phase对象purpose差异已经原文解释，不将其说成新bug或笼统errors=[]。训练需另存reward分项/实际entered/obs-state-mask，并显式test_noise=0；当前默认训练worker不包含raw诊断字段，未把可导入分析器冒称训练证据已齐备。

### S5-OBSERVED-DEATH：真实死亡证据与相同输入对照（已执行）

ObserverRepair完成R1 Frame/观察器/PySC2适配及R2 reset/step传递；封闭完整roster用明确death tags判断空enemy全灭，count/count_in贯通，敌军消失不伪造unit_died，隐藏重见不制造enter，原optimistic行为保留。tests04实际19 passed/0.20秒；此前tests01缺intent、tests02缺priority、tests03缺first_wins的fixture失败和全部输出保留，未弱化断言。编排首次因外部bash无jq失败，未启动游戏；改Python标准库后继续。

M01/M03/M04各2回合真实SC2、seed406、termination=plan、上限600，串行3次启动，总墙钟16.514秒，6/6真实env.step成功终止。使用原有PlanFollower读取修改观察器，不是改了策略源码或训练。新frames.jsonl保存完整ResponseObservation base64/每帧hash和实际death tags；原始只读R1/R2和修改版分别独立进程消费同503输入，六终帧真实_outcome为None→1。不是原版独立控制的新对局，不声称原版新跑了600步超时。新数据仍11个内部/估计不等，4终帧observer早于内部poll；不拿12→11作效果统计、不补造旧G4 death字段。入口results/stage5/observer/summary.json。

### S5-CLEAN-OBSERVER：协调补丁和隔离重建（已执行）

Main发现tests的count=0/1参数与DSL count=2不一致，使overflow路径可能被更早的mismatch挡住；对齐fixture source、不改production/断言。预登记后仅执行`python -B -m pytest -q work/repos/StratagemDSL-MARL/tests/test_observed_death.py -k unknown_rosters`：6 passed、13 deselected、0.15秒，tests05保留。R1四文件提交248b69888b，R2四文件提交19c48063fc，根补丁顺序及SHA见env/upstreams.json与patches各README。

新固定基线两检出实际apply后，PYTHONPATH指向clean R1、测试文件指向clean R2，完整当前19项通过（0.25秒）；existing verifier新增replay-only --source-root与导入断言，三图503输入逐行等于已验证修改版，七模块路径均在clean下。总检查墙钟1.20秒，四子命令exit0，无新游戏/训练；记录reconstruction/{execution,summary}.json。旧实际工具快照af55fd44...保存在executed-runner.py，不用当前hash冒充旧脚本。两份观察器独立review未收齐，G5未验收。

### G5独立review与后续修正预登记

ObserverEvidenceReview完成独立protobuf/源码/回放解析，接受当前六局及503同输入consumer证据；ObserverCodeReview静态指出F1 R1部分隐藏区域假事件、F2 fake provider未迁移死亡通道，判incorrect。两报告原文落盘，既有真机成功不抵消集成问题。Main另选五个既有R1实际consumer回归在clean源码执行，5 passed/0.58秒（upstream-regressions/），说明这五条通过但没有覆盖F1/F2，未将其用于否认review。

results/stage5/observer-followup/protocol.json预登记F1/F2及相关R3 producer迁移，全部限定离线consumer验证/真实旧输入重放，不新增游戏或训练。新增共享PlanSim observed_deaths账本由实际模拟死亡/可观察性产生并于reset清空；各controller独立游标，不恢复消失推断。原始版本/失败/六局均保留。持久化EvidenceReview时曾有一次Python字符串引号SyntaxError，发生于cell解析阶段、未执行任何项目代码或写文件；已修正后原文保存。

### S5-F1：部分隐藏区域事件修复（已执行）

预登记在observer-followup/protocol.json。`python -B tools/research_region_memory.py --repo work/repos/StratagemDSL-RL --output results/stage5/observer-followup/regions-before --expect regression`实际确认初始observer补丁会因A隐藏/B仍可见而产生假leave，再因A同位置重见产生假enter并提前win；诊断exit0表示捕捉到已预期回归，不是旧实现正确。

Main将R1每成员最后region知识与当前可见regions摘要分离，明确死亡移除历史，未知敌军暂时缺失不当移动。相同输入SHA48b49342...的修后probe（regions-after）不再提前终止，真实移出/再次进入仍到win；0.171秒、exit0。新consumer回归加五个相关既有consumer共6项通过（0.68秒），日志regions-tests/；没有新SC2或训练。R1选择性提交c647cdb3cae3bef61cc0775eb828319f094d7ef6，根补丁0003-hidden-member-region-history.patch已导出。

会话恢复后依次重读五文件；eval kernel不存在，未假定旧变量保留。SimulatorEvidence/BridgeEvidence原任务为parked，history确认仅完成读取、无实现或验证；已通过agent消息恢复原任务，未重复创建新任务或覆盖其内容。

F1 clean重建：对已有固定基线R1+0001/0002实际apply --check/apply根0003，再执行research_region_memory.py --repo work/repos/stage5-clean/StratagemDSL-RL --output results/stage5/observer-followup/regions-clean --expect fixed，exit0、0.193秒、同输入SHA48b49342...，无提前win且真实移动仍完成计划。补丁SHA为27bd15122c774c39c34c1f7db1481d72e4d5ad70306ec036613bb6e4a60ac620，未重跑旧失败或真机。

### S5-F2：模拟死亡producer与fake传递（已执行）

SimulatorEvidence按observer-followup协议实现PlanSim真实模拟死亡账本/Frame区间和R2 observe独立游标，声明不从消失、转移owner或离开视野推断死亡。以未改动上游lesson04为输入（非原创），baseline01实际加载19c旧fake provider配当前相同producer/consumer，1 failed/4 deselected，真实kills=0而预期2；修后regression01为10 passed、100条依赖弃用warning、0.50秒，consumer kills=2。原命令、源码/输入快照、SHA、stdout/stderr及失败全保留。没有SC2、训练、模型调用。

R1选择性commit d57e06a38d1bf96d8053f056f4b5653501d9e07c，R2 commit13fe6400b6648f27679065869abe38d79ddbe201；根0004/0002补丁分别SHA2977b9f423c0650a21796946abe9e7e87afc91f5954285e95fbc187ddb8873a3、802d3b59cdbde93106ccce475919cdbe4b3c78c31e9ce1507a4dcb409ac9b482。Main在clean两检出apply后运行两份相同consumer测试，10 passed/100 warnings、0.57秒；完整warning内容保存reconstruction/stdout.log，未压掉异常、无skip。当前独立followup review未收齐。

BridgeEvidence报告.conda/llm无pytest，run01在import阶段失败且未运行consumer。Main准许只补装固定pytest及缺失测试依赖，要求不升级已存运行依赖、不重装源码wheel/不改base，先记录包清单/解析计划与安装日志；结果仍待该任务实际回传。该限制不影响其他已完成证据。

### S5-R3：标准桥接与fake provider迁移（已执行）

BridgeEvidence迁移standard runner→agent→Runtime的同响应dead_tags必需keyword，过滤Snapshot/幻象并在agent reset清身份/计划；fake独立游标读取PlanSim账本。run02在显式当前R1/src、R3 fork及.conda/llm下实际8 passed、1条skvideo弃用warning、16.89秒（总墙钟17.60秒），无SC2/模型/RL。确定性原生protobuf走真实Features/agent/PlanTracker，覆盖两不同death、重复/失踪/过滤、fast_setup两模式、同agent reset与fake多step/observe/restart；另三项既有bridge回归通过。run01缺pytest的导入失败保留。

安装前后清单经Main标准库差分，只有pytest9.1.1/iniconfig2.3.1/pluggy1.7.0/Pygments2.21.0/tomli2.5.0五项新增，changed={}、removed=[]。原llm运行锁不覆盖，测试增量另锁env/llm-test-requirements.lock.txt及llm-stage5-test-delta.json；没有重装源码wheel或改base。

R3六文件选择性提交ec7a707b70b3c9005aaa04decfabe6514488aa22，根补丁SHA2ae5797651cafe9a2923acd820738f58f97491c86b80fd0604d2e2cb85e732d8。新20a8f4de固定基线检出apply后，clean R1/R3 PYTHONPATH和llm解释器实际模块断言通过，同8项再次通过（15.65秒，总15.80秒），完整记录bridge/reconstruction/；没有新游戏。Main为非作者完成源码/consumer复核，结论见review-bridge.md，不冒称R3真实feature-layer试验。

RegionReview和SimulatorReview独立followup分别判correct并关闭F1/F2，无新增阻断；原incorrect审查和失败不改写，报告原文代存。最终组合的R1/R2旧真实503输入重放单独登记final-replay/protocol.json，完成后才批准G5总门禁。

### G5最终集成与门禁

F1/F2独立followup报告均correct，Main非作者R3review完成。按final-replay/protocol.json，在最终clean R1/R2源码重放M01/M03/M04既有完整真实输入，三个命令exit0，503行consumer/state全部等于先前修改版，模块导入来自clean；没有新增SC2或训练。G5总门禁results/stage5/acceptance.json已通过，保留所有原failed/incorrect记录。保存后自动进入⑥，先测真实优化与checkpoint吞吐，再冻结完整实验配置和预算。

## 16. S6真实训练与场景实验

G5保存：选择性提交a8d496bccd2f5772c7d5cb809196e085876838ed，普通SSH push实际返回79dad30→a8d496b main成功。此后才开始⑥实现，未向原始检出写入。

S6资源OBS：2026-12-07T01:34:35+08:00，`df -h .; free -h; nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv,noheader`与独立sc2 Python导入torch实际返回磁盘65G可用、内存41Gi available、4090仅332MiB/0%瞬时利用率；torch2.5.1+cpu、cuda_available=False、默认16线程。执行约束改为每任务4线程/1引擎、总并发2，不更换依赖或抢占GPU。

S6-PILOT执行前登记：results/stage6/pilot-protocol.json规定M01/QMIX/seed11/精确6000步、训练墙钟900秒、独立新进程seed11101四局、真实参数优化与保存加载；只测接口/吞吐，不据它声称收敛。正式矩阵预算尚未冻结，M05仍禁跑。S6-RECORDING-CONTRACT记录actual entered与battle/phase/terminal/scale/total；Main仅扩展R2诊断字段，不改奖励/动作/终止，验证将由真实pilot与脚本运行覆盖。

当前LSP references(env.py:step)实际返回No language server for .py，未强装服务；使用已读源码定位。LearningPilot/SceneExperiments在已划定文件内实现并执行各自预登记实验，结果尚待真实回传，不能预填通过。

### S6-PILOT：真实优化与独立恢复已执行

train-attempt01实际6000步/22次optimiser.step，22条loss/gradient均有限，actor哈希改变；SC2 4.10.0.75689。训练18败/6任务超时/1外部budget截断/0胜；rollout+reset+优化20.787096秒、288.640603步/秒，runner21.525122秒。最终batch4含315转移非终态截断，保留实际next state/mask并按上游TD-lambda终端初始化约束裁剪到horizon316；具体采样偏离在pilot.md，不冒称原stock runner。

eval-attempt01在启动游戏前因JSON tuple/list比较退出1，原失败/源码保留；canonical JSON比较修复后eval-attempt02新PID/seed11101/greedy/test_noise0，4局×600步全超时、0更新、actor和checkpoint全部SHA不变，9.669458秒。没有重训或挑选checkpoint。共8400次实际奖励分项重组、零非法action/技术restart，完整索引results/stage6/pilot/manifest.json。

### S6-SCENES与ORACLE：开发图已执行

SceneExperiments按preregistration执行105局、69streams、17073转移，379.554秒，27胜/66败/12超时；17073次重组最大误差0，无重启、重试或replay失败。原始轨迹/full protobuf/69回放238415570 bytes保留runs/stage6/scenes/attempt01，索引results/stage6/scenes/attempt01/。M04单次佯攻3/3物理成功、estimated signals仅1；M03单信号实际刺激并有限等候进攻仍3败；early_main9胜却严格链0；H05在M01/M04共6个错误目标高回报超时得到真机支持。独立review仍待回传。

Main按oracle/protocol另建四图并运行各seed401/409/419一个fresh-game：12局均成功，完整命令runs-execution.json；真实RemoteController step/observe正计数、actions/act/debug零，非学习。原图未改；其回报是明确注明的诊断重算，不是假称Env.step返回，不参与公平RL排名。总66.54秒。

### S6-CLEAN与存储校准：已执行

R2两文件选择性提交b3883656cb290807152bd456a7cdbbf14c284250，根0003补丁SHA3d472f73ad58d783e1aa7ec1ce352a3fede2987f037747c85a7387ee0b37c7bb。在已有独立固定基线+0001/0002上实际apply成功，再按reconstruction/run-code.txt运行clean R1/R2真实M01/seed501/plan：109步success，实际info_detail字段重组109次通过，phase奖励合计20，obs168/state252，模块均来自clean。命令、原始帧/回放/模块hash在reconstruction/；这是一局新非学习诊断，不混入105局或pilot。

存储校准按storage-protocol执行：原pilot steps131382126 bytes，独立gzip副本6235041 bytes，2.414秒；解压SHA精确等于原始450349a5...，原pilot不删除。先前gzip-only analyzer消费者3局全部指标/输入SHA相等、无新游戏。main-v1据实际吞吐与存储冻结60训练×48000步，四图各QMIX 2×2及VDN、三种子、每模型32独立评测；不是由M05或好成绩挑预算。主矩阵尚待独立正确性审查后运行。

S6-RELEASE-GATES实际5个CLI拒绝探针通过（3.67秒）：M05训练、新M05评测无release、M01时距扰动无release、M05脚本无release、M05 oracle构建无release均在环境/构建前拒绝。NN runner保留真实非零退出与0环境/优化步summary，脚本/oracle未创建输出目录；没有新M05观察或游戏。协议、完整命令/stdout/stderr在results/stage6/release-probes/，不是5场失败对局，也不是M05性能。

S6独立审查：LearningReview原判incorrect并提供四个具体消费者风险；报告research/stage6/review-learning.md。SceneReview实际解码17178条protobuf、核对105局/17073步/102438合法动作，复算59772个random动作及全部69场景+12oracle回放；仅指出文字时序过述，原report在review-scenes.md。Main按其step51首击/step56离岗证据改正文，不改无序aggregate、未重跑SC2。

S6-INTERRUPTION-PROVENANCE原反例已执行：相同实际pilot CLI在打印Mixer Size后收到真实SIGINT，process exit=-2，summary status=running/exit_code=0，已观察环境步/优化步均0，1.066秒。前版源码/输出/命令保留interruption/before*；这是本轮编排器缺陷，不冒称上游新发现。修后及四项review的窄消费者验证按review-fixes/protocol.json进行，不计作新学习实验或M05观察。

S6-REVIEW-FIXES run01：实际`python -B tools/check_stage6_contracts.py --output results/stage6/review-fixes/run01`退出0、2.779秒。真实ReplayBuffer/EpisodeBatch覆盖31–35、63–67插入的十个边界；混合长度[6,2,3,4]、horizon4下真实TD-lambda消费者在受控gamma=.9/Q=5 fixture给非终态末步5.5、真实终态1（主实验gamma=.99未改）。真实OS leader exit7后，其忽略TERM的同组子进程被KILL，无剩余活成员。围绕原pilot真实模型字节的临时纯合同fixture验证9拒绝路径/3正向合法合同；temp已删除、原模型SHA不变，未调用SC2或签发项目M05 release。原始输入、执行源码快照、stdout/stderr、唯一上游Tensor复制warning保留。

SIGINT修后实际同触发点CLI：process=130、summary interrupted/130，0已观察环境/优化步，1.108秒。原before反例不重跑。main-v2在v1未执行时创建，60个job、288万总训练步、种子、超参/因素、评测数量逐项未变；变化仅工程代码/来源约束和seed公式的可执行offset表示。旧v1与独立incorrect报告均保留，非作者跟进尚待回传。

独立LearningReview跟进明确关闭LR1–LR4，但指出finally的分析/哈希阶段仍会漏掉SIGINT；原文保存review-learning-followup.md。Main将整个持久化阶段纳入interrupt-aware边界，失败时保留原摘要/索引字节快照，写入interrupted/非零及显式incomplete索引。

S6-FINALIZATION-INTERRUPTION按协议实际运行一次：原pilot模型/seed11101新进程真实M01 eval4局、2400步、0优化；在artifact_index阶段真实SIGINT，actual process/raw/curated均130/interrupted。先前completed摘要原字节保留且SHA等于已生成analysis的实际输入，模型四文件不变，自有进程组无活成员。完整命令、stdout/stderr、阶段前后摘要和真实回放在interruption/finalization*；外层墙钟11.44秒。该诊断不合并进primary eval，未重训、未碰M05。

S6-GOAL-METRICS实际离线消费者0.074秒通过：既有M01 false_target的2000假目标伤害/零真目标接触被识别，真实成功plan未误标；pilot四回合Wilson上界0.489890836...、成功完成时间null。新指标读取真实HP/slot，外部budget截断不当作失败投机，未新增游戏。main-v3仅更新最终收尾实现SHA，所有60个job与比较预算不变；pre-main-acceptance只放行真实主实验，不是阶段⑥验收。

S6-MAIN-03已启动：先选择性提交并推送112808156247c1b28356b2151ef13add59307968（16afe19→1128081成功），再执行`/bin/bash -lc 'set -euo pipefail; source env/activate-sc2.sh; test ! -e results/stage6/main-v3-launch.log; python -u -B tools/run_stage6_matrix.py --protocol configs/stage6/main-v3.json --output results/stage6/main-v3 --runs runs/stage6/main-v3 2>&1 | tee results/stage6/main-v3-launch.log'`。后台bg_18；实际case/退出码/耗时等由各run和最终summary生成，尚未收到整批结果。不轮询、不重复启动，不提前发放M05 release。

S6-POSTPROCESS-FIXES执行前登记：results/stage6/postprocess-fixes/protocol.json。两份独立静态review的报告原样保存；仅修未冻结工具。验证计划为35-case删减/重复/缩水及真实旧report错贴seed/模型/raw来源的拒绝、原pilot数据构成的明确可视化fixture、真实OS父SIGINT取消（不启动SC2）。编辑验收器时一次旧行号误指函数声明被工具语法诊断立即指出，已重读正确位置并修复；当时未执行该源码或游戏。

S6-POSTPROCESS-FIXES run01实际exit0、11.007秒：35-case有效目录以及7个空/缺/重复/缩水/错seed拒绝，真实旧报告5个seed/map/factor/raw-dir/checkpoint错贴拒绝均通过。父SIGINT作用于真实OS进程控制，忽略INT的第一个孩子被监督清理，只启动1/4，另3个cancelled_not_started，返回130，无剩余活成员；没有SC2。输入、源码快照、命令和stdout/stderr在run01/。

首次打开真实PNG已见孤立点，但一行fixture的标题与legend重叠；原图保留。仅重跑plot CLI、同样实际pilot输入到plot-layout02，再打开PNG确认孤立点/缺失空白保留，标题无重叠。共24个seed-bin目录项，仅1项有24个真实完成episode，其余23项空，1个budget_truncated不进图；48k画布不表示pilot训练了48k。未重跑其他通过的消费者或游戏。

AnalysisReview与EvaluationReview跟进均返回correct/scoped closure，原文保存review-analysis-followup.md、review-evaluation-followup.md。前者实际查看最终PNG并闭合三项；后者核对真实OS record：仅os-case-0启动、child忽略INT后TERM退出-15、无活成员、后三case取消，不能外推本probe使用了KILL或SC2。post-main-tools-acceptance.json记录边界。检查点42ee6d82dafea0d533e308d4e68517241f8763b9普通SSH push实际成功（1128081→42ee6d8），未纳入仍变化的主运行结果。

S6-MAIN-03整批实际完成：60条job结果全部completed，最终status=completed/jobs=60/wall_seconds=7717.694287694991，外层7717.74秒。没有追加预算或按成绩重跑；具体科学指标尚待已登记分析输出。

S6-FROZEN-EVALUATION已启动：`source env/activate-sc2.sh; python -u -B tools/run_stage6_evaluation.py --protocol configs/stage6/main-v3.json --matrix results/stage6/main-v3 --output results/stage6/evaluation-v3 --runs runs/stage6/evaluation-v3 --release results/stage6/heldout-release.json`，tee至evaluation-v3-launch.log（bg_20）。该实际程序先核对完成矩阵/所有15个M01模型后发布release，再运行固定35-case，没有按成绩选择模型。

S6-ANALYSIS主数据与曲线生成同时启动（bg_21）：analyze_stage6_matrix指向完成main-v3，输出main-analysis-v3；成功后plot_stage6_curves输出curves-v3/bin6000。命令/退出码/耗时将保存在main-analysis-execution.json；当前不预填指标或绘图成功。

S6-MAIN-ARCHIVE：完成后目录实测1501文件/271072746 bytes（无单文件>10MB）；按main-curation-protocol生成完整每文件SHA/size/相对路径索引main-archive-index.json，实际0.183秒。全文bundle原地保留，只用.gitignore排除逐job train/evaluation目录与command原日志，公开matrix/config/command JSON、筛选统计曲线及完整索引；未删除或重写任何数据，不把271MB运行副本直接上传Git。

S6-FROZEN-EVALUATION整批实际完成：35/35case completed，1186.143997秒（外层1186.24）。官方release在真实全模型核对后生成，时间2026-12-07T00:46:52.039970+00:00，固定main-v3 SHA6dfb5c8c...、矩阵SHAaac9de4f...，全部15个M01 ID均列入。

S6统计已执行：主聚合714.909秒exit0，60runs/20groups/12配对行/23375训练episode行；真实曲线0.979秒exit0，480个seed-bin行，60budget截断不补零，PNG已实际打开。次级聚合63.78秒exit0，31学习评测runs/10组，原primary物理指标从raw/gzip精确重建；固定复评32局的actor、结局、步数、回报一致。

主统计实际2880000训练步/23195更新，训练2617胜/18482败/2216超时/60外截断；主评测230胜/371败/1319超时、严格链5、wrong-target198。上述跨异质条件合计仅记账。M05 33/480胜（104败/343超时），时距19/240胜（22败/199超时），复评32超时独列；详细所有seed在public JSON/CSV，不池化复评。

完整验收器首次exit1：仅输出路径folder.relative_to(ROOT)把relative CLI path与绝对ROOT混用，在第一个train的已执行检查后失败。原run-verification日志/退出码保留。仅加resolve、未改数据或断言，run-verification02实际exit0/3.85秒，151个学习run、288万训练步、全部模型与24脚本/3oracle控制合同通过；不是新游戏。

完成证据归并：129新脚本=33胜/74败/22超时，15oracle全物理胜/严格链9，60checkpoint及500个次级/分析文件共28438627 bytes完成索引，0.050秒。主公共投影60行478921 bytes、次级31行128122 bytes，仅省全文episode目标列表，原文件和SHA不改。全原始和所有失败继续留本地。

MainDataReview独立主数据审查完成，限定correct/置信0.97：实际120个不同Python进程（60train/60eval），主评测838864环境转移，主训练+评测共3718864奖励检查、3744159接口检查、25295episode起点；没有技术重启/非法动作。480曲线bin全部有真实观测，三训练seed等权SD与12配对对照一致。它没有再次反序列化所有模型/重解压全raw/解析每个回放，不能扩写审查范围。转存时read默认agent payload约300行后省略了尾部，已按raw范围补读并完整恢复§8/正确判定；工具问题已报告，未改review结论。

### S6-FINAL-REVIEWS与G6验收

按behavior-analysis-protocol，LearnedBehaviorReview只读核对真实greedy动作、HP/slot、奖励与终点：M04 baseline96胜及全部M04的225胜均先首伤后完整离岗；不是无decoy入区。四个预定错误目标第0局病例及其不合分类回合已复核，具体首击/摧毁/失败步数和全部八模型分布保存在research/stage6/review-learned-behavior-original.md。没有新增SC2、训练或测试，不把说明例当独立训练重复。

SecondaryDataReview核对全部35-case/31模型评测case、15来源模型与release时间顺序、480留出/240时距/32固定复评和24脚本/3oracle，限定correct。固定复评真实PID不同、actor/结局/步数/回报一致，decoded trace SHA一致而replay文件SHA不同。该review未重新解码全部raw；选定203.8MB M05 trace因reader64MB限制不可提取，使用该例已有episode/physical/archive证据及可读时距raw，不冒称缺失步骤已做。完整原文review-secondary-data.md。

IntegratedReview核对十一问/贡献/完整主次级结果与参考归属，限定correct、无新增阻断，原文research/review-456-independent.md。MainDataReview原文尾部已补齐；四份独立报告均按各自范围保留，Main只将有证据的行为解释和限制合入内部综合报告，不修改review原判定。

closure-protocol.json登记最终证据整合：不再运行已通过验收器或游戏，仅引用既有run-verification02的exit0（3.827755秒）、完整151-run合同与四份review，生成带证据文件SHA的G6总门禁。收尾文档编辑首次因最新快照未显示移动后行号而被工具拒绝，重新读取锚点后成功；未执行代码或改变数据。G6接受负结果与有界复现，不批准⑦，选择性提交/普通push实际结果另记。

S6-CLOSURE-DOCUMENT-CHECK实际执行：以`.conda/sc2/bin/python -B -`运行只读标准库文档/门禁核验（完整内联命令另存closure-document-check-command.txt），5组PASS、exit0、0.010256938636302948秒。核对G6九项要求和四份审查/前置门禁引用、acceptance指纹、主数据与既有run合同记账、独立次级/控制分母、维护文档和本地Markdown链接及G7未完成状态。结构化结果results/stage6/closure-document-check.json；未运行项目验收器、测试、游戏或训练。记录中的文档SHA指核验时文本，后加本维护/保存记录不伪称相同输入字节。

选择性提交边界：工具识别到review-learned-behavior.md在转存后被未归属改动重写；该工作区文件保留、不纳入本轮提交。已将agent完整210行原文另存review-learned-behavior-original.md（17165 bytes，SHA bf3519918643634d87cf161ac4ced46a610559f3c060103169009dc97cd7c86b），正式链接/验收绑定原文。复现表与时距解释按已完成证据更新，未改变实验。此前Main导出的R2 0003补丁SHA与已记载clean重建一致，作为已生成成果选择性纳入；不暂存其他未归属内容。

G6-VCS实际保存：选择性commit生成01a645327c，主题`research: accept bounded G6 experiments and independent reviews`，555个成果路径；没有运行git status/diff来重验源码。随后以`GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ConnectionAttempts=1' GIT_TERMINAL_PROMPT=0 git push origin main`普通推送，实际exit0、5.73524840734899秒，输出`a2eada8..01a6453 main -> main`。完整命令环境及stdout/stderr在results/stage6/g6-final-push-execution.json。本保存记录随收尾文档commit，最终推送输出另见交付终端；不为写回自引用提交号反复改门禁。

G6原文绑定实际交付：选择性工具基于并行已保存的01a645327c，仅提交剩余14行门禁来源/指纹变更为0a59541ebb（`docs: bind G6 acceptance to preserved reviewer original`）。随后实际普通SSH `git push origin main`返回01a6453..0a59541，exit0、5.24秒，未force-push。结构化回执results/stage6/gate-original-delivery.json；未重新运行实验、验收器或检查他人改动。本回执及保存注记随最后选择性收尾提交，不自引用其未来hash。
