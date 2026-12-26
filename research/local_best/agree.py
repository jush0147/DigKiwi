import csv,sys,gzip,json
from collections import defaultdict,Counter
B=(sys.argv[1] if len(sys.argv)>1 else '.')+'/research/'
sys.path[:0]=[B+'branching',B+'attainable']
from forms import geometry,PIECES
from data import panel
from study import historical
def cells(p,r,c,y): return frozenset((a+y,b+c) for a,b in geometry(p,r))
def load(f,cols):
    d=defaultdict(dict)
    for r in csv.DictReader(open(B+f)):
        m=list(map(int,r['move'].split(',')))
        d[int(r['game']),int(r['locked'])][(PIECES[m[0]],cells(PIECES[m[0]],*m[1:]))]=tuple(int(r[c]) for c in cols)
    return d
sets={}
G=list(historical(36))
sets['old']=(load('reveal_order/results/roots.csv',('F','S','R')),lambda i,t:G[i][t],list(panel()))
for n in('blind','last'):
    L={}
    for i in range(32):
        L[i]=[json.loads(x) for x in gzip.open(B+f'stop_search/{n}/{i:02}.jsonl.gz','rt')]
    pos=sorted({(int(r['game']),int(r['locked'])) for r in csv.DictReader(open(B+f'stop_search/{n}/timing.csv'))})
    sets[n]=(load(f'stop_search/{n}/reference.csv',('F','F','R')),lambda i,t,L=L:next(x for x in L[i] if x.get('observation',{}).get('locked')==t),pos)
if __name__=='__main__':
    allc=Counter()
    for n,(d,get,pos) in sets.items():
        c=Counter(); loss=[]
        for i,t in pos:
            m=d.get((i,t))
            if not m: c['no solution']+=1; continue
            x=get(i,t); o,q=x['observation'],x['decision']; assert o['locked']==t
            k=(q['piece'],cells(q['piece'],q['rotation'],q['column'],q['row']-o['garbage_rows']))
            best=max(v[1] for v in m.values()); top=max(v[2] for v in m.values())
            s=m.get(k)
            if s is None: c['pick reaches none']+=1; loss.append(best)
            elif s[0]>=top or s[1]>=best: c['pick is best']+=1
            else: c['pick is worse']+=1; loss.append(best-s[1])
        print(n,len(pos),dict(c),'mean orders lost of 24 where it differs %.1f'%(sum(loss)/max(1,len(loss)))); allc+=c
    print(dict(allc))
