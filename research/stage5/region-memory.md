# F1修正：部分隐藏不应成为新的区域进入事件

范围：ObserverCodeReview F1，RUN-OFFLINE。原独立review的incorrect记录保留；本条解决其R1区域知识问题，不抵消F2/fake及其他provider迁移要求。

## 最小真实消费者反例

`tests/play/test_observed_regions.py`构造实际Strategy、Scenario、Frame、ForceTracker和PlanTracker。目标force两成员：A在zone内，B在区外；随后A因Snapshot过滤不在visible-only Frame中，B仍可见；A在原位置重新可见。计划需要两次真正的enter才能由watch→seen→win；未直接写plan state或伪造消费者返回。

原始观察器补丁版本248b69888b在这个输入上实际产生假leave/enter，并于重见时提前win。预登记工具`tools/research_region_memory.py --expect regression`输出见`results/stage5/observer-followup/regions-before/`；诊断exit0只表示如实捕捉到预期回归，绝不是该版本正确。

## 修复

`play/observe.py`分别保留每个成员最后已知的region membership和用于事件比较的联合历史：

- 当前可见成员按真实位置更新，暂不可见敌军保持最后知识；明确死亡删除其历史。
- 己方沿用完整观察假设，缺失成员不保留位置历史。
- 事件用历史差分检测，避免隐藏/同区重见制造新进入。
- 公共`regions`仍在有可见成员时描述当前可见成员，而非把隐藏成员的旧位置当成当前事实。全队不可见时沿用既有last-seen边界。

没有取消Snapshot过滤，也没有禁用真正的leave/enter。身份匹配、部分可见count谓词、optimistic guard与原生事件顺序仍是已有边界，不宣称一般可见性等价。

## 同输入结果与窄回归

两次输入SHA完全相同：`48b49342f3dcb1299045a94716d72345d2ae40e6fb2571d2584e22b3b7dd5ef9`。

| 输入帧 | 修前活动phase | 修后活动phase |
|---|---|---|
| 初次A入区 | seen | seen |
| A隐藏、B仍可见在外 | seen（假leave） | seen（无新事件） |
| A同位置重见 | win（假第二次enter） | seen（无新事件） |
| A真实移出 | win已锁存 | seen，真实leave |
| A真正再次进入 | win | win，真实第二次enter |

修后诊断`--expect fixed`退出0、0.171秒；新consumer回归与五个既有匹配/校准/订单/episode/plan消费者共6项实际通过（0.68秒，无skip），记录`regions-after/`、`regions-tests/`。这是确定性Frame输入实验，不是新增SC2/LLM/RL运行。生产修复后未重跑已知旧失败，旧before数据不覆盖。

源码保存与重建：core commit c647cdb3cae3bef61cc0775eb828319f094d7ef6；根0003补丁SHA27bd15122c774c39c34c1f7db1481d72e4d5ad70306ec036613bb6e4a60ac620。已在固定基线+前两补丁的clean检出实际apply，并用相同输入执行regions-clean probe，exit0、0.193秒，导入路径明确来自clean；没有复跑旧失败或启动游戏。
