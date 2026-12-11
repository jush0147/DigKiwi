"""Frozen 24-source comparison. The environment alone receives a source seed."""
import gzip
import hashlib
import json
import resource
import subprocess
import sys
from pathlib import Path

binary = Path(sys.argv[1]).resolve()/"astra_9l"
dest = Path(__file__).resolve().parent/"fresh"
dest.mkdir(exist_ok=True)
for i in range(int(sys.argv[2]),24,12):
    seed = int.from_bytes(hashlib.sha256(f"kiwi-preview-v1/{i}".encode()).digest()[:8],"big")
    for mode in ("formal","preview512","preview2048"):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        raw = subprocess.check_output(["prlimit","--cpu=300:300","--",binary,str(seed),"9","0",mode,"base"])
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        seconds = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
        subprocess.run([binary,"--replay"],input=raw,check=True)
        head,body = raw.split(b"\n",1)
        meta = dict(json.loads(head),cpu_s=seconds)
        data = json.dumps(meta).encode()+b"\n"+body
        (dest/f"{i:03}-{mode}.gz").write_bytes(gzip.compress(data,mtime=0))
