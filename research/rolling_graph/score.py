"""Independent board and observation replay, plus per-opening paired estimates."""
import csv,json,lzma,math,statistics,sys
from collections import Counter
from run import ARMS
sys.path.insert(0,'../overlap')
from check import drop,PC
assert __debug__

def est(a):
    mean=statistics.mean(a)
    rad=1.96*statistics.stdev(a)/math.sqrt(len(a))
    return [round(x,7) for x in [mean,mean-rad,mean+rad]]

def one(log,arm,n,final,ns,pieces,holes):
    obs=(0,9,'-',0,0)
    prior=0
    trace=[]
    c=Counter()
    names=('work actual fresh parents newnodes gap gap_nodes root patches repriced '
           'deferred same_step later exceptions extra emitted second_pass age1 age2 age3 age4 regen').split()
    for i in range(n):
        g,hold,b,*data=next(log).split()
        cmd,second,w,read,*values,lines,dig=map(int,data)
        (actual,fresh,parents,newnodes,gap,gap_nodes,root,patches,repriced,
         deferred,same_step,later,exceptions,extra,emitted,second_pass,*age,regen)=values
        assert (int(g),PC[int(hold)],int(b,16))==(obs[1],obs[2],obs[4])
        d,g=obs[:2]
        assert obs[3]==i+(obs[2]!='-')
        assert 1<=read<=g<=9 and 0<parents<=225
        assert w==fresh+sum(age) and 0<w<=parents*68
        assert min(values)>=0 and 0<=newnodes<=parents
        if arm=='T':
            assert actual==fresh+regen
        else:
            assert regen==0 and actual==fresh-deferred+same_step+later
            assert same_step<=deferred<=fresh and later<=w-fresh and actual<=w
            assert gap<=w-fresh and gap_nodes<=parents-newnodes
            if arm in 'CN':assert fresh==w and newnodes==parents
            if arm=='H':assert not gap
            if arm in 'CG':assert not deferred and actual==fresh
            if arm=='D':assert not same_step
            if i==0:assert fresh==w
            elif arm not in 'CN':assert root>0
        for key,x in zip(names,[w]+values,strict=True):
            c[key]+=x
            if prior:c['e_'+key]+=x
        if prior:c['events']+=1
        c['has_gap']+=arm!='T' and gap>0
        c['has_later']+=later>0
        if prior:c['e_has_gap']+=arm!='T' and gap>0
        new=drop(obs,pieces,holes,cmd)
        assert new[0]==d+dig
        assert obs[4].bit_count()+4-dig-new[4].bit_count()==10*(lines-dig)
        ng=min(100-new[0],new[1])
        obs=(new[0],ng,*new[2:])
        trace.append((g,hold,b,cmd,second,w,read,lines,dig))
        prior=g if lines==0 and g<9 and ng==9 else 0
    assert obs[0]==final
    if arm!='T':assert c['same_step']+c['later']<=c['deferred']
    fields=names+['e_'+k for k in names]+'events has_gap has_later e_has_gap'.split()
    return dict(n=n,d=final,score=n if final==100 else 321,ns=ns,
        **{key:c[key] for key in fields}),trace

def analyze(src,base):
    games=[]
    while line:=src.readline():
        tag,seed,pieces,holes=line.split()
        assert tag=='S' and len(pieces)==327 and len(holes)==100
        assert pieces[:2] not in ('SZ','ZS') and all(a!=b for a,b in zip(holes,holes[1:]))
        assert all(sorted(pieces[i:i+7])==list(PC[:-1]) for i in range(0,321,7))
        traces={}
        rec={}
        for i in range(len(ARMS)):
            flag,arm,n,d,ens,ns=next(src).split()
            assert flag=='A' and arm==ARMS[(len(games)+i)%len(ARMS)]
            r,tr=one(src,arm,int(n),int(d),int(ns),pieces,holes)
            rec[arm]=dict(seed=seed,arm=arm,order=i,ens=int(ens),**r)
            traces[arm]=tr
        assert all(traces[a]==traces['C'] for a in ARMS)
        for k in ('fresh','parents','newnodes','gap','gap_nodes','root','patches','repriced','age1','age2','age3','age4'):
            assert len({rec[a][k] for a in 'GDAW'})==1
        assert rec['H']['fresh']==rec['A']['fresh']+rec['A']['gap']
        for a in ARMS:
            rec[a]['same']=int([t[3] for t in traces[a]]==[t[3] for t in traces['C']])
        games.append(rec)
    assert len(games)==len(set(r['C']['seed'] for r in games))
    with open(base+'.csv','w') as f:
        out=csv.DictWriter(f,list(games[0]['C']),lineterminator='\n')
        out.writeheader()
        for g in games:
            for a in ARMS:out.writerow(g[a])
    report=dict(n=len(games),arms={},paired={})
    for a in ARMS:
        r=[g[a] for g in games]
        totals={k:sum(x[k] for x in r) for k in r[0] if k not in ('arm','seed','order')}
        report['arms'][a]=dict(totals=totals,failed=sum(x['d']!=100 for x in r),
            mean=est([x['score'] for x in r]),ms=est([x['ns']/1e6 for x in r]),
            le161=sum(x['score']<=161 for x in r),best=min(x['score'] for x in r))
        print(a,report['arms'][a])
    for a,b in ('AT','AG','AN','AH','AW','AD','DG','GC','NC','CT'):
        score=[g[a]['score']-g[b]['score'] for g in games]
        cpu=[(g[a]['ns']-g[b]['ns'])/1e6 for g in games]
        report['paired'][a+b]=dict(score=est(score),ms=est(cpu),event_ms=est([(g[a]["ens"]-g[b]["ens"])/1e6 for g in games]),
            actual=est([g[a]['actual']-g[b]['actual'] for g in games]),
            wtl=[sum(x<0 for x in score),score.count(0),sum(x>0 for x in score)],
            cpu_wins=sum(x<0 for x in cpu))
        print(a+b,report['paired'][a+b])
    with open(base+'.json','w') as f:json.dump(report,f,indent=2);f.write('\n')

if __name__=='__main__':
    with lzma.open(sys.argv[1],'rt') as f:analyze(f,sys.argv[2])
