"""tail_pilot.py RESULTS     The trial settings of `tail`, and its chance of 175 pieces or fewer against the 57 of 1,155 counted games."""
import glob, sys, numpy as np
D={}
for f in sorted(glob.glob(''+sys.argv[1]+'/tail[pc]*/tail.csv')):
    k=f.split('/')[-2]
    for l in open(f):
        v=l.strip().split(','); D.setdefault(k,{}).setdefault(v[1],[]).append([float(x) if x!='inf' else 0 for x in v[2:]])
c=np.array([r for k in D if 'check' in k for r in D[k]['plain']])
P=c[:,9:]; print('check <=175 ..163:',[f'{x:.4f}+-{s:.4f}' for x,s in zip(P.mean(0)[::-1],(P.std(0,ddof=1)/len(P)**.5)[::-1])][:7])
for k in D:
    if 'pilot' in k:
        a=np.array(D[k]['plain']); s=np.array(D[k]['start'])
        print(k,'start noise',s[:,8],'plain noise',a[:,8],'secs',s[:,4],a[:,4],'P156',[f'{x:.1e}' for x in a[:,-1]],'P155',[f'{x:.1e}' for x in a[:,-2]])
q=np.array([r[-1] for k in D if 'pilot' in k for r in D[k]['plain']]);print(len(q),q.mean(),q.std(ddof=1)/q.mean(),q.std(ddof=1)/len(q)**.5/q.mean())
q=np.array([r[-2] for k in D if 'pilot' in k for r in D[k]['plain']]);print(len(q),q.mean(),q.std(ddof=1)/q.mean())
