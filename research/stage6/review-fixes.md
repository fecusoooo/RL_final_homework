# G6主实验前审查修正

原独立报告`review-learning.md`和`review-scenes.md`的incorrect判定原样保留。以下是Main的修正/验证记录，不替代非作者跟进，也不构成G6总验收。主矩阵和M05仍未执行。

| 项目 | 实际修正 | 窄验证与边界 |
|---|---|---|
| LR1：sample_latest环绕退回uniform | 正常训练仍均匀；最后截断更新用明确最近四个槽位，连续区间保留view，环绕显式取模。按最短非终态真实horizon裁剪。 | 真实ReplayBuffer/EpisodeBatch在31/32/33/34/35及63–67次插入共10处均包含最新轨迹。真实TD-lambda混合长度[6,2,3,4]裁剪到4；非终态末步target5.5，真实终态target1，padding loss mask为0。 |
| LR2：leader异常退出遗漏引擎子进程 | 每次退出都检查本次新建Linux session/process group的活成员，TERM后必要时KILL；不只等leader。剩余未知/活进程则停止启动新任务，真实exit code与完整cleanup分别记录。 | 真实OS父进程exit7，留下忽略SIGTERM的同组子进程；观察到TERM→KILL，无剩余活成员。未向其他组发送信号。不是SC2崩溃试验，不外推到主动逃逸session的任意程序。 |
| LR3：release可错认M02为M01 | 训练前核对完整冻结job配置；checkpoint记录实际map/source/spec/manifest及完整配置身份。release核对完成主矩阵的SHA、全部job、实际checkpoint路径、config SHA与完整配置，而非相信release标签。 | 临时合同fixture围绕原pilot真实模型字节，拒绝错误实际地图、spec、完整配置、完成job对应路径和缺模型集合；fixture已删除，原模型SHA不变。它不是一次新训练或正式release。 |
| LR4：正向release不限制eval seed/count | M05和时距评测在构建环境前核对完整派生配置，包括实际模型seed对应的20500/30100 offset与32/16回合；script固定完整配置/仅M05，oracle固定登记seed。 | 正向纯元数据消费者fixture通过，错误开发seed、缩成1局分别拒绝；未调用环境，也没有新M05观察。真实正向SC2支路仍待完整主模型集合。 |
| Main-SIGINT：摘要exit0与process=-2不一致 | 捕获KeyboardInterrupt并明确interrupted/130，保留完整finally清理与异常记录。 | 相同真实CLI/Mixer Size后SIGINT：原process=-2、summary running/0；修后process=130、summary interrupted/130。两次均0已观察环境/优化步，原反例未重跑或覆盖。 |
| SR1：共现与先后混称 | 只改解释：M04 random条件共同出现3/12，而真实离岗后首次接触2/12。 | 依据既存episode1 step51先伤real、step56才离岗。原aggregate定义/数值、raw帧及回放均不改，无新游戏。 |

## 实际执行

- `python -B tools/check_stage6_contracts.py --output results/stage6/review-fixes/run01`：exit0，2.779秒，10个环绕边界、混合bootstrap、真实进程组、9个拒绝case及3个正向纯合同fixture通过。完整命令/源码快照/输入/输出/上游Tensor复制warning保留；不 suppress 该warning、不改上游learner。
- `results/stage6/interruption/{before,after}-execution.json`：实际CLI、SIGINT、进程退出和摘要字段；修后1.108秒。不是失败对局或额外训练种子。
- 临时合同fixture已删除；`results/stage6/review-fixes/run01/temporary-fixture-inputs.json`明确标为测试输入记录，路径不可当真实release。正式`results/stage6/heldout-release.json`未签发。

## 预执行版本修订

`configs/stage6/main-v1.json`未执行且不覆盖。`main-v2.json`只更换修正实现的SHA、增加job/矩阵来源与可执行seed offset字段；60个job逐项相同，地图/48000步/三种子/因素/epsilon/优化器/评测次数均未变。修正是让实现满足原先声明的方法，不宣称错误实现与正确实现的数值结果等价。未来比较统一使用v2，不拼接不同实现挑胜者。

## 收尾阶段追加闭合

独立跟进`review-learning-followup.md`已关闭LR1–LR4，另指出finally中的分析/哈希不在原catch范围。Main扩展整个持久化边界，保存失败前原摘要/索引快照；失败索引不冒充完整。`interruption/finalization-execution.json`记录一次真实4局/2400步eval后的artifact_index SIGINT：process/raw/curated均130/interrupted，checkpoint不变、无活的自有进程，analysis实际输入SHA仍对应保存的原摘要。该4局只作生命周期验证，不并入primary结果。v3只更新此实现，v1/v2未执行且保留；Main据此完成pre-main门禁，G6仍待主矩阵/留出/综合审查。
