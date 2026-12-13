"""下载官方 Qwen Q8 权重及 llama.cpp CPU 运行时，验证下载完整性。"""
from pathlib import Path
import urllib.request,json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent
MODEL='Qwen3-Embedding-0.6B-Q8_0.gguf'
REV='370f27d7550e0def9b39c1f16d3fbaa13aa67728'
SHA='06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439'
def download(urls,path,expected=None):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists() and (not expected or hashlib.file_digest(path.open('rb'),'sha256').hexdigest()==expected):return
 for url in urls:
  try:
   op=urllib.request.build_opener()
   req=urllib.request.Request(url,headers={'User-Agent':'amadeus-local-setup','Accept':'application/octet-stream'})
   print('Downloading',path.name,flush=True)
   with op.open(req,timeout=45) as r,path.with_suffix('.part').open('wb') as out:
    total=0
    while chunk:=r.read(1024*1024):
     out.write(chunk);total+=len(chunk)
     if total%(64*1024*1024)==0:print(total//1024//1024,'MB',flush=True)
   if expected:
    with path.with_suffix('.part').open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=expected:raise ValueError('SHA256 mismatch')
   path.with_suffix('.part').replace(path);return
  except Exception as exc:print(type(exc).__name__,str(exc),flush=True)
 raise RuntimeError('下载失败：'+path.name)
def main():
 model=ROOT/'models/qwen3-embedding-0.6b-q8'/MODEL
 download([f'https://modelscope.cn/models/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/master/{MODEL}',f'https://hf-mirror.com/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/{REV}/{MODEL}',f'https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/{REV}/{MODEL}'],model,SHA)
 (model.parent/'manifest.json').write_text(json.dumps({'repo':'Qwen/Qwen3-Embedding-0.6B-GGUF','revision':REV,'file':MODEL,'sha256':SHA},indent=2),encoding='utf-8')
 import subprocess,shutil
 npm=shutil.which('npm.cmd') or shutil.which('npm')
 if not npm:raise RuntimeError('需要本机 Node.js/npm 运行量化模型')
 runtime=ROOT/'tools/qwen-runtime';runtime.mkdir(parents=True,exist_ok=True)
 subprocess.run([npm,'install','--prefix',str(runtime),'node-llama-cpp@3.22.4','@node-llama-cpp/win-x64@3.22.4','--omit=optional','--ignore-scripts','--no-audit','--no-fund'],check=True)
 print('Qwen model and CPU runtime ready',flush=True)
if __name__=='__main__':main()
