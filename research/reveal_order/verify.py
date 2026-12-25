"""Replay all nonempty lower certificates with the pinned second engine."""
from sample import HERE,packet,panel
from scores import recover
from independent import wordlist
import subprocess,sys,json
from pathlib import Path

def check(folder,second):
    if second:from second import Replay
    lower,_=recover(folder)
    obs={'%d,%d'%k:dict(o=o,words=wordlist(packet(o)[2])) for k,o in panel().items() if k in lower}
    data=subprocess.check_output(['node',HERE/'replay.mjs',folder/'physical.gz'],
                                 input=json.dumps(obs),text=True)
    n=m=b=0
    for line in data.splitlines():
        k,w,steps=json.loads(line)
        o=obs[k]['o']
        q=o['current']+''.join(o['next'])+w
        h=o['hold']
        if second:engine=Replay(o)
        n+=1
        for t,s in enumerate(steps):
            if second:h=engine.play(q[t],h,s)
            m+=1
            b+=len(s['keys'])
    assert n==sum(mask.bit_count() for v in lower.values() for mask in v.values())
    result=dict(paths=n,locks=m,keys=b,second_engine=second)
    if second:(folder/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)

if __name__=='__main__':check(Path(sys.argv[1]),'--node-only' not in sys.argv)
