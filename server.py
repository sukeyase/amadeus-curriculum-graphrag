"""amadeus 独立 Web 界面，保留现有 RAG 核心。"""
import asyncio
import os
import json
from contextlib import asynccontextmanager
from pathlib import Path
from starlette.applications import Starlette
from starlette.responses import JSONResponse, HTMLResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from rag_qa import CourseRAG, explain_error, driver

ROOT=Path(__file__).resolve().parent
state={'llm_configured':bool(os.getenv('LLM_API_KEY')),'ready':False,'graph':False,'vector':False,'errors':[]}
rag=None
lock=asyncio.Lock()
model_instances={}
MODEL_INFO=[{'id':'qwen-q8','name':'千问 0.6B Q8','description':'官方 8 位量化 · 1024 维 · 约 639 MB'},{'id':'bge','name':'BGE 中文轻量版','description':'ONNX 量化 · 512 维 · 约 24 MB'}]
SELECTION=ROOT/'.cache/model-choice.json'

def get_model(model_id):
    if model_id not in model_instances:
        candidate=CourseRAG(model_id)
        try:
            candidate.build_vectors()
        except Exception:
            if hasattr(candidate.embedder,'close'):candidate.embedder.close()
            raise
        candidate.graph_ready=state['graph']
        model_instances[model_id]=candidate
    return model_instances[model_id]

def update_model_state():
    state.update(vector=rag.index is not None,embedding_model=rag.model_id,embedding_label=rag.model_label,vector_status=rag.status)

def initialize():
    global rag
    selected='bge'
    if SELECTION.exists():
        try:selected=json.loads(SELECTION.read_text(encoding='utf-8'))['model']
        except (ValueError,KeyError):pass
    if selected not in ['bge','qwen-q8']:selected='bge'
    try:
        rag=get_model(selected)
    except Exception as exc:
        if selected == 'bge':
            raise
        state['errors'].append('千问加载失败，已使用 BGE：'+str(exc))
        rag=get_model('bge')
    try:
        if os.getenv('NEO4J_PASSWORD'):
            rag.connect_graph()
            state['graph'] = True
    except Exception as exc:state['errors'].append(explain_error(exc))
    for instance in model_instances.values():instance.graph_ready=state['graph']
    update_model_state()
    state.update(ready=True,courses=len(rag.tables['courses']),relations=len(rag.rows),skipped=len(rag.skipped_rows),
                 offers=len(rag.tables['offers']),offer_courses=int(rag.tables['offers']['course_code'].nunique()),
                 colleges=len(rag.tables['colleges']),switching=False)

async def prepare():
    try: await asyncio.to_thread(initialize)
    except Exception as exc:
        state['errors'].append(explain_error(exc))
        state['failed']=True

@asynccontextmanager
async def lifespan(app):
    task=asyncio.create_task(prepare())
    yield
    await task
    for instance in model_instances.values():
        if hasattr(instance.embedder,'close'):instance.embedder.close()

VIS_DIR = ROOT / 'lib/vis-9.1.2'
if not VIS_DIR.is_dir():
    import pyvis
    VIS_DIR = Path(pyvis.__file__).resolve().parent / 'templates/lib/vis-9.1.2'

AVATAR_DIR = ROOT / 'static/live2d'
VENDOR_DIR = ROOT / 'lib/live2d'
VENDOR_SCRIPTS = ('pixi.min.js', 'live2dcubismcore.min.js', 'cubism4.min.js')
HAS_AVATAR = (AVATAR_DIR / 'amadeus.model3.json').is_file() and all(
    (VENDOR_DIR / name).is_file() for name in VENDOR_SCRIPTS
)

async def home(request):
    page = (ROOT / 'frontend/index.html').read_text(encoding='utf-8')
    if not HAS_AVATAR:
        page = page.replace('<body>', '<body class="no-avatar">')
        for name in VENDOR_SCRIPTS:
            page = page.replace(f'<script src="/vendor/{name}"></script>', '')
    return HTMLResponse(page, headers={'Cache-Control': 'no-cache'})
async def status(request): return JSONResponse(state)
async def models(request):
    return JSONResponse(dict(models=MODEL_INFO,active=state.get('embedding_model'),switching=state.get('switching',False)))

