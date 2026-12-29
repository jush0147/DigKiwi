"""Conditional pairs on reused roots, with the start as the resampling unit."""
from fork import out,generate,read,Path,sys,json
from summarize_return import writecsv
from second import Game,sim
from collections import Counter
import numpy as np

# Adapted from option_value/shifted.py to check the final cap too.
def verify_locks(g,index,shifts):
    trace=g['trace']+[[g['final'],None]]
    for j,(o,inputs) in enumerate(g['trace']):
        engine=Game(o)
        p=o['current']
        engine.start(p)
        if engine.active_y!=sim.PIECE_DEFS[engine.active_piece_id]['spawn'][1]:
            shifts.append([index,j])
        keys=inputs[:]
        if keys[0]=='Hold':
            p=o['hold']
            engine.start(p)
            keys.pop(0)
        assert keys[-1]=='HD'
        for key in keys:
            if key in ['HD','SD']:
                engine.update_ghost_piece()
                engine.active_y=engine.ghost_y
                engine.active_x=engine.ghost_x
            elif key in ['Left','Right']:
                assert engine.move_current_block(1 if key=='Right' else -1)
            else:
                assert engine.rotate_current_block(dict(CW=1,CCW=-1,Rot180=2)[key])
        shape=sim.PIECE_DEFS[engine.active_piece_id]['blocks'][engine.active_rot]
        rows=o['rows'][:]
        for y,row in enumerate(shape):
            for x,v in enumerate(row):
                if v:
                    r,c=19-y-engine.active_y,x+engine.active_x
                    assert 0<=r<20 and 0<=c<10 and not rows[r]>>c&1
                    rows[r]|=1<<c
        g=o['garbage_rows']
        digs=rows[:g].count(1023)
        new=o['remaining']-digs
        g-=digs
        target=min(new,9 if 1023 not in rows else g+int(digs>0 and g<3))
        kept=[r for r in rows if r!=1023]+[0]*rows.count(1023)
        assert not any(kept[20-target+g:])
        after=trace[j+1][0]
        assert new==after['remaining'] and target==after['garbage_rows']
        assert kept[:20-target+g]==after['rows'][target-g:]

def verify(c,test,sides):
    o=c['o']
    t=o['locked']
    q,h=test['q'],test['h']
    assert q[6]==c['p'] and all(x!=y for x,y in zip(h,h[1:]))
    for u in range(1,len(q)):
        assert q[u] not in q[max(0,u-(t+1+u)%7):u]
    for j,g in enumerate(sides):
        assert g['pieces']==t+12 and g['remaining']==g['final']['remaining'] and len(g['trace'])==12
        assert g['trace'][0]==[o,c['first'][j]]and g['trace'][1][1]==c['answers'][j]['inputs']
        hold=o['hold']
        for n,(a,k)in enumerate(g['trace']+[[g['final'],[]]]):
            assert a['current']+''.join(a['next'])==q[n:n+6]and a['hold']==hold and a['locked']==t+n
            d=o['remaining']-a['remaining']
            m=a['garbage_rows']
            assert a['rows'][:m][::-1]==[1023^(1<<x)for x in h[d:d+m]]
            if k and k[0]=='Hold':hold=q[n]
    def obs(j,n):return sides[j]['trace'][n][0]if n<12 else sides[j]['final']
    def diff(n):return obs(0,n)['remaining']-obs(1,n)['remaining']
    same=[obs(0,n)==obs(1,n)for n in range(2,13)]
    assert not same[0]and sorted(same)==same
    for k in range(2,12):
        if same[k-2]:assert sides[0]['trace'][k]==sides[1]['trace'][k]
    return dict(join=2+same.index(True) if any(same)else 0,
                **{f'd{j}':diff(j) for j in (2,4,7,12)},**{f'eq{j}':int(same[j-2]) for j in (2,4,7,12)})
def main(dest,folder=out):
    m=json.loads((folder/'manifest.json').read_bytes())
    cases=m['cases']
    assert cases==generate(m['master'])
    rows=[]
    shifts=[]
    count=0
    for idx,c in enumerate(cases):
        seq=read(folder/f'{idx:02}.json.gz')
        assert len(seq)==24
        for j,test in enumerate(c['tests']):
            rows.append(dict(idx=idx,i=c['i'],t=c['t'],p=c['p'],j=j,**verify(c,test,seq[2*j:2*j+2])))
        for g in seq:
            verify_locks(g,count,shifts)
            count+=1
    assert count==936
    checked=dict(second_locks=12*count,shifts=shifts)
    ids=sorted({c['i']for c in cases})
    ix=np.random.default_rng(359157).integers(len(ids),size=(10000,len(ids)))
    def estimate(values):
        totals=np.array([sum(x for z,x in zip(cases,values)if z['i']==i)for i in ids])
        counts=np.array([sum(z['i']==i for z in cases)for i in ids])
        ratios=totals[ix].sum(1)/counts[ix].sum(1)
        return dict(mean=float(np.mean(values)),ci95=np.quantile(ratios,[.025,.975]).tolist())
    summary=dict(starts=len(ids),windows=len({(z['i'],z['t'])for z in cases}),letters=len(cases),pairs=len(rows),
                 checked=checked,joins=dict(sorted(Counter(z['join']for z in rows).items())))
    tab=[dict(idx=k,i=z['i'],t=z['t'],p=z['p'])for k,z in enumerate(cases)]
    for key in ['d2','d4','d7','d12','eq2','eq4','eq7','eq12']:
        x=np.array([r[key]for r in rows]).reshape(39,12)
        means=x.mean(1)
        def signs(y):return [int((y>0).sum()),int((y==0).sum()),int((y<0).sum())]
        summary[key]=dict(**estimate(means),pairs=signs(x),letters=signs(means))
        for line,v in zip(tab,means):line[key]=float(v)
        if key.startswith('d'):
            a,b=x[:,:6].mean(1),x[:,6:].mean(1)
            for line,v,w in zip(tab,a,b):line[key+'_a']=float(v);line[key+'_b']=float(w)
            summary[key]['split']=dict(sign_agree_tie_disagree=signs(a*b),
                train_positive_test=estimate((a>0)*b),signed_test=estimate(np.sign(a)*b),
                product=estimate(a*b))
    writecsv(dest/'pairs.csv',rows)
    writecsv(dest/'letters.csv',tab)
    (dest/'probe.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary['d12'],summary['eq12'])
if __name__=='__main__':main(Path(sys.argv[1]))
