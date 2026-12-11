"""Only after policy execution, test whether any shorter path was possible."""
import gzip
import json
import subprocess
from bounds import out, binary

with (out/"dev_bounds.jsonl").open("w") as f:
    for r in map(json.loads,(out/"public.jsonl").read_text().splitlines()):
        if not r["prefix"]:
            continue
        header, *turns, end = map(json.loads,gzip.open(out/f'dev-{r["index"]:02}.gz'))
        stream = []
        for turn in turns:
            queue = [turn["cur"],*turn["q"]]
            newly = turn["draws"] - len(stream)
            stream.extend(queue[-newly:])
            assert stream[-6:] == queue
        query = dict(rows=turns[0]["rows"],hold=None,stream=stream,
                     witness=min(r["pieces"],r["base"]),limit=4_000_000)
        result = json.loads(subprocess.check_output([binary,"--offline-lower"],
                            input=json.dumps(query).encode()))
        print(json.dumps(dict(index=r["index"],query=query,**result)),file=f,flush=True)
