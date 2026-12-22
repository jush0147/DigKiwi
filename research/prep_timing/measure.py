"""Exact integers for before/after reveal decisions. No realized future used."""
import sys,csv,math,statistics,json
from collections import defaultdict,Counter
from fractions import Fraction as F
from itertools import zip_longest
from pathlib import Path

ALL="IJLOSTZ"
def groups(a):
    g=len(a['holes'])
    qs=a['q'] if g>3 else '-'
    rs={q:(ALL if len(qs)==1 else qs.replace(q,'')) if g==5 else '-' for q in qs}
    xs=[x for x in range(10) if x!=int(a['holes'][-1])]
    w={x:1 if x in [0,9] else 2 for x in xs}
    return xs,qs,rs,w
def process(a,z,examples=None):
    assert a['id']==z['id']
    g=len(a['holes'])
    xs,qs,rs,w=groups(a)
    nr=len(rs[qs[0]])
    den=sum(w.values())*len(qs)*nr
    assert all(len(u)==nr for u in rs.values())
    # Each cell is a list of success masks over r. Group by trigger, response,
    # then public reveal x,q. Multiple routes are allowed only AFTER r is public.
    matrix=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(int))))
    slots=defaultdict(int)
    for act,b,j,forced,k,q,x,r,path in z['hits']:
        assert (j==-1)==(k=='-') and b==path.split('!')[0]+'!' and x in xs
        assert path.count('!')==g+1+(j>=0) and j<=g
        for u in (qs if q=='-' else q):
            mask=(1<<nr)-1 if r=='-' else 1<<rs[u].index(r)
            cell=matrix[act][x,u][b]
            cell['all']|=mask
            if j<0:cell['none']|=mask
            else:
                cell[j]|=mask
                if j in [0,g]:cell['ends']|=mask
                if j==g:cell['late']|=mask
                if j<g:cell['early']|=mask
                if forced:cell['forced']|=mask
                if j==z['old'][act]:cell['maxdig']|=mask
                if k=='Z':cell['zero']|=mask
                if k=='C':cell['clear']|=mask
                if j==g or forced:cell['wait']|=mask
                full = 0<j<g and k=='Z' and a['remaining']>=9+j
                if not full:cell['no_refill']|=mask
                if not full or forced:cell['no_voluntary']|=mask
                for idx in range(nr):
                    if mask>>idx&1:slots[act,x,u,idx]|=1<<j
    conditions=['none','all','late','early','ends','forced','wait','maxdig','zero','clear','no_refill','no_voluntary']
    stats={k:0 for k in conditions+['single','oracle_r','blind','hole','piece','actual','actual_late','actual_wait','actual_no_vol','actual_no_refill','old_all','oracle_a']}
    best=''
    grid={}
    nslots=Counter()
    envelope=defaultdict(int)
    for act,tab in sorted(matrix.items()):
        v=Counter()
        disp=[0]*(g+1)
        per_x=defaultdict(Counter)
        per_q=defaultdict(Counter)
        fixed=Counter()
        cells={}
        for (x,u),row in tab.items():
            opt=Counter(); union=0; menu=[]
            for b,c in row.items():
                base=c['none']
                for k in conditions:
                    opt[k]=max(opt[k],(c[k]|base).bit_count())
                for j in range(g+1):opt[j]=max(opt[j],(c[j]|base).bit_count())
                union|=c['all']
                p=w[x]*c['all'].bit_count()
                fixed[b]+=p
                per_x[x][b]+=p
                per_q[u][b]+=p
                menu.append((b,c['all']))
            for k in conditions:v[k]+=w[x]*opt[k]
            for j in range(g+1):disp[j]+=w[x]*opt[j]
            v['oracle_r']+=w[x]*union.bit_count()
            cells[x,u]=opt['all']
            envelope[x,u]=max(envelope[x,u],opt['all'])
            if examples is not None and union.bit_count()>opt['all']:
                examples.setdefault('leak',(a,act,x,u,rs[u],menu))
        v['single']=max(disp)
        v['blind']=max(fixed.values())
        v['hole']=sum(max(p.values()) for p in per_x.values())
        v['piece']=sum(max(p.values()) for p in per_q.values())
        if v['all']>stats['all']:
            best=act
            grid=cells
        if act==z['actual']:
            stats.update(actual=v['all'],actual_late=v['late'],actual_wait=v['wait'],actual_no_vol=v['no_voluntary'],actual_no_refill=v['no_refill'])
        if z['old'][act]==g:
            stats['old_all']=max(stats['old_all'],v['all'])
        for k,m in v.items():stats[k]=max(stats[k],m)
    stats['oracle_a']=sum(w[x]*v for (x,u),v in envelope.items())
    s=stats
    assert 0<=s['none']<=s['late']<=s['ends']<=s['all']<=s['oracle_r']<=den
    assert s['actual_late']<=s['actual']<=s['all']<=s['oracle_a']<=den
    assert s['late']<=s['wait']<=s['all'] and s['forced']<=s['wait']
    assert s['blind']<=min(s['hole'],s['piece'])<=max(s['hole'],s['piece'])<=s['all']
    assert s['single']>=s['maxdig'] and s['single']<=s['all']
    assert s['late']<=s['old_all']<=s['all']
    assert s['early']<=s['all'] and s['no_refill']<=s['all']
    assert s['wait']==s['forced'] and s['wait']<=s['no_voluntary']<=s['all']
    assert s['no_refill']<=s['no_voluntary'] and s['actual_wait']<=s['actual_no_vol']<=s['actual']
    if g<5:assert s['oracle_r']==s['all']
    # Conditional ANOVA on the optimal observable value v(x,q).
    # Include cells with zero successes, integrate r only AFTER max over b.
    mean=F(s['all'],den)
    sw=sum(w.values())
    ex={x:F(sum(grid.get((x,q),0) for q in qs),len(qs)*nr) for x in xs}
    eq={q:F(sum(w[x]*grid.get((x,q),0) for x in xs),sw*nr) for q in qs}
    vx=sum(w[x]*(ex[x]-mean)**2 for x in xs)/sw
    vq=sum((eq[q]-mean)**2 for q in qs)/len(qs)
    tot=F(sum(w[x]*v**2 for (x,q),v in grid.items()),den*nr)-mean**2
    assert tot>=vx+vq>=0
    if len(qs)==1:assert tot==vx
    if examples is not None:
        for key,m in slots.items():
            j=(m&-m).bit_length()-1
            if (m>>j)+1!=1<<(m.bit_length()-j):examples.setdefault('gap',(a,key,m))
        for k in ['late','early','wait','ends','maxdig','single','oracle_r','hole','piece','blind','no_refill']:
            d=abs(s['all']-s[k])/den
            if d>examples.get('gain_'+k,(0,))[0]:
                examples['gain_'+k]=(d,a,best,stats,grid,dict(z['old']))
    return dict(id=a['id'],g=g,nq=len(qs),nr=nr,den=den,n=len(z['old']),old=sum(v==g for v in z['old'].values()),best=best,**stats,vx=vx,vq=vq,vi=tot-vx-vq)
