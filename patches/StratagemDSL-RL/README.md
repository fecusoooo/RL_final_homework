# StratagemDSL-RL课程补丁

原始目录`StratagemDSL-RL/`只读；开发在`work/repos/StratagemDSL-RL`的`course/stages-4-6`。上游基线：`a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71`。补丁顺序以env/upstreams.json为准；两个切片的验收与整体G5门禁分别记录。

## 0001-pnml-node-identity.patch

对应独立工作提交`9600d3f75d`；完整commit在补丁From行。只改`net/pnml.py`、`tests/l3_net/test_interchange.py`、`docs/COMMANDS.md`。

- 全文档采用互不相交的ID命名空间，弧端点引用同一映射，保留显示名称；不再有损清洗用户名。
- reader明确拒绝重复ID及本结构表示无法无损保存的同类重复显示名，不静默覆盖。
- plain capacity/once/halt/转移变体统一避让全部原节点名，不覆盖合法用户halt或其他节点，不禁止合法输入来绕过缺陷。
- 没有改变原Strategy/网、Galaxy游戏调度、Pattern或语义检查；plain原有guard/时序/优先级抽象边界不变。

从干净固定基线重放（`NEW_R1`必须是独立目标，不是原始目录）：

```bash
git clone --no-checkout https://github.com/rlcourse-2026-sc2/StratagemDSL-RL.git "$NEW_R1"
git -C "$NEW_R1" switch --detach a52a4fe7e75fc9f7f9f09b17e3a85f11238d4c71
git -C "$NEW_R1" apply --check "$PWD/patches/StratagemDSL-RL/0001-pnml-node-identity.patch"
git -C "$NEW_R1" apply "$PWD/patches/StratagemDSL-RL/0001-pnml-node-identity.patch"
source env/activate-sc2.sh
python tools/research_pnml_fix.py --repo "$NEW_R1" --output results/stage5/pnml/replay-new --pytest
```

本机为避免额外网络请求，实际从已有原始Git对象执行`clone --no-hardlinks --no-checkout`，然后显式切回相同SHA。成功证据`results/stage5/pnml/reconstruction/`：消费者检查exit0；69项窄回归通过，SNAKES一条弃用warning无skip。脚本对所选checkout的实际import路径有断言，不借活跃工作树冒充重建。

原反例和失败：`results/stage4/net/run02/pnml_identifier_collision/`、`run03/plain_halt_collision/`。修后同字节输入：`results/stage5/pnml/run01/`。普通PNML/plain XML和直接IR SNAKES分别检查；没有声称测试第三方PNML importer或真实SC2。

补丁SHA-256：`7805c5d266f2665af75000a2be87b64827092bcb8d00a7d1905b984fe898c9a7`。完整工作提交`9600d3f75d17197d9b0da364fb2e45bbf12a9566`与顺序已登记env/upstreams.json；标准入口`python tools/prepare_sources.py`会按该列表应用或保留已应用补丁。上述独立clean重建实际使用显式apply命令，不冒称本轮重新运行过整个prepare_sources。

## 0002-observed-death-evidence.patch

在0001之后应用；工作提交`248b69888b76726b6ae0adbf23da4d926771adc7`，补丁SHA-256 `9ab8335c0a891941c7f0996c35ca1b232a719c26122b647d0a1d79ebd1f1053c`。只改play/game、observe、plantracker、pysc2_backend四文件，增加同响应明确死亡证据及封闭完整roster的零计数知识；count与count_in共同消费，动态成员/不完整roster仍未知。

需搭配R2 `0001-observed-death-transport.patch`，应用与重放见相邻`patches/StratagemDSL-MARL/README.md`。Main已在独立固定基线检出应用两仓补丁，当前19项回归通过，并以新`--source-root`模式重放三图503个完整已记录输入，逐行等于已验证的修改版结果；没有新增游戏。原版/修改版、当前source/patch/hash与真实失败分别保存，不把此修复称为完整Galaxy/observer同步。

## 0003-hidden-member-region-history.patch

独立review F1的跟进，依次在0001/0002之后应用；core commit`c647cdb3cae3bef61cc0775eb828319f094d7ef6`，补丁SHA-256 `27bd15122c774c39c34c1f7db1481d72e4d5ad70306ec036613bb6e4a60ac620`。R1 ForceTracker保留每个隐藏成员最后的区域知识用于事件差分，公共regions在有可见成员时仍是当前可见位置摘要；防止部分隐藏/同位置重见变成虚假的第二次enter，不关闭真正移动事件。

固定五帧consumer输入的修前/修后/clean结果见results/stage5/observer-followup/regions-{before,after,clean}；输入SHA相同，原来提前win、修后保持seen直到真正移出再进入。新回归加五个相关既有consumer共6项通过。clean检出实际apply后也通过同输入probe（0.193秒、exit0）。本补丁未消除F2提供者缺口，整体G5门禁仍需后续完成。

## 0004-simulated-death-evidence.patch

core commit`d57e06a38d1bf96d8053f056f4b5653501d9e07c`，SHA-256 `2977b9f423c0650a21796946abe9e7e87afc91f5954285e95fbc187ddb8873a3`。在原PlanSim实际death处理处记录当前玩家可观察的tag，按回合保留append-only observed_deaths账本并于reset清空；Frame承载当前advance区间，不根据消失猜死亡。直接Frame和R2 fake传递的10项consumer回归见results/stage5/simulator/；皆RUN-OFFLINE，不作为SC2替代。

按顺序应用本补丁与R2的0002后，Main在clean两检出实际跑同10项，10 passed/100条旧protobuf弃用warning，0.57秒；命令/环境及完整日志见results/stage5/simulator/reconstruction/。本方与先前基线比较只隔离fake transport，不把它称为完整原版系统重放。