async def switch_model(request):
    global rag
    if not state['ready']:return JSONResponse({'error':'知识库正在准备，请稍后切换。'},status_code=503)
    claimed=False
    try:
        payload=await request.json()
        model_id=payload.get('model')
        if model_id not in ['bge','qwen-q8']:return JSONResponse({'error':'不支持的模型。'},status_code=400)
        if state.get('switching'):return JSONResponse({'error':'已有模型正在切换，请稍候。'},status_code=409)
        state['switching']=True
        claimed=True
        async with lock:
            candidate=await asyncio.to_thread(get_model,model_id)
            SELECTION.parent.mkdir(exist_ok=True)
            SELECTION.with_suffix('.tmp').write_text(json.dumps({'model':model_id}),encoding='utf-8')
            SELECTION.with_suffix('.tmp').replace(SELECTION)
            rag=candidate
            update_model_state()
        return JSONResponse(dict(active=rag.model_id,label=rag.model_label,status=rag.status))
    except Exception as exc:
        return JSONResponse({'error':'模型切换失败，已保留原模型：'+str(exc)},status_code=500)
    finally:
        if claimed:state['switching']=False

async def chat(request):
    if not state['ready']: return JSONResponse({'error':'知识库正在准备，请稍候再试。'},status_code=503)
    try:
        payload=await request.json()
        question=payload.get('question','')
        if not isinstance(question,str) or not question.strip() or len(question)>2000:
            return JSONResponse({'error':'请输入 1–2000 字的问题。'},status_code=400)
        mode=payload.get('mode','rag')
        if mode not in ('rag','llm','direct','no_rag'):
            mode='rag'
        async with lock:
            result=await asyncio.to_thread(rag.answer,question.strip(),state['llm_configured'] and bool(payload.get('use_llm',True)),mode)
            result['embedding_model']=rag.model_label
        if state['graph'] and result.get('rows'):
            route=result.get('route','')
            include_college=('学院' in route) or ('开课' in route)
            has_support=any('c_name' in row and 'i_id' in row for row in result.get('rows', []))
            has_prereq=any(row.get('kind')=='prerequisite' for row in result.get('rows', []))
            if has_support or has_prereq or (include_college and any('c_name' in row for row in result.get('rows', []))):
                try:
                    result['graph']=await asyncio.to_thread(read_answer_graph,result['rows'],include_college)
                except Exception:
                    result['graph_error']='本次回答的 Neo4j 关系图暂时无法读取，文字依据仍可查看。'
        return JSONResponse(result)
    except Exception as exc:
        return JSONResponse({'error':explain_error(exc)},status_code=500)

def read_graph():
    def read(tx):
        records=list(tx.run("MATCH (n) WHERE n:Course OR n:Indicator OR n:College RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props ORDER BY id LIMIT 601"))
        nodes=[]
        for row in records[:600]:
            props=row['props']
            group=next((label for label in ['Course','Indicator','College'] if label in row['labels']), 'Course')
            node=dict(id=row['id'],group=group,name=str(props.get('name','')),code=str(props.get('code',props.get('id',''))))
            if group=='Course':
                for key in ('module','courseType','credits'):
                    if props.get(key): node[key]=str(props[key])
            if group=='Indicator' and props.get('level'):
                node['level']=str(props['level'])
            nodes.append(node)
        ids=[n['id'] for n in nodes]
        records_edges=list(tx.run("MATCH (a)-[r]->(b) WHERE elementId(a) IN $ids AND elementId(b) IN $ids AND type(r) IN ['SUPPORTS','OFFERS','PREREQUISITE_OF','PART_OF'] RETURN elementId(r) AS id, elementId(a) AS source, elementId(b) AS target, type(r) AS type, r.strength AS strength ORDER BY id LIMIT 2001",ids=ids))
        edges=[dict(id=r['id'],source=r['source'],target=r['target'],type=r['type'],strength=r['strength']) for r in records_edges[:2000]]
        return dict(nodes=nodes,edges=edges,source='Neo4j',truncated=len(records)>600 or len(records_edges)>2000)
    with driver.session() as session:
        return session.execute_read(read)

