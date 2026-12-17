"""Branch at each real formal BC-4 decision, retaining the original source game."""
from audit import bins, data, out, history, seed
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import subprocess

def read(raw):
    header, *turns, end = map(json.loads,raw.splitlines())
    assert end["status"] == "finish" and end["pieces"] == len(turns)
    subprocess.run([bins/"astra_9l","--replay"],input=raw,check=True)
    return header["args"], turns, list(history(turns))[-1]

def same_source(a,b):
    assert a[0][0] == b[0][0]
    assert a[2].startswith(b[2]) or b[2].startswith(a[2])
    assert a[1][0]["rows"] == b[1][0]["rows"]

def state(turn):
    return [turn[k] for k in ("rows","g","cur","q","hold","mask","deadline","draws")]

def load(split,i,arm):
    case = read(gzip.open(data/split/f"{i:03}-{arm}.gz").read())
    assert case[0][:4] == [str(seed(split,i)),"9","0","formal"]
    assert case[0][4] == ("base" if arm=="base" else "trained")
    return case

def compare(i):
    base = load("final",i,"base")
    trained = load("final",i,"1000")
    same_source(base,trained)
    a,b = base[1],trained[1]
    t = next((j-1 for j,(x,y) in enumerate(zip(a,b)) if state(x)!=state(y)),None)
    result = dict(index=i,base=len(a),trained=len(b),source=base[2],other_source=trained[2])
    if t is not None:
        assert t>=0 and state(a[t])==state(b[t])
        result.update(turn=t, observation=state(a[t]),bc4=a[t]["path"],other=b[t]["path"],
                      bc4_route=[r["path"] for r in a[t:]],other_route=[r["path"] for r in b[t:]])
    return result

def fork(i):
    base = load("dev",i,"base")
    turns = base[1]
    records = []
    for t,row in enumerate(turns):
        prefix = [r["path"] for r in turns[:t]]
        def branch(path):
            raw = subprocess.check_output([bins/"astra_9l",base[0][0],"9",str(len(path)),
                    "quick","base","fork9"],input=json.dumps(path).encode())
            game = read(raw)
            same_source(base,game)
            assert state(game[1][t]) == state(row)
            return game[1]
        alternative = branch(prefix)
        if t+1 == len(turns) or t+1 == len(alternative):
            changed = len(turns) != len(alternative)
        else:
            changed = state(turns[t+1]) != state(alternative[t+1])
        if not changed:
            continue
        control = branch(prefix+[row["path"]])
        assert t+1 == len(turns) or state(control[t+1]) == state(turns[t+1])
        records.append(dict(index=i,seed=base[0][0],turn=t,observation=state(row),
            original=len(turns),challenger=len(alternative),control=len(control),
            prefix=prefix,bc4=[r["path"] for r in turns[t:]],
            other=[r["path"] for r in alternative[t:]],control_route=[r["path"] for r in control[t:]]))
    return records

with ThreadPoolExecutor(3) as pool:
    paired = list(pool.map(compare,range(200)))
    (out/"original-pairs.json").write_text(json.dumps(paired,indent=2)+"\n")
    records = [r for batch in pool.map(fork,range(12)) for r in batch]
    (out/"forks.json").write_text(json.dumps(records,indent=2)+"\n")
    print(len(records))
