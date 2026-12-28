"""Execute TRIAL.md on an archived panel. No strategy or random input access."""
import csv, gzip, json, sys
from pathlib import Path
from collections import Counter
import numpy as np

s,d=map(Path,sys.argv[1:3])
starts=json.loads((s/'draw.json').read_bytes())['seeds']
n=len(starts)
idx=np.random.default_rng(160303).integers(n,size=(10000,n))
def summary(x):
    a=np.array(x)
    return dict(mean=float(a.mean()),ci=np.quantile(a[idx].mean(1),[.025,.975]).tolist(),
                positive=int((a>0).sum()),negative=int((a<0).sum()))

def classify(p):
    if not p['sameShort']:return 'swap X'
    if not p['u']:return 'empty'
    if p['overlap']<p['u']:return 'physical'
    if p['canSave']<p['u']:return 'information'
    if p['retained']<p['u']:return 'objective'
    return 'all'

def group(v):
    return dict(n=len(v),kinds=dict(Counter(map(classify,v))),
                physical=sum(p['u']-p['overlap'] for p in v),
                information=sum(p['overlap']-p['canSave'] for p in v),
                objective=sum(p['canSave']-p['retained'] for p in v),
                retained=sum(p['retained'] for p in v),
                exchange=sum(p['retained']<p['v'] for p in v))

def describe(a):
    t=[z for z in a if z['n']>1]
    x=[z for z in t if z['better']]
    pairs=[p for z in x for p in z['pairs']]
    return dict(rows=len(a),arms=sum(len(z['menu']) for z in a),
                positive=sum(bool(z['n']) for z in a),extensions=sum(z.get('unrestricted',0)>0 for z in a),
                ties=len(t),separated=len(x),games=len(set(z['i'] for z in x)),
                wide_ties=sum(bool(z.get('tied')) for z in t),improvable=sum(z['delta']>0 for z in a),
                intervened=sum('keys' in z for z in a),
                conflict=sum(z.get('best',0)<z.get('unrestricted',0) for z in a),
                mean_ties=sum(z['better'] for z in t)/max(1,len(t)),
                mean_separated=sum(z['better'] for z in x)/max(1,len(x)),
                pairs=group(pairs))
def timing(x):
    return dict(total_us=int(x.sum()),quantiles_us=np.quantile(x,[.5,.95,.99,1]).tolist())
jobs=list(map(json.loads,gzip.open(d/'survey.gz')))
times=np.array(json.loads((d/'us.json').read_bytes())).reshape(len(jobs),-1)
assert times.shape[1]==2
for z,t in zip(jobs,times):z['time']=int(t[0])

events=[]
rows=[]
for i in range(n):
    *a,end=map(json.loads,gzip.open(s/f'{i:02}.jsonl.gz'))
    assert end['seed']==starts[i]
    wide=dict(trace=[[r['observation'],r['decision']['inputs']] for r in a if r['decision']['action']=='play'],
              status=end['status'],remaining=100-end['cleared'],pieces=end['pieces'])
    group_i=[z for z in jobs if z['i']==i]
    chosen=next((z for z in group_i if z['delta']),None)
    fork=json.loads(gzip.decompress((d/'forks'/f'{i:02}.json.gz').read_bytes()))
    assert bool(chosen)==bool(fork)
    t=0
    if fork:
        (t,(arm,)),=fork
        assert chosen['t']==t and chosen['keys']==arm['trace'][0][1]
        event=next(p for p in chosen['pairs'] if p['before']==chosen['wide'])
        events.append(event)
    else:arm=wide
    def score(g):return g['pieces'] if g['status']=='finish' else 241
    def keys(g):return sum(len(k) for o,k in g['trace'] if k)
    wide['trace']=wide['trace'][t:]
    r=dict(i=i,observations=len(group_i),ties=sum(z['n']>1 for z in group_i),
           split=sum(z['better']>0 for z in group_i),
           gain=sum(z['better'] for z in group_i)/max(1,len(group_i)),
           time_us=sum(z['time'] for z in group_i if not chosen or z['t']<=t),
           t=t if chosen else '',g=chosen['g'] if chosen else '',kind=classify(event) if chosen else '',
           potential=chosen['delta'] if chosen else 0,wide=score(wide),new=score(arm),
           saved=score(wide)-score(arm),wide_status=wide['status'],new_status=arm['status'],
           wide_locks=wide['pieces'],new_locks=arm['pieces'],key_delta=keys(arm)-keys(wide))
    def progress(g,k):
        if not chosen:return 0
        tr=g['trace']
        left=tr[k][0]['remaining'] if k<len(tr) else g['remaining']
        return tr[0][0]['remaining']-left
    for h in ['short','long',*range(1,25)]:
        k=h if isinstance(h,int) else chosen['g']+1+(h=='long') if chosen else 0
        w,p=progress(wide,k),progress(arm,k)
        for tag,v in [('w',w),('p',p),('diff',p-w)]:r[tag+str(h)]=v
        if isinstance(h,str):
            r['hit_'+h]=int(p>=k-1)-int(w>=k-1)
    rows.append(r)

with (d/'paired.csv').open('w',newline='') as file:
    w=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)

def results(arm):
    scores=[z[arm] for z in rows]
    return dict(mean=float(np.mean(scores)),best=min(scores),fail=scores.count(241),
                hits={str(k):sum(x<=k for x in scores)for k in [156,159,165,170,175]},
                short=sum(bool(z['kind']) and z[arm[0].replace('n','p')+'short']>=z['g'] for z in rows),
                long=sum(bool(z['kind']) and z[arm[0].replace('n','p')+'long']>z['g'] for z in rows))
def display(arm,extra=False):
    time=[z[arm+'_locks']/3.727+(z['time_us']/1e6 if extra else 0) for z in rows]
    return dict(mean_seconds=float(np.mean(time)),attempts_hour=3600/float(np.mean(time)))
def splits(key):
    groups={}
    for z in rows:
        if not z['kind']:continue
        a=groups.setdefault(z[key],dict(n=0,short=0,long=0,progress=0,saved=0))
        for col,v in zip(a,[1,z['hit_short'],z['hit_long'],z['diff24'],z['saved']]):a[col]+=v
    return groups

out=dict(starts=n,all=describe(jobs),by_g={g:describe([z for z in jobs if z['g']==g]) for g in range(3,7)},
         first=group(events),by_kind=splits('kind'),first_g=splits('g'),
         wide=results('wide'),new=results('new'),upper_zero=1-.05**(1/n),
         time=dict(price=timing(times[:,0]),reference=timing(times[:,1]),
                   ratio=float(times[:,1].sum()/times[:,0].sum()),wide=display('wide'),
                   hidden=display('new'),added=display('new',True)))
for k in ['gain','potential','hit_short','hit_long','diffshort','difflong','key_delta','saved','time_us']+[
        'diff'+str(j) for j in range(1,25)]:
    out[k]=summary([z[k] for z in rows])
for k in [156,159,165,170,175,241]:
    out['change_'+str(k)]=summary([int(z['new']<=k)-int(z['wide']<=k) if k<241 else
                                  int(z['new']==k)-int(z['wide']==k) for z in rows])
(d/'report.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:out[k] for k in ['all','first','gain','hit_long','diff24','wide','new','saved','time']},indent=1))
