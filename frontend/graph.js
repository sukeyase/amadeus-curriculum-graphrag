'use strict';
let graphData=null,graphNetwork=null,graphLoadId=0;
const graphGroupNames={Course:'课程',Indicator:'毕业要求指标点',College:'学院'};
const graphRelationNames={SUPPORTS:'支撑',OFFERS:'开设',PREREQUISITE_OF:'先修于',PART_OF:'属于'};
function showChatView(){document.querySelector('.main-panel').classList.remove('graph-mode');document.querySelector('#graph-view').hidden=true;document.querySelector('.breadcrumb strong').textContent='智能问答';document.querySelector('#open-graph').classList.remove('active');document.querySelector('#new-chat').classList.add('active')}
window.showChatView=showChatView;
async function openGraph(query=''){
 closeDrawer();document.querySelector('.main-panel').classList.add('graph-mode');document.querySelector('#graph-view').hidden=false;document.querySelector('.breadcrumb strong').textContent='知识图谱';document.querySelector('#open-graph').classList.add('active');document.querySelector('#new-chat').classList.remove('active');
 if(typeof query==='string')document.querySelector('#graph-search').value=query;
 await loadGraph();
}
window.openGraph=openGraph;document.querySelector('#open-graph').onclick=()=>openGraph();
async function loadGraph(){
 const id=++graphLoadId;document.querySelector('#graph-message').textContent='正在读取 Neo4j 图谱…';document.querySelector('#graph-count').textContent='读取中';
 try{const response=await fetch('/api/graph');const data=await response.json();if(!response.ok)throw new Error(data.error||'图谱暂时无法读取');if(id!==graphLoadId)return;graphData=data;renderGraph()}
 catch(e){if(id!==graphLoadId)return;graphData=null;graphNetwork?.destroy();graphNetwork=null;window.graphNetwork=null;document.querySelector('#graph-detail').hidden=true;document.querySelector('#graph-message').textContent=e.message+' 请检查数据库后点击“刷新”。';document.querySelector('#graph-count').textContent='连接未就绪'}
}
function renderGraph(){
 if(!graphData)return;
 const query=document.querySelector('#graph-search').value.trim().toLowerCase(),type=document.querySelector('#graph-type').value,strength=document.querySelector('#graph-strength').value;
 let edges=graphData.edges.filter(e=>(!type||e.type===type)&&(!strength||(e.type==='SUPPORTS'&&e.strength===strength))),nodes=graphData.nodes;
 let matches=[];
 if(query){matches=nodes.filter(n=>(n.name+' '+n.code).toLowerCase().includes(query));const ids=new Set(matches.map(n=>n.id));edges=edges.filter(e=>ids.has(e.source)||ids.has(e.target));const visible=new Set([...ids,...edges.flatMap(e=>[e.source,e.target])]);nodes=nodes.filter(n=>visible.has(n.id))}
 else if(type||strength){const ids=new Set(edges.flatMap(e=>[e.source,e.target]));nodes=nodes.filter(n=>ids.has(n.id))}
 if(!type||type==='OFFERS'){
  const visibleIds=new Set(nodes.map(n=>n.id));
  const offerEdges=graphData.edges.filter(e=>e.type==='OFFERS'&&(visibleIds.has(e.source)||visibleIds.has(e.target)));
  if(offerEdges.length){
   const added=new Set(offerEdges.flatMap(e=>[e.source,e.target]));
   nodes=graphData.nodes.filter(n=>visibleIds.has(n.id)||added.has(n.id));
   const edgeIds=new Set(edges.map(e=>e.id));
   for(const edge of offerEdges){if(!edgeIds.has(edge.id)){edges.push(edge);edgeIds.add(edge.id)}}
  }
 }
 const matchedIds=new Set(matches.map(n=>n.id));
 const nodeViews=nodes.map(n=>({id:n.id,label:n.group==='Indicator'?n.code:(n.name.length>12?n.name.slice(0,11)+'…':n.name),group:n.group,title:esc(n.name)+(n.code?' · '+esc(n.code):''),size:matchedIds.has(n.id)?24:n.group==='College'?25:(n.group==='Indicator'&&n.level==='1'?19:14),borderWidth:matchedIds.has(n.id)?3:1,font:{size:n.group==='College'?13:11}}));
 const edgeViews=edges.map(e=>({id:e.id,from:e.source,to:e.target,label:e.type==='SUPPORTS'?(e.strength||'')+'支撑':graphRelationNames[e.type],title:esc(graphRelationNames[e.type]+(e.strength?' · '+e.strength+'支撑':'')),arrows:'to',dashes:e.type==='PREREQUISITE_OF',width:e.type==='PREREQUISITE_OF'?1.7:1,color:{color:e.type==='SUPPORTS'?({高:'#6a9f85',中:'#9aafd0',低:'#c7d2c8'}[e.strength]||'#a7bcae'):e.type==='OFFERS'?'#d4bb94':e.type==='PART_OF'?'#b8a6d6':'#8e7fb0',opacity:.75},font:{size:9,color:'#8c9d91',strokeWidth:3,strokeColor:'#fcfdfc',align:'middle'}}));
 graphNetwork?.destroy();document.querySelector('#graph-detail').hidden=true;
 graphNetwork=new vis.Network(document.querySelector('#graph-network'),{nodes:nodeViews,edges:edgeViews},{autoResize:true,groups:{Course:{color:{background:'#deeee4',border:'#75a28a'},shape:'dot'},Indicator:{color:{background:'#e2edf8',border:'#87a5c7'},shape:'dot'},College:{color:{background:'#f4e9d8',border:'#c7a26b'},shape:'diamond'}},nodes:{font:{face:'Microsoft YaHei, sans-serif',color:'#587361'},borderWidth:1},edges:{smooth:{enabled:true,type:'continuous',roundness:.12},width:1,selectionWidth:2},interaction:{hover:true,tooltipDelay:150,hideEdgesOnDrag:true,keyboard:{enabled:false},navigationButtons:false},physics:{solver:'forceAtlas2Based',forceAtlas2Based:{gravitationalConstant:-38,centralGravity:.012,springLength:130,springConstant:.035,avoidOverlap:.5},stabilization:{iterations:180},minVelocity:.8}});
 window.graphNetwork=graphNetwork;window.graphVisibleData={nodes,edges};
 graphNetwork.once('stabilizationIterationsDone',()=>{graphNetwork.setOptions({physics:{enabled:false}});graphNetwork.fit({animation:{duration:350}})});
 graphNetwork.on('click',params=>{
  if(params.nodes.length)showNodeDetail(nodes.find(n=>n.id===params.nodes[0]),edges);
  else if(params.edges.length)showEdgeDetail(edges.find(e=>e.id===params.edges[0]));
  else document.querySelector('#graph-detail').hidden=true;
 });
 document.querySelector('#graph-count').textContent=`${nodes.length} 个节点 · ${edges.length} 条关系 · Neo4j`;
 document.querySelector('#graph-message').textContent=!nodes.length?'没有匹配的节点或关系，试试其他关键词或筛选条件。':graphData.truncated?'当前展示前 600 个节点 / 2000 条关系。':'';
}
function detail(content){const el=document.querySelector('#graph-detail');el.innerHTML='<button class="detail-close" aria-label="关闭详情">×</button>'+content;el.hidden=false;el.querySelector('.detail-close').onclick=()=>el.hidden=true}
function showNodeDetail(node,edges){if(!node)return;const outgoing=edges.filter(e=>e.source===node.id).length,incoming=edges.filter(e=>e.target===node.id).length;const meta=[node.code,node.module&&('模块：'+node.module),node.courseType&&('类型：'+node.courseType),node.credits&&('学分：'+node.credits)].filter(Boolean).map(esc).join('<br>');detail(`<span class="eyebrow">${esc(graphGroupNames[node.group])}</span><strong>${esc(node.name)}</strong><p>${meta}<br>当前视图：${outgoing} 条出向关系 · ${incoming} 条入向关系</p>${node.group!=='College'?'<button class="text-button" id="ask-node">围绕这个节点提问 ↗</button>':''}`);const ask=document.querySelector('#ask-node');if(ask)ask.onclick=()=>{showChatView();document.querySelector('#question').value=node.group==='Course'?node.name+'支撑哪些指标点？':'指标点'+node.code+'的高支撑课程有哪些？';refreshSend();document.querySelector('#question').focus()}}
function showEdgeDetail(edge){if(!edge)return;const a=graphData.nodes.find(n=>n.id===edge.source),b=graphData.nodes.find(n=>n.id===edge.target);detail(`<span class="eyebrow">关系详情</span><strong>${esc(a?.name||'')} → ${esc(b?.name||'')}</strong><p>关系：${esc(graphRelationNames[edge.type])}${edge.strength?'<br>支撑强度：'+esc(edge.strength):''}<br>来源：Neo4j</p>`)}
let graphDebounce;document.querySelector('#graph-search').oninput=()=>{clearTimeout(graphDebounce);graphDebounce=setTimeout(renderGraph,180)};
document.querySelector('#graph-type').onchange=renderGraph;document.querySelector('#graph-strength').onchange=renderGraph;document.querySelector('#graph-refresh').onclick=loadGraph;document.querySelector('#graph-fit').onclick=()=>graphNetwork?.fit({animation:{duration:400}});
const originalShowEvidence=showEvidence;
showEvidence=function(result){originalShowEvidence(result);const button=document.createElement('button');button.className='text-button';button.innerHTML=icon('nodes')+' 在交互图谱中探索';const route=result.route||'';const names=[...new Set((result.rows||[]).map(r=>r.c_name).filter(Boolean))];const indicator=(result.rows||[]).find(r=>r.i_id)?.i_id;const collegeQuery=(route.includes('学院')||route.includes('开课'))?(names.length===1?names[0]:(indicator||result.rows?.find(r=>r.college)?.college||'')):'';button.onclick=()=>openGraph(route.includes('清单')?'':(collegeQuery||result.rows?.find(r=>r.c_name)?.c_name||''));document.querySelector('#drawer-content').prepend(button)};

