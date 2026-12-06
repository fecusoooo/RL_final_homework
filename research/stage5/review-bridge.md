# R3死亡证据迁移的非作者集成复核

审查者Main；实现/原实验作者BridgeEvidence。结论：本切片可接受，无发现的剩余阻断；不把确定性provider或fake结果当R3真机feature-layer证据。

## 已读生产者到消费者

- `runner.run_episode`在reset/step取得timestep后，读取同一次`env._obs[0]`的dead_units，再调用`agent.step(ts, dead_tags=...)`，没有新增observe请求。
- `StratagemMainAgent.step`只更新一次Runtime；reset先走原MainAgent reset，再重建Runtime两个tracker。原配置仍指向同一Runtime对象，不把新tracker丢到无人使用的旁路。
- `StratagemRuntime.frame_of/update`明确要求death keyword，过滤非Visible/幻象后保留原名字归一化和坐标变换；Frame.dead_tags进入真实ForceTracker，再由PlanTracker派发/求值。原advisory异常日志路径仍在，没有为“通过”吞掉新错误或直接写win。
- R3 fake的每局初始化清游标；observe读取PlanSim可观察账本尚未交付区间，沿原恒等tag映射发入protobuf，再推进游标。账本来自真正模拟死亡处理，而非可见列表减少。
- 对stratagem目录和tests的实际frame_of/runtime.update/agent.step引用定位均已迁移。新的required keyword与自定义runner责任写入现有STRATAGEM_BRIDGE文档；没有留静默空证据兼容shim。

## 测试和证据

完整读取新增test_stratagem_evidence.py、研究执行器、result.json、实际stdout与imports。8项包括fast_setup两种模式、两个过滤负例、fake多step/重复observe/restart，以及三项既有bundle/config/指挥分组/fake运行用例。没有把expected结果写进plan state：原生ResponseObservation经本仓库Features转换，standard runner驱动真实agent/Runtime/ForceTracker/PlanTracker；不同tag死亡推动watch→one→both→win，重复tag不推进，未见/Snapshot/幻象不建立roster。

run02实为8 passed、1条skvideo/scipy.misc弃用warning、16.89秒、exit0；imports指向R3 fork与当前R1/src/R3 runtime。输入protobuf和trace是明确构造的确定性provider记录，不是R2真实503帧的重放，也不是新游戏。原run01缺pytest在导入前失败并保留。

Main另对before/after包清单作标准库差分：只新增pytest9.1.1、iniconfig2.3.1、pluggy1.7.0、Pygments2.21.0、tomli2.5.0；changed={}、removed=[]。保留原环境锁，新增测试依赖另锁env/llm-test-requirements.lock.txt；没有重装R1/R3 wheel或改base。当前源码验证依赖显式PYTHONPATH，不能声称旧wheel自动变成新实现。

## 干净重建实证

Main选择性提交R3 ec7a707b70b3c9005aaa04decfabe6514488aa22，将根补丁实际apply到新20a8f4de固定基线。使用独立llm解释器，PYTHONPATH选择clean R1/src与clean R3，先断言五个关键module实际路径，再运行相同8项：8 passed、1条同类warning、15.65秒、exit0。模块、命令、junit和完整stdout/stderr在results/stage5/bridge/reconstruction/；没有新增SC2/模型/训练。

## 不外推

没有验证真实R3 feature-layer游戏或在线LLM；模拟近似、任意force归属、optimistic UNKNOWN事件与完整时间同步仍不保证。可见性过滤后的region知识依赖已修F1；fake账本依赖已修F2，必须按env/upstreams顺序部署R1/R2/R3补丁。原独立逻辑review与失败不可删除；F1/F2独立followup报告分别关闭其具体问题，整个G5仍由总验收整合。