def read(data,results,examples=None):
    with open(data) as l,open(results) as r:
        return [process(json.loads(a),json.loads(z),examples) for a,z in zip_longest(l,r)]
def save(rows,name):
    with open(name,'w') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
def summary(rows):
    print('triggers',sum(a['n'] for a in rows),'pass old',sum(a['old'] for a in rows))
    for g in [0,3,4,5]:
        group=[a for a in rows if not g or a['g']==g]
        print('g',g,'N',len(group),'old',sum(a['old']>0 for a in group))
        if not group:continue
        for k in list(rows[0])[8:-3]:
            m=sum(F(a[k],a['den']) for a in group)/len(group)
            print(k,'nonzero',sum(a[k]>0 for a in group),'mean',round(float(m),8),'full',sum(a[k]==a['den'] for a in group),'diff',sum(a['all']!=a[k] for a in group))
        for label,sub in [('total',group),('nq>1',[a for a in group if a['nq']>1])]:
            v=[sum(a[k] for a in sub) for k in ['vx','vq','vi']]
            if sum(v):print('ANOVA',label,len(sub),'sum',round(float(sum(v)),7),'shares',[round(float(z/sum(v)),7) for z in v])
if __name__=='__main__':
    examples={}
    rows=read(sys.argv[1],sys.argv[2],examples)
    save(rows,sys.argv[3]);summary(rows)
    if len(sys.argv)>4:
        with open(sys.argv[4],'w') as f:
            for k,s in examples.items():print(k,s,file=f)
