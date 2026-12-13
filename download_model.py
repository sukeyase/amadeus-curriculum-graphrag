"""获取与本实验对应的 BGE ONNX 文件，并校验 SHA-256。"""
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request

ROOT = Path(__file__).resolve().parent / 'models/bge-small-zh-v1.5'
MANIFEST = {
    "source": "https://huggingface.co/onnx-community/bge-small-zh-v1.5-ONNX",
    "base_model": "BAAI/bge-small-zh-v1.5",
    "files": {
        "tokenizer.json": "3d09c84ebd10306706a79a8276b3ab736a40d8ec03251c7639f4e52c3a1a4f8e",
        "model_quantized.onnx": "99a6e522710c00220c89f8c52e0cc5aa09d4cbb1c34c0e932eab3a9dfdc65df3",
        "model_quantized.onnx_data": "952623481ca8beea884e3d3c9ecaf8a3c7bf1d0c21de29e970cd31af9d37a90b"
    }
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    source = MANIFEST['source']
    for name, checksum in MANIFEST['files'].items():
        target = ROOT / name
        if target.is_file() and digest(target) == checksum:
            continue
        remote = name if name == 'tokenizer.json' else 'onnx/' + name
        part = target.with_suffix(target.suffix + '.part')
        for host in (source, source.replace('huggingface.co', 'hf-mirror.com')):
            try:
                url = f'{host}/resolve/main/{remote}'
                print('下载', name, flush=True)
                with urllib.request.urlopen(url, timeout=90) as response, part.open('wb') as stream:
                    shutil.copyfileobj(response, stream)
                if digest(part) != checksum:
                    raise ValueError('SHA-256 校验失败')
                part.replace(target)
                break
            except (OSError, ValueError) as exc:
                print(f'{host} 下载失败，{exc}')
        else:
            raise RuntimeError('无法获取对应的模型文件，' + name)
    (ROOT / 'manifest.json').write_text(json.dumps(MANIFEST, indent=2), encoding='utf-8')
    print('BGE 本地模型已就绪。')


if __name__ == '__main__':
    main()
