from menus import *
import measure,subprocess
cases=[]
for f,b,d in [('target/roots','target/results','dev'),('target/trial.in','target/trial.out','trial')]:
 for a,z,s in zip(map(json.loads,open(f)),map(json.loads,open(b)),csv.DictReader(open(d+'.menus.csv'))):
    if s['minimum']=='2' and z['actual']==s['a']:
        cases.append({**a,'id':d+'-'+a['id']})
def gen():
 for j in range(10):
    for a in cases:
        hs=a['holes']
        for i in range(len(hs)-1,0,-1):
            if hs[i]==str(j) or hs[i-1]==str(j) or hs[i+1:i+2]==str(j):continue
            yield {**a,'holes':hs[:i]+str(j)+hs[i+1:]}
p=subprocess.Popen(['target/release/hunt'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
for n,u in enumerate(gen()):
    print(json.dumps(u),file=p.stdin,flush=True)
    v=json.loads(p.stdout.readline())
    if len(set(h[2] for h in v['hits'] if h[2]>=0))>=3:
        r=slots(u,v,measure.process(u,v))
        if r['minimum']>2:print('match',u,r,flush=True)
    if n%50==0:print(n,flush=True)
p.stdin.close()
assert p.wait()==0
