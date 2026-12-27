"""Cluster by original game. Optimal outcomes use hindsight, never a player."""
from fork_menus import R,Path,sys,interventions,identity,table,csv,due
import numpy as np
import json

def stats(x,seed=140016):
    x=np.asarray(x,dtype=int)
    assert x.shape[1]==2
    samples=np.random.default_rng(seed).integers(len(x),size=(10000,len(x)))
    z=x[samples].sum(axis=1)
    return dict(n=int(x[:,1].sum()),total=int(x[:,0].sum()),mean=float(x[:,0].sum()/x[:,1].sum()),
                ci=np.quantile(z[:,0]/z[:,1],[.025,.975]).tolist())

def digs(o,arm,k):
    if k>=len(arm['trace']):return o['remaining']-arm['remaining']
    return o['remaining']-arm['trace'][k][0]['remaining']

def evidence(d):
    archive={};exits=[]
    for i,t,seen,items,extra in interventions(d):
        if i not in archive:archive[i]=dict(R.read(d/'other'/f'{i:02}.json.gz'))
        for arm,plan in zip(archive[i][t],extra,strict=True):
            assert [k for o,k in arm['trace'][:len(plan)]]==plan
            code=str(identity(arm['trace'][len(plan)][0],len(plan)))
            assert code not in seen
            seen[code]=arm
        assert set(seen)=={str(z) for z,p in items}
        exits.append(((i,t),list(seen.values())))
    return dict(exits)
def report(d):
    paths=evidence(d)
    counts={(int(r['i']),int(r['t'])):r for r in csv.DictReader((d/'counts.csv').open())}
    rank={(i,t):v for i,t,v in R.read(d/'rank.gz')}
    records=[];names=['single','stored','ranked','best']
    for i,events in enumerate(R.roots()):
        groups=[dict(R.read(d/f'{name}'/f'{i:02}.json.gz')) for name in ['stored','ranked']]
        a=R.tape(i)
        assert all(set(s)==set(events)for s in groups)
        for t,(r,p) in events.items():
            o=a[t]['observation'];s,w=groups[0][t];e,=groups[1][t]
            v=paths.get((i,t),[])
            assert len(v)==int(counts[i,t]['probed'])
            for x,keys in [(s,p[:1]),(w,p),(e,rank[i,t])]:
                assert [k for _,k in x['trace'][:len(keys)]]==keys
            for arm in [s,w,e]+v:
                assert arm['trace'][0][0]==o and arm['status']=='limit' and arm['pieces']==t+14
                if arm is not s:assert all(digs(o,arm,j)>=n for j,n in enumerate(due(r)))
            assert any(o['remaining']-a[t+j]['observation']['remaining']<n for j,n in enumerate(due(r)))
            z=dict(counts[i,t],stored_length=len(p),ranked_length=len(rank[i,t]),changed=int(p!=rank[i,t]))
            for k in range(1,15):
                y=o['remaining']-a[t+k]['observation']['remaining']
                z[f'wide{k}']=y
                gains=[digs(o,u,k)-y for u in (s,w,e)]
                if v:gains.append(max(digs(o,u,k)-y for u in v))
                for name,val in zip(names,gains):z[f'{name}{k}']=val
                z[f'choice{k}']=gains[2]-gains[1]
            records.append(z)
    table(d/'contrast.csv',sorted(records,key=lambda z:-int(z['probed'])))
    groups={'all':records,'fixed':[v for v in records if int(v['probed'])==1],
            'multiple':[v for v in records if int(v['probed'])>1],
            'exact':[v for v in records if int(v['probed'])>0],
            'other':[v for v in records if int(v['probed'])==0]}
    out={}
    for name,group in groups.items():
        out[name]={}
        for arm in names+['choice']:
            if not all(arm+'14'in r for r in group):continue
            for k in [1,6,10,14]:
                field=f'{arm}{k}'
                raw=np.array([z[field]for z in group])
                cluster=np.zeros((64,2),int)
                for r in group:cluster[int(r['i'])]+=(r[field],1)
                out[name][field]=dict(stats(cluster),wins=int((raw>0).sum()),losses=int((raw<0).sum()))
        print(name,len(group),[(k,round(v['mean'],3))for k,v in out[name].items() if k.endswith('14')])
    (d/'summary.json').write_text(json.dumps(out,indent=1)+'\n')
if __name__=='__main__':report(Path(sys.argv[1]))
