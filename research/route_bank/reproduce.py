"""Regenerate each improved route from its policy and public branch choice."""
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from mine import complete, game, out, public, run, solver, source


def regenerate(path):
    record = json.loads(gzip.decompress(path.read_bytes()))
    if not record["changes"]:
        return 0
    seed = source(record["index"])
    assert seed == record["seed"]
    mode, *args = record["changes"][-1]["method"]
    prefix = None
    if mode == "visible":
        t, n = args
        original = record["original"]
        obs = {key: original[t][key] for key in public}
        choices = json.loads(run([game, "--opening-locks"], obs))
        prefix = [r["path"] for r in original[:t]] + [choices[n]["path"]]
    else:
        assert mode == "preview512"
    replay = complete(seed, mode, prefix)
    assert replay == record["improved"], record["index"]
    return 1


if __name__ == "__main__":
    first = int(sys.argv[2]) if len(sys.argv)>2 else 0
    pending = [p for p in sorted((out/"raw").glob("*.gz")) if int(p.stem)>=first]
    with ProcessPoolExecutor(4) as pool:
        print("Reproduced", sum(pool.map(regenerate, pending)))
    from export import history
    example = json.loads(gzip.decompress((out/"raw/0228.gz").read_bytes()))
    original = example["original"]
    request = dict(rows=original[0]["rows"], stream=list(list(history(original))[-1]),
                   hold=None, disable_roof=True, witness=len(example["improved"]), limit=8_000_000)
    answer = json.loads(run([solver, "--offline-lower"], request))
    assert answer["lower"] == request["witness"]
    saved = out/"228-check.json"
    if saved.exists():
        previous = json.loads(saved.read_text())
        for record in (answer, previous):
            record.pop("cpu_us", None)
        assert answer == previous
    else:
        saved.write_text(json.dumps(answer,indent=2)+"\n")
