"""rush_all.py ORDER     The cost of the hurry on all 2,055 boards, from the answers of the recheck (#401): ORDER is research/recheck/order of commit ade7b398a94d88d1403f224809d0847362f2a65e. The first locks of the player are counted from the pieces used, not read from order_rush.txt.gz, where a board that was not solved has -1."""
import gzip,random,sys,os,statistics as S
HERE=os.path.dirname(os.path.abspath(__file__))
M={}
for l in gzip.open(HERE+'/order_rush.txt.gz','rt'):
    x=list(map(int,l.split())); M.setdefault(x[0],[]).append(x[1:])
Z=lambda f:[l.split() for l in gzip.open(os.path.join(sys.argv[1],f),'rt')]
six=[int(x[4]) for x in Z('r.6.gz')]
def ci(v,G):
    k={}
    for a,g in zip(v,G): k.setdefault(g,[]).append(a)
    k=list(k.values()); m=lambda z:sum(map(sum,z))/sum(map(len,z)); random.seed(1); b=sorted(m(random.choices(k,k=len(k))) for _ in range(4000)); return '%.2f [%.2f, %.2f]'%(m(k),b[100],b[3899])
for D in (1,2,3):
    m=M[D]; r=Z(f'rush.{D}.gz'); t=Z(f'then.{D}.gz'); assert len(m)==len(r)==len(t)==len(six)==2055
    G=[x[0] for x in m]; h=[int(x[6]) for x in r]; first=[int(x[5]) for x in r]; fp=[len(r[i][2])-len(t[i][2]) for i in range(2055)]; assert all(m[i][4] in(-1,fp[i]) for i in range(2055)); pl=[fp[i]+int(t[i][4]) for i in range(2055)]
    diff=[(i,(m[i][1],m[i][2],m[i][3],m[i][5]),(first[i],six[i],h[i],pl[i])) for i in range(2055) if min(m[i][1:4]+[m[i][5]])>=0 and (m[i][1],m[i][2],m[i][3],m[i][5])!=(first[i],six[i],h[i],pl[i])]
    uns=[i for i in range(2055) if min(m[i])<0]
    slow=[i for i in range(2055) if fp[i]>first[i]]
    print(D,'bad orders',sum(h[i]<six[i] or pl[i]<six[i] for i in range(2055)),'min',round(S.mean(six),2),'hurry',round(S.mean(h),2),'player',round(S.mean(pl),2),'| cost hurry',ci([a-b for a,b in zip(h,six)],G),'player',ci([a-b for a,b in zip(pl,six)],G),'difference',ci([a-b for a,b in zip(h,pl)],G),'| unsolved before',len(uns),'their hurry cost',round(S.mean(h[i]-six[i] for i in uns),2),'| slower on %.1f%%: %.2f %.2f'%(100*len(slow)/2055,S.mean(h[i]-six[i] for i in slow),S.mean(pl[i]-six[i] for i in slow)),'| changed',diff)
