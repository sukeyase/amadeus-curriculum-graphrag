"""小样本课程语义检索对照；不经过 LLM 或精确图谱路由。"""
from pathlib import Path
import json,time,statistics
import numpy as np
from rag_qa import CourseRAG
ROOT=Path(__file__).resolve().parent
CASES=[
 ('哪些课程能帮助未来教师做到依法执教，遵守职业道德？',['GA1.2']),
 ('哪些课程有助于关心爱护学生，成为学生成长的引路人？',['GA2.2']),
 ('想加强数学、物理和自然科学基础，应该关注哪些课程支撑关系？',['GA3.2']),
 ('哪些课程有助于用专业知识解决计算机软硬件的实际工程问题？',['GA3.3']),
 ('哪些课程能帮助理解中学信息技术课程标准及教育心理学基础？',['GA4.1']),
 ('想学习根据中学生特点设计和实施课堂教学，哪些课程相关？',['GA4.2']),
 ('哪些课程能提升班主任的班级组织与建设能力？',['GA5.2']),
 ('想组织学生心理健康教育活动，哪些课程能够提供支撑？',['GA5.3']),
 ('哪些课程帮助设计主题教育、组织校园社团活动？',['GA6.3']),
 ('哪些课程与自主学习、终身学习和反思习惯有关？',['GA7.1']),
 ('想制定教师职业发展规划，了解基础教育改革，哪些课程相关？',['GA7.2']),
 ('哪些课程帮助与学生家长、同事进行有效沟通？',['GA8.3']),
]
def main():
 report={'description':'12 道人工改写的课程问题，按对应毕业要求指标点标注相关关系；直接比较语义向量检索，不调用大模型或精确查询。','caveat':'这是本项目的小样本诊断，不是完整基准；未用于调参。耗时是本机短文本查询，包含向量生成与 FAISS 检索，不含加载模型和回答生成。','models':[],'cases':[{'query':q,'relevant_indicators':gold} for q,gold in CASES]}
 for model_id in ['bge','qwen-q8']:
  rag=CourseRAG(model_id)
  try:
   started=time.perf_counter();rag.build_vectors();build_s=time.perf_counter()-started
   rag.embedder.encode('用于预热的课程问题',is_query=True)
   hit1=hit5=0;rr=[];timings=[];details=[]
   for query,gold in CASES:
    assert any(r['i_id'] in gold for r in rag.rows),gold
    t=time.perf_counter();vector=rag.embedder.encode(query,is_query=True);scores,ids=rag.index.search(vector,len(rag.rows));timings.append((time.perf_counter()-t)*1000)
    rank=next((i+1 for i,index in enumerate(ids[0]) if rag.rows[int(index)]['i_id'] in gold),None)
    hit1+=rank==1;hit5+=rank is not None and rank<=5;rr.append(1/rank if rank else 0)
    details.append({'query':query,'first_relevant_rank':rank,'top5':[dict(rag.rows[int(index)],score=float(score)) for score,index in zip(scores[0][:5],ids[0][:5])]})
   data={'id':model_id,'label':rag.model_label,'dimensions':rag.index.d,'hit_at_1':hit1/len(CASES),'hit_at_5':hit5/len(CASES),'mrr':statistics.mean(rr),'median_query_ms':statistics.median(timings),'index_prepare_seconds':build_s,'details':details}
   report['models'].append(data);print(model_id,'hit@1',hit1,'hit@5',hit5,'median ms',round(data['median_query_ms'],1),flush=True)
  finally:
   if hasattr(rag.embedder,'close'):rag.embedder.close()
 for model in report['models']:
  precisions=[];recalls=[];accepted=0
  for (query,gold),detail in zip(CASES,model['details']):
   rows=detail['top5'];tp=sum(row['i_id'] in gold for row in rows)
   relevant=sum(row['i_id'] in gold for row in rag.rows)
   precisions.append(tp/len(rows));recalls.append(tp/relevant)
   accepted+=any(row['i_id'] in gold and row['score']>=.55 for row in rows)
  model.update(precision_at_5=statistics.mean(precisions),recall_at_5=statistics.mean(recalls),threshold_hit_at_5=accepted/len(CASES))
 report['metric_notes']='Precision@5 与 Recall@5 按问题宏平均；相关集合为支持人工标注指标点的全部有效课程关系。阈值命中只评估向量过滤，不代表完整问答准确率。'
 for path in [ROOT/'model-comparison.json',ROOT/'frontend/model-comparison.json']:
  path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
