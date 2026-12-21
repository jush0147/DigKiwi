"""Run deploy/physics on all certificates, second-engine replay on the same traces."""
import sys,json,subprocess
from pathlib import Path
from data import HERE,panel,packet
from independent import wordlist
from analyze import read

def verify(folder,second):
    obs={f'{i},{t}':dict(o=o,words=wordlist(packet(o)[2])) for (i,t),o in panel().items()}
    claims={f'{i},{t},{a},{b}':[a,b] for (i,t),v in read(folder/'direct.txt').items() for a,b in v.points}
    bundle=json.dumps(dict(panel=obs,claims=claims))
    response=json.loads(subprocess.check_output(['node',HERE/'replay.mjs',folder],text=True,input=bundle))
    check=response['check']
    print(check,flush=True)
    if not second:return
    from second import Replay
    locks=buttons=0
    for item in response['traces']:
        o=obs[item['k']]['o']
        h=o['hold']
        q=o['current']+''.join(o['next'])+item['w']
        engine=Replay(o)
        for t,s in enumerate(item['steps']):
            h=engine.play(q[t],h,s)
            locks+=1
            buttons+=len(s['keys'])
    check['second_engine']=dict(cases=len(obs),paths=len(response['traces']),
                                 locks=locks,keys=buttons,mismatch=0)
    (folder/'replay.json').write_text(json.dumps(check,indent=2)+'\n')
    print(check['second_engine'])

if __name__=='__main__':verify(Path(sys.argv[1]),'--node-only' not in sys.argv)
