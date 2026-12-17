"""Check the automatic rule on the two motivating starts without forcing any move."""
import json
import os
import subprocess
from run import out
from experiment import game, model, plan, ranking


def inspect(i):
    seed,base,n,_,_=plan(i,0)
    env={k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
    env["NINE_DIRECT_TOP3"]="1"
    log=[]
    steps=[]
    with subprocess.Popen([game,seed,"9","0","formal","nine",model],
                          env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as p:
        try:
            for line in p.stdout:
                if line.startswith(b"NINE_DIRECT "):
                    log.append(line.decode().strip())
                elif line.startswith(b"{"):
                    t=json.loads(line)
                    if "turn" in t:
                        steps.append(t)
                        if len(steps)==n:
                            break
        finally:
            p.terminate()
    assert len(steps)==n and steps[:-1]==base[:n-1]
    assert steps[-1]["path"]==ranking[i]["action"]
    assert steps[-1]["nodes"]==base[n-1]["nodes"]
    assert len(log)==1 and int(log[0].split()[2])==ranking[i]["witness"]["id"]
    return dict(index=i,log=log,steps=steps)


if __name__=="__main__":
    records=[inspect(i) for i in (25,254)]
    (out/"triggers.json").write_text(json.dumps(records,indent=2)+"\n")
