"""Fixed public decisions paired on common conditional source and hole tapes."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from pathlib import Path
import random,secrets,hashlib,json,sys,subprocess,gzip,time
here=Path(__file__).resolve().parent
out=here/'trial'
letters='IOTSZJL'
roots=json.loads((here/'results/roots.json').read_bytes())
expected=json.loads((here.parent/'return_path/blind/draw.json').read_bytes())['binaries']['switch-host']

def git(*args):
    return subprocess.check_output(['git',*args],cwd=here).decode().strip()

def sample(master):
    rng=random.Random(master)
    tapes=[]
    for root in roots:
        o=root['o']
        q=o['current']+''.join(o['next'])
        k=o['locked']%7
        pool=''.join(p for p in letters if k==0 or p not in q[-k:])
        assert root['pool']==pool and len(pool)==7-k
        block=[]
        for i in range(32):
            src=q+''.join(rng.sample(pool,len(pool)))
            while len(src)<216-root['t']:
                src+=''.join(rng.sample(letters,7))
            holes=[(r^1023).bit_length()-1 for r in reversed(o['rows'][:o['garbage_rows']])]
            while len(holes)<o['remaining']:
                h=rng.choice([0,9]+list(range(1,9))*2)
                if h!=holes[-1]:holes.append(h)
            block.append(dict(q=src,h=holes))
        tapes.append(block)
    return tapes

def draw(host):
    assert not out.exists() and not git('status','--porcelain')
    assert hashlib.sha256(host.read_bytes()).hexdigest()==expected
    master=secrets.token_hex(32)
    m=dict(freeze=git('rev-parse','HEAD'),utc=datetime.now(timezone.utc).isoformat(),
           master=master,host=expected,tapes=sample(master))
    out.mkdir()
    (out/'draw.json').write_text(json.dumps(m,indent=1)+'\n')

def play(mode,host):
    m=json.load(open(out/'draw.json'))
    assert m['tapes']==sample(m['master'])
    if mode=='run':
        assert hashlib.sha256(host.read_bytes()).hexdigest()==m['host']==expected
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!trial')
        assert not git('status','--porcelain','--','trial/draw.json')
    def batch(j):
        i,b=j
        root=roots[i]
        path=out/f"{root['game']:02}-{b:02}.json.gz"
        if mode=='run' and path.exists():
            json.load(gzip.open(path))
            return 'retained '+path.name
        job=dict(root=root,tests=m['tapes'][i][b:b+8])
        buf=subprocess.check_output(['node',here.parent/'shortfall/play.mjs',host],input=json.dumps(job).encode())
        data=json.loads(buf)
        assert len(data)==24
        for a,f,w in zip(data[::3],data[1::3],data[2::3],strict=True):
            assert a==dict(f,arm='P0') and f['arm']=='F0' and w['arm']=='W'
            assert w['trace'][0]==root['wideKeys'] and f['trace'][0]==root['arms'][0]['keys'][0]
        buf=json.dumps([v for v in data if v['arm']!='P0'],separators=(',',':')).encode()
        if mode=='run':
            with path.open('xb')as f:f.write(gzip.compress(buf,mtime=0))
        else:assert json.loads(buf)==json.load(gzip.open(path))
        return path.name
    start=time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        tasks=[pool.submit(batch,(i,b)) for b in range(0,32,8)for i in [3,2,4,0,1,6,5]]
        for result in as_completed(tasks):print(result.result(),round(time.monotonic(),2),flush=True)
if __name__=='__main__':
    _,mode,host=sys.argv
    assert mode in ('draw','run','repeat')
    if mode=='draw':draw(Path(host).resolve())
    else:play(mode,Path(host).resolve())
