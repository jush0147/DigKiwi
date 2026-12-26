"""At selected cells compare the entire set of successful prefix keys and tags."""
import subprocess,json
from score import readlines,solve
def check(i,a,x=None,y=None,q=None):
    def run(mode):
        args=['target/release/second-hole',mode,'2','quiet']
        if x is not None:args.extend([str(x),str(y),q])
        return json.loads(subprocess.run(args,input=json.dumps(a),capture_output=True,
                                        text=True,check=True).stdout)
    b=run('lazy')
    z=run('native')
    assert z['table']==b['table']
    print(i,a.get('act','-'),x,y,q,z['stats']['calls'],z['stats']['rows'],flush=True)

a=list(readlines('roots'))
for i,x,y,q in [(92,5,8,'O'),(3,1,3,'L'),(73,7,4,'O'),(30,7,1,'I'),(30,8,1,'I'),
                (30,8,5,'I'),(30,8,1,'J'),(1536,5,1,'O')]:
    check(i,a[i],x,y,q)
for v in readlines('checks'):
    if v['idx']==480:check(480,v)
