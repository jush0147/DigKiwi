"""Independent lower-bound cross-check on the discovered pair of decisions.
Reads guideline.json instead of geometry.py. Enumerates on the entire board,
not just the cap. No lowest-cell templates and no transposition table.
"""
from pathlib import Path
import gzip
import json
import sys

HERE = Path(__file__).resolve().parent
FULL = (1 << 10) - 1
SEED = 13462831103


def orientations():
    cfg=json.loads((HERE.parent.parent/"support/guideline.json").read_text())
    result={}
    for p,shape in cfg["minos"].items():
        cells=shape["coords"]
        poses=set()
        for _ in range(4):
            r0=min(r for r,c in cells)
            c0=min(c for r,c in cells)
            poses.add(tuple(sorted((r-r0,c-c0) for r,c in cells)))
            cells=[(c,-r) for r,c in cells]
        result[p]=sorted(poses)
    return result


SHAPES=orientations()


def prove(obs, locked_budget, known):
    board=tuple(sum(1<<c for c,x in enumerate(row) if x!=".")
                for row in obs["board_bottom_up"])
    g=obs["garbage"]
    assert obs["current_and_next_five"].startswith(known)
    assert not obs["deadline"].strip() and obs["hold"]
    assert locked_budget<=len(known)
    assert g+max(3,len(board)-g)+4*(locked_budget-g)<20
    counts=[0]*(locked_budget+1)

    def visit(board,garbage,held,step):
        counts[step]+=1
        assert garbage>0, "found a shorter geometric route"
        if locked_budget-step<garbage:
            return
        for p,reserve in ((known[step],held),(held,known[step])):
            for shape in SHAPES[p]:
                for x in range(10-max(c for r,c in shape)):
                    for y in range(len(board)+1):
                        if locked_budget-step==garbage and y>=garbage:
                            continue
                        placed=[(r+y,1<<(c+x)) for r,c in shape]
                        if any(r<len(board) and board[r]&b for r,b in placed):
                            continue
                        if not any(r==0 or (r<=len(board) and board[r-1]&b)
                                   for r,b in placed):
                            continue
                        new=list(board)+[0]*4
                        for r,b in placed:
                            new[r]|=b
                        left=garbage-new[:garbage].count(FULL)
                        while new and new[-1]==0:
                            new.pop()
                        visit(tuple(row for row in new if row!=FULL),left,reserve,step+1)

    visit(board,g,obs["hold"],0)
    return dict(visible_queue=known,excluded_through=locked_budget,states_by_depth=counts)


def read(path):
    with gzip.open(path,"rt") as f:
        return next(r for r in map(json.loads,f) if r["seed"]==SEED and r.get("arm","base")=="base")


def verify():
    game=read(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
    cert=read(HERE/"data/development.jsonl.gz")
    root=next(t for t in cert["checks"] if t["g"]==4)
    assert root["status"]=="MATCH" and root["lower"]==6
    i=root["prefix"]
    a,b=game["turns"][i:i+2]
    assert a["dug"]==1 and "Hold" not in a["inputs"] and b["before"]["hold"]==a["before"]["hold"]
    assert root["targets"][0]["g"]==4 and not root["targets"][0]["swap"]
    known=a["before"]["current_and_next_five"]
    return dict(seed=SEED, prefix=i, root=prove(a["before"],5,known),
                forced_base_after=prove(b["before"],5,known[1:]),
                base_inputs=a["inputs"], shorter_route=root["route"])


if __name__=="__main__":
    result=verify()
    file=HERE/"data/counterexample.json"
    if sys.argv[1]=="audit":
        assert json.loads(file.read_text())==result
    else:
        file.write_text(json.dumps(result,indent=2)+"\n")
    print(result)
