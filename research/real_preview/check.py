"""Audit every complete replay, then extract shorter alternatives for inspection."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"astra_9l"
scores = {}
shorter = []
for i in range(24):
    for mode in ("formal","preview512","preview2048"):
        raw = gzip.open(out/"fresh"/f"{i:03}-{mode}.gz").read()
        subprocess.run([binary,"--replay"],input=raw,check=True)
        header,*turns,end = map(json.loads,raw.splitlines())
        assert len(turns)==end["pieces"] and end["cleared"]==9
        if mode=="formal":
            seed = header["args"][0]
            base = len(turns)
            original = [r["path"] for r in turns]
        assert header["args"] == [seed,"9","0",mode,"base"]
        if len(turns)<base:
            shorter.append(dict(index=i,seed=seed,mode=mode,base=base,pieces=len(turns),
                                original=original,alternative=[r["path"] for r in turns]))
        score = scores.setdefault(mode,dict(total=0,wins=0,ties=0,losses=0,cpu_s=0))
        score["total"] += len(turns)
        score["cpu_s"] += header["cpu_s"]
        score["wins" if len(turns)<base else "ties" if len(turns)==base else "losses"] += 1
print(scores)
print([(r["index"],r["mode"],r["base"],r["pieces"]) for r in shorter])
(out/"shorter.json").write_text(json.dumps(shorter,indent=2)+"\n")
(out/"scores.json").write_text(json.dumps(scores,indent=2)+"\n")
