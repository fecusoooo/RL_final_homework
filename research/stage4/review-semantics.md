# Q03/Q08/Q09独立复核

审查者：主助手Main；实现/实验作者为SemanticsStudy，本包不是作者自评。只读源与既有输出，没有重新运行parser/Validator/游戏/测试，没有修改被审源码。全G4仍需其余审查。

## 实际复核

- 阅读完整answers.md、consumer-investigation.md、acceptance.json、真实summary以及采集器的source_inventory/run_case/main路径。
- 逐行读取R1 Validator.validate的普通检查→Pattern→无error才strict的顺序；P016局部谓词与N040全局报告消费者；execution:183–287的错误、警告、守卫边界和最终backend_probe门；PatternChecker绑定、checked/pass与BFS witness路径；FactExtractor忽略guard、按控制流连接事实、find_path不按edge strength筛选。
- 独立解析全部158份保存的result.json、输入hash、474条配置结果，与matrix及135行catalog关联核对。检查51个golden来源记录、golden匹配字段、实际目标码、中文触发/修复建议是否存在，以及九类关键代表（合法/缺角色/三种NOT CHECKED/断因果/坏候选/region_id/M04）。计算结果另存`results/stage4/semantics/independent-review.json`，没有发现不一致。
- 独立统计：158输入、474 profiles、51 golden，135 code=106 error+29 warning；113实际触发，22只有源码证据，catalog没有把未触发项标RUN。该数是code覆盖，不是分支覆盖或158个独立原创地图。

## 判定

本包Q03/Q08/Q09可接受，无证实的阻断项。关键边界说明正确：

1. `checked=true`可以是角色校验失败，不能宣称所有义务已搜索；无绑定/未知/未定义pattern的passed=true不构成证明。Feint的抽取图路径不是物理因果或必胜定理。
2. capability_probe_only的loose/裸Validator strict均无诊断，而pipeline发E010，符合实际注入边界。不能把三个profile统称同一strict。
3. G3坏候选三配置无diagnostic、三witness PASS；历史600步SC2超时只是引用，不重复计本轮新对局。M04仅P016警告不代表全局死锁，未为消警告篡改地图。
4. H01四谓词常量True是实际Python消费者事实；右侧Galaxy只有真实生成文本，未运行，所以没有将其冒称物理False对照。H02时钟probe是已知跨回合限制；没有声称双回合真机对照。观察器22.4换算不能未经校准当Galaxy c_timeGame秒。

## 限制

未重新执行原检查；没有逐个135 code的每条分支做独立触发，也未证明所有可能调用点都可达。语义表的输入示例是实际触发代表，不保证字节全局最小。静态code全集指当前四个诊断所有者及显式Pattern义务，不包括Galaxy vendored编译器/地形CLI的全部错误文本。未认证H01的迷雾/寻路物理反例和RL影响。以上不是被掩盖的通过项，应在G4总验收和后续未决问题中保留。
