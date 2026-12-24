import glob,os,csv,numpy as np
H=os.path.dirname(os.path.abspath(__file__))+'/d/research/'
g=np.random.default_rng(7);N=20000
def ci(n,v,f='%.3f'): print(f'{n:52s}',f%v[0],'[%s, %s]'%tuple(f%x for x in np.percentile(v[1:],[2.5,97.5])))
def boot(M):
    n=len(M);w=np.vstack([np.ones(n),g.multinomial(n,np.ones(n)/n,size=N)]);return w@M
ss=open(H+'price/seeds.txt').read().split();sets={'wide':ss[:64],'own':ss[64:]};P={}
for w,k in sets.items():
    # per seed: boards, locks, rows, then gain/count for the two cuts (top quarter, >=.3)
    sw=[];end={}
    for f in glob.glob(H+f'price/results/boards/{w}-*.csv'):
        for r in csv.reader(open(f)):
            if r[1]=='end': end[r[0]]=[float(x) for x in r[2:5]]
            else: sw.append((k.index(r[0]),float(r[3]),float(r[9])))
    a=np.array(sw);q=np.quantile(a[:,1],.75);M=np.zeros((64,11));M[:,:3]=[end[s] for s in k];o=a[:,0].astype(int)
    for j,c in enumerate((q,.3)):
        t=a[:,1]>=c
        for i,(m) in enumerate((t,~t)):
            np.add.at(M[:,3+4*j+2*i],o[m],a[m,2]);np.add.at(M[:,4+4*j+2*i],o[m],1)
    P[w]=boot(M);b=P[w]
    print(w,'cut %.3f'%q,'>=.3 freq %.4f'%(b[0,8]/b[0,0]))
    ci(w+' share top quarter',b[:,3]/(b[:,3]+b[:,5]));ci(w+' share >=0.3',b[:,7]/(b[:,7]+b[:,9]))
    ci(w+' small (<.3) rows per 100 boards',100*b[:,9]/b[:,0]);ci(w+' large rows per 100 boards',100*b[:,7]/b[:,0])
W,O=P['wide'],P['own']
T=W[:,3]/W[:,0]+O[:,3]/O[:,0];R=W[:,5]/W[:,0]+O[:,5]/O[:,0]
ci('both batches: share top quarter',T/(T+R));print('P(share<=.25)',np.mean(T[1:]/(T+R)[1:]<=.25),'P(share<.5)',np.mean(T[1:]/(T+R)[1:]<.5))
ci('both: top minus rest per switch',(W[:,3]/W[:,4]-W[:,5]/W[:,6]+O[:,3]/O[:,4]-O[:,5]/O[:,6])/2)
# #108
s8=open(H+'autopsy/seeds.txt').read().split();M=np.zeros((128,8))
for f in glob.glob(H+'autopsy/results/autopsy-*.csv'):
    for r in csv.reader(open(f)):
        i=s8.index(r[0])
        if r[1]=='end': M[i,:3]=[float(x) for x in r[2:5]];continue
        p=[int(x) for x in r[7].split()];v=[float(x.split(':')[1]) for x in r[8].split()]
        M[i,3]+=1;M[i,4]+=v[p[1]];M[i,5]+=v[p[2]];M[i,6]+=v[p[4]];M[i,7]+=v[p[1]]*(p[4]==p[1])
A=boot(M);ci('#108 gain per mistake',A[:,4]/A[:,3]);ci('#108 rows per 100 boards',100*A[:,4]/A[:,0]);print('freq',A[0,3]/A[0,0])
sm=W[:,9]/W[:,0];L=A[:,4]/A[:,0]
ci('share: #108 large + #106 wide small',L/(L+sm))
sm2=(W[:,9]/W[:,0]+O[:,9]/O[:,0])/2;ci('share: #108 large + #106 both small',L/(L+sm2))
k=185/(A[0,2]/A[0,1]);ci('pieces: large #108',A[:,4]/A[:,0]*k);ci('pieces: small #106 wide',sm*k);ci('pieces: small #106 both',sm2*k)
ci('gross: other dice / rollouts',A[:,5]/A[:,4]);ci('gross: 48 worlds / rollouts',A[:,6]/A[:,4]);ci('48 worlds minus dice, per mistake',(A[:,6]-A[:,5])/A[:,3]);ci('gain where 48 picks same lock as rollouts, share',A[:,7]/A[:,4])
