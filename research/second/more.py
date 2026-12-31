import sys, gzip, random, collections
B={tuple(l.split('\t')[:2]):l.rstrip('\n').split('\t') for l in gzip.open(__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/boards.tsv.gz','rt')}
D={}
for f in sys.argv[1:]:
    for l in open(f):
        s,t,c,*x=l.rstrip('\n').split('\t'); r={}
        for y in x: k,v=y.split('='); w,j=k.split(':'); r[w,int(j)]=[float(z) for z in v.split(',')]
        D[s,t]=int(c),r
m=lambda v:sum(v)/len(v)
# level of the two followers on the same boards and futures, from V2 Wide's own lock
rows=[(k,m(r['quick',0]),m(r['trials',0])) for k,(c,r) in D.items() if r]
print(len(rows),'boards played; mean cost quick %.4f trials %.4f, trials less quick %.4f rows'%(m([x[1] for x in rows]),m([x[2] for x in rows]),m([x[2]-x[1] for x in rows])))
G=collections.defaultdict(list)
for k,a,b in rows: G[k[0]].append(b-a)
R=random.Random(1); g=list(G.values()); d=sorted(m([z for y in R.choices(g,k=len(g)) for z in y]) for _ in range(2000)); print('  95%%: %.4f %.4f'%(d[50],d[1949]))
# same for the other locks
for z in 'b','c':
    v=[]
    for k,(c,r) in D.items():
        j=int(B[k][3]) if z=='b' else c
        if r and j: v.append((k[0],m(r['quick',0])-m(r['quick',j]),m(r['trials',0])-m(r['trials',j])))
    print(z,len(v),'boards: saves quick %.4f trials %.4f rows a board'%(m([x[1] for x in v]),m([x[2] for x in v])), 'better with quick on %.0f%%, with trials on %.0f%%'%(100*m([x[1]>0 for x in v]),100*m([x[2]>0 for x in v])))
    xs=[x[1] for x in v]; ys=[x[2] for x in v]; mx,my=m(xs),m(ys)
    cov=m([(a-mx)*(b-my) for a,b in zip(xs,ys)]); print('   correlation of the two savings %.2f'%(cov/(m([(a-mx)**2 for a in xs])*m([(b-my)**2 for b in ys]))**.5), 'spread',(m([(a-mx)**2 for a in xs]))**.5,(m([(b-my)**2 for b in ys]))**.5)
    for h in 0,1:
        w=[x for x in v if (sum(map(ord,x[0]))%2)==h]; print('   half',h,len(w),'%.4f %.4f'%(m([x[1] for x in w]),m([x[2] for x in w])))
