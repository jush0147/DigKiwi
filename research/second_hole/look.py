"""No remaining piece uncertainty. Two second holes require opposite first actions."""
import json,subprocess
from score import solve, readlines, P, matrices, read
from witness import replay,X
a=list(readlines('roots'))[1483]
assert a['q']=='OZ'
def run(mode):
    p=subprocess.run(['target/release/second-hole',mode,'2','trace'],input=json.dumps(a),
                     capture_output=True,text=True,check=True)
    z=json.loads(p.stdout)
    v=solve(a,z)
    print(mode,v['X'],v['Y'],v['blind'],v['den'],z['stats']['calls'])
    return z,p.stderr.splitlines()

base,lines=run('lazy')
actual,_=run('native')
assert base['table']==actual['table']
support={}
for h,x,t,v in matrices(a,base):
    if (x,t)!=(3,(3,)):continue
    n=int(h[0],16)
    ys={i for i in range(10) if read(v,i)[1]//1024}
    board=tuple(n>>j&1023 for j in range(0,90,10))
    hold=chr((n>>90)&127)
    piece='J' if hold=='Z' else 'Z'
    key=(piece,bool(n>>97),format(n&((1<<90)-1),'x'))
    support[key]=ys
    if ys:print(key,'hold',hold,[v for v in board if v],'second hole',sorted(ys))
assert set.union(*support.values())=={0,1,4,5,6,7}
for y,plan in [(1,('J',True)),(6,('Z',False))]:
    assert [k[:2] for k,ys in support.items() if y in ys]==[plan]
print('conditional weight of union / best single / total',
      sum(1 if y==0 else 2 for y in set.union(*support.values())),
      max(sum(1 if y==0 else 2 for y in s) for s in support.values()),16)
items=[]
for y in [1,6]:
    for line in lines:
        (x,*draws),mask,path=json.loads(line)
        if x!=3 or not mask>>y&1:continue
        if not 'OZ'.startswith(''.join(P[j] for j in draws if j!=7)):continue
        items.append(dict(a,idx=1483,x=x,y=y,goal=2,tail='OZ',path=path,policy='Y'))
        break
assert len(items)==2
replay(items)
print(open('target/replay').read().strip())
