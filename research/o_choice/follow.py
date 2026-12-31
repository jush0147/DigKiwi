"""Separate from the two registered arms. Reuse those exact same draws."""
from trial import out,roots,sample,expected,here,hashlib,Path,sys,json,gzip,subprocess,ThreadPoolExecutor,as_completed
host=Path(sys.argv[2]).resolve()
mode=sys.argv[1]
assert mode in ('run','repeat')
folder=here/'follow'
folder.mkdir(exist_ok=True)
m=json.load(open(out/'draw.json'))
assert m['tapes']==sample(m['master'])
if mode=='run':assert hashlib.sha256(host.read_bytes()).hexdigest()==expected

def batch(job):
    i,b=job
    root=roots[i]
    f=folder/f"{root['game']:02}-{b:02}.json.gz"
    data=dict(root=root,tests=m['tapes'][i][b:b+8])
    buf=subprocess.check_output(['node',here/'follow.mjs',host],input=json.dumps(data).encode())
    if mode=='run':
        with f.open('xb') as fp:fp.write(gzip.compress(buf,mtime=0))
    else:assert json.loads(buf)==json.load(gzip.open(f))
    return f.name

with ThreadPoolExecutor(4)as pool:
    jobs=[pool.submit(batch,(i,b)) for i in [3,2,4,0,1,6,5]for b in range(0,32,8)]
    for f in as_completed(jobs):print(f.result(),flush=True)
