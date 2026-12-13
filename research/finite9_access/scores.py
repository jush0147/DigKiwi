from access import *
from collections import Counter


def trace(job):
    g,j,a=job
    req=dict(**case(g['i']),roll=[t['inputs'] for t in g['roll']],trace_scores=True,
             arm=ARMS[a],world=14027001001+2*g['i']+j)
    p=subprocess.run(['prlimit','--cpu=90:91','--',ROOT/'target/release/examples/full_cheese','--projection'],
                     cwd=ROOT,text=True,input=json.dumps(req),capture_output=True,timeout=200)
    assert p.returncode==0,p.stderr
    return json.loads(p.stdout)


def main(mode):
    games=[]
    for start in range(0,16,4):
        with gzip.open(DATA/f'batch{start}.jsonl.gz') as f:
            games.extend(map(json.loads,f))
    jobs=[(g,j,a) for g in games for j in range(2) for a in range(2)]
    path=DATA/'scores.jsonl.gz'
    if mode=='write':
        with ThreadPoolExecutor(4) as pool:
            rows=list(pool.map(trace,jobs))
        with gzip.open(path,'wt') as f:
            for r in rows:
                print(json.dumps(r,separators=(',',':')),file=f)
    else:
        with gzip.open(path) as f:
            rows=list(map(json.loads,f))
    c=Counter()
    for (g,j,a),r in zip(jobs,rows,strict=True):
        assert [x[0] for x in r]==[t['inputs'] for t in g['arms'][2*j+a]['finite']]
    for (g,j,_),u,v in zip(jobs[::2],rows[::2],rows[1::2],strict=True):
        for k,((x,p),(y,q)) in enumerate(zip(u,v)):
            if p:
                c['scored']+=1
                c['promoted']+=int(g['arms'][2*j+1]['finite'][k]['performance']['searches'][0]['branches']['world_promotions']>0)
                c['scores_changed']+=int(p!=q)
                c['move_changed']+=int(x!=y)
            for l,r in zip(p,q,strict=True):
                assert l[:-1]==r[:-1]
                c['roots']+=1
                c['changed_roots']+=int(l!=r)
                for m,n in zip(l[-1],r[-1],strict=True):
                    c['worlds']+=1
                    c['changed_worlds']+=int(m!=n)
            if x!=y:
                break
    print(c)


if __name__=='__main__':
    main(sys.argv[1])
