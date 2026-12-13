"""本地 BGE 中文嵌入：ONNX CPU 推理，不调用云 API。"""
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
import onnxruntime as ort

class LocalBGEEmbedder:
    def __init__(self, model_dir):
        root = Path(model_dir)
        required = ['tokenizer.json','model_quantized.onnx','model_quantized.onnx_data']
        if any(not (root / name).exists() for name in required):
            raise RuntimeError('本地模型文件缺失，请先运行 download_model.py')
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_id=0,pad_token='[PAD]')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=4
        self.session=ort.InferenceSession(str(root/'model_quantized.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
        self.inputs={item.name for item in self.session.get_inputs()}

    def encode(self,texts,normalize_embeddings=True,is_query=False):
        texts=[texts] if isinstance(texts,str) else list(texts)
        if not texts or any(not text.strip() for text in texts):
            raise ValueError('嵌入文本不能为空')
        if is_query:
            texts=['为这个句子生成表示以用于检索相关文章：'+t for t in texts]
        vectors=[]
        for start in range(0,len(texts),16):
            encoded=self.tokenizer.encode_batch(texts[start:start+16])
            feeds={'input_ids':np.asarray([e.ids for e in encoded],dtype=np.int64), 'attention_mask':np.asarray([e.attention_mask for e in encoded],dtype=np.int64), 'token_type_ids':np.asarray([e.type_ids for e in encoded],dtype=np.int64)}
            outputs=self.session.run(None,{k:v for k,v in feeds.items() if k in self.inputs})
            hidden=outputs[0]
            vectors.append(hidden[:,0,:] if hidden.ndim==3 else hidden)
        result=np.ascontiguousarray(np.concatenate(vectors),dtype=np.float32)
        if not np.isfinite(result).all():
            raise ValueError('本地模型产生了非有限值')
        if normalize_embeddings:
            result /= np.maximum(np.linalg.norm(result,axis=1,keepdims=True),1e-12)
        return result
