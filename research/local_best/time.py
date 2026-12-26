import csv,sys,random,statistics as st
from collections import defaultdict
B=sys.argv[1]+'/research/stop_search/'
def ratio(f,a,b,seed):
    m=defaultdict(list); g=set()
    for r in csv.DictReader(open(B+f)):
        m[r['mode'],int(r['game']),int(r['locked'])].append(int(r['ns']))
    tot=defaultdict(float); n=0; slow=0
    for (mode,i,t),v in m.items():
        if mode in(a,b): tot[mode,i]+=st.median(v)/1e6; g.add(i)
    pos=[k for k in m if k[0]==a]
    slow=sum(st.median(m[(b,)+k[1:]])>st.median(m[k]) for k in pos)
    g=sorted(g); A=sum(tot[a,i] for i in g); C=sum(tot[b,i] for i in g)
    R=random.Random(seed); s=[]
    for _ in range(10000):
        w=[R.choice(g) for _ in g]; s.append(sum(tot[b,i] for i in w)/sum(tot[a,i] for i in w))
    s.sort(); print(f,b,'/',a,'%.1f -> %.1f ms ratio %.3f [%.3f, %.3f]'%(A,C,C/A,s[250],s[9750]),'games',len(g),'faster',sum(tot[b,i]<tot[a,i] for i in g),'positions',len(pos),'slower',slow)
ratio('blind/timing.csv','full','defer',1); ratio('blind/timing.csv','cap','defer',2); ratio('last/timing.csv','defer','last',3)
