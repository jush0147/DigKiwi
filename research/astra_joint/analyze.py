"""Independent panel replay, public-input and trajectory checks. No hidden future lookups."""
import csv,json,sys
from pathlib import Path
from run import arms,seed,read,stable,verify,common
assert __debug__

def div(x,n):
    return (1 if x>=0 else -1)*(abs(x)//n)

def score(v):
    n=len(v)
    assert n in (4,6,8,16)
    return div(3*div(sum(v),n)+div(sum(sorted(v)[-((n+3)//4):]),(n+3)//4),4)

def rerun(rows,margin):
    """Only read a score if still alive. Return exactly the expected trace."""
    if not rows:return []
    result=[dict(r,dropped=False) for r in rows]
    live=list(range(len(result)))
    cuts={}
    for n,threshold in [(4,120),(8,60),(16,None)]:
        values={}
        for i in live:
            v=rows[i]['scores'][:n]
            assert len(v)==n
            result[i].update(scores=v,ranking=score(v))
            values[i]=score(v)
        if not margin:continue
        if threshold and len(live)>1:
            leader=min(values.values())
            for i,x in values.items():
                if x-leader>threshold:
                    cuts[i]=(16-n)*100000+min(x-leader,99999)
                    live.remove(i)
            if len(live)==1:break
    worst=max(result[i]['ranking'] for i in live)
    for i,penalty in cuts.items():
        result[i].update(dropped=True,ranking=worst+1000000+penalty)
    return result

def best(rows):
    return min(rows,key=lambda r:(r['ranking'],r['root']))

def controls(t):
    return (t['selected'][:5],t['path'])

def public(t):
    return tuple(t[k] for k in ('turn','remaining','g','rows','deadline','spawned','cur','hold','q','mask','draws'))

def check_log(ts,cap,margin):
    stream=[]
    held=None
    for j,t in enumerate(ts):
        q=[t['cur']]+t['q']
        n=6 if not stream else take
        assert t['hold']==held and len(q)==6
        if stream:assert stream[-(6-n):]==q[:6-n]
        stream+=q[-n:]
        assert len(stream)==t['draws'] and t['turn']==j
        for start in range(0,len(stream),7):
            bag=stream[start:start+7]
            assert len(bag)==len(set(bag))
        rem=set('IOTSZJL')-set(stream[len(stream)//7*7:])
        assert sum(1<<'IOTSZJL'.index(c) for c in rem)==t['mask']
        if cap:
            b=cap-j
            source=([held] if held else [])+q
            extra=max(b+1-len(source),0)
            forced=source[:b+1].count('O')+int('O' in rem and extra>=len(rem))+max(0,extra-len(rem))//7
            assert t['non_o_upper']==min(b,b+1-forced)
        if 'path' not in t:
            assert cap and t['non_o_upper']<t['remaining']
            return
        assert not cap or t['non_o_upper']>=t['remaining']
        hold=t['path'].startswith('[Hold')
        assert t['selected'][4]==hold and t['selected'][0]==((held or q[1]) if hold else q[0])
        take=1+int(hold and held is None)
        if hold:held=q[0]
        rows,chosen=t['panel']
        if rows:
            assert len(set(r['root'] for r in rows))==len(rows)
            assert rerun(rows,margin)==rows
            for r in rows:
                if r['root']==chosen:assert r['action']==t['selected'][:5]

def load(root,i,mode,a):
    h,ts,end=read(root,i,mode,a)
    job=json.loads((root/f'{mode}-{i}-{a}.json').read_text())
    assert job['status']==0 and job['seed']==h['seed']==seed(i)
    assert (h['cache'],h['panel'])==arms[a] and h['source']=='uniform' and not h['audit']
    assert h['limit']==(161 if mode=='161' else None)
    assert end['status'] in ('excluded','finish','topout')
    stop=ts.pop()['stop'] if end['status']=='excluded' else None
    assert len(ts)==end['pieces']
    if stop:assert stop['remaining']==100-end['cleared']
    if end['status']=='finish':assert end['cleared']==100
    check_log(ts+([stop] if stop else []),h['limit'],a=='j')
    panels=[t['panel'] for t in ts if t['panel'][0]]
    row=dict(source=i,arm=a,mode=mode,status=end['status'],locks=len(ts),dug=end['cleared'],
        cpu=round(job['cpu'],6),wall=round(job['wall'],6),nodes=sum(t['nodes'] for t in ts),
        decisions=len(panels),cells=sum(len(r['scores']) for rows,_ in panels for r in rows),
        possible=sum(16*len(rows) for rows,_ in panels),
        fallback=sum(best(rows)['root']!=chosen for rows,chosen in panels))
    return ts,stop,row

def analyze(root):
    verify(root)
    games=[]
    changes=[]
    for i in range(2):
        for x,y in zip(read(root,i,'audit','u')[1],read(root,i,'audit','j')[1],strict=True):
            assert rerun(x['panel'][0],True)==y['panel'][0]
        u,us,b=load(root,i,'161','u')
        j,js,c=load(root,i,'161','j')
        full,_,f=load(root,i,'full','j')
        games.extend([b,c,f])
        assert len(full)>=len(j)
        for x,y in zip(j,full):
            assert stable(x)==dict(stable(y),non_o_upper=x['non_o_upper'])
        if js:assert public(js)==public(full[len(j)])
        equal=0
        for x,y in zip(u,j):
            assert public(x)==public(y)
            common(x,y)
            if x['panel'][0]:assert rerun(x['panel'][0],True)==y['panel'][0]
            if controls(x)!=controls(y):
                changes.append(dict(i=i,turn=equal,original=controls(x),joint=controls(y),remaining=x['remaining'],
                                    original_root=x['panel'][1],joint_root=y['panel'][1]))
                break
            assert x["panel"][1]==y["panel"][1]
            equal+=1
        else:
            assert len(j)==len(u) and js==us
        counterfactual=[]
        uniform=[]
        m_cells=lost=0
        for t in [us,js]:
            if t:print('stop',i,t['turn'],t['remaining'],t['non_o_upper'])
        for t in u:
            rows=t['panel'][0]
            if not rows:continue
            r=best(rows)
            six=min(rows,key=lambda v:(score(v['scores'][:6]),v['root']))
            if r['root']!=six['root']:
                uniform.append((t['turn'],six['ranking']-r['ranking']))
            short=rerun(rows,True)
            m_cells+=sum(len(v['scores']) for v in short)
            lost+=sum(v['root']==r['root'] and v['dropped'] for v in short)
            m=best(short)
            if r['root']!=m['root']:
                true=next(v for v in rows if v['root']==m['root'])
                counterfactual.append([t['turn'],r['root'],m['root'],true['ranking']-r['ranking']])
        print(i,'matrix-only M cells',m_cells,'U16 winner dropped',lost,'U6 prefix cells',b['possible']*6//16,'U6 changes',uniform)
        print(i,'shared actions',equal,'matrix-only changes on baseline',counterfactual,'speedup',b['cpu']/c['cpu'])
    print('actual changes',changes)
    (root/'changes.json').write_text(json.dumps(changes,indent=2)+'\n')
    with (root/'games.csv').open('w') as out:
        w=csv.DictWriter(out,fieldnames=games[0],lineterminator='\n')
        w.writeheader();w.writerows(games)
    for field in ('cpu','nodes','cells'):
        b,c=[sum(t[field] for t in games if t['mode']=='161' and t['arm']==a) for a in ('u','j')]
        print(field,b,c,c/b,b/c)
if __name__=='__main__':
    analyze(Path(sys.argv[1]))
