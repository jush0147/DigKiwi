"""Allocation sweep. Selection, narrow reference and real Wide continuation are separate."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from panel import lines,ARMS

BUDGETS=(96,192,384,768)
DEPTHS=(2,4,8,16)
U=np.array([1,2,4])


def examples(folder,source):
    rows=lines(folder/(source+'.jsonl.gz'))
    used=[r for r in rows if r['t'] is not None]
    return used,[r['i'] for r in rows if r['t'] is None]


def cube(rows,d):
    matrix=[dict(r['log'][4:])[d] for r in rows]
    v=np.array([[[x[0] for x in row] for row in mat] for mat in matrix])
    cost=np.array([[[x[1:] for x in row] for row in mat] for mat in matrix])
    assert v.shape[2:]==(4,3) and np.all(v[:,:,:,2]<=v[:,:,:,1])
    return v,cost


def evaluate(rows):
    q={d:cube(rows,d) for d in (*DEPTHS,20)}
    target=q[20][0].mean(axis=1)
    actual_d=np.array([[r['wide'],*[x['digs'] for x in r['results']]] for r in rows])
    actual=1000*np.stack([actual_d,actual_d>=12,actual_d>=13],axis=2)
    gaps=np.array([[item[1] for item in r['log'][:4]] for r in rows])
    n=len(rows)
    idx=np.arange(n)
    def output(key,pick,cost,pred,work,margin):
        assert (pick>=0).all()
        hold=(target[idx,pick]-target[:,0])/1000
        played=(actual[idx,pick]-actual[:,0])/1000
        for i,r in enumerate(rows):
            yield dict(i=r['i'],t=r['t'],plan=key,budget=work,pick=int(pick[i]),nodes=int(cost[i,0]),
                ms=cost[i,1]/1e6,estimate=pred[i]/1000,margin=margin[i]/1000,
                reference=hold[i]@U,progress=hold[i,0],reach12=hold[i,1],reach13=hold[i,2],
                wide20=played[i,0],wide12=played[i,1],wide13=played[i,2],wide_u=played[i]@U)
    # Same candidate prefix and independent score panel for every policy.
    metrics=[]
    for budget in BUDGETS:
        for k in (2,3,4):
            for d in DEPTHS:
                m=budget//(k*d)
                if m<1: continue
                v,c=q[d]
                f=v[:,:m,:k]@U
                f=f-f[:,:,:1]
                cost=c[:,:m,:k].sum(axis=(1,2))
                pred=f.mean(axis=1)
                chosen=pred.argmax(axis=1)
                def report(suffix,p):
                    return output(f'{k}x{d}x{m}{suffix}',p,cost,pred[idx,p],m*k*d,pred[idx,p])
                yield from report('',chosen)
                # Disjoint confirmation. Do not reconsider any rejected rival.
                if m>=2:
                    split=m//2
                    scout=f[:,:split,:].mean(axis=1)
                    challenger=scout.argmax(axis=1)
                    check=f[:,split:,:].mean(axis=1)
                    vote=np.where(check[idx,challenger]>0,challenger,0)
                    yield from report('v',vote)
                err=(pred[:,1:]-(target[:,1:k]-target[:,:1])@U)/1000
                # First challenger held constant across the K sweep.
                metrics.append(dict(budget=budget,k=k,d=d,m=m,root_1_rmse=float(np.sqrt((err[:,0]**2).mean())),
                    rmse=float(np.sqrt((err**2).mean())),mean_ms=float(cost[:,1].mean()/1e6)))
        # 1/3 of budget for 4 challengers including the baseline.
        # Spend the rest on the chosen pair using new, disjoint simulations.
        for depth in (2,4,8):
            for review in (depth,depth*2):
                if budget%(12*depth) or budget%(3*review): continue
                m=budget//(12*depth)
                h=budget//(3*review)
                u,c=q[depth]
                v,e=q[review]
                assert h+m<=v.shape[1]
                score=u[:,:m]@U
                score=score-score[:,:,:1]
                check=v[:,m:m+h]@U
                gap=20+gaps//4
                chosen=np.argmax((score.sum(1)-m*gap)[:,1:],axis=1)+1
                test=check[idx,:,chosen]-check[:,:,0]
                cost=c[:,:m].sum((1,2))+(e[idx,m:m+h,chosen]+e[:,m:m+h,0]).sum(axis=1)
                delta=test.mean(axis=1)
                first=score.sum(1)[idx,chosen]
                cut=gap[idx,chosen]
                positive=(first>m*cut)&(delta>cut)
                trimmed=(test.sum(1)-test.max(1))>(h-1)*cut
                base=v[:,m:m+h,0]
                peer=v[idx,m:m+h,chosen]
                tail=((peer-base)[:,:,1:]@[2,4]).sum(axis=1)
                gain=(peer-base)[:,:,0].sum(axis=1)
                for suffix,accept in [('v',positive),('t',positive&trimmed&(tail>0)&(gain>=-50*h))]:
                    pick=np.where(accept,chosen,0)
                    yield from output(f'r{depth}-{review}{suffix}',pick,cost,np.where(accept,delta,0),
                                      budget,first/m-cut)
    evaluate.metrics=metrics


def summarize(rows):
    n=len(rows)
    ri=np.random.default_rng(2912).integers(n,size=(10000,n))
    result=dict(n=n,changed=sum(r['pick']!=0 for r in rows))
    for key in ('ms','nodes','estimate','progress','reach12','reach13','reference','wide20','wide12','wide13','wide_u'):
        x=np.array([r[key] for r in rows])
        result[key]=float(x.mean())
        if key in ('reference','wide_u','wide20','reach12','reach13'):
            result[key+'_ci']=np.quantile(x[ri].mean(axis=1),[.025,.975]).tolist()
    result['optimism']=result['estimate']-result['reference']
    return result


def save_csv(file,rows):
    with file.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(folder,source):
    rows,skipped=examples(folder,source)
    data=list(evaluate(rows))
    save_csv(folder/(source+'-choices.csv'),data)
    save_csv(folder/(source+'-error.csv'),evaluate.metrics)
    groups={}
    for r in data:
        groups.setdefault(str(r['budget'])+'/'+r['plan'],[]).append(r)
    summary={k:summarize(g) for k,g in groups.items()}
    (folder/(source+'-plans.json')).write_text(json.dumps(dict(skipped=skipped,summary=summary),indent=2)+'\n')
    print(source,'eligible',len(rows))
    for key,r in summary.items():
        if key.startswith('192/') and ('v' not in key):
            print(key,r['changed'],*[round(r[f],4) for f in ('ms','reference','optimism','wide20','wide_u')])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('source',choices=ARMS)
    run(**vars(p.parse_args()))
