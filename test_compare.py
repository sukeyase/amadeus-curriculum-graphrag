import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag_qa import CourseRAG

rag = CourseRAG('api')
def check(q, *expected):
    result = rag.answer(q, use_llm=True)
    assert result['retrieval']['mode'] == 'compare'
    for item in expected:
        assert item in result['answer'], result['answer']
    assert all(f'[{i}]' in result['answer'] for i in result['citations'])
    print('PASS', q)

check('对比数据结构和操作系统', '相差 2 学分', 'GA3.4', '仅数据结构 低')
check('操作系统和计算机网络的两跳先修对比', 'C语言程序设计 → 数据结构 → 操作系统', '离散数学 → 数据结构 → 计算机网络')
check('对比操作系统与计算机网络的全部先修路径', '高等数学B（一） → 离散数学')
check('数据结构、操作系统、计算机网络学分比较', '3.5 学分', '数据结构学分最高')
check('对比GA3.1和GA3.4的支撑课程', '共同支撑课程', '操作系统')
check('对比数据结构', '至少两个')
check('数据结构和操作系统哪个学分高', '相差 2 学分')
