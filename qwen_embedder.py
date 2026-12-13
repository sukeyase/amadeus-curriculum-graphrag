"""Qwen3 Embedding Q8 via a project-owned node-llama-cpp CPU subprocess."""
from pathlib import Path
import json,subprocess,time,urllib.request,urllib.error,threading,socket,shutil
import numpy as np
ROOT=Path(__file__).resolve().parent
class LocalQwenEmbedder:
    fingerprint='qwen3-embedding-0.6b-Q8_0:06507c7b:node-3.22.4:last:eos:instruct-v1'
    def __init__(self):
        self.process=None;self.base_url=None;self.log=None;self.start_lock=threading.Lock();self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def ensure_server(self):
        with self.start_lock:
            if self.process is not None and self.process.poll() is None:return
            model=ROOT/'models/qwen3-embedding-0.6b-q8/Qwen3-Embedding-0.6B-Q8_0.gguf'
            node=shutil.which('node')
            runtime=ROOT/'tools/qwen-runtime/node_modules/node-llama-cpp/dist/index.js'
            if not model.exists() or not node or not runtime.exists():raise RuntimeError('千问模型或运行时尚未安装，请运行 download_qwen.py')
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
            (ROOT/'.cache').mkdir(exist_ok=True)
            self.log=(ROOT/'.cache/qwen-runtime.log').open('ab')
            cmd=[node,str(ROOT/'qwen_worker.mjs'),str(model),str(port)]
            self.process=subprocess.Popen(cmd,cwd=str(ROOT),stdin=subprocess.PIPE,stdout=self.log,stderr=self.log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.base_url=f'http://127.0.0.1:{port}'
            try:
                for _ in range(300):
                    if self.process.poll() is not None:raise RuntimeError('千问运行时启动失败，请查看 .cache/qwen-runtime.log')
                    try:
                        with self.http.open(self.base_url+'/health',timeout=1) as response:
                            if response.status==200:return
                    except (urllib.error.URLError,TimeoutError):pass
                    time.sleep(.2)
                raise RuntimeError('千问加载超时，请稍后重试')
            except Exception:
                self.close();raise
    def encode(self,texts,normalize_embeddings=True,is_query=False):
        texts=[texts] if isinstance(texts,str) else list(texts)
        if not texts or any(not t.strip() for t in texts):raise ValueError('嵌入文本不能为空')
        self.ensure_server();vectors=[]
        for offset in range(0,len(texts),8):
            batch=texts[offset:offset+8]
            if is_query:batch=['Instruct: Given a question about university courses and graduation requirements, retrieve relevant course-to-indicator support relationships.\nQuery: '+t for t in batch]
            batch=[t+'<|endoftext|>' for t in batch]
            request=urllib.request.Request(self.base_url+'/v1/embeddings',data=json.dumps({'input':batch,'model':'qwen3-embedding-0.6b-q8','encoding_format':'float'}).encode(),headers={'Content-Type':'application/json'})
            with self.http.open(request,timeout=180) as response:result=json.load(response)
            data=sorted(result['data'],key=lambda item:item['index'])
            if [r['index'] for r in data]!=list(range(len(batch))):raise ValueError('千问返回的向量顺序或数量错误')
            vectors.extend(row['embedding'] for row in data)
        arr=np.asarray(vectors,dtype=np.float32)
        if arr.ndim!=2 or arr.shape!=(len(texts),1024) or not np.isfinite(arr).all():raise ValueError('千问向量返回的维度或数值异常')
        norms=np.linalg.norm(arr,axis=1,keepdims=True)
        if np.any(norms==0):raise ValueError('千问返回了零向量')
        if normalize_embeddings:arr/=norms
        return np.ascontiguousarray(arr)
    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
            self.process=None
        if self.log:self.log.close();self.log=None
