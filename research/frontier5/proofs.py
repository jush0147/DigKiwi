"""Small verification path from the atlas archive and two historical tapes."""
from atlas import *
from tree import I

def proofs(build,src,dst):
    catalog={int(k):v for k,v in json.loads((src/'atlas.json').read_bytes()).items()}
    assert sorted(catalog)==sorted(I)
    batches={};jobs=[];wanted=[]
    allproofs={}
    lookup={}
    for u,r in sorted(catalog.items()):
        group,i,t=(r[k] for k in ('archive','i','t'))
        name=ROOT/group/f'{i:02}.jsonl.gz'
        if name not in batches:batches[name]=gzip.decompress(name.read_bytes()).splitlines()
        o=json.loads(batches[name][t])['observation']
        assert o['locked']==t and list(query(o,5))==r['query']
        assert r['frontier']==list(frontier(u))
        assert set(map(int,r['paths']))==set(frontier(u))-{0}
        lookup[u]=(None,None,None,None,r['query'],None)
        allproofs[u]={}
        for a,path in r['paths'].items():
            jobs.append((dict(o,next=o['next'][:4]+['I']),'',path))
            wanted.append((u,int(a)))
    assert prove(build,lookup)=={u:{int(a):n for a,n in r['nodes'].items()} for u,r in catalog.items()}
    locks=0
    for (u,a),(steps,_,_) in zip(wanted,check(jobs),strict=True):
        locks+=len(steps)
        assert sum(z['digs']<<(4-j) for j,z in enumerate(steps))==a
        allproofs[u][a]=[z['keys'] for z in steps]
    dump(dst/'keys.gz',json.dumps(allproofs,sort_keys=True).encode())
    print(len(catalog),'classes',len(jobs),'witnesses',locks,'locks')
    for u in [DOWN[21],DOWN[21]^(1<<21)]:
        print(catalog[u])
if __name__=='__main__':proofs(*map(Path,sys.argv[1:]))
