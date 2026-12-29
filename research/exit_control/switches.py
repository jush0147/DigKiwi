"""Within each archived pair, randomize a single same-bag exchange."""
from outcomes import *
from register_exits import git
from itertools import permutations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import random,secrets,time
PROBE=HERE/'probe'
P='IOTSZJL'
K=16

def edges(o,f):
    z=f['pair']
    n=z['D']-2
    labels={w:a+b for w,a,b in zip(z['W'],z['pos']['labels'],z['neg']['labels'],strict=True)}
    if not {'YN','NN'}<=set(labels.values()):return []
    q=o['current']+''.join(o['next'])
    k=(o['locked']+7)%7
    pool=''.join(p for p in P if not k or p not in q[-k:])
    fixed,bag=(pool,P) if len(pool)<n else ('',pool)
    out=[]
    for perm in permutations(bag):
        a=fixed+''.join(perm)
        if labels[a[:n]]!='YN':continue
        for j in range(len(fixed),n):
            for r in range(j+1,len(a)):
                b=a[:j]+a[r]+a[j+1:r]+a[j]+a[r+1:]
                if labels[b[:n]]=='NN':out.append([a,b])
    return out

def generate(master):
    rng=random.Random(master)
    worlds={}
    for i in range(N):
        _,f,_,rows,_=load(i)
        if not f:continue
        o=rows[f['t']]['observation']
        pairs=edges(o,f)
        if not pairs:continue
        tests=[]
        for j in range(K):
            a,b=rng.choice(pairs)
            q=o['current']+''.join(o['next'])
            rest=''
            while len(rest)+len(q)+len(a)<18:rest+=''.join(rng.sample(P,len(P)))
            h=[(v^1023).bit_length()-1 for v in reversed(o['rows'][:o['garbage_rows']])]
            while len(h)<21:
                x=rng.choice([0,9]+list(range(1,9))*2)
                if x!=h[-1]:h.append(x)
            tests.append(dict(plus=(q+a+rest)[:18],off=(q+b+rest)[:18],h=h))
        worlds[str(i)]=dict(edges=len(pairs),tests=tests)
    return worlds

def draw():
    assert not PROBE.exists() and not git('status','--porcelain')
    master=secrets.token_hex(32)
    m=dict(freeze=git('rev-parse','HEAD').decode().strip(),utc=datetime.now(timezone.utc).isoformat(),
           master=master,worlds=generate(master))
    PROBE.mkdir()
    (PROBE/'manifest.json').write_text(json.dumps(m,indent=1)+'\n')
    print('pairs',len(m['worlds']))

def play(mode,b):
    m=json.loads((PROBE/'manifest.json').read_bytes())
    assert m['worlds']==generate(m['master'])
    if mode=='play':
        assert not git('status','--porcelain')
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!research/exit_control/probe/manifest.json')
    def one(idx):
        i=int(idx)
        _,f,_,rows,_=load(i)
        job=dict(f=f,o=rows[f['t']]['observation'],tests=m['worlds'][idx]['tests'])
        result=json.loads(subprocess.check_output(['node',HERE/'switches.mjs',b/'switch-host'],
                                                  input=json.dumps(job),text=True))
        assert len(result)==4*K
        path=PROBE/f'{i:02}.json.gz'
        if mode=='play':save(path,result)
        else:assert result==read(path)
    start=time.monotonic()
    with ThreadPoolExecutor(4)as p:
        for j,_ in enumerate(p.map(one,m['worlds']),1):
            print(j,round(time.monotonic()-start,2),flush=True)

if __name__=='__main__':
    if sys.argv[1]=='draw':draw()
    else:play(sys.argv[1],Path(sys.argv[2]).resolve())
