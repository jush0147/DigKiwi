import csv,gzip,json,glob,math,io,subprocess,statistics as st
from statistics import NormalDist
R='/home/user/digkiwi'; B='research/mean_vs_tail/results/'
def g(ref): return list(csv.DictReader(io.StringIO(gzip.decompress(subprocess.check_output(['git','-C',R,'show',ref])).decode())))
P={}
for f in glob.glob(B+'systems/*.json'):
    d=json.load(open(f)); P.setdefault(d['strategy'],[]).append(d)
G={}
for ref in ['36c561fc:research/paired_eval/results/games_20000.csv.gz','2aacb765:research/convert_paired_eval/results/games_15000.csv.gz']:
    for r in g(ref): G.setdefault(r['strategy'],[]).append(int(r['pieces']) if r['status']=='finish' else 999)
E={}
for a,ds in sorted(P.items()):
    p=[d['p']['161'] for d in ds]; m=st.mean(p); se=st.stdev(p)/len(p)**.5; E[a]=(m,se)
    print(a,len(ds),'<=161 per 1e6 %.3f (%.3f) max share %.0f%%'%(m*1e6,se*1e6,100*max(p)/sum(p)),end=' ')
    if a in G:
        x=[v for v in G[a] if v<999]; mu,sd=st.mean(x),st.stdev(x)
        z=[]
        for t in (170,173,175):
            q=[d['p'][str(t)] for d in ds]; o=sum(v<=t for v in G[a])/len(G[a]); z.append((st.mean(q)-o)/math.hypot(st.stdev(q)/len(q)**.5,math.sqrt(o*(1-o)/len(G[a]))))
        print('mean %.2f sd %.2f n %d fail %d normal/exact %.1f z170/173/175 %s'%(mu,sd,len(G[a]),len(G[a])-len(x),NormalDist(mu,sd).cdf(161.5)/m,['%.2f'%v for v in z]))
        E[a]+=(mu,)
    else: print()
o=sum(v<=175 for v in G['wide_v2'])/5000
print('within-player slope wide 175->161: x%.2f per piece'%((o/E['wide_v2'][0])**(1/14)))
for a in('wide_v2','convert'):
    f=E['flux'];w=E[a]; r=w[0]/f[0]; s=math.hypot(f[1]/f[0],w[1]/w[0]); d=f[2]-w[2]
    print('flux->%s: %.2f pieces, ratio %.1f [%.1f,%.1f], per piece %.2f [%.2f,%.2f], shift rule predicts %.0f'%(a,d,r,r*math.exp(-1.96*s),r*math.exp(1.96*s),r**(1/d),(r*math.exp(-1.96*s))**(1/d),(r*math.exp(1.96*s))**(1/d),2.11**d))
def shift(ref,b,t):
    u=t
    while ref[u]<b:u+=1
    return u-1-t+math.log(b/ref[u-1])/math.log(ref[u]/ref[u-1])
# output of ind3 (independent DP)
import os
for k in (1,2):
    law={}
    for r in csv.DictReader(open(B+f'exact_k{k}.csv')): law.setdefault(r['policy']+r['beta'],[]).append(float(r['cdf']))
    for t in {1:(178,162),2:(167,154)}[k]: print('authors csv k',k,'T',t,'P0 %.3e ratio %.3f shift %.3f'%(law['stationary0'][t],law['best'][t]/law['stationary0'][t],shift(law['stationary0'],law['best'][t],t)))
if os.path.exists('k2.txt'):
    fin={};sta={};wall=k=None
    for l in open('k2.txt'):
        w=l.split()
        if l.startswith('WALL='): wall=int(l[5])
        elif l.startswith('k='): k=int(l[2]);fin={};sta={}
        elif l[0]=='T' and 'finite' in l: fin[int(w[0][1:])]=float(w[2]);sta[int(w[0][1:])]=float(w[4])
        elif l.startswith('BEST'):
            t=int(w[1][1:]);b=float(w[2]);print('own DP wall',wall,'k',k,'T',t,'best/stationary %.3f shift %.3f | best/true-mean-opt %.3f shift %.3f'%(b/sta[t],shift(sta,b,t),b/fin[t],shift(fin,b,t)))
