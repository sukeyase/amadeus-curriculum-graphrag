"""从本地获得的原模型文件生成网页入口，不改动作者的模型。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'static/live2d'


def prepare(root):
    source = root / '大肥鱼.model3.json'
    output = root / 'amadeus.model3.json'
    if not source.is_file():
        raise FileNotFoundError('请将作者原包的完整模型目录放入 static/live2d，保留内部结构。')
    data = json.loads(source.read_text(encoding='utf-8-sig'))
    files = data['FileReferences']
    motion = 'Animation/IDLE.motion3.json'
    for name in [files['Moc'], *files['Textures'], files['Physics'], motion]:
        if not (root / name).is_file():
            raise FileNotFoundError(name)
    expressions = sorted((root / 'Exp3').glob('*.exp3.json'))
    if not expressions:
        raise FileNotFoundError('缺少 Exp3 中的表情文件')
    files['Expressions'] = [
        {'Name': p.name.removesuffix('.exp3.json'), 'File': p.relative_to(root).as_posix()}
        for p in expressions
    ]
    files['Motions'] = {
        'ExpressionFX': [{'File': motion, 'FadeInTime': 0.3, 'FadeOutTime': 0.3}]
    }
    for group in data.get('Groups', []):
        if group.get('Name') == 'LipSync' and not group.get('Ids'):
            group['Ids'] = ['ParamMouthOpenY']
    with output.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
    print('已生成', output.name, '，表情数量', len(expressions))


if __name__ == '__main__':
    prepare(ROOT)

