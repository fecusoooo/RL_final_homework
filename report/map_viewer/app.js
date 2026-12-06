(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('viewer-data').textContent);
  const roles = {
    decoy: {label:'诱饵', color:'#b5791e'}, relay:{label:'协同侦察',color:'#16878d'},
    main:{label:'主力',color:'#3670b8'}, defenders:{label:'守军',color:'#bd4e63'},
    fake:{label:'假目标',color:'#7c5d78'}, real:{label:'真目标',color:'#a46420'},
    untracked:{label:'未分组单位',color:'#6b737a'}
  };
  const regionLabels = {feint_zone:'佯攻区', rally_zone:'集结区', escape_zone:'撤离 / 信号区', defense_zone:'守备覆盖'};
  const unitNames = {Medivac:'医疗运输机', Marine:'陆战队员', Stalker:'追猎者', Nexus:'星灵枢纽', Pylon:'水晶塔'};
  const resultNames = {success:'胜利', failure:'失败', timeout:'超时', draw:'平局'};
  const state = {map:0, policy:'plan', episode:0, frame:0, playing:false, speed:2, unit:null, panel:'events', raf:0, previousTime:null, elapsed:0};
  let trails = [], terrainCanvas = null, transform = null, graphNodes = [];
  const scene = () => data.maps[state.map];
  const run = () => scene().runs[state.policy];
  const episode = () => run().episodes[state.episode];
  const frame = () => episode().frames[state.frame];
  const role = name => roles[name] || roles.untracked;
  const fmt = (value, places=1) => Number(value).toFixed(places);
  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }
  function download(name, text, type) {
    const url = URL.createObjectURL(new Blob([text], {type}));
    const anchor = node('a'); anchor.href=url; anchor.download=name; anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function pause() {
    state.playing=false; state.previousTime=null; state.elapsed=0;
    cancelAnimationFrame(state.raf);
    $('play').textContent = state.frame === episode().frames.length-1 ? '重放' : '播放';
  }
  function setFrame(index) {
    state.frame = Math.max(0, Math.min(episode().frames.length-1, Number(index)));
    renderFrame();
  }
  function tick(timestamp) {
    if (!state.playing) return;
    if (state.previousTime !== null) state.elapsed += Math.min(.5, (timestamp-state.previousTime)/1000) * state.speed;
    state.previousTime=timestamp;
    let next=state.frame;
    while (next < episode().frames.length-1) {
      const interval=episode().frames[next+1].time-episode().frames[next].time;
      if (state.elapsed < interval) break;
      state.elapsed -= interval; next++;
    }
    if (next !== state.frame) setFrame(next);
    if (state.frame === episode().frames.length-1) { pause(); return; }
    state.raf=requestAnimationFrame(tick);
  }
  function togglePlay() {
    if (state.playing) { pause(); return; }
    if (state.frame === episode().frames.length-1) setFrame(0);
    state.playing=true; state.previousTime=null; state.elapsed=0;
    $('play').textContent='暂停'; state.raf=requestAnimationFrame(tick);
  }
  function prepareTerrain() {
    const t=scene().terrain, [left,bottom,right,top]=t.bounds;
    terrainCanvas=document.createElement('canvas'); terrainCanvas.width=right-left; terrainCanvas.height=top-bottom;
    const ctx=terrainCanvas.getContext('2d');
    for(let y=bottom;y<top;y++) for(let x=left;x<right;x++) {
      const level=t.levels[y][x];
      ctx.fillStyle=level===0?'#42545b':level===-1?'#d9c49f':level===1?'#cdded6':level===2?'#9cbdaa':'#729c88';
      ctx.fillRect(x-left,top-y-1,1,1);
    }
  }
  function label(ctx, text, x, y, color='#203542', size=11) {
    ctx.font=`600 ${size}px system-ui`; const width=ctx.measureText(text).width;
    x=Math.max(transform.x+3,Math.min(transform.x+transform.w-width-8,x));
    y=Math.max(transform.y+13,Math.min(transform.y+transform.h-4,y));
    ctx.fillStyle='rgba(255,255,255,.85)'; ctx.fillRect(x-3,y-12,width+6,16);
    ctx.fillStyle=color; ctx.fillText(text,x,y);
  }
  function drawMap() {
    if (!terrainCanvas) return;
    const canvas=$('map-canvas'), t=scene().terrain, [left,bottom,right,top]=t.bounds;
    const width=$('map-wrap').clientWidth;
    if (!width) return;
    const height=Math.max(320,Math.min(600,width*(top-bottom)/(right-left)+35));
    const dpr=window.devicePixelRatio || 1;
    const bw=Math.round(width*dpr), bh=Math.round(height*dpr);
    if(canvas.width!==bw || canvas.height!==bh) { canvas.width=bw; canvas.height=bh; }
    canvas.style.height=`${height}px`;
    const ctx=canvas.getContext('2d'); ctx.setTransform(dpr,0,0,dpr,0,0); ctx.clearRect(0,0,width,height);
    const scale=Math.min((width-70)/(right-left),(height-54)/(top-bottom));
    const w=(right-left)*scale, h=(top-bottom)*scale, x=(width-w)/2+8, y=16;
    transform={x,y,w,h,scale,left,bottom,right,top};
    const point=(wx,wy)=>[x+(wx-left)*scale,y+(top-wy)*scale];
    ctx.imageSmoothingEnabled=false; ctx.drawImage(terrainCanvas,x,y,w,h);
    ctx.save(); ctx.beginPath(); ctx.rect(x,y,w,h); ctx.clip();
    ctx.strokeStyle='rgba(255,255,255,.18)'; ctx.lineWidth=1;
    for(let value=Math.ceil(left/10)*10;value<right;value+=10) { const [px]=point(value,bottom); ctx.beginPath();ctx.moveTo(px,y);ctx.lineTo(px,y+h);ctx.stroke(); }
    for(let value=Math.ceil(bottom/10)*10;value<top;value+=10) { const [,py]=point(left,value);ctx.beginPath();ctx.moveTo(x,py);ctx.lineTo(x+w,py);ctx.stroke(); }
    if($('show-regions').checked) {
      for(const region of scene().regions) {
        const [px,py]=point(...region.center);
        const color=region.name==='defense_zone'?'#a65c6b':region.name==='feint_zone'?'#9d691e':'#527c87';
        ctx.beginPath();ctx.arc(px,py,region.radius*scale,0,Math.PI*2);
        ctx.fillStyle=region.name==='defense_zone'?'rgba(189,78,99,.035)':'rgba(255,255,255,.05)';ctx.fill();
        ctx.setLineDash(region.name==='defense_zone'?[6,4]:[3,3]);ctx.strokeStyle=color;ctx.lineWidth=1.2;ctx.stroke();ctx.setLineDash([]);
        if($('show-labels').checked) label(ctx,regionLabels[region.name] || region.name,px-region.radius*scale*.4,py-region.radius*scale+15,color,10);
      }
    }
    if($('show-trails').checked) {
      episode().units.forEach((unit,index)=>{
        const path=trails[index]; if(!path || path.length<2) return;
        ctx.beginPath(); let started=false;
        for(const pos of path) { if(pos[0]>state.frame) break; const p=point(pos[1],pos[2]); if(!started){ctx.moveTo(...p);started=true;}else ctx.lineTo(...p); }
        ctx.strokeStyle=role(unit.force).color;ctx.globalAlpha=state.unit===index?.85:.25;ctx.lineWidth=state.unit===index?2.5:1.2;ctx.stroke();ctx.globalAlpha=1;
      });
    }
    const centers=new Map();
    for(const current of frame().units) {
      const [index,wx,wy,hp,shield]=current, unit=episode().units[index], c=role(unit.force), [px,py]=point(wx,wy);
      const size=unit.kind==='asset'?8:unit.name==='Medivac'?6:4.5;
      ctx.fillStyle=c.color;ctx.strokeStyle='#fff';ctx.lineWidth=1.4;
      ctx.beginPath();
      if(unit.force==='real') {ctx.moveTo(px,py-size-2);ctx.lineTo(px+size,py);ctx.lineTo(px,py+size+2);ctx.lineTo(px-size,py);ctx.closePath();}
      else if(unit.kind==='asset') ctx.rect(px-size,py-size,size*2,size*2);
      else if(unit.name==='Medivac') {ctx.moveTo(px,py-size-2);ctx.lineTo(px+size+2,py+size);ctx.lineTo(px,py+size/2);ctx.lineTo(px-size-2,py+size);ctx.closePath();}
      else ctx.arc(px,py,size,0,Math.PI*2);
      ctx.fill();ctx.stroke();
      if(state.unit===index) {ctx.beginPath();ctx.arc(px,py,size+5,0,Math.PI*2);ctx.strokeStyle='#193c46';ctx.lineWidth=2;ctx.stroke();}
      const ratio=Math.max(0,Math.min(1,(hp+shield)/(unit.hpMax+unit.shieldMax)));
      ctx.fillStyle='rgba(30,45,52,.25)';ctx.fillRect(px-size,py+size+4,size*2,2);
      ctx.fillStyle=c.color;ctx.fillRect(px-size,py+size+4,size*2*ratio,2);
      const aggregate=centers.get(unit.force)||[0,0,0];aggregate[0]+=wx;aggregate[1]+=wy;aggregate[2]++;centers.set(unit.force,aggregate);
    }
    if($('show-labels').checked) for(const [name,[sx,sy,count]] of centers) {
      const [px,py]=point(sx/count,sy/count);
      const lower=['real','fake','relay'].includes(name);
      label(ctx,`${role(name).label} ${frame().alive[name] ?? count}`,px+10,py+(lower?30:-12),role(name).color,11);
    }
    ctx.restore();
    ctx.strokeStyle='#a6b7b9';ctx.lineWidth=1;ctx.strokeRect(x,y,w,h);
    ctx.fillStyle='#536871';ctx.font='10px ui-monospace, monospace';ctx.textAlign='center';
    for(let value=Math.ceil(left/10)*10;value<=right;value+=10) ctx.fillText(String(value),point(value,bottom)[0],y+h+16);
    ctx.textAlign='right';for(let value=Math.ceil(bottom/10)*10;value<=top;value+=10) ctx.fillText(String(value),x-7,point(left,value)[1]+3);
    ctx.textAlign='left';ctx.fillText('SC2 world x →',x+w-100,y+h+32);ctx.fillText('y ↑',x-22,y-4);
    canvas.setAttribute('aria-label',`${scene().id} ${scene().title}，第${frame().step}步，主力${frame().alive.main}，守军${frame().alive.defenders}，真实目标${frame().alive.real}`);
  }
  function renderForces() {
    const root=$('force-status');root.replaceChildren();
    for(const force of scene().forces) {
      const row=node('div',undefined,'force-row');row.style.setProperty('--role-color',role(force.name).color);
      row.append(node('i',undefined,'legend-dot'),node('span',role(force.name).label),node('strong',`${frame().alive[force.name] ?? 0} / ${force.count}`));
      const max=episode().units.filter(u=>u.force===force.name).reduce((sum,u)=>sum+u.hpMax+u.shieldMax,0);
      const current=frame().units.filter(u=>episode().units[u[0]].force===force.name).reduce((sum,u)=>sum+u[3]+u[4],0);
      const track=node('div',undefined,'hp-track'),fill=node('div',undefined,'hp-fill');fill.style.width=`${max?100*current/max:0}%`;
      track.title=`生命与护盾合计 ${fmt(current)} / ${fmt(max)}`;track.append(fill);row.append(track);root.append(row);
    }
  }
  function renderPlanState() {
    for(const chip of $('phase-status').children) chip.classList.toggle('active',frame().phases.includes(chip.dataset.phase));
    const root=$('budget-status');root.replaceChildren();
    for(const name of ['budget','signals']) if(Object.hasOwn(frame().marking,name)) {
      const cap=scene().graphModel.places.find(p=>p.id===name)?.capacity;
      const row=node('div',undefined,'token-row');row.append(node('span',name==='budget'?'预算剩余（估计）':'完成信号（估计）'),node('strong',`${frame().marking[name]}${cap==null?'':` / ${cap}`}`));root.append(row);
    }
    for(const entry of graphNodes) {
      entry.element.classList.toggle('is-active',(frame().marking[entry.id] || 0)>0 && !entry.transition);
      entry.element.classList.toggle('is-fired',entry.transition && frame().fired.includes(entry.id));
    }
  }
  function renderUnit() {
    const root=$('unit-detail');root.replaceChildren();
    if(state.unit===null) {root.append(node('p','选择一个单位，检查它在当前记录帧中的坐标与生命。'));return;}
    const unit=episode().units[state.unit], current=frame().units.find(u=>u[0]===state.unit);
    const dl=node('dl');
    const values=[['部队',`${role(unit.force).label} / ${unit.force}`],['单位',unitNames[unit.name] || unit.name],['Tag',unit.tag]];
    if(current) values.push(['位置',`(${fmt(current[1],2)}, ${fmt(current[2],2)})`],['生命',`${fmt(current[3])} / ${fmt(unit.hpMax)}`],['护盾',`${fmt(current[4])} / ${fmt(unit.shieldMax)}`]);
    else values.push(['本帧','已不在当前 raw 单位记录中']);
    for(const [key,value] of values) dl.append(node('dt',key),node('dd',value));root.append(dl);
  }
  function renderFrame() {
    $('timeline').value=String(state.frame);
    $('time-label').textContent=`${fmt(frame().time)} / ${fmt(episode().seconds)} s · 步 ${frame().step}/${episode().steps} · loop ${frame().loop}`;
    const final=state.frame===episode().frames.length-1;
    $('frame-outcome').textContent=final?`记录结束 · ${resultNames[episode().outcome] || episode().outcome}`:'记录进行中';
    $('back').disabled=state.frame===0;$('forward').disabled=final;
    if(!state.playing) $('play').textContent=final?'重放':'播放';
    renderForces();renderPlanState();renderUnit();drawMap();
    for(const item of $('event-list').querySelectorAll('button')) {
      const index=Number(item.dataset.frame);item.classList.toggle('current',index===state.frame);item.classList.toggle('future',index>state.frame);
      item.setAttribute('aria-pressed',String(index===state.frame));
    }
  }
  function buildEvents() {
    const list=$('event-list');list.replaceChildren();
    episode().frames.forEach((record,index)=>{
      const entries=record.events.map(event=>{
        const actor=role(event.force).label, region=regionLabels[event.region] || event.region || '';
        const verbs={enter:'进入',leave:'离开',died:'阵亡',spawned:'出现',spawn:'出现'};
        return {estimated:false,text:`${actor} ${verbs[event.event] || event.event}${region?` · ${region}`:''}${event.slot!==undefined?`（槽位 ${event.slot}）`:''}`};
      }).concat(record.fired.map(id=>({estimated:true,text:`计划推进：${id}`})));
      for(const entry of entries) {
        const li=node('li'),button=node('button',undefined,'event-button');button.type='button';button.dataset.frame=String(index);
        button.append(node('time',`${fmt(record.time)}s · 步 ${record.step}`),node('span',entry.text,'event-copy'),node('span',entry.estimated?'估计':'观测派生',`event-badge${entry.estimated?' estimated':''}`));
        button.addEventListener('click',()=>{pause();setFrame(index);});li.append(button);list.append(li);
      }
    });
    $('event-empty').hidden=list.children.length>0;
  }
  function graphId(title) {return title.replace(/^[pnt]:/,'');}
  function describeGraph(id, transition) {
    const model=transition?scene().graphModel.transitions:scene().graphModel.places;
    const item=model.find(item=>item.id===id || item.origin===id);
    if(!item) return;
    $('graph-detail').textContent=transition?`${id} · ${item.dispatch}\n${item.label}\n本帧估计触发：${frame().fired.includes(id)?'是':'否'}`:
      `${id} · ${item.kind}\n${item.label}\n初始标记 ${item.tokens}；容量 ${item.capacity ?? '未指定'}；当前估计 ${frame().marking[id] ?? '未提供'}`;
  }
  function renderGraph() {
    const parsed=new DOMParser().parseFromString(scene().graphs[$('graph-kind').value],'image/svg+xml');
    if(parsed.querySelector('parsererror')) throw new Error('计划 SVG 解析失败');
    const svg=document.importNode(parsed.documentElement,true);
    const box=svg.getAttribute('viewBox').split(/\s+/).map(Number),zoom=$('graph-zoom').value;
    svg.style.width=zoom==='fit'?'100%':`${box[2]*Number(zoom)}px`;svg.style.height='auto';svg.setAttribute('aria-label',`${scene().id} ${$('graph-kind').value} 静态结构`);
    $('graph-view').replaceChildren(svg);
    graphNodes=[...svg.querySelectorAll('g.node')].map(element=>{
      const title=element.querySelector('title')?.textContent || '',id=graphId(title);
      const transition=title.startsWith('t:') || (!scene().graphModel.places.some(p=>p.id===id) && scene().graphModel.transitions.some(t=>t.id===id));
      element.setAttribute('tabindex','0');element.setAttribute('role','button');element.setAttribute('aria-label',`结构节点 ${id}`);
      element.addEventListener('click',()=>describeGraph(id,transition));
      element.addEventListener('keydown',event=>{if(event.key==='Enter' || event.key===' '){event.preventDefault();describeGraph(id,transition);}});
      return {element,id,transition};
    });
    $('graph-detail').textContent='结构来自本图编译产物。点击节点查看原始定义；高亮只对应当前观测侧估计。';renderPlanState();
  }
  function activatePanel(name) {
    state.panel=name;
    for(const button of document.querySelectorAll('[data-panel]')) {
      const selected=button.dataset.panel===name;button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;
      $(`panel-${button.dataset.panel}`).hidden=!selected;
    }
    if(name==='plan') renderGraph();
  }
  function buildEvidence() {
    const list=$('evidence-list');list.replaceChildren();
    const items=[...scene().evidence,{label:'冻结源码',path:scene().source.path,sha256:scene().source.sha256},
      {label:'当前策略摘要',path:run().summaryPath},{label:'当前策略原始帧',path:run().tracePath,sha256:run().traceSha256},
      {label:'当前回合 SC2Replay',...episode().replay},{label:'最终地图清单',path:data.provenance.manifestPath,sha256:data.provenance.manifestSha256}];
    for(const item of items) {
      const dd=node('dd'),link=node('a',item.path);
      link.href=`${data.provenance.repo}/blob/main/${item.path.split('/').map(encodeURIComponent).join('/')}`;link.target='_blank';link.rel='noopener noreferrer';dd.append(link);
      if(item.sha256) dd.append(node('code',`SHA-256 ${item.sha256}`));list.append(node('dt',item.label),dd);
    }
    $('warnings').hidden=!scene().diagnostics.length;
    $('warnings').textContent=scene().diagnostics.join('\n')+(scene().id==='M04'?'\nspent 是预算耗尽后的驻留节点，独立主攻/失败分支仍继续；原警告未被隐藏。':'');
  }
  function selectEpisode() {
    pause();state.frame=0;state.unit=null;
    const ep=episode();$('timeline').max=String(ep.frames.length-1);$('timeline').value='0';
    $('record-result').textContent=`记录结局：${resultNames[ep.outcome] || ep.outcome} · ${ep.steps} 步`;
    $('record-result').className=`result-label ${ep.outcome==='success'?'is-success':ep.outcome==='failure'?'is-failure':'is-warning'}`;
    trails=ep.units.map(()=>[]);ep.frames.forEach((f,index)=>f.units.forEach(u=>trails[u[0]].push([index,u[1],u[2]])));
    const picker=$('unit-select');picker.replaceChildren(new Option('选择单位或点击地图',''));
    ep.units.forEach((unit,index)=>picker.add(new Option(`${role(unit.force).label} · ${unitNames[unit.name] || unit.name} · ${index+1}`,String(index))));
    $('checkpoint-list').replaceChildren();
    for(const point of ep.checkpoints) {const b=node('button',`${point.label} · ${point.step}`);b.type='button';b.addEventListener('click',()=>{pause();setFrame(point.step);});$('checkpoint-list').append(b);}
    buildEvents();buildEvidence();if(state.panel==='plan')renderGraph();renderFrame();
    $('load-status').textContent=`已载入 ${scene().id} · ${state.policy==='plan'?'计划跟随脚本':'主力直接进攻'} · 回合 ${ep.index+1} · ${ep.frames.length} 个原始记录帧`;
  }
  function selectPolicy() {
    state.policy=$('policy-select').value;state.episode=0;
    $('episode-select').replaceChildren();run().episodes.forEach((ep,index)=>$('episode-select').add(new Option(`回合 ${ep.index+1} · ${resultNames[ep.outcome]} · ${fmt(ep.seconds)}s`,String(index))));
    $('run-protocol').textContent=`SC2 ${run().gameVersion} · seed ${run().seed} · step_mul ${run().stepMul}`;
    selectEpisode();
  }
  function selectMap(index) {
    pause();state.map=index;state.frame=0;state.unit=null;
    const current=scene();
    document.querySelectorAll('.map-tab').forEach((button,i)=>button.setAttribute('aria-pressed',String(i===index)));
    $('map-code').textContent=current.id;$('map-version').textContent=current.version;$('map-title').textContent=current.title;
    $('heldout-label').hidden=!current.heldOut;$('map-mechanism').textContent=current.description;
    const wins=policy=>current.runs[policy].episodes.filter(ep=>ep.outcome==='success').length;
    $('map-score').textContent=`计划 ${wins('plan')}/3 · 直攻 ${wins('direct')}/3`;
    $('force-legend').replaceChildren();for(const f of current.forces) {const item=node('span',undefined,'legend-item');item.style.setProperty('--role-color',role(f.name).color);item.append(node('i',undefined,`legend-dot${f.kind==='asset'?' asset':''}`),node('span',`${role(f.name).label} · ${f.composition[0][0]}`));$('force-legend').append(item);}
    $('phase-status').replaceChildren();for(const phase of current.plan.phases) {const chip=node('button',phase.id,'phase-chip');chip.type='button';chip.dataset.phase=phase.id;chip.title=phase.purpose;chip.addEventListener('click',()=>{activatePanel('plan');describeGraph(phase.id,false);});$('phase-status').append(chip);}
    $('source-code').textContent=current.source.text;$('source-path').textContent=`${current.source.path} · SHA-256 ${current.source.sha256}`;
    graphNodes=[];prepareTerrain();selectPolicy();
  }
  function bind() {
    data.maps.forEach((map,index)=>{const button=node('button',undefined,'map-tab');button.type='button';button.dataset.map=map.id;button.setAttribute('aria-pressed','false');button.append(node('span',map.id,'map-index'),node('span',map.title,'map-name'));button.addEventListener('click',()=>selectMap(index));$('map-tabs').append(button);});
    $('policy-select').addEventListener('change',()=>{pause();selectPolicy();});
    $('episode-select').addEventListener('change',()=>{pause();state.episode=Number($('episode-select').value);selectEpisode();});
    $('speed-select').addEventListener('change',()=>{state.speed=Number($('speed-select').value);});
    $('play').addEventListener('click',togglePlay);
    $('restart').addEventListener('click',()=>{pause();setFrame(0);});
    $('back').addEventListener('click',()=>{pause();setFrame(state.frame-1);});
    $('forward').addEventListener('click',()=>{pause();setFrame(state.frame+1);});
    $('timeline').addEventListener('input',()=>{pause();setFrame($('timeline').value);});
    for(const id of ['show-regions','show-trails','show-labels']) $(id).addEventListener('change',drawMap);
    $('unit-select').addEventListener('change',()=>{state.unit=$('unit-select').value===''?null:Number($('unit-select').value);renderUnit();drawMap();});
    $('map-canvas').addEventListener('click',event=>{
      const rect=$('map-canvas').getBoundingClientRect(),mx=event.clientX-rect.left,my=event.clientY-rect.top;
      let chosen=null,best=18;
      for(const unit of frame().units) {const x=transform.x+(unit[1]-transform.left)*transform.scale,y=transform.y+(transform.top-unit[2])*transform.scale,distance=Math.hypot(mx-x,my-y);if(distance<best){best=distance;chosen=unit[0];}}
      state.unit=chosen;$('unit-select').value=chosen===null?'':String(chosen);renderUnit();drawMap();
    });
    $('map-canvas').addEventListener('keydown',event=>{if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();pause();setFrame(state.frame+(event.key==='ArrowRight'?1:-1));}});
    document.querySelectorAll('[data-panel]').forEach(button=>button.addEventListener('click',()=>activatePanel(button.dataset.panel)));
    document.querySelector('.detail-tabs').addEventListener('keydown',event=>{
      if(event.key!=='ArrowLeft'&&event.key!=='ArrowRight')return;
      const buttons=[...document.querySelectorAll('[data-panel]')],index=buttons.indexOf(document.activeElement);if(index<0)return;
      event.preventDefault();const target=buttons[(index+(event.key==='ArrowRight'?1:buttons.length-1))%buttons.length];activatePanel(target.dataset.panel);target.focus();
    });
    $('graph-kind').addEventListener('change',renderGraph);$('graph-zoom').addEventListener('change',renderGraph);
    $('download-source').addEventListener('click',()=>download(scene().source.path.split('/').pop(),scene().source.text,'text/plain;charset=utf-8'));
    $('export-data').addEventListener('click',()=>download('feint-map-viewer-data.json',JSON.stringify(data),'application/json'));
    document.addEventListener('visibilitychange',()=>{if(document.hidden && state.playing)pause();});
    new ResizeObserver(drawMap).observe($('map-wrap'));
    const episodes=data.maps.reduce((sum,m)=>sum+Object.values(m.runs).reduce((n,r)=>n+r.episodes.length,0),0);
    $('dataset-size').textContent=`${data.maps.length} 张地图 · ${episodes} 个记录回合`;
    selectMap(0);activatePanel('events');
  }
  try {bind();} catch(error) {$('load-status').textContent=`查看器初始化失败：${error.message}`;$('load-status').classList.add('is-failure');console.error(error);}
})();
