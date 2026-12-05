# 实验与执行记录

最后维护：2026-12-05。**正式实验数：0；项目测试、DSL 解析/检查/编译/打包、fake 运行、真实 SC2、RL 训练及真实 LLM 调用均未执行。** 本轮只有资料读取、只读盘点及成果仓库/文档管理。README 和论文的数字不属于这里的实验结果。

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
