"""Offline forks only. Keep the player and intervention paths separate from tapes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv, gzip, json, subprocess, sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'shortlists'
SEEDS=json.loads((BASE/'blind/draw.json').read_bytes())['seeds']

def read(p):
    return json.loads(gzip.decompress(p.read_bytes()))

def write(p,x):
    p.write_bytes(gzip.compress(json.dumps(x,separators=(',',':')).encode(),mtime=0))

def roots():
    buttons=dict(read(BASE/'data/joint_keys.gz'))
    cases=[{} for _ in SEEDS]
    for j,r in enumerate(csv.DictReader((BASE/'data/joint.csv').open())):
        if r['group']=='live' and r['grade']=='2':
            i,t=int(r['i']),int(r['t'])
            assert t not in cases[i]
            cases[i][t]=(r,buttons[j])
    assert sum(map(len,cases))==1153
    return cases

def tape(i):
    path=BASE/'blind'/f'{i:02}.jsonl.gz'
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()[:-1]]

def stored(i,t,o,r,p):
    return [p[:1],p]

def collect(b,d,intervene=stored):
    d.mkdir(exist_ok=True,parents=True)
    def visit(job):
        i,events=job
        a=tape(i)
        prefix=[r['decision']['inputs'] for r in a]
        jobs=[]
        for t,(r,p) in events.items():
            o=a[t]['observation']
            assert o['locked']==t and o['hold'] and o['remaining']>=15
            plans=intervene(i,t,o,r,p)
            jobs.append(dict(seed=SEEDS[i],o=o,prefix=prefix[:t],plans=plans))
        info=''.join(json.dumps(z,separators=(',',':'))+'\n' for z in jobs)
        raw=subprocess.check_output([b/'repair-host'],input=info,text=True)
        out=[]
        for t,j,line in zip(events,jobs,raw.splitlines(),strict=True):
            arms=json.loads(line)
            for arm,plan in zip(arms,j['plans'],strict=True):
                assert arm['status']=='limit' and arm['pieces']==t+14
                assert [k for o,k in arm['trace'][:len(plan)]]==plan
            out.append([t,arms])
        write(d/f'{i:02}.json.gz',out)
        return len(out)
    with ThreadPoolExecutor(max_workers=4) as ex:
        print(sum(ex.map(visit,enumerate(roots()))),'forks')

if __name__=='__main__':
    collect(*map(Path,sys.argv[1:]))
