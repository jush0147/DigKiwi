import csv,glob,numpy as np
R='WORK/'; S=R+'audit/112/research/legal_limit/small/'; B=R+'audit/112/research/batch/results/'
print('A. small games: cap bias of exact judge; min bias of every capped judge; judges with u .43-.53; net cap effect at u=.482')
for g in('iIVO','IVTO','VOJL'):
    L=[l.strip() for l in open(S+f'c-{g}.txt')]
    e=[float(x) for x in L[2].split('[')[1].split(']')[0].split(',')]
    p=[i for i in range(len(e)) if e[i]>93 and e.index(e[i])==i]
    J={}
    for l in L[3:]:
        r=l.split(',')
        if float(r[3])>0: J[r[0],int(r[1])]=(float(r[8]),100*float(r[7])/float(r[6]),[100.]+[e[i] for i in p],[float(r[5])]+[float(r[10+i]) for i in p])
    U={}
    for l in open(S+f'w-{g}.txt'):
        r=l.split(',')
        if r[0] in('flux','rich'):U[r[0],int(r[1])]=float(r[4])-100
    ex=J['exact',0][0]; k,v=min(((k,v[0]) for k,v in J.items() if k[0]!='exact'),key=lambda t:t[1])
    print(g,'exact %.2f'%ex,'min blind %.2f'%v,k)
    for eff in(95,96,97):
        u={k:np.interp(eff,v[2][::-1],v[3][::-1]) for k,v in J.items()}
        near=[J[k][0] for k in J if .43<u[k]<.53]
        ks=sorted(U,key=lambda k:u[k]); n=np.interp(.482,[u[k] for k in ks],[J[k][0]-U[k] for k in ks])
        print('  eff',eff,'total bias near u .48: %.1f..%.1f (%d)'%(min(near),max(near),len(near)),'net cap %.2f'%n,'u range of paired %.2f-%.2f'%(u[ks[0]],u[ks[-1]]))
print('B. fan, #90 one piece')
F={w:{} for w in(20,60,180)}
for f in glob.glob(B+'wall-*/wall.csv'):
    for r in csv.reader(open(f)):
        if r[0]=='a2.bin' and r[1]=='16:9:0:0:0:0:0:30':F[int(r[2])][int(r[3])]=float(r[5])
G={w:{} for w in F}
for r in csv.reader(open(R+'audit/112/fan10.csv')):G[int(r[1])][int(r[2])]=float(r[4])
for r in csv.reader(open('fan10more.csv')):G[180][int(r[2])]=float(r[5 if len(r)>7 else 4])
for w in G:
    d=np.array([G[w][s]-F[w][s] for s in sorted(G[w])]);se=d.std(ddof=1)/len(d)**.5
    print(w,len(d),d.round(2),'%.2f +- %.2f'%(d.mean(),se))
S5=sorted(G[180])
ext=lambda v:v[2]+(v[2]-v[1])*(q:=(v[2]-v[1])/(v[1]-v[0]))/(1-q)
for n,X in(('fan3',F),('fan10',G)):
    v=[np.mean([X[w][s] for s in S5]) for w in(20,60,180)];print(n,'same seeds',np.round(v,2),'end %.1f'%ext(v))
print('C. 169.2 corrected',[round(169.2*(1+x/100),1) for x in(2.86,3.79,3.99)],'max efficiency',185.31/191.5)
