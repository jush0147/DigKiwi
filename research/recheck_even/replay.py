"""replay.py RAW PLAY OUT   Seeds against the registered formula, then 24 random pairs of the whole games played again."""
import gzip,hashlib,json,os,random,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
A=[tuple(map(int,l.split())) for l in gzip.open(sys.argv[1],'rt')]
want={int(hashlib.sha256(f'even futures 1 {i}'.encode()).hexdigest()[:15],16) for i in range(16800)}
out=[f'{len(A)} pairs; seeds equal to the registered 16800: {({a[0] for a in A})==want}']
def game(x):
    s,even=x; e=dict(os.environ); e.pop('EVEN_FUTURES',None)
    if even: e['EVEN_FUTURES']='1'
    return json.loads(subprocess.run([sys.argv[2],'--strategy','wide_v2','--threads','1','--seed',str(s)],env=e,capture_output=True,text=True).stdout.splitlines()[-1])['pieces']
P=random.Random(400).sample(A,24)
with ThreadPoolExecutor(4) as t: R=list(t.map(game,[(a[0],k) for a in P for k in (0,1)]))
out.append(f'{sum(R[2*i]==a[1] for i,a in enumerate(P))} usual and {sum(R[2*i+1]==a[2] for i,a in enumerate(P))} even of 24 games give the same count')
open(sys.argv[3],'w').write('\n'.join(out)+'\n'); print('\n'.join(out))
