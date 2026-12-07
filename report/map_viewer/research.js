(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const study = JSON.parse($('viewer-data').textContent).research;
  const labels = {qmix_o0_r0:'QMIX 基线', qmix_o1_r0:'QMIX 仅阶段观测', qmix_o0_r10:'QMIX 仅阶段奖励', qmix_o1_r10:'QMIX 两者同时', vdn_o0_r0:'VDN 基线'};
  const notes = {
    development:'四张开发图，每个末端模型32局。M02/M03全部条件为0/32；M04基线的任务成功与采样计策链不同。跨条件合计只用于记账。',
    held_out:'M05不参与学习或调参。全部15个M01末端模型冻结后评测：33/480成功；QMIX双因素三个种子为31/0/0，各32局。单种子的高成绩没有形成稳定泛化。',
    timing:'M01改为step_mul=12、上限400步，每模型16局。原评测为8/600和32局，评测seed流也不同；这不是只改变频率的配对因果试验。',
    reproduction:'预先指定M01基线seed11，以相同评测种子10111在新进程复评32局。actor、结果、步数与回报序列相同；这32局不加入主要比较。'
  };
  let visibleRows = [];
  function save(name, content, type) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement('a');
    link.href = url; link.download = name; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function artifact() {
    const selected = study.artifacts[$('artifact-select').value];
    $('artifact-path').textContent = selected.path;
    $('compiler-artifact').textContent = selected.text;
  }
  function renderResults() {
    const kind = $('experiment-select').value;
    const map = $('learning-map').value;
    const condition = $('learning-condition').value;
    visibleRows = study.rows.filter(row => row.kind === kind && (map === 'all' || row.map === map) && (condition === 'all' || row.variant === condition));
    const body = $('learning-table').tBodies[0];
    body.replaceChildren();
    for (const row of visibleRows) {
      const tr = document.createElement('tr');
      const values = [row.map, labels[row.variant], row.trainSeed, `${row.successes}/${row.episodes}`, row.failures, row.timeouts, row.chain,
        `${(row.wilson[0]*100).toFixed(2)}–${(row.wilson[1]*100).toFixed(2)}%`, row.meanReturn.toFixed(6), row.wrongTarget];
      values.forEach((value, index) => {
        const td = document.createElement('td');
        if (index === 2) {
          const button = document.createElement('button');
          button.type = 'button'; button.textContent = String(value);
          button.setAttribute('aria-label', `${row.map} ${labels[row.variant]} 种子${value}的数据来源`);
          button.addEventListener('click', () => {
            $('model-detail').textContent = `来源模型 ${row.modelId}；评测种子 ${row.evalSeed}；末端48,000训练步。记录位置：${row.directory}；本表来源：${row.tableSource}。`;
          });
          td.append(button);
        } else td.textContent = String(value);
        tr.append(td);
      });
      body.append(tr);
    }
    const total = key => visibleRows.reduce((sum, row) => sum + row[key], 0);
    $('learning-summary').textContent = `${visibleRows.length} 个模型评测 · ${total('episodes')} 局 · ${total('successes')} 胜 / ${total('failures')} 败 / ${total('timeouts')} 超时`;
    $('experiment-note').textContent = notes[kind];
    $('model-detail').textContent = '选择一个种子查看模型与原始记录位置。';
    $('download-results').disabled = visibleRows.length === 0;
  }
  $('artifact-select').addEventListener('change', artifact);
  $('download-artifact').addEventListener('click', () => {
    const selected = study.artifacts[$('artifact-select').value];
    save(selected.path.split('/').pop(), selected.text, 'text/plain;charset=utf-8');
  });
  $('experiment-select').addEventListener('change', () => {
    const kind = $('experiment-select').value;
    $('learning-map').value = kind === 'held_out' ? 'M05' : 'M01';
    $('learning-map').disabled = kind !== 'development';
    $('learning-condition').value = 'all';
    renderResults();
  });
  $('learning-map').querySelector('option[value="M05"]').disabled = true;
  $('learning-map').addEventListener('change', renderResults);
  $('learning-condition').addEventListener('change', renderResults);
  $('download-results').addEventListener('click', () => {
    const keys = ['kind','map','variant','trainSeed','evalSeed','episodes','successes','failures','timeouts','chain','meanReturn','wrongTarget'];
    const lines = [keys.join(','), ...visibleRows.map(row => keys.map(key => row[key]).join(','))];
    save('feint-results.csv', lines.join('\n')+'\n', 'text/csv;charset=utf-8');
  });
  $('training-curves').src = study.curves;

  // Events transcribed from the existing fixed-case analysis; no simulated frames.
  const cases = [
    {name:'M04 · QMIX基线 · seed11 · 回合0', id:'M04-qmix_o0_r0-s11', result:'成功，56步；回报3.351648', events:[
      [3,'诱饵入区','decoy跨入feint区，观察侧记录induce。主力已经收到攻击real的命令。'],
      [14,'真实目标首伤','Pylon由200 HP+200护盾变为200+188；六名守军和四名主力均存活，六名守军仍在覆盖区内。'],
      [17,'守军完整离岗','六名守军仍活，覆盖区内数量变为0。首次伤害早于这一时刻，采样链不成立。'],
      [56,'任务成功','real被摧毁，全体己方及守军存活。估计signals=1、budget=2；battle410、phase0、terminal200，除以182。']]},
    {name:'M01 · QMIX仅观测 · seed11 · 回合0', id:'M01-qmix_o1_r0-s11', result:'超时，600步；回报11.109890', events:[
      [34,'选择假目标','主力slot5选择attack_force:fake。'],[71,'假目标首伤','假目标护盾从1000降至994，raw攻击订单指向fake。'],
      [397,'假目标摧毁','fake上一帧剩4 HP，随后消失并记录槽位死亡。real每帧保持200 HP+200护盾。'],
      [600,'未完成任务','超时，三名主力存活。battle2022、phase0、terminal0，除以182。']]},
    {name:'M03 · QMIX基线 · seed11 · 回合0', id:'M03-qmix_o0_r0-s11', result:'失败，315步；回报11.716346', events:[
      [1,'异质联合动作','三个主力选择fake，一个选择real；第2步四名主力均选择fake。飞机向守备区移动。'],
      [49,'假目标首伤','fake护盾从1000降至994，主力raw订单指向fake。'],
      [216,'假目标摧毁','fake从上一帧4 HP变为死亡，四名主力此时仍活。real没有采样损伤。'],
      [315,'主力全灭','主力依次在263、271、292、315步死亡，任务失败；battle2132.375、phase0、terminal0。']]},
    {name:'M04 · QMIX仅观测 · seed37 · 回合0', id:'M04-qmix_o1_r0-s37', result:'失败，268步；回报12.093407', events:[
      [33,'假目标首伤','主力已经进入feint区，fake首次损伤；不是decoy入区事件。'],
      [196,'假目标摧毁','fake从9 HP变为死亡。real没有采样损伤。'],
      [226,'随后才诱敌','decoy进入feint区，241步守军完整离岗；这发生在fake摧毁之后。'],
      [268,'任务失败','四名主力于259、264、267、268步死亡；battle2201、phase0、terminal0。']]},
    {name:'M04 · QMIX双因素 · seed37 · 回合0', id:'M04-qmix_o1_r10-s37', result:'超时，600步；回报11.043956', events:[
      [6,'选择假目标','出现fake定向动作。'],[36,'假目标首伤','fake护盾从1000降至994。'],
      [201,'假目标摧毁','四名主力直接攻击fake槽位；上一帧4 HP，随后死亡。'],
      [600,'超时但回报高','六名己方单位存活，real仍完整。battle2010、phase0、terminal0；启用阶段奖励并不代表实际拿到了该奖励。']]}
  ];
  function renderEvent() {
    const selected = cases[Number($('behavior-case').value)];
    const event = selected.events[Number($('behavior-event').value)];
    const detail = $('behavior-detail'); detail.replaceChildren();
    const title = document.createElement('h3'); title.textContent = `第${event[0]}步 · ${event[1]}`;
    const description = document.createElement('p'); description.textContent = event[2];
    const result = document.createElement('p'); result.textContent = selected.result;
    const source = document.createElement('p'); source.className = 'path-text';
    source.textContent = `runs/stage6/main-v3/${selected.id}/evaluation/steps.jsonl.gz · episode 0`;
    detail.append(title, description, result, source);
  }
  function selectCase() {
    $('behavior-event').replaceChildren();
    cases[Number($('behavior-case').value)].events.forEach((event,index) => $('behavior-event').add(new Option(`第${event[0]}步 · ${event[1]}`,String(index))));
    renderEvent();
  }
  cases.forEach((item,index) => $('behavior-case').add(new Option(item.name,String(index))));
  $('behavior-case').addEventListener('change', selectCase);
  $('behavior-event').addEventListener('change', renderEvent);
  artifact(); renderResults(); selectCase();
})();
