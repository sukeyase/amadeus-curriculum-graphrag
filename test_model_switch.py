"""模型切换失败保持原模型；不同模型的向量缓存相互隔离。"""
import unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from rag_qa import CourseRAG
import server

class CacheIsolationTests(unittest.TestCase):
 def test_different_models_never_share_vectors(self):
  bge=CourseRAG('bge');qwen=CourseRAG('qwen-q8')
  bge.embedder=SimpleNamespace(encode=lambda texts:np.ones((len(texts),512),dtype=np.float32)/np.sqrt(512))
  qwen.embedder=SimpleNamespace(encode=lambda texts:np.ones((len(texts),1024),dtype=np.float32)/32)
  with tempfile.TemporaryDirectory() as tmp,patch('rag_qa.BASE_DIR',Path(tmp)):
   bge.build_vectors();qwen.build_vectors()
   self.assertEqual(bge.index.d,512);self.assertEqual(qwen.index.d,1024)
   self.assertEqual(len(list((Path(tmp)/'.cache').glob('*.npy'))),2)
   bge.embedder.encode=lambda texts:(_ for _ in ()).throw(AssertionError('cache was not reused'))
   bge.build_vectors()

class SwitchFailureTests(unittest.IsolatedAsyncioTestCase):
 async def test_switch_failure_keeps_previous_model(self):
  async def payload():return {'model':'qwen-q8'}
  old=SimpleNamespace(model_id='bge')
  with patch.object(server,'rag',old),patch.dict(server.state,{'ready':True,'switching':False}),patch.object(server,'get_model',side_effect=RuntimeError('simulated load failure')):
   result=await server.switch_model(SimpleNamespace(json=payload))
   self.assertEqual(result.status_code,500);self.assertIs(server.rag,old);self.assertFalse(server.state['switching'])
 async def test_rejected_concurrent_switch_does_not_clear_flag(self):
  async def payload():return {'model':'bge'}
  with patch.dict(server.state,{'ready':True,'switching':True}):
   result=await server.switch_model(SimpleNamespace(json=payload));self.assertEqual(result.status_code,409);self.assertTrue(server.state['switching'])
 async def test_unknown_model_is_rejected(self):
  async def payload():return {'model':'unknown'}
  with patch.dict(server.state,{'ready':True,'switching':False}):
   result=await server.switch_model(SimpleNamespace(json=payload));self.assertEqual(result.status_code,400)
if __name__=='__main__':unittest.main()
