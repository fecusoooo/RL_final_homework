# StratagemDSL-MARL观察证据补丁

固定上游：`8a9801f815eda776becd7192e3d1b2bd44073684`。工作提交：`19c48063fc735824d7021e95a8c2cad94ed02098`；补丁`0001-observed-death-transport.patch`，SHA-256 `958ca663d01066ae5c7788b4c96d661f4ddfc1a8595b53e918a7a6c7ad224ef8`。

**依赖顺序**：先将R1固定基线依次应用`patches/StratagemDSL-RL/0001-pnml-node-identity.patch`、`0002-observed-death-evidence.patch`，再将本补丁应用于独立R2检出。`env/upstreams.json`已记录此顺序与工作commit；`tools/prepare_sources.py`是标准重建入口。禁止在根目录原始仓库应用补丁或向上游推送。

本补丁把同一raw响应的dead_units送入计划观察器；不将敌军失踪当死亡，按tag去重并在reset清证据。过滤snapshot/幻象，同时保留未确死、暂不可见单位的最后region membership，避免同区重见伪造enter。实际知识仍依赖观察到的force归属和封闭roster；原optimistic event guard语义没有改，不承诺全时序或所有迷雾语义正确。

原版与修正版的完整相同protobuf比较在`results/stage5/observer/`。原19项回归及三次失败fixture都保留；Main仅加强了count参数与DSL绑定一致性，再验证六个受影响参数案例，未削弱断言。

## 已实际完成的干净重建

在`work/repos/stage5-clean/`下重新检出两原始SHA并按上述顺序apply；环境依赖复用已锁定`.conda/sc2`。执行：

```bash
source env/activate-sc2.sh
PYTHONPATH="$PWD/work/repos/stage5-clean/StratagemDSL-RL/src" \
  python -B -m pytest -q work/repos/stage5-clean/StratagemDSL-MARL/tests/test_observed_death.py
python -B tools/research_observed_death.py replay --version modified \
  --source-root work/repos/stage5-clean \
  --input results/stage5/observer/M01-run/frames.jsonl \
  --spec results/stage4/runtime/M01-build/m01_dual_lane_telemetry.sc2te.json \
  --output <新的空结果目录>
```

上面M01命令是重放入口；本次另对M03/M04执行相同模式，实际完整命令/环境/退出码在`results/stage5/observer/reconstruction/execution.json`。当前完整19项通过；三图503行consumer/state与先前修改版结果逐行相等，实际模块路径均来自clean源码，证据`reconstruction/summary.json`。这不是新增SC2或RL运行，也不是重新安装了一套依赖环境。

`--source-root`仅用于replay，拒绝被其他mode默默忽略。新增入口前的实际执行脚本保存在`results/stage5/observer/executed-runner.py`，SHA见对应旧protocol；该快照仅留证，ROOT按原tools位置定义，不应直接从归档目录执行。

## 0002-simulated-death-transport.patch

依赖R1的0004 producer；R2工作提交`13fe6400b6648f27679065869abe38d79ddbe201`，补丁SHA-256 `802d3b59cdbde93106ccce475919cdbe4b3c78c31e9ce1507a4dcb409ac9b482`。FakeController独立observe游标取PlanSim可观察死亡区间，并按现有serial×TAG_STRIDE转换外部tag；多次advance/debug不丢事件，重复observe不重发，restart/自动respawn清旧回合证据。

旧transport实际不发death，原lesson04计数0而应为2；修后计数2。原失败和同输入记录见results/stage5/simulator/baseline01与regression01。两仓clean检出再过10项producer/consumer回归；没有新增SC2、RL或模型调用，不以模拟通过代替真实引擎验收。

## 0003-learning-signal-diagnostics.patch

工作提交`b3883656cb290807152bd456a7cdbbf14c284250`；补丁SHA-256
`3d472f73ad58d783e1aa7ec1ce352a3fede2987f037747c85a7387ee0b37c7bb`。
在前两份R2补丁后应用；只记录实际`plan_entered`与battle/phase/terminal/scale/total，
不更改奖励值、动作、state或终止定义。真实M01 pilot训练6000步、独立评测2400步
已逐步校验分项重组等于实际env.step标量返回。不是新奖励算法，G6尚未总验收。
干净基线追加应用与正phase设置的消费者记录另存results/stage6/reconstruction/。

clean追加应用与真机消费者已完成：实际模块来自clean R1/R2，M01/seed501/
obs_plan_phase=true/reward_phase=10/info_detail=true，109步success，实际返回分项
重组109次通过、非终态phase合计20、obs168/state252。该1局是诊断重建，不是RL；
完整可执行命令/源码、退出码、模块路径、帧和回放见reconstruction/{protocol,execution,summary}.json。
