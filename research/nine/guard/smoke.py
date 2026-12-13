"""Regression only. Replay all six known misses with first-candidate protection."""
import gzip,json,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent.parent/"staged"
for i in range(6):
    t=json.loads((root/f"miss-{i}.json").read_text())
    src=gzip.decompress((root/"raw"/f"{i:02}-R6.gz").read_bytes())
    seed=json.loads(src.splitlines()[0])["args"][0]
    cmd=[Path(sys.argv[1]).resolve()/"zero_local",seed,"R6","probe","batch=0","reuse=1",
         "skip-discarded","staged","protect-first",f'focus={t["turn"]}']
    _,u,_=map(json.loads,subprocess.check_output(cmd,input=src).splitlines())
    d=t["draw"]
    first=d["scores"][0][0]
    assert len(dict(u["draw"]["scores"])[first])==16
    assert (u["proposal"]==t["path"])==(first==d["chosen"])
    print(i,u["profile"]["rescue"],u["proposal"]==t["path"])
