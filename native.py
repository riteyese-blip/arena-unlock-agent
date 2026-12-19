"""Win64 lab adapter for the locally installed Ollama 0.40.8 llama.cpp runtime."""
import ctypes as c
import os,sys,json
from pathlib import Path
P,I,S,B=c.c_void_p,c.c_int32,c.c_char_p,c.c_bool
class Params(c.Structure):
    # Win64 passes aggregates larger than 8 bytes indirectly. Only set n_ctx.
    _fields_=[('n_ctx',c.c_uint32),('_storage',c.c_uint64*80)]

class Native:
    def __init__(self):
        import hashlib
        if sys.platform != "win32" or c.sizeof(P) != 8:
            raise RuntimeError("Windows x64 확인 환경 전용입니다. --engine ollama를 사용하세요.")
        root=Path.home()
        lib=root/'AppData/Local/Programs/Ollama/lib/ollama'
        digest=hashlib.sha256((lib/"libllama.dll").read_bytes()).hexdigest()
        if digest != "964a737fd553199cdbae34d584d63f0112d042977e06c017c85b6db3e3ffd80e":
            raise RuntimeError("실험용 DLL 버전이 다릅니다. --engine ollama를 사용하세요.")
        models=root/'.ollama/models'
        manifest=json.loads((models/'manifests/registry.ollama.ai/library/qwen3/4b-instruct-2507-q4_K_M').read_text())
        blob=next(x['digest'] for x in manifest['layers'] if x['mediaType'].endswith('.model'))
        path=models/'blobs'/blob.replace(':','-')
        assert path.open('rb').read(4)==b'GGUF'
        self.dirs=[os.add_dll_directory(str(lib))]
        gg=c.CDLL(str(lib/'ggml.dll'))
        self.ll=c.CDLL(str(lib/'libllama.dll'))
        gg.ggml_backend_load_all_from_path.argtypes=[S]
        gg.ggml_backend_load_all_from_path(bytes(lib))
        def bind(name,ret,*args):
            f=getattr(self.ll,'llama_'+name)
            f.restype=ret;f.argtypes=args
            return f
        bind('backend_init',None)()
        mp=bind('model_default_params',Params)()
        self.model=bind('model_load_from_file',P,S,Params)(bytes(path),mp)
        if not self.model:raise RuntimeError('GGUF')
        self.v=bind('model_get_vocab',P,P)(self.model)
        cp=bind('context_default_params',Params)()
        cp.n_ctx=2048
        self.ctx=bind('init_from_model',P,P,Params)(self.model,cp)
        if not self.ctx:raise RuntimeError('context')
        self.mem=bind('get_memory',P,P)(self.ctx)
        self.clear=bind('memory_clear',None,P,B)
        self.tokenize=bind('tokenize',I,P,S,I,P,I,B,B)
        self.batch=bind('batch_get_one',Params,P,I)
        self.decode=bind('decode',I,P,Params)
        self.sampler=bind('sampler_init_greedy',P)()
        self.sample=bind('sampler_sample',I,P,P,I)
        self.stop=bind('vocab_is_eog',B,P,I)
        self.piece=bind('token_to_piece',I,P,I,P,I,I,B)
        self.release=bind('free',None,P)
        self.fm=bind('model_free',None,P)
        self.fs=bind('sampler_free',None,P)

    def close(self):
        self.fs(self.sampler);self.release(self.ctx);self.fm(self.model)
    def __call__(self,role,msg,limit=65):
        self.clear(self.mem,True)
        prompt=f"<|im_start|>system\n{role}<|im_end|>\n<|im_start|>user\n{msg}<|im_end|>\n<|im_start|>assistant\n".encode()
        toks=(I*2048)();n=self.tokenize(self.v,prompt,len(prompt),toks,2048,True,True)
        if not 0<n<2048-limit:raise ValueError('length')
        result=bytearray();buf=c.create_string_buffer(512)
        for _ in range(limit):
            if self.decode(self.ctx,self.batch(toks,n))!=0:raise RuntimeError('decode')
            v=self.sample(self.sampler,self.ctx,-1)
            if self.stop(self.v,v):break
            size=self.piece(self.v,v,buf,512,0,False)
            if size<0:raise ValueError('piece')
            result.extend(buf.raw[:size]);toks[0]=v;n=1
        return result.decode('utf8','ignore').strip()

if __name__=='__main__':
    a=Native()
    print(a('감정을 한 단어로 분류하세요.','하드 모드가 잠겼어요. 너무 불안해요.'))
    a.close()


