"""运行：python -m unittest -v test_rag.py"""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from rag_qa import CourseRAG, QwenEmbedder, explain_error

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.rag=CourseRAG()
    def test_course_returns_all_supports(self):
        expected=[r for r in self.rag.rows if r['c_name']=='离散数学']
        result=self.rag.answer('离散数学支撑哪些毕业要求指标点？',False)
        self.assertTrue(expected)
        self.assertEqual(result['rows'],expected)
    def test_indicator_strength(self):
        result=self.rag.answer('指标点2-3的高支撑课程有哪些？',False)
        expected=[r for r in self.rag.rows if r['i_id']=='GA2.3' and r['strength']=='高']
        self.assertTrue(expected)
        self.assertEqual(result['rows'],expected)
    def test_missing_exact_code_does_not_fall_back(self):
        result=self.rag.answer('指标点99-99的高支撑课程有哪些？',False)
        self.assertEqual(result['rows'],[])
    def test_multiple_questions_keep_filters_separate(self):
        result=self.rag.answer('离散数学支撑哪些指标点？ 指标点2-3的高支撑课程有哪些？',False)
        self.assertEqual(len(result['subquestions']),2)
        first,second=result['subquestions']
        self.assertEqual(first['rows'],[r for r in self.rag.rows if r['c_name']=='离散数学'])
        self.assertEqual(second['rows'],[r for r in self.rag.rows if r['i_id']=='GA2.3' and r['strength']=='高'])
        self.assertTrue(first['rows'])
        self.assertTrue(second['rows'])
    def test_single_question_preserves_combined_constraints(self):
        result=self.rag.answer('离散数学是否高支撑指标点2-3？',False)
        self.assertEqual(result['rows'],[])
    def test_greeting(self):
        result=self.rag.answer('你好',False)
        self.assertEqual(result['route'],'问候')
        self.assertIn('你好',result['answer'])
    def test_service_errors_are_actionable(self):
        self.assertIn('账户', explain_error(RuntimeError('overdue-payment')))
    def test_out_of_scope(self):
        self.assertEqual(self.rag.answer('今天天气怎么样？',False)['rows'],[])
    @patch('rag_qa.client')
    def test_embedding_order_and_normalization(self,mock):
        mock.return_value.embeddings.create.return_value=SimpleNamespace(data=[SimpleNamespace(index=1,embedding=[0.,2.]),SimpleNamespace(index=0,embedding=[3.,0.])])
        actual=QwenEmbedder().encode(['a','b'])
        np.testing.assert_array_equal(actual,[[1,0],[0,1]])
    @patch('rag_qa.client')
    def test_embedding_rejects_missing_rows(self,mock):
        mock.return_value.embeddings.create.return_value=SimpleNamespace(data=[SimpleNamespace(index=0,embedding=[3.,0.])])
        with self.assertRaises(ValueError):
            QwenEmbedder().encode(['a','b'])

if __name__=='__main__': unittest.main()