def read_answer_graph(rows, include_college=False):
    facts=[dict(course=row['c_name'],indicator=row['i_id'],strength=row['strength']) for row in rows if 'c_name' in row and 'i_id' in row]
    courses=list(dict.fromkeys(row['c_name'] for row in rows if 'c_name' in row))
    prereqs=[]
    for row in rows:
        if row.get('kind')=='prerequisite' and row.get('base') and row.get('c_name'):
            if row.get('relation')=='后续':
                prereqs.append(dict(start=row['base'],end=row['c_name']))
            else:
                prereqs.append(dict(start=row['c_name'],end=row['base']))
    def read(tx):
        nodes={};edges={}
        if facts:
            records=tx.run("UNWIND $facts AS fact MATCH (c:Course)-[r:SUPPORTS]->(i:Indicator) WHERE c.name=fact.course AND i.id=fact.indicator AND r.strength=fact.strength RETURN DISTINCT elementId(c) AS cid,c.name AS course,c.code AS code,elementId(i) AS iid,i.id AS indicator,i.name AS description,elementId(r) AS rid,r.strength AS strength",facts=facts)
            for r in records:
                nodes[r['cid']]=dict(id=r['cid'],name=r['course'],code=r['code'],group='Course')
                nodes[r['iid']]=dict(id=r['iid'],name=r['description'],code=r['indicator'],group='Indicator')
                edges[r['rid']]=dict(id=r['rid'],source=r['cid'],target=r['iid'],type='SUPPORTS',strength=r['strength'])
            indicator_ids=list(dict.fromkeys(fact['indicator'] for fact in facts))
            records=tx.run("UNWIND $ids AS id MATCH (child:Indicator {id:id})-[r:PART_OF]->(parent:Indicator) RETURN elementId(child) AS cid,elementId(parent) AS pid,parent.id AS pcode,parent.name AS pname,elementId(r) AS rid",ids=indicator_ids)
            for r in records:
                nodes[r['pid']]=dict(id=r['pid'],name=r['pname'],code=r['pcode'],group='Indicator',level='1')
                edges[r['rid']]=dict(id=r['rid'],source=r['cid'],target=r['pid'],type='PART_OF',strength=None)
        if include_college and courses:
            records=tx.run("MATCH (col:College)-[o:OFFERS]->(c:Course) WHERE c.name IN $courses RETURN DISTINCT elementId(col) AS id,col.name AS name,col.id AS code,elementId(c) AS cid,c.name AS course,c.code AS ccode,elementId(o) AS eid",courses=courses)
            for r in records:
                nodes[r['id']]=dict(id=r['id'],name=r['name'],code=r['code'],group='College')
                nodes[r['cid']]=dict(id=r['cid'],name=r['course'],code=r['ccode'],group='Course')
                edges[r['eid']]=dict(id=r['eid'],source=r['id'],target=r['cid'],type='OFFERS',strength=None)
        if prereqs:
            records=tx.run("UNWIND $prereqs AS p MATCH (a:Course {name:p.start})-[r:PREREQUISITE_OF]->(b:Course {name:p.end}) RETURN DISTINCT elementId(a) AS aid,a.name AS aname,a.code AS acode,elementId(b) AS bid,b.name AS bname,b.code AS bcode,elementId(r) AS rid",prereqs=prereqs)
            for r in records:
                nodes[r['aid']]=dict(id=r['aid'],name=r['aname'],code=r['acode'],group='Course')
                nodes[r['bid']]=dict(id=r['bid'],name=r['bname'],code=r['bcode'],group='Course')
                edges[r['rid']]=dict(id=r['rid'],source=r['aid'],target=r['bid'],type='PREREQUISITE_OF',strength=None)
        return dict(nodes=list(nodes.values()),edges=list(edges.values()),source='Neo4j')
    with driver.session() as session:
        return session.execute_read(read)

async def graph(request):
    if not state['ready'] or not state['graph']:
        return JSONResponse({'error':'请在 .env 中配置独立的 Neo4j 数据库并重启服务。未连接时仍可使用 CSV 问答。'},status_code=503)
    try:
        return JSONResponse(await asyncio.to_thread(read_graph))
    except Exception as exc:
        return JSONResponse({'error':explain_error(exc)},status_code=503)

routes = [
    Route('/', home),
    Route('/api/status', status),
    Route('/api/models', models),
    Route('/api/models/switch', switch_model, methods=['POST']),
    Route('/api/graph', graph),
    Route('/api/chat', chat, methods=['POST']),
    Mount('/ui', StaticFiles(directory=ROOT / 'frontend')),
    Mount('/graph-vendor', StaticFiles(directory=VIS_DIR)),
]
if HAS_AVATAR:
    routes.extend([
        Mount('/assets', StaticFiles(directory=AVATAR_DIR)),
        Mount('/vendor', StaticFiles(directory=VENDOR_DIR)),
    ])
app = Starlette(lifespan=lifespan, routes=routes)
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8501)
