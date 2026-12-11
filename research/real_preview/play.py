"""Paired regression: actual preview only, no synthetic queue."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"astra_9l"
split, mode = sys.argv[2:4]
assert split in ("dev","final") and mode in ("preview512","preview2048")
dest = out/split
dest.mkdir(exist_ok=True)

def play(i):
    target = dest/f"{i:03}-{mode}.gz"
    if target.exists():
        return
    base = out.parent/"paired_training"/split/f"{i:03}-base.gz"
    with gzip.open(base) as f:
        header, first, *rest, end = map(json.loads,f)
    args = [binary,header["args"][0],"9","0",mode,"base"]
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(args,stdout=log)
        _,status,usage = os.wait4(proc.pid,0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        assert proc.returncode == 0
        log.seek(0)
        raw = log.read()
    subprocess.run([binary,"--replay"],input=raw,check=True)
    start,*turns,last = map(json.loads,raw.splitlines())
    assert first["rows"]==turns[0]["rows"] and last["status"]=="finish"
    for row in turns:
        if row["hold"] is None and row["path"].startswith("[Hold"):
            post = row["after_hold"]
            assert post["cur"]==row["q"][0] and post["q"][:4]==row["q"][1:]
            assert post["prior"].startswith("[Hold")
    start["cpu_s"] = usage.ru_utime + usage.ru_stime
    start["base"] = end["pieces"]
    result = json.dumps(start).encode()+b"\n"+raw.split(b"\n",1)[1]
    target.write_bytes(gzip.compress(result,mtime=0))
    print(i,end["pieces"],last["pieces"],round(start["cpu_s"],2),flush=True)

with ThreadPoolExecutor(3) as pool:
    list(pool.map(play,range(12 if split=="dev" else 200)))
