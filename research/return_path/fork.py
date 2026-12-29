from summarize_return import HERE,read,src,dump,mod
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import sys,secrets,random,json,gzip,subprocess,time
git=mod['git']
out=HERE/'probe'
def generate(master):
    rng=random.Random(master)
    pieces='IOTSZJL'
    cases=[]
    for i in range(64):
        plans,_=read(src/f'{i:02}.json.gz')
        rows=[json.loads(x)for x in gzip.open(src/f'{i:02}.jsonl.gz')]
        for t,f in enumerate(plans):
            if not f or not f['offers']:continue
            v,=f['offers']
            o=rows[t]['observation']
            a=o['current']+''.join(o['next'])
            used=t%7
            pool=''.join(x for x in pieces if not used or x not in a[-used:])
            assert f['pool']==pool
            for j,p in enumerate(pool):
                if not v['leaves'][j]:continue
                tests=[]
                for _ in range(12):
                    b=pool.replace(p,'')
                    q=a+p+''.join(rng.sample(b,len(b)))
                    while len(q)<18:q+=''.join(rng.sample(pieces,7))
                    h=[(m^1023).bit_length()-1 for m in reversed(o['rows'][:9])]
                    while len(h)<21:
                        k=rng.choice([0,9]+list(range(1,9))*2)
                        if k!=h[-1]:h.append(k)
                    tests.append(dict(q=q[:18],h=h))
                cases.append(dict(i=i,t=t,p=p,o=o,first=[rows[t]['decision']['inputs'],v['keys']],
                         answers=[f['second'][j],v['reply'][j]],tests=tests))
    assert len(cases)==39
    return cases

def draw():
    assert not out.exists() and not git('status','--porcelain')
    master=secrets.token_hex(32)
    m=dict(freeze=git('rev-parse','HEAD').decode().strip(),utc=datetime.now(timezone.utc).isoformat(),
           master=master,cases=generate(master))
    out.mkdir()
    (out/'manifest.json').write_text(json.dumps(m,indent=1)+'\n')

def run(mode,b):
    m=json.loads((out/'manifest.json').read_bytes())
    assert m['cases']==generate(m['master'])
    if mode=='play':
        assert not git('status','--porcelain')
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!research/return_path/probe/manifest.json')
        assert mod['hashes'](b)==json.loads((src/'draw.json').read_bytes())['binaries']
    def one(idx):
        result=json.loads(subprocess.check_output(['node',HERE/'fork.mjs',b/'switch-host'],
                                                  input=json.dumps(m['cases'][idx]),text=True))
        assert len(result)==24
        dest=out/f'{idx:02}.json.gz'
        if mode=='play':dump(dest,result)
        else:assert result==read(dest)
    start=time.monotonic()
    with ThreadPoolExecutor(4)as p:
        for j,_ in enumerate(p.map(one,range(len(m['cases']))),1):
            if j%4==0 or j==39:print(mode,j,round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='draw':draw()
    else:run(sys.argv[1],Path(sys.argv[2]).resolve())
