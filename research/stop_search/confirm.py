"""Check every bit used in a lower-bound proof. All share three public actions."""
from evaluate import positions
from inputs import HERE,packet
from itertools import permutations
from pathlib import Path
import json,sys,subprocess,csv

def confirm(folder):
    from second import Replay
    obs={'%d,%d'%k:o for k,o in positions(folder).items()}
    claimed={}
    for r in csv.DictReader((folder/'timing.csv').open()):
        if r['mode']!='defer' or r['pass']!='0':continue
        k=r['game']+','+r['locked']
        words=permutations(packet(obs[k])[2])
        for i,w in enumerate(words):
            if int(r['bits'])>>i&1:claimed[k,''.join(w)]=r['pick']
    data=subprocess.check_output(['node',HERE/'confirm.mjs',folder/'paths.gz'],input=json.dumps(obs),text=True)
    total=moves=keys=0
    for line in data.splitlines():
        k,w,steps=json.loads(line)
        pick=claimed.pop((k,w))
        o=obs[k]
        q=o['current']+''.join(o['next'])+w
        h=o['hold']
        engine=Replay(o)
        assert steps[0]['piece']=='IOTSZJL'[int(pick[0])]
        total+=1
        for t,step in enumerate(steps):
            h=engine.play(q[t],h,step)
            moves+=1;keys+=len(step['keys'])
    assert not claimed
    result=dict(paths=total,locks=moves,inputs=keys,disagreements=0)
    print(result)
    (folder/'verified.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':confirm(Path(sys.argv[1]))
