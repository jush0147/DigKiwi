"""Predeclared players differ only at their first qualifying observation."""
from game_data import games
from statistics import mean,median
from pathlib import Path
import numpy as np
import csv,json,sys
from scipy.stats import binomtest

targets=[156,159,165,170,175,180,185,190]
def score(f):
    return f['pieces']if f['status']=='finish'else 241
def times(x):
    if not x:return {'n':0}
    return dict(n=len(x),mean=mean(x),quantiles=np.quantile(x,[.5,.95,.99,1]).tolist(),
                over250=sum(y>250 for y in x),sumMs=sum(x))
def describe(a):
    return dict(n=len(a),mean=mean(a),median=median(a),best=min(a),failures=a.count(241),
            hits={k:sum(x<=k for x in a)for k in targets})
def totals(a,b):
    wins=sum(x<y for x,y in zip(a,b))
    worse=sum(x>y for x,y in zip(a,b))
    return dict(**describe(a),better=wins,same=len(a)-wins-worse,worse=worse,
        improvement95=list(binomtest(wins,len(a)).proportion_ci()),meanSaved=mean(b)-mean(a))
def pick(mode,data):
    d=0
    for r in data:
        if isinstance(mode,int) and not r['g']<=mode-r['t']<=r['limit']:continue
        d+=r['ms']
        for p in r['certs']:
            if mode=='first' or mode=='guard'and p['full'] or isinstance(mode,int)and p['deadline']>=mode:
                return p,d
    return None,d
def write(out,k,rows):
    with (out/(k+'.csv')).open('w')as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def main(out):
    starts=[];certs=[];calls=[];fixed=[]
    for i,s,tr,end,data in games():
        old=score(end)
        for r in data:
            assert [p['h']for p in r['certs']]==sorted({p['h']for p in r['certs']},reverse=True)
            calls.append(dict(i=i,**{k:v for k,v in r.items() if k!='certs'},certs=len(r['certs'])))
            for p in r['certs']:
                new=score(p['fork'])
                horizon=p['deadline']
                assert new<=old or new>horizon and old>horizon
                if p['full']:assert new<=old
                certs.append(dict(i=i,t=r['t'],h=p['h'],deadline=horizon,full=p['full'],old=old,new=new,
                                  gain=p['total'],words=len(p['bag']),xy=p['actual'],ref=r['ref'],alt=p['first']))
        start=dict(i=i,seed=s,wide=old,status=end['status'],queries=len(data),queryMs=sum(v['ms']for v in data))
        for m in ['guard','first',*targets]:
            p,cost=pick(m,data)
            n=score(p['fork'])if p else old
            if m=='guard':assert n<=old
            if isinstance(m,int):
                assert n<=m or old>m
                fixed.append(dict(i=i,K=m,wide=old,score=n,switch=int(bool(p)),ms=cost))
            else:
                start.update({m:n,m+'Switch':int(bool(p)),m+'Ms':cost,m+'Deadline':p['deadline']if p else None})
        starts.append(start)
    old=[v['wide']for v in starts]
    switched=[r for r in starts if r['firstSwitch']]
    assert len(starts)==160
    write(out,'starts',starts)
    write(out,'queries',calls)
    write(out,'targets',fixed)
    if certs:write(out,'certs',certs)
    results=dict(wide=describe(old),zero95=1-.05**(1/len(old)),queries=times([r['ms']for r in calls]),
           truncated=sum(r['cut']for r in calls),withCertificate=sum(bool(r['certs'])for r in calls),
           certificates=len(certs),full=sum(r['full']for r in certs),switchTimes=times([v['ms']for v in calls if v['certs']]),
           firstHit=sum(r['first']<=r['firstDeadline']<r['wide']for r in switched),
           firstLost=sum(r['wide']<=r['firstDeadline']<r['first']for r in switched))
    for m in ['first','guard']:
        new=[v[m]for v in starts]
        excess=times([r[m+'Ms']for r in starts])
        results[m]=dict(**totals(new,old),switches=sum(v[m+'Switch']for v in starts),
                        msPerGame=excess,serialDeltaMs=excess['mean']+250*(mean(new)-mean(old)))
    results['fixed']={}
    for k in targets:
        a=[v for v in fixed if v['K']==k]
        results['fixed'][k]=dict(switches=sum(v['switch']for v in a),wide=sum(v['wide']<=k for v in a),
            gained=sum(v['score']<=k<v['wide']for v in a),lost=sum(v['wide']<=k<v['score']for v in a),
            msPerGame=times([v['ms']for v in a]))
    print(json.dumps(results,indent=2))
if __name__=='__main__':main(Path(sys.argv[1]))
