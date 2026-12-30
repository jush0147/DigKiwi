"""Draw 16 independent crossed blocks for each of four fixed roots."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from datetime import datetime,timezone
import gzip,json,random,secrets,subprocess,sys,time,hashlib
HERE=Path(__file__).resolve().parent
OUT=HERE/'trial'
letters='IOTSZJL'
blocks=16
def git(*args):
    return subprocess.check_output(['git',*args],cwd=HERE).decode().strip()
def choices():
    return json.loads(subprocess.check_output(['node',HERE/'choices.mjs']))
def sample(master):
    rng=random.Random(master)
    cases=[]
    for root in choices():
        o=root['o']
        shown=o['current']+''.join(o['next'])
        n=root['t']%7
        b=''.join(x for x in letters if n==0 or x not in shown[-n:])
        assert root['pool']==b and len(b)==7-n
        def supply():
            v=shown+''.join(rng.sample(b,len(b)))
            while len(v)<216-root['t']:v+=''.join(rng.sample(letters,7))
            return v
        def garbage():
            v=[(m^1023).bit_length()-1 for m in reversed(o['rows'][:9])]
            while len(v)<o['remaining']:
                h=rng.choice([0,9]+list(range(1,9))*2)
                if h!=v[-1]:v.append(h)
            return v
        runs=[]
        for _ in range(blocks):
            qs=[supply(),supply()]
            hs=[garbage(),garbage()]
            runs.append([dict(q=q,h=h)for q in qs for h in hs])
        cases.append(dict(root=root,runs=runs))
    return cases
def draw(host):
    assert not OUT.exists() and not git('status','--porcelain')
    sha=hashlib.sha256(host.read_bytes()).hexdigest()
    assert sha==json.loads((HERE.parent/'return_path/blind/draw.json').read_bytes())['binaries']['switch-host']
    master=secrets.token_hex(32)
    m=dict(freeze=git('rev-parse','HEAD'),utc=datetime.now(timezone.utc).isoformat(),master=master,host=sha,cases=sample(master))
    OUT.mkdir()
    (OUT/'manifest.json').write_text(json.dumps(m,indent=1)+'\n')
def run(host,mode):
    m=json.loads((OUT/'manifest.json').read_bytes())
    assert m['cases']==sample(m['master'])
    if mode=='run':
        assert hashlib.sha256(host.read_bytes()).hexdigest()==m['host']
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!trial/manifest.json',':!trial.py',':!play.mjs',':!TRANSPORT.md')
    def one(job):
        idx,c=job
        root=c['root']
        dest=OUT/f"{root['t']}-{idx:02}.json.gz"
        tests=sum(c['runs'][idx:idx+2],[])
        data=dict(root=root,tests=tests)
        if mode=='run'and dest.exists():raise FileExistsError(dest)
        r=subprocess.check_output(['node',HERE/'play.mjs',host],input=json.dumps(data).encode())
        if mode=='run':dest.write_bytes(gzip.compress(r,mtime=0))
        else:assert json.loads(r)==json.load(gzip.open(dest))
        return dest.name
    start=time.monotonic()
    jobs=[(i,c)for c in m['cases']for i in range(0,blocks,2)]
    with ThreadPoolExecutor(4)as p:
        for n,f in enumerate(as_completed([p.submit(one,j) for j in jobs]),1):
            print(n,f.result(),round(time.monotonic()-start,1),flush=True)
if __name__=='__main__':
    mode=sys.argv[1]
    host=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(host)
    else:run(host,mode)
