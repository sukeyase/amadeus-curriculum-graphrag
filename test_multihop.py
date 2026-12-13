import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag_qa import CourseRAG

rag = CourseRAG('api')

def check(question, count, expected=''):
    result = rag.answer(question, use_llm=False)
    text = result['answer']
    assert result['retrieval']['mode'] == 'multi_hop', question
    assert (len(text.split('\n\n')) if result['rows'] else 0) == count, text
    assert expected in text, text
    assert all(f'[{i}]' in text for i in result['citations'])
    assert len(result['rows']) == len(result['evidence'])
    print('PASS', question)

check('操作系统的全部先修课', 5)
check('操作系统的直接先修课', 1)
check('操作系统的两跳先修课', 2)
check('操作系统的两跳以内先修课', 3)
check('操作系统的间接先修课', 4)
check('操作系统的至少三跳先修课', 2)
check('操作系统和计算机网络的共同先修课程', 10)
check('从离散数学经过数据结构到操作系统的路径', 1)
check('操作系统到离散数学的路径', 0)
check('数据结构的后续课程', 2)
check('数学科学学院开设哪些高支撑GA2.3的课程', 2)
check('高支撑GA2.3的课程来自哪些学院', 7)
check('操作系统的直接先修课程由哪个学院开设', 1, '计算机科学与技术学院')
check('操作系统的直接先修课程高支撑哪些指标点', 3)
edges = rag.rag_all_prerequisites()
def extra(a,b):
    return dict(kind='prerequisite', relation='先修', c_name=a, base=b)
rag.rag_all_prerequisites = lambda: edges + [extra('离散数学','操作系统'),
    extra('操作系统','离散数学'), extra('离散数学','操作系统')]
check('离散数学到操作系统的所有路径', 2)
check('离散数学到操作系统的最短路径', 1)
check('离散数学到操作系统的两跳路径', 1)
check('数据结构和操作系统共同高支撑哪些指标点', 2)
check('哪些课程高支撑GA3', 51)
