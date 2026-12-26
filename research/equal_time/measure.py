"""Predeclared conditional contrasts and crossed-source diagnostics."""
from audit import trajectories
from choose import *
from itertools import permutations
from functools import lru_cache
import numpy as np
NBOOT=10000

@lru_cache(None)
def multiplicities(n):
    ids=np.random.default_rng(160176).integers(0,n,size=(NBOOT,n))
    m=np.zeros((NBOOT,n),int)
    np.add.at(m,(np.arange(NBOOT)[:,None],ids),1)
    return m

def estimate(groups,arr):
    # One row of arr per retained case. The nine scenario cells are internal.
    ids,ix=np.unique(groups,return_inverse=True)
    vals=np.array(arr,float)
    num=np.bincount(ix,weights=vals)
    den=np.bincount(ix)
    m=multiplicities(len(ids))
    boot=(m@num)/(m@den)
    return dict(mean=float(np.mean(vals)),ci=np.quantile(boot,[.025,.975]).tolist(),
                game_equal=float((num/den).mean()),games=len(ids),cases=len(vals))

def pairing(rows,x,y):
    # Positive D means x digs more. Compare the winner to a fair coin.
    dx=rows[x]-rows[y]
    products=defaultdict(list)
    choices=defaultdict(list)
    training=[]
    diagonal=[]
    for i in range(3):
        for j in range(3):
            d=dx[:,i,j]
            rest=dx[:,np.arange(3)!=i][:,:,np.arange(3)!=j]
            training.append(d*np.sign(rest.mean((1,2)))/2)
            for k in range(3):
                for l in range(3):
                    tag=('same' if i==k and j==l else 'pieces' if i==k else
                         'holes' if j==l else 'neither')
                    products[tag].append(d*dx[:,k,l])
                    choices[tag].append(np.sign(d)*dx[:,k,l]/2)
    for perm in permutations(range(3)):
        diagonal.append(abs(dx[:,range(3),perm].mean(1))/2)
    stats=lambda v:np.mean(v,axis=0)
    p={k:stats(v) for k,v in products.items()}
    d0=p['neither']
    effect=dict(repeat=d0,pieces=p['pieces']-d0,holes=p['holes']-d0,
                interaction=p['same']-p['pieces']-p['holes']+d0)
    assert np.allclose(sum(effect.values()),p['same'])
    gain={k:stats(v) for k,v in choices.items()}
    gain.update(train2x2=stats(training),three_abs=stats(diagonal),
                grid_abs=abs(dx.mean((1,2)))/2,over_x=np.maximum(-dx.mean((1,2)),0),
                fixed=dx.mean((1,2))/2)
    return dict(**effect,total=p['same'],**{'gain_'+k:v for k,v in gain.items()})

def analyze(src,dst):
    plans=json.loads((HERE/'design/plans.json').read_bytes())
    N=len(plans)
    ids=np.array([p['i'] for p in plans])
    raw=np.empty((N,3,3,5,13),int)
    active=np.array([p['arm'] for p in plans])
    w=[]
    for j,r in enumerate(plans):
        draws=trajectories(src,j)
        for cell,paths in enumerate(draws):
            ip,ih=divmod(cell,3)
            for a,which in enumerate(r['arm']):
                g=paths[which]
                ds=[7+digs(g,t-r['t']) for t in range(12,25)]
                raw[j,ip,ih,a]=ds
                row=dict(case=j,i=r['i'],ix=r['ix'],p=ip,h=ih,t7=r['t'],forced_t8=r['u'],
                         arm=ARMS[a],path=which,status=g['status'])
                row.update({f'd{t}':int(z) for t,z in enumerate(ds,12)})
                w.append(row)
    table(dst/'worlds.csv',w)
    d=raw[:,:,:,:,-1]
    means=d.mean(axis=(1,2))
    percase=[]
    for j,r in enumerate(plans):
        row=dict(case=j,i=r['i'],ix=r['ix'],t7=r['t'],forced_t8=r['u'])
        for a,name in enumerate(ARMS):
            row[name+'_path']=r['arm'][a]
            row[name+'_sum']=int(d[j,:,:,a].sum())
        percase.append(row)
    table(dst/'cases.csv',percase)
    out=dict(cases=N,starts=len(np.unique(ids)),worlds=9*N,replicas=len(w),
             simulated=9*sum(len(p['plans']) for p in plans),primary='shape-press / all / digs24',
             arms={},comparisons={})
    for a,name in enumerate(ARMS):
        out['arms'][name]=dict(sums=raw[:,:,:,a,:].sum((0,1,2)).tolist(),
            digs24=estimate(ids,means[:,a]),by12=int(np.sum(raw[:,:,:,a,0]>=8)),
            ge15=int(np.sum(d[:,:,:,a]>=15)),ge16=int(np.sum(d[:,:,:,a]>=16)))
    for a in range(1,5):
        for b in range(a):
            tag=ARMS[a]+'-'+ARMS[b]
            summary=out['comparisons'][tag]={}
            both=active[:,a]!=active[:,b]
            for sub,mask in [('all',np.ones(N,bool)),('changed',both)]:
                diff=d[mask,:,:,a]-d[mask,:,:,b]
                groups=ids[mask]
                agg=diff.sum((1,2))
                substats=summary[sub]=dict(digs24=estimate(groups,agg/9),
                    win_tie_loss=[int(np.sum(np.sign(agg)==sign)) for sign in (1,0,-1)],
                    cells=[int(np.sum(np.sign(diff)==sign)) for sign in (1,0,-1)])
                for cut in [15,16]:
                    delta=(d[mask,:,:,a]>=cut).astype(int)-(d[mask,:,:,b]>=cut).astype(int)
                    substats['ge'+str(cut)]=estimate(groups,delta.mean((1,2)))
                if sub=='changed':
                    calc=pairing({a:d[mask,:,:,a],b:d[mask,:,:,b]},a,b)
                    summary['transfer']={k:estimate(groups,v) for k,v in calc.items()}
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    for a,info in out['arms'].items():print(a,info['digs24']['mean'],info['ge15'],info['ge16'])
    for tag,item in out['comparisons'].items():print(tag,item['all']['digs24'])
    return out

if __name__=='__main__':analyze(*map(Path,sys.argv[1:]))
