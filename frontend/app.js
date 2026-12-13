'use strict';
const $=s=>document.querySelector(s), icon=id=>`<svg aria-hidden="true"><use href="#i-${id}"/></svg>`;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function markdown(text){return esc(text).split('\n').map(line=>{line=line.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/`([^`]+)`/g,'<code>$1</code>');if(/^[-*] /.test(line))return `<li>${line.slice(2)}</li>`;return line?`<p>${line.replace(/^#{1,4} /,'')}</p>`:''}).join('')}
let messages=[],busy=false,useLLM=false,knowledge={},activeRequest=0,modelSwitching=false,retrievalMode=(localStorage.getItem('amadeus.teacher.mode')==='direct'?'direct':'rag');
const avatarState={speaking:false,mouth:0,expression:'neutral',expressionUntil:0,manualUntil:0,pendingScene:null,idleMotion:true,motionIntensity:1};
window.avatarState=avatarState;
let replyPlayback=null;
function stopReply(){if(replyPlayback){cancelAnimationFrame(replyPlayback.frame);replyPlayback.body.innerHTML=markdown(replyPlayback.text);replyPlayback.actions.hidden=false;if(replyPlayback.graphCard){replyPlayback.graphCard.hidden=false;window.resizeInlineGraphs?.();}replyPlayback=null;}avatarState.speaking=false;avatarState.mouth=0;}
function animateReply(text){
 stopReply();const message=[...document.querySelectorAll('.message.assistant')].at(-1);if(!message)return;
 const body=message.querySelector('.answer-body'),actions=message.querySelector('.message-actions'),chars=Array.from(text);
 const duration=Math.min(16000,Math.max(1500,chars.length*24)),start=performance.now();
 replyPlayback={body,actions,text,frame:0,graphCard:message.querySelector('.inline-graph-card')};actions.hidden=true;const graphCard=message.querySelector('.inline-graph-card');if(graphCard)graphCard.hidden=true;avatarState.speaking=true;let previous=-1;
 function tick(now){if(!replyPlayback)return;const progress=Math.min(1,(now-start)/duration),count=Math.floor(progress*chars.length);
 if(count!==previous){body.innerHTML=markdown(chars.slice(0,count).join(''));previous=count;$('#conversation').scrollTop=$('#conversation').scrollHeight;}
 const pause=/[，。！？、；：,.!?\s]/.test(chars[Math.max(0,count-1)]||' ');
 avatarState.mouth=pause?0:Math.max(0,Math.sin((now-start)*.032))*(.25+.35*(.5+.5*Math.sin((now-start)*.011)));
 if(progress>=1){stopReply();return;}replyPlayback.frame=requestAnimationFrame(tick);
 }replyPlayback.frame=requestAnimationFrame(tick);
}
const avatarKeys = {
 dark:1, tears:2, dizzy:3, happy:4, shy:5, proud:6, blush:7,
 loading:8, bunny:9, basin:10, glasses:11, monocle:12, sweat:13
};
function applyScene(name,duration){
 if(avatarState.expression==='loading' && name!=='loading'){
  window.avatarModel?.internalModel.motionManager.stopAllMotions();
 }
 avatarState.expression=name;
 avatarState.expressionUntil=performance.now()+duration;
 $('#expression-choice').value=name;
}
function setAvatarExpression(name,duration=3000){
 avatarState.pendingScene=busy ? {name:'loading',duration:Infinity} : null;
 applyScene(name,duration);
 avatarState.manualUntil=avatarState.expressionUntil;
}
function setAvatarScene(name,duration=3500){
 if(performance.now()<avatarState.manualUntil){
  avatarState.pendingScene={name,duration};
  return;
 }
 avatarState.pendingScene=null;
 applyScene(name,duration);
}
function replyScene(question,result){
 const duration=Math.min(12000,Math.max(3500,Array.from(result.answer||'').length*24+800));
 const mode=result.retrieval?.mode;
 if(result.warning||result.route==='连接提示')return setAvatarScene('sweat');
 if(result.rows?.length){
  const scene={compare:'glasses',multi_hop:'monocle',profile:'lean',list:'point',multi:'proud',vector:'glasses',exact:'point'};
  return setAvatarScene(scene[mode]||'smile',duration);
 }
 if(/谢谢|感谢/.test(question))return setAvatarScene('happy');
 if(/真棒|厉害|可爱/.test(question))return setAvatarScene('shy');
 if(/^(你好|您好|嗨|哈喽|hi|hello)/i.test(question))return setAvatarScene('blush');
 if(mode==='social')return setAvatarScene('bunny');
 if(mode==='direct_llm'||result.route?.includes('直答'))return setAvatarScene('smile');
 setAvatarScene(mode==='compare'?'lean':'dizzy',2400);
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopReply()});
try{messages=JSON.parse(localStorage.getItem('amadeus.teacher.messages')||'[]');if(!Array.isArray(messages))messages=[]}catch{messages=[]}
function toast(text){$('#toast').textContent=text;$('#toast').classList.add('visible');setTimeout(()=>$('#toast').classList.remove('visible'),2300)}
function toggleEnlarge(){const expanded=$('.avatar-card').classList.toggle('expanded');$('#avatar-enlarge').setAttribute('aria-label',expanded?'退出放大形象':'放大查看高清形象')}
function speak(text){$('#companion-speech').textContent=text}
function persist(){try{localStorage.setItem('amadeus.teacher.messages',JSON.stringify(messages.slice(-30)))}catch{}}
function renderMessages(){
 window.disposeInlineGraphs?.();
 $('#welcome').hidden=messages.length>0;$('#messages').replaceChildren();
 messages.forEach(m=>{
  const el=document.createElement('article');el.className='message '+m.role;
  if(m.role==='user'){const bubble=document.createElement('div');bubble.className='user-bubble';bubble.textContent=m.text;el.append(bubble)}
  else{el.innerHTML=`<div class="assistant-heading"><span class="mini-brand">m</span>amadeus <small>${m.result.retrieval?.mode==='direct_llm'?'无检索对照':'学习搭档'}</small></div><div class="answer-body">${markdown(m.result.answer)}</div><div class="message-actions"><button class="copy-answer" title="复制回答" aria-label="复制回答">${icon('copy')}</button>${m.result.rows?.length?`<button class="evidence-button">${icon('nodes')} 查看 ${m.result.rows.length} 条依据</button>`:''}<span class="route-chip">${esc(m.result.route||'')}${m.result.route?.includes('向量')&&m.result.embedding_model?' · '+esc(m.result.embedding_model):''}</span></div>${m.result.warning?`<p class="inline-warning">${esc(m.result.warning)}</p>`:''}`;
   el.querySelector('.copy-answer').onclick=()=>navigator.clipboard.writeText(m.result.answer).then(()=>toast('回答已复制')).catch(()=>toast('当前浏览器不允许复制'));
   const evidence=el.querySelector('.evidence-button');if(evidence)evidence.onclick=()=>showEvidence(m.result);
  }$('#messages').append(el);
  if(m.role==='assistant')window.renderInlineGraph?.(el,m.result);
 });
 if(busy){const thinking=document.createElement('div');thinking.className='message';thinking.innerHTML=`<div class="assistant-heading"><span class="mini-brand">m</span>amadeus</div><div class="answer-body thinking">正在查阅课程知识，整理回答…</div>`;$('#messages').append(thinking)}
 $('#conversation').scrollTop=$('#conversation').scrollHeight;
}
function refreshSend(){$('#send').disabled=busy||modelSwitching||!$('#question').value.trim();$('#send').setAttribute('aria-label',busy?'正在回答':'发送问题')}
function updateModeLabel(){const direct=retrievalMode==='direct';const label=$('#mode-label');if(label)label.textContent=direct?'RAG 已关闭':(useLLM?'知识增强':'证据检索');const button=$('#mode-switch');if(button){button.hidden=!knowledge.llm_configured;button.textContent=direct?'开启 RAG':'关闭 RAG';button.classList.toggle('direct',direct);button.title=direct?'当前 RAG 已关闭，直接问大模型；点击重新开启':'关闭 RAG，改为纯大模型对照回答'}}
async function send(question){
 if(busy||modelSwitching||!question.trim())return;question=question.trim();const requestId=++activeRequest;let replyText=null;
 stopReply();avatarState.manualUntil=0;setAvatarScene('loading',Infinity);messages.push({role:'user',text:question});$('#question').value='';$('#question').style.height='32px';busy=true;refreshSend();renderMessages();speak('让我找一找，答案都藏在知识关系里。');
 try{const response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,use_llm:useLLM,mode:retrievalMode==='direct'?'llm':'rag'})});const result=await response.json();if(!response.ok)throw new Error(result.error||'暂时无法连接，请重试');if(requestId!==activeRequest)return;messages.push({role:'assistant',result});replyText=result.answer;replyScene(question,result);speak(result.rows?.length?'查到了！我把依据也一起整理好了。':'我在呢，还想了解些什么？');persist()}
 catch(e){if(requestId===activeRequest){messages.push({role:'assistant',result:{answer:e.message,rows:[],route:'连接提示'}});persist();setAvatarScene('sweat',3500);speak('刚才连接不太顺利，再试一次好吗？')}}
 finally{if(requestId===activeRequest){busy=false;refreshSend();renderMessages();if(replyText)animateReply(replyText);$('#question').focus()}}
}
$('#send').onclick=()=>send($('#question').value);
$('#mode-switch').onclick=()=>{retrievalMode=retrievalMode==='direct'?'rag':'direct';try{localStorage.setItem('amadeus.teacher.mode',retrievalMode)}catch{}updateModeLabel();toast(retrievalMode==='direct'?'RAG 已关闭：本次不检索知识库，直接问大模型':'RAG 已开启：恢复知识库检索与证据');$('#question').focus()};
$('#question').addEventListener('input',()=>{const q=$('#question');q.style.height='32px';q.style.height=Math.min(q.scrollHeight,160)+'px';refreshSend()});
$('#question').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send($('#question').value)}});
document.querySelectorAll('[data-question]').forEach(el=>el.onclick=()=>send(el.dataset.question));
function newChat(){stopReply();avatarState.manualUntil=0;avatarState.pendingScene=null;setAvatarScene('neutral',0);window.showChatView?.();activeRequest++;busy=false;messages=[];persist();renderMessages();refreshSend();speak('新的一页开始了，今天想探索什么？');$('#question').focus()}
$('#new-chat').onclick=newChat;$('#clear-chat').onclick=newChat;
let previousFocus=null;
function drawer(title,content,eyebrow='KNOWLEDGE'){previousFocus=document.activeElement;$('#drawer-title').textContent=title;$('#drawer-eyebrow').textContent=eyebrow;$('#drawer-content').innerHTML=content;$('#overlay').hidden=false;$('#close-drawer').focus()}
function closeDrawer(){$('#overlay').hidden=true;previousFocus?.focus()}
$('#close-drawer').onclick=closeDrawer;$('#overlay').onclick=e=>{if(e.target===$('#overlay'))closeDrawer()};document.addEventListener('keydown',e=>{if(e.key==='Escape'){if($('.avatar-card').classList.contains('expanded'))toggleEnlarge();else closeDrawer();}if(e.key==='Tab'&&!$('#overlay').hidden){const nodes=[...$('.drawer').querySelectorAll('button,input,a,textarea')].filter(n=>!n.disabled);const first=nodes[0],last=nodes.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});
function retrievalSummary(retrieval){
 if(!retrieval)return '';
 const bits=[];
 if(retrieval.mode)bits.push('模式 '+retrieval.mode);
 if(retrieval.backend)bits.push('后端 '+retrieval.backend);
 if(retrieval.model)bits.push('模型 '+retrieval.model);
 if(retrieval.threshold!==undefined)bits.push('阈值 '+retrieval.threshold);
 if(retrieval.top_k)bits.push('Top-K '+retrieval.top_k);
 if(retrieval.file)bits.push('数据 '+retrieval.file);
 if(retrieval.college)bits.push('学院 '+retrieval.college);
 return bits.join(' · ');
}
function evidenceRowHtml(row,index){
 const head=row.kind==='indicator'?`<strong>指标点 ${esc(row.i_id||'')} · ${esc(row.i_name||'')}</strong>`:row.kind==='college'?`<strong>学院 ${esc(row.college||'')}</strong>`:row.kind==='prerequisite'?`<strong>${esc(row.relation||'先修')}课程《${esc(row.c_name||'')}》</strong>`:(row.i_id?`<strong>${esc(row.c_name||'')} <span class="strength">${esc(row.strength||'')}支撑</span> ${esc(row.i_id)}</strong>`:`<strong>课程 ${esc(row.c_name||'')}</strong>`);
 const meta=[];
 if(row.i_id&&row.i_name)meta.push(row.i_name);
 if(row.kind==='indicator')meta.push(row.level==='1'?'一级指标':'二级指标');
 if(row.kind==='college')meta.push('开课记录：'+(row.courses??0)+' 门');
 if(row.kind==='prerequisite')meta.push('与《'+esc(row.base||'')+'》的'+esc(row.relation||'先修')+'关系');
 if(row.college!==undefined&&row.kind!=='college')meta.push('开课学院：'+(row.college||'未记录'));
 if(row.semester)meta.push('开课学期：'+row.semester);
 if(row.score!==undefined)meta.push('相似度：'+Number(row.score).toFixed(3));
 if(row.source)meta.push('来源：'+row.source);
 if(row.graph_id)meta.push('Neo4j：'+row.graph_id);
 return `<div class="evidence-row"><span class="evidence-index">[${index+1}]</span><div>${head}${meta.map(x=>`<small>${esc(x)}</small>`).join('')}</div></div>`;
}
function evidenceGroupHtml(group){
 const rows=group.rows||[];
 const rel=rows.filter(r=>r.c_name&&r.i_id).slice(0,12);
 const summary=retrievalSummary(group.retrieval);
 const cites=(group.citations||[]).length?'引用编号：'+group.citations.map(n=>'['+n+']').join(' '):'';
 return `${group.question?`<h3>${esc(group.question)}</h3>`:''}<p>检索方式：${esc(group.route||'')}${summary?'<br>'+esc(summary):''}${group.normalized?'<br>规范问题：'+esc(group.normalized):''}${cites?'<br>'+esc(cites):''}</p><div class="relation-viz">${rel.map(r=>`<div class="relation-line"><span class="relation-node">${esc(r.c_name)}</span><span class="relation-edge">${esc(r.strength)}支撑 →</span><span class="relation-node">${esc(r.i_id)}</span></div>`).join('')}</div><h3>检索证据 · ${rows.length} 条</h3>${rows.map(evidenceRowHtml).join('')}`;
}
function showEvidence(result){
 const groups=(result.subquestions&&result.subquestions.length)?result.subquestions:[result];
 const summary=retrievalSummary(result.retrieval);
 const cites=(result.citations||[]).length?'引用编号：'+result.citations.map(n=>'['+n+']').join(' '):(result.grounded===false?'未标注证据编号':'');
 const head=(groups.length>1)?`<p>检索方式：${esc(result.route||'')}${summary?'<br>'+esc(summary):''}${result.normalized?'<br>规范问题：'+esc(result.normalized):''}${cites?'<br>'+esc(cites):''}</p>`:'';
 drawer('每个回答，都有依据',`${head}${groups.map(evidenceGroupHtml).join('')}`,'EVIDENCE');
}
$('#open-knowledge').onclick=()=>drawer('你的课程知识空间',`<p>以课程培养方案为依据，连接课程与毕业要求指标点。</p><div class="stat-grid"><div class="stat"><strong>${knowledge.courses??'—'}</strong><span>门课程</span></div><div class="stat"><strong>${knowledge.relations??'—'}</strong><span>条支撑关系</span></div><div class="stat"><strong>${knowledge.colleges??'—'}</strong><span>个学院</span></div><div class="stat"><strong>${knowledge.offer_courses??'—'}/${knowledge.courses??'—'}</strong><span>门课程有开课学院</span></div></div><h3>服务状态</h3><p>图谱查询：${knowledge.graph?'已连接':'CSV 离线模式'}<br>语义检索：${knowledge.vector?'已就绪':'未就绪'}<br>回答生成：${useLLM?'DeepSeek':'仅检索证据'}</p>${(knowledge.skipped||(knowledge.offer_courses!==undefined&&knowledge.courses&&knowledge.offer_courses<knowledge.courses))?`<h3>数据完整性</h3>${knowledge.skipped?`<p>原始数据中有 ${knowledge.skipped} 条关系引用了尚未提供的课程，已跳过这些关系，避免生成错误结论。</p>`:''}${knowledge.offer_courses!==undefined&&knowledge.courses&&knowledge.offer_courses<knowledge.courses?`<p>${knowledge.courses-knowledge.offer_courses} 门课程没有开课学院记录（offers.csv 未提供）。</p>`:''}`:''}${(knowledge.errors||[]).map(e=>`<p>${esc(e)}</p>`).join('')}`);
$('#open-settings').onclick=()=>{
 drawer('让陪伴，更合你意',`<div class="setting-row"><div><strong>智能整理回答</strong><p>${knowledge.llm_configured?'使用 DeepSeek 规范问题并组织回答':'请先填写 DeepSeek 密钥并重启服务'}</p></div><input type="checkbox" id="setting-llm" ${knowledge.llm_configured?'':'disabled'} ${useLLM?'checked':''} aria-label="智能整理回答"></div><div class="setting-row"><div><strong>向量检索模型</strong><p id="embedding-hint">千问侧重语义理解，BGE 更轻量。首次切换需要准备索引。</p></div><select id="embedding-choice" aria-label="向量检索模型" ${modelSwitching?'disabled':''}><option value="qwen-q8" ${knowledge.embedding_model==='qwen-q8'?'selected':''}>千问 0.6B Q8</option><option value="bge" ${knowledge.embedding_model==='bge'?'selected':''}>BGE 中文轻量版</option></select></div><button class="text-button" id="embedding-compare">查看本实验的检索对比 ↗</button><div class="setting-row avatar-setting"><div><strong>身体动作幅度</strong><p>轻微摆动到更明显的重心转移</p></div><input id="motion-intensity" type="range" min="0.5" max="1.5" step="0.1" value="${avatarState.motionIntensity}" aria-label="身体动作幅度"></div><div class="setting-row avatar-setting"><div><strong>高清形象</strong><p>原始高清贴图，${window.avatarApp?.renderer.resolution||2} 倍画布</p></div><span class="tiny-tag">HD</span></div><div class="setting-row avatar-setting"><div><strong>模型视角</strong><p>半身近景或全身展示</p></div><button class="text-button" id="setting-view">切换视角</button></div><p class="close-note">向量模型选择会保存，其他偏好作用于当前页面。形象不会调用摄像头或麦克风。</p>`,'PREFERENCES');
 $('#embedding-choice').onchange=e=>switchEmbedding(e.target);
 $('#embedding-compare').onclick=showModelComparison;
 $('#motion-intensity').oninput=e=>avatarState.motionIntensity=Number(e.target.value);
 $('#setting-llm').onchange=e=>{useLLM=e.target.checked;updateModeLabel()};$('#setting-view').onclick=()=>window.toggleAvatarView?.();
};
async function switchEmbedding(select){
 const previous=knowledge.embedding_model;modelSwitching=true;select.disabled=true;refreshSend();
 const hint=$('#embedding-hint');hint.textContent='正在准备所选模型，请稍候…';
 try{const response=await fetch('/api/models/switch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:select.value})});const data=await response.json();if(!response.ok)throw new Error(data.error||'切换失败');await pollStatus();hint.textContent=data.status;toast('已切换为 '+data.label)}
 catch(e){select.value=previous||'bge';hint.textContent=e.message;toast(e.message)}
 finally{modelSwitching=false;select.disabled=false;refreshSend()}
}
async function showModelComparison(){
 try{const response=await fetch('/ui/model-comparison.json');if(!response.ok)throw new Error('对照结果尚未生成');const data=await response.json();
 drawer('在你的课程数据上，比一比',`<p>${esc(data.description)}</p>${data.models.map(m=>`<h3>${esc(m.label)}</h3><div class="stat-grid"><div class="stat"><strong>${Math.round(m.hit_at_5*100)}%</strong><span>前 5 条至少命中一条相关关系</span></div><div class="stat"><strong>${Math.round(m.median_query_ms)} ms</strong><span>单条检索中位耗时</span></div></div><p>首条命中：${Math.round(m.hit_at_1*100)}% · MRR：${m.mrr.toFixed(3)} · 向量维度：${m.dimensions}</p>${m.precision_at_5!=null?`<p>前 5 条精确率：${(m.precision_at_5*100).toFixed(1)}%<br>前 5 条召回率：${(m.recall_at_5*100).toFixed(1)}%<br>当前 0.55 阈值下命中：${(m.threshold_hit_at_5*100).toFixed(1)}%</p>`:''}`).join('')}<p>${esc(data.caveat)}</p>`,'MODEL COMPARISON');
 }catch(e){toast(e.message)}
}
$('#credits-button').onclick=()=>drawer('关于这位学习搭档',`<p>amadeus 是 AI 课程学习助手。</p><h3>Live2D 形象</h3><p>DeepSeek-chan（大肥鱼）<br>原画及拆分：神宫凉子<br>Live2D 建模：霓虹猫_NeonNeko<br>来源：神宫凉子免费配布模型</p><p>原始高清贴图与模型保持完整。表情随问答场景切换，也可点击角色或手动选择，回答时口型随文字播放；尚未接入语音。</p>`,'CREDITS');
async function pollStatus(){try{const r=await fetch('/api/status');const firstLoad=knowledge.llm_configured===undefined;
 knowledge=await r.json();
 if(firstLoad) useLLM=Boolean(knowledge.llm_configured);
 if(!knowledge.llm_configured){useLLM=false;retrievalMode='rag'}
 updateModeLabel();
 if(knowledge.failed){toast(knowledge.errors.join(' / '));return}
 if(knowledge.ready){$('#knowledge-summary').textContent=`${knowledge.courses} 门课程 · ${knowledge.relations} 条关系`;$('#knowledge-dot').style.background='#64a485'}else{setTimeout(pollStatus,1500)}}catch{setTimeout(pollStatus,3000)}}
updateModeLabel();renderMessages();pollStatus();
(async()=>{
 if(document.body.classList.contains('no-avatar'))return;
 try{
 const stage=$('#avatar-stage'),canvas=$('#avatar');
 const app=new PIXI.Application({view:canvas,resizeTo:stage,backgroundAlpha:0,antialias:true,resolution:Math.max(2,Math.min(window.devicePixelRatio||1,3)),autoDensity:true,powerPreference:'high-performance'});
 window.avatarApp=app;
 const model=await PIXI.live2d.Live2DModel.from('/assets/amadeus.model3.json',{autoInteract:true});app.stage.addChild(model);window.avatarModel=model;
 // This model exports two rectangular helper meshes in the nose group.
 // Exclude only those meshes from visible rendering; keep the actual nose,
 // source textures and model files untouched.
 const core=model.internalModel.coreModel;
 const helperMeshIds=new Set(['ArtMesh246','ArtMesh682']);
 const helperIndices=new Set([...core.getDrawableIds()].map((id,i)=>helperMeshIds.has(id)?i:-1).filter(i=>i>=0));
 const originalOpacity=core.getDrawableOpacity.bind(core);
 core.getDrawableOpacity=i=>helperIndices.has(i)?0:originalOpacity(i);
 window.avatarHiddenHelpers=[...helperMeshIds];
 let fullBody=false;
 function fit(){const h=model.internalModel.originalHeight,w=model.internalModel.originalWidth;const scale=fullBody?Math.min(app.screen.width/w,app.screen.height/h)*.94:app.screen.height/h*1.9;model.scale.set(scale);model.anchor.set(.5,0);model.position.set(app.screen.width/2,fullBody?10:-12)}
 window.toggleAvatarView=()=>{fullBody=!fullBody;fit();$('#avatar-view').title=fullBody?'切换半身近景':'切换全身展示';$('#avatar-view').textContent=fullBody?'半身':'全身'};
 new ResizeObserver(()=>{app.renderer.resize(stage.clientWidth,stage.clientHeight);fit()}).observe(stage);fit();
 // Keep cosmetic expressions deterministic; the source idle motion contains
 // tears/sweat effects and is deliberately not registered as an idle loop.
 core._model.parameters.ids.forEach((id,i)=>{if(/^key\d+$/.test(id))core.setParameterValueByIndex(i,0)});
 const restingHand=core.getParameterValueById('Movement1');
 let nextLoadingMotion=0;
 let wasPointing=false;
 model.internalModel.on('beforeModelUpdate',()=>{
  const now=performance.now();
  if(avatarState.expression==='loading'&&busy&&now>nextLoadingMotion&&model.internalModel.motionManager.isFinished()){
   nextLoadingMotion=now+500;model.motion('ExpressionFX',0,2);
  }
  if(avatarState.expressionUntil && now>=avatarState.expressionUntil){
   const pending=avatarState.pendingScene;
   avatarState.pendingScene=null;
   applyScene(pending?.name||'neutral',pending?.duration||0);
   if(!pending)avatarState.expressionUntil=0;
  }
  const current=avatarState.expression;
  for(let i=1;i<=13;i++)core.setParameterValueById('key'+i,avatarKeys[current]===i?1:0);
  const pointing=current==='point'||current==='monocle';
  core.setParameterValueById('LeanInput',current==='lean'?-30:0);
  core.setParameterValueById('Movement3',pointing?1:0);
  if(pointing||wasPointing)core.setParameterValueById('Movement1',pointing?0:restingHand);
  wasPointing=pointing;
  if(avatarState.idleMotion){
   const t=now/1000;
   const a=avatarState.motionIntensity;
   // These are native deformation parameters, not a CSS/canvas translation.
   // The original rig spans +/-30; sub-2-unit inputs were barely visible.
   core.addParameterValueById('ParamAngleZ',a*2.5*Math.sin(t*.85+.4));
   core.setParameterValueById('ParamBodyAngleX',a*10*Math.sin(t*.85));
   core.setParameterValueById('ParamBodyAngleZ',a*6*Math.sin(t*.85+.55));
   core.setParameterValueById('ParamBodyAngleY',a*3*Math.sin(t*1.7));
   core.setParameterValueById('HipAngleX',-a*4*Math.sin(t*.85+.2));
   core.setParameterValueById('ParamBreath',.5+.35*Math.sin(t*1.7));
  }
  const form={smile:.45,grateful:.45,blush:.25,happy:.5,thinking:0,concerned:-.15,error:-.15}[avatarState.expression]||0;
  core.setParameterValueById('ParamMouthForm',form);
  core.setParameterValueById('ParamMouthOpenY',avatarState.speaking?avatarState.mouth:0);
 });
 const reactions=[
  ['bunny','我在呢，你想了解哪门课程？'],['shy','被你发现啦！'],
  ['proud','出道难题考考我吧。'],['basin','准备好接住你的问题了！'],
  ['dizzy','转晕啦，让我缓一缓。'],['dark','又在偷偷戳我？'],
  ['tears','轻一点嘛。'],['happy','好啦，一起继续学习吧！']
 ];
 let tapIndex=0;
 model.interactive=true;
 model.on('pointertap',()=>{
  if(busy||avatarState.speaking)return;
  const [name,text]=reactions[tapIndex++%reactions.length];
  setAvatarExpression(name,2400);
  speak(text);
 });
 $('#avatar-view').onclick=window.toggleAvatarView;
 $('#avatar-enlarge').onclick=toggleEnlarge;
 canvas.addEventListener('dblclick',toggleEnlarge);
 $('#greet').onclick=()=>{setAvatarExpression('blush');speak('嗨，我是 amadeus。很高兴见到你！')};
 $('#heart').onclick=()=>{setAvatarExpression('happy');speak('今天也要为每一点小进步开心。')};
 $('#expression-choice').onchange=e=>{const name=e.target.value;setAvatarExpression(name,name==='neutral'?0:4000);if(['tears','sweat','dizzy','loading'].includes(name))model.motion('ExpressionFX',0,2);};
 $('#idle-motion').onchange=e=>avatarState.idleMotion=e.target.checked;
 $('#reset').onclick=()=>{model.internalModel.motionManager.stopAllMotions();setAvatarExpression('neutral',0);speak('不着急，我们一个问题一个问题来。')};
 $('#avatar-loading').remove();$('#avatar-label').textContent='在线陪伴';window.__avatarReady=true;
 if(matchMedia('(prefers-reduced-motion: reduce)').matches){app.ticker.maxFPS=24}else{app.ticker.maxFPS=60}
 }catch(e){console.error(e);window.__avatarError=String(e);$('#avatar-loading').innerHTML=`<span>形象暂时没有连接成功</span><small>${esc(e.message)}</small><button class="text-button" onclick="location.reload()">重新连接</button>`;$('#avatar-label').textContent='待连接'}
})();
