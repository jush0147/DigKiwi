import subprocess,csv,io,itertools,collections,statistics as s
R='/home/user/rv-audit-recent'
g=lambda *a:subprocess.run(['git','-C',R,*a],capture_output=True,text=True).stdout
D=collections.defaultdict(dict)
for f in g('ls-tree','-r','--name-only','15a98c86','research/batch/results').split():
    if 'wall' in f:
        for r in csv.reader(io.StringIO(g('show','15a98c86:'+f))):
            try: D[r[0],r[1],int(r[2])][int(r[3])]=float(r[5])
            except Exception: pass
n={int(r[0]):float(r[2]) for r in csv.reader(open(R+'/research/audit_recent/findings/fan/fan10.csv'))}
for k,v in sorted(D.items()):
    print(k,len(v),min(v),max(v),round(s.mean(v.values()),3),'first8',round(s.mean(v[x] for x in n if x in v),3) if all(x in v for x in n) else None)
    if k[0]=='small.bin+big.bin' and k[2]==180 and '16:9:0:2:16' in k[1]:
        d=[n[x]-v[x] for x in n]; t=abs(sum(d))
        print([round(x,3) for x in d], sum(abs(sum(a*b for a,b in zip(d,q)))>=t-1e-9 for q in itertools.product((1,-1),repeat=8))/256)
