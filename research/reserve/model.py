"""Conditional V2 Wide outcome regression, fitted only to old on-policy locks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import numpy as np

HERE=Path(__file__).resolve().parent
OLD={'convert':'wide','relay':'wide','sub160':'wide','ledge':'v2','sprint3':'wide_v2'}
COLORS='IOTSZJL'


def games():
    seeds=set()
    for label,arm in OLD.items():
        folder=HERE.parent/label/'results'
        with ZipFile(folder/'games.zip') as z:
            for i,seed in enumerate(json.loads((folder/'draw.json').read_bytes())['seeds']):
                assert seed not in seeds
                seeds.add(seed)
                *turns,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines())
                assert end['seed']==seed and end['status']=='finish'
                yield len(seeds),turns
    assert len(seeds)==432


def batch(cmd,rows):
    prompt=b''.join(json.dumps(x,separators=(',',':')).encode()+b'\n' for x in rows)
    out=subprocess.check_output(cmd,input=prompt)
    result=list(map(json.loads,out.splitlines()))
    assert len(result)==len(rows)
    return result


def vector(after,x):
    if x is None:
        return None
    o=after['observation']
    hand=o['current'] if after['swap'] else o['hold']
    assert len(x)==120
    # Hand and the five consecutive visible draws, never the next reveal.
    pieces=[int(c==v) for v in [hand,*o['next']] for c in COLORS]
    bits=[(r>>i)&1 for r in after['cap'][:4] for i in range(10)]
    return x+pieces+bits


def encode(binary,pairs):
    req=[dict(observation=o,inputs=keys) for o,keys in pairs]
    rows=[r for chunk in batch(['node',HERE/'after.mjs'],[req[i:i+512] for i in range(0,len(req),512)]) for r in chunk]
    valid=[r for r in rows if r is not None]
    def part(j):
        return batch([binary],valid[j::4])
    with ThreadPoolExecutor(4) as pool:
        chunks=list(pool.map(part,range(4)))
    it=iter(chunks[i%4][i//4] for i in range(len(valid)))
    return [(a['dig'],vector(a,next(it))) if a is not None else (None,None) for a in rows]


def training(binary):
    features=[]
    samples=0
    buf=[]
    def flush():
        data=encode(binary,[(o,k) for i,o,k,_,_ in buf])
        for (i,o,keys,first,remaining),(dig,x) in zip(buf,data,strict=True):
            if x is not None:
                assert dig==first
                features.append([i,dig,remaining,*x])
        buf.clear()
    for i,g in games():
        for t in range(8,120):
            o=g[t]['observation']
            if o['hold'] and o['remaining']>=35 and o['garbage_rows']>=3:
                next_rem=g[t+1]['observation']['remaining']
                buf.append((i,o,g[t]['decision']['inputs'],o['remaining']-next_rem,
                            next_rem-g[t+20]['observation']['remaining']))
                samples+=1
        if len(buf)>6000:
            flush()
    flush()
    print('samples',samples,'usable',len(features),flush=True)
    return np.array(features,dtype='<i4')


def predict(params,x,dig):
    a=np.clip((x-params['mu'])/params['sd'],-5,5)
    for k in range(3):
        a=a@params[f'w{k}']+params[f'b{k}']
        if k<2:
            a=np.maximum(a,0.)
    p=np.clip(a[:,1:]/3,0,1)
    p=np.minimum.accumulate(p,axis=1)
    i=np.arange(len(x))
    return np.stack([a[:,0]+10+dig,p[i,1-dig],p[i,2-dig]],axis=1)


def fit(a,folder):
    import sklearn
    from sklearn.neural_network import MLPRegressor
    from sklearn.metrics import roc_auc_score
    info=dict(rows=len(a),inputs=a.shape[1]-3,digest=sha256(a.tobytes()).hexdigest(),sklearn=sklearn.__version__)
    x=a[:,3:].astype(float)
    dig=a[:,1]
    y=a[:,2]
    z=np.stack([y-10,3*(y>=11),3*(y>=12),3*(y>=13)],axis=1)
    for final in (False,True):
        use=np.ones(len(a),bool) if final else a[:,0]%5!=0
        mu=x[use].mean(0)
        sd=np.maximum(.1,x[use].std(0))
        net=MLPRegressor(hidden_layer_sizes=(48,16),batch_size=512,alpha=2.,learning_rate_init=.003,
                         random_state=917,max_iter=24,tol=0,n_iter_no_change=25)
        net.fit(np.clip((x[use]-mu)/sd,-5,5),z[use])
        pars=dict(mu=mu,sd=sd)
        for i,(w,b) in enumerate(zip(net.coefs_,net.intercepts_)):
            pars[f'w{i}']=w
            pars[f'b{i}']=b
        if not final:
            val=~use
            pred=predict(pars,x[val],dig[val])
            target=(y+dig)[val]
            info.update(validation=dict(n=len(target),mse=float(np.mean((pred[:,0]-target)**2)),
                   constant=float(target.var()),auc12=roc_auc_score(target>=12,pred[:,1]),
                   auc13=roc_auc_score(target>=13,pred[:,2])))
    np.savez_compressed(folder/'after.npz',**pars)
    info['model']=sha256((folder/'after.npz').read_bytes()).hexdigest()
    (folder/'fit.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('cache',type=Path)
    parser.add_argument('--binary',type=Path)
    args=parser.parse_args()
    if args.binary:
        np.save(args.cache,training(args.binary))
    fit(np.load(args.cache),args.folder)
