import csv,os,statistics as s
W='/tmp/claude-0/s/894924487635/scratchpad/verify/work131/'
L=lambda f:{l.replace('-',',').split(',')[0]:int(l.split(',')[-1]) for l in open(W+f) if l[:3]=='981'}
for i in range(4):
    r=L(f'r{i}.txt');d=L(f'600-{i}.csv');print('rerun600',i,[(k,r[k],d[k]) for k in r if r[k]!=d[k]],len(r))
g=L('g2.txt')
for i in range(4): 
    d=L(f'600-{i}.csv');print('g2 vs',i,sum(g[k]!=d[k] for k in g))
lo=L('loose.csv');K=sorted(lo)
for w in (600,3000):
    m=[s.mean(L(f'{w}-{i}.csv')[k] for k in K) for i in range(4)]+[s.mean(lo.values())]
    G=m[0]-m[4];print(w,m,'type share',(m[2]-m[3])/G,'conn',(m[3]-m[4])/G,'conn+type',(m[2]-m[4]),(m[2]-m[4])/G,'ops',m[0]-m[2])
cur=None
d={}
for l in open(W+'wide.txt'):
    l=l.strip()
    if l[:3]=='981': d.setdefault(cur,{})[l.split(',')[0]]=int(l.split(',')[2])
    else: cur=l
for c in d:
    i=c[-1]
    for w in ('600','3000'):
        x=L(f'{w}-{i}.csv');print(c,w,[(d[c][k],x[k]) for k in d[c]])