if(new URLSearchParams(location.search).get('view')==='graph')openGraph();
// One independent subgraph per answer, rebuilt and disposed with its message.
let inlineGraphInstances=[];
window.disposeInlineGraphs=()=>{for(const item of inlineGraphInstances)item.network.destroy();inlineGraphInstances=[]};
window.resizeInlineGraphs=()=>requestAnimationFrame(()=>{for(const item of inlineGraphInstances){item.network.redraw();item.network.fit({animation:false})}});
window.renderInlineGraph=(message,result)=>{
 let data=result.graph;
 if(!data?.edges?.length){
  const nodes=new Map(),edges=new Map();
  function node(group,name,code){
   const id=group+':'+(code||name);
   nodes.set(id,{id,name,code,group});
   return id;
  }
  function link(source,target,type,strength){
   const id=JSON.stringify([source,target,type,strength]);
   edges.set(id,{id,source,target,type,strength});
  }
  for(const row of result.rows||[]){
   if(!row.c_name)continue;
   const course=node('Course',row.c_name,row.c_code);
   if(row.kind==='prerequisite'&&row.base){
    const base=node('Course',row.base,row.base_code);
    if(row.relation==='后续')link(base,course,'PREREQUISITE_OF');
    else link(course,base,'PREREQUISITE_OF');
   }
   if(row.i_id)link(course,node('Indicator',row.i_name,row.i_id),'SUPPORTS',row.strength);
   if(row.college&&result.route?.includes('学院')){
    for(const name of row.college.split('、'))link(node('College',name),course,'OFFERS');
   }
  }
  data={nodes:[...nodes.values()],edges:[...edges.values()],source:'回答依据'};
 }
 if(!data.edges?.length)return;
 const card=document.createElement('section');card.className='inline-graph-card';card.setAttribute('aria-label','本次回答的课程关系图');
 card.innerHTML=`<div class="inline-graph-header"><div><strong>这条回答，对应这些关系</strong><small>${esc(data.source)} · ${data.nodes.length} 个节点 · ${data.edges.length} 条关系</small></div><button class="text-button">打开完整图谱 ↗</button></div><div class="inline-graph-canvas" aria-label="可拖动缩放的回答关系图"></div><div class="inline-graph-caption">绿色为课程，蓝色为指标点，橙色为学院；连线上标注先修、开设或支撑强度。点击节点查看说明。</div>`;
 message.querySelector('.message-actions').before(card);
 card.querySelector('button').onclick=()=>{const route=result.route||'';const names=[...new Set((result.rows||[]).map(r=>r.c_name).filter(Boolean))];const indicator=(result.rows||[]).find(r=>r.i_id)?.i_id;const q=(route.includes('学院')||route.includes('开课'))?(names.length===1?names[0]:(indicator||data.nodes.find(n=>n.group==='College')?.name||'')):(data.nodes.find(n=>n.group==='Course')?.name||'');openGraph(q)};
 const network=new vis.Network(card.querySelector('.inline-graph-canvas'),{
  nodes:data.nodes.map(n=>({id:n.id,label:n.group==='Indicator'?n.code:n.name,shape:n.group==='College'?'diamond':'box',margin:12,widthConstraint:{maximum:145},color:{background:n.group==='Indicator'?'#e8f0fa':n.group==='College'?'#f6ead7':'#e5f2e9',border:n.group==='Indicator'?'#9bb3cf':n.group==='College'?'#c7a26b':'#8ab49b'},font:{size:12,color:'#456450',face:'Microsoft YaHei, sans-serif'},borderWidth:1})),
  edges:data.edges.map(e=>({id:e.id,from:e.source,to:e.target,label:e.type==='SUPPORTS'?((e.strength||'')+'支撑'):e.type==='OFFERS'?'开设':e.type==='PART_OF'?'属于':'先修',arrows:'to',dashes:e.type==='PREREQUISITE_OF',width:e.type==='PREREQUISITE_OF'?1.7:1.3,color:{color:e.type==='SUPPORTS'?({高:'#6c9d7d',中:'#91aac7',低:'#b5c6b6'}[e.strength]||'#9bbba5'):e.type==='OFFERS'?'#c7a26b':e.type==='PART_OF'?'#b8a6d6':'#8e7fb0'},font:{size:10,color:'#799583',strokeWidth:4,strokeColor:'#fbfdfb'},smooth:{enabled:true,type:'cubicBezier',forceDirection:'horizontal',roundness:.4}}))
 },{layout:{hierarchical:{enabled:true,direction:'LR',sortMethod:'directed',levelSeparation:220,nodeSpacing:70,treeSpacing:95}},physics:false,interaction:{hover:true,zoomView:true,dragView:true},edges:{width:1.3},nodes:{shapeProperties:{borderRadius:9}}});
 inlineGraphInstances.push({network,card});
 network.on('click',params=>{const caption=card.querySelector('.inline-graph-caption');if(params.nodes.length){const n=data.nodes.find(n=>n.id===params.nodes[0]);caption.textContent=n.group==='College'?`学院：${n.name}`:n.group==='Indicator'?`${n.code}：${n.name}`:`课程：${n.name}`}else if(params.edges.length){const e=data.edges.find(e=>e.id===params.edges[0]),a=data.nodes.find(n=>n.id===e.source),b=data.nodes.find(n=>n.id===e.target);caption.textContent=e.type==='OFFERS'?`${a.name} 开设 ${b.name}`:`《${a.name}》${e.strength}支撑 ${b.code}（${b.name}）`;}});
 requestAnimationFrame(()=>network.fit({animation:false}));
};
renderMessages();
