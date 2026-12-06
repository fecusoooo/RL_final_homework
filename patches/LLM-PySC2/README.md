# LLM-PySC2观察证据提供者补丁

原始顶层检出只读。固定上游`20a8f4debb2cf7b977f0f9340db97da9abce56f1`；工作提交`ec7a707b70b3c9005aaa04decfabe6514488aa22`；根补丁`0001-observed-death-bridge.patch`，SHA-256 `2ae5797651cafe9a2923acd820738f58f97491c86b80fd0604d2e2cb85e732d8`。

依赖当前R1 Frame死亡证据、F1区域记忆和PlanSim observed_deaths提供者；按env/upstreams.json顺序准备R1/R2/R3，不将旧R1 wheel与新bridge混用。

## 行为与API cutover

标准runner在每个reset/step返回后，从产生该timestep的env._obs[0]取dead_units，显式传给main agent和Runtime，最后进入真实ForceTracker/PlanTracker。dead_tags是必需keyword，自定义runner也必须提供同响应证据，无事件传空tuple；没有额外observe或静默缺失兜底。过滤Snapshot/幻象、保留原坐标与名字转换；agent reset重建观察知识。fake provider用自身游标读取已知模拟死亡账本，并在restart清游标。

## 环境与验证

`.conda/llm`原wheel仍是阶段①快照，不会被源码patch自动更新。本次只补装缺失的固定测试包，原运行依赖无升级/移除；新增清单env/llm-test-requirements.lock.txt，前后清单/解析计划/安装report在results/stage5/bridge/pytest-install/。在已有锁定环境中补测试包：

```bash
.conda/llm/bin/python -m pip install --no-deps -r env/llm-test-requirements.lock.txt
```

执行修正版必须选定实际源码及R3 fork，例如：

```bash
source env/activate-sc2.sh  # 仅取得原生库/底图/SC2路径；解释器仍显式选llm
PYTHONPATH="$PWD/work/repos/StratagemDSL-RL/src:$PWD/work/repos/LLM-PySC2" \
  .conda/llm/bin/python -B tools/research_bridge_evidence.py --output <新的空目录>
```

工作树run02实际8 passed、1条skvideo弃用warning，17.60秒总墙钟；缺pytest的run01失败保留。Main另从新固定基线R3 apply本补丁，用clean R1/src及clean R3重新跑相同8项，先断言实际import路径：8 passed、15.65秒、exit0。clean原始命令、junit、模块与日志见results/stage5/bridge/reconstruction/。

全部是RUN-OFFLINE的确定性protobuf/模拟provider消费者证据，没有新真实SC2、远端模型/API或RL调用；不能拿R2六局冒充R3真机feature-layer验证。原始策略输入、protobuf、trace及完整执行源码保留用于复查。
