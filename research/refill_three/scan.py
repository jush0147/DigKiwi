from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from collections import defaultdict,Counter
import subprocess,json,sys,time
sys.path[:0]=['../refill_machine','../hole_queries']
from graph import bits,maximal
from pack import Problem
from cuts import menus,cover,trie,double
from families import frontier
def probe(row):
    _,i,u,roots,cost=json.loads(subprocess.check_output(["../sixth_preview/target/release/sixth-preview"],input=json.dumps(row).encode()))
    assert not cost['upper']
    counts=Counter()
    for z,(piece,hold,b,rows) in enumerate(roots):
        if len(rows)<5:continue
        pairs=defaultdict(set)
        for r,at,w in rows:
            path=tuple((p,*v)for p,v in r[:3+(at<3)])
            pairs[path[:2]].add(path[2:])
        if not any(len(t)>=5 for t in pairs.values()):continue
        paths=[defaultdict(int)for c in u]
        for r,at,w in rows:
            path=tuple((p,*v)for p,v in r[:3+(at<3)])
            for xy,m in w:
                for j in bits(m):paths[j][path]|=1<<xy
        for c,d in zip(u,paths):
            if len(d)<5:continue
            tree=trie(d)
            high=0
            for a in tree.values():
                for t in a.values():
                    if len(t)<5 and all(isinstance(r,int) or len(r)<=2 for r in t.values()):continue
                    raw=maximal(x for ys in menus(t) for x in ys)
                    if len(raw)>4: high=max(high,len(cover(raw)))
                    if any(not isinstance(r,int) and len(maximal(r.values()))>4 for r in t.values()):high=max(high,10)
            if high<5:continue
            counts[high]+=1
            full=double(menus(tree),False)
            p=Problem(dict(d),(b,hold,row[4][2:],row[2]),3)
            a2=frontier(p,2,None)
            if full!=tuple(a2):
                print('HIT',row,z,c,len(d),high,[m.bit_count()for m in full][:5],[m.bit_count()for m in a2][:5],flush=True)
            elif len(sys.argv)>1 and sys.argv[1]=='verbose':print('almost',row,z,c,len(d),high,flush=True)
    return counts
def run(rows):
    start=time.time()
    total=Counter()
    with ProcessPoolExecutor(4) as pool:
        for i,v in enumerate(pool.map(probe,rows),1):
            total.update(v)
            if i%100==0:print(i,total,round(time.time()-start,1),flush=True)
    print(i,total,round(time.time()-start,1),flush=True)
if __name__=='__main__':
    words=[''.join(w)for w in permutations('OTJSZIL')if w[0]<w[1]]
    run([[3,i,77,[103],w,[4,8,6],"IJLOSTZ"]for i,w in enumerate(words)])
