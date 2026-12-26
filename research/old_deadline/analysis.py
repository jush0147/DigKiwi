"""Unweighted conditional counts, plus hole- and bag-weighted root averages."""
import csv,json,sys,lzma
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import zip_longest
from pathlib import Path
from decision import word_index

def load():
    counts=open('target/counts') if '--live' in sys.argv else lzma.open('evidence/counts.xz')
    ref=list(csv.DictReader(open('../early_menu/corrected/second_hole_points.csv')))
    for i,(line,(idx,res,data),r) in enumerate(zip_longest(open('target/roots'),map(json.loads,counts),ref)):
        a=json.loads(line)
        g=len(a['holes'])
        assert i==idx==int(r['idx']) and r['id']==a['id'] and set(a['q'])==set(res)
        n=word_index(a['q'],g-2)[2]
        yield i,a,n,res,data,r

W=[1]+[2]*8+[1]
def integers(a,n):
    return (18-W[int(a['holes'][-1])])*272*n*len(a['q'])
def weight(x,y):
    return W[x]*W[y]*(272//(18-W[x]))

def clock(a,model):
    if a['dug']>=9:return -1
    return 2-(a['age']-a['dug']) if model=='11' else int(model)

def run():
    models=['11','1','0']
    groups={b:Counter() for b in models}
    totals={b:Counter() for b in models}
    root_counts={b:Counter() for b in models}
    strata=Counter()
    best=defaultdict(list)
    roots=Counter()
    fields='Y loss first second third final missed jointLostMin bothMissMin'.split()
    writer=csv.writer(open('target/points.csv','w'),lineterminator='\n')
    writer.writerow(['root','id','g','dug','age','model','allow','den','available',*fields])
    for i,a,n,res,data,r in load():
        g=len(a['holes'])
        den=integers(a,n)
        assert den==int(r['den'])
        assert sum(weight(x,y)*s[0] for x,y,q,s,_ in data)==int(r['Y'])
        roots.update(all=1,low_refill=int(a['dug']>9-g),already=int(a['dug']>=9),late=int(a['dug']<9 and clock(a,'11')<0))
        for model in models:
            b=clock(a,model)
            counts=groups[model]
            row=Counter()
            ar=Counter()
            if b>=0:
                ar['active']=1
                counts['active']+=len(a['q'])*81
                qs=sum(v<=b for v in res.values())
                row['available']=qs*(den//len(a['q']))
                counts['available']+=qs*81
            for x,y,q,c0,c1 in data:
                w=weight(x,y)
                row['Y']+=w*c0[0]
                if b<0 or res[q]>b:continue
                t=(c0,c1)[b]
                Y=t[0]
                J,L,minJ,maxJ,cy,cj=t[-6:]
                G=Y-J
                assert G<=L<=n and J>=maxJ>=minJ>=0 and minJ>=Y-L
                counts['available_Y']+=1
                ar['available_Y']=1
                if not G:continue
                deltas=[u-v for u,v in zip(t[:g-2],t[1:g-1])]
                delta=deltas+[0]*(5-g)+[t[g-2]-J]
                assert sum(delta)==G and min(delta)>=0
                for f,v in zip(fields[1:],[G,*delta,L,J-maxJ,L-Y+minJ]):row[f]+=w*v
                typ='immediate' if delta[0]==G else 'defer' if delta[0]==0 else 'split'
                flags=dict(conflicts=True,zero_joint=J==0,oracle_resolves=cy==cj,
                    paid_waste=L>G,no_waste=L==G,unavoidable_both_miss=L-Y+minJ>0,
                    displaced=J>maxJ,full_loss=L==n,partial=L<n,late_all=delta[-1]==G,
                    wait_then_full=not delta[0] and L==n,
                    three_steps=sum(v>0 for v in delta)>=3,swapped=maxJ>minJ)
                flags[typ]=True
                for k,v in flags.items():
                    if v:
                        counts[k]+=1
                        ar[k]=1
                        if model=='11':best[k].append((n,i,x,y,q,b,t))
                if model=='11':
                    strata[g,b,typ]+=1
                    best['price'].append((F(L,G),n,i,x,y,q,b,t))
                    best['savings'].append((F(n-L,n),n,i,x,y,q,b,t))
            ar['available']=int(row['available']>0)
            root_counts[model].update(ar)
            totals[model].update({k:F(v,den) for k,v in row.items()})
            writer.writerow([i,a['id'],g,a['dug'],a['age'],model,b,den,row['available'],*[row[k] for k in fields]])
    assert roots['all']==1842
    print('base',dict(roots))
    for b in models:
        print('model',b,'roots',dict(sorted(root_counts[b].items())))
        print('conditions',dict(sorted(groups[b].items())))
        t=totals[b]
        assert t['loss']==sum(t[k] for k in ('first','second','third','final'))
        print('root means %',[(k,round(100*float(t[k]/1842),8)) for k in ['available',*fields]])
        print('guard %',float(100*(t['Y']-t['loss'])/1842),'loss shares %',[round(float(100*t[k]/t['loss']),5) for k in ('first','second','third','final')])
    print('clock conflicts',sorted(strata.items()))
    for k,v in sorted(best.items()):
        print(k,max(v) if k in ['price','savings'] else min(v))

if __name__=='__main__':run()
