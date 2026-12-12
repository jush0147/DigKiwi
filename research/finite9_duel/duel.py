"""Paired finite-nine disagreement study. No outcome enters fork selection."""
from pathlib import Path
import gzip,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"finite9_branches"))
from cohort import ex,checksum,audit_game,trajectory_queue
DATA=HERE/"data"
CASES=[(t,s+i) for i in range(12) for t,s in (("fresh9",12913915001),("cap9",12964832001))]
ORIGINAL=[(i,a,0,0) for i in range(len(CASES)) for a in ("base","plain160")]

VALID=[(t,s+i) for i in range(10) for t,s in (("fresh9",13017832001),("cap9",13064891001))]

def run(tag,jobs,out):
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    cases=VALID if tag=="valid" else CASES
    file=DATA/(tag+".jsonl.gz")
    if out!="audit":
        folder=Path(out)/tag
        folder.mkdir(exist_ok=True,parents=True)
        def path(k):
            return folder/("-".join(map(str,k))+".json")
        def worker(k):
            i,a,w,l=k
            if not path(k).exists():
                args=[w,l] if l else ["actual"]
                g=ex.call("game",["--9l-diversity",*cases[i],a,*args])
                audit_game(g)
                g.update(suffix=w,lock=l)
                ex.save(path(k),g)
        for batch in (jobs[:4],jobs[4:]):
            if batch:
                ex.execute(batch,worker,4)
                cpu=sum(json.loads(path(k).read_text())["cpu_ticks"] for k in batch)/100
                print(tag,len(batch),cpu,flush=True)
                assert cpu<=8*len(batch)
        with gzip.open(file,"wt") as f:
            for k in jobs:
                print(json.dumps(json.loads(path(k).read_text()),separators=(",",":")),file=f)
    rows=ex.load(file)
    for g,(i,a,w,l) in zip(rows,jobs,strict=True):
        assert (g["task"],g["seed"])==cases[i] and (g["variant"],g["suffix"],g["lock"])==(a,w,l)
        audit_game(g)
        assert g["profile"]=="screen" and g["reveal"]=="atomic"
        for j,t in enumerate(g["turns"],1):
            b=t["performance"]["searches"][0]["branches"]
            plain=a=="plain160" or (a=="once_plain160" and j==l)
            assert b["beam_width"] in ((80,160) if a=="first_placement" else (160 if plain else 80,))
            assert b["root_pimc_worlds"] in (0,0 if plain else 4)
            assert not b["dedicated_endgame"] and not b["wide_endgame"] and not t["added"]
            assert b["planned_remaining"]==b["actual_remaining"]==b["branch_remaining"]==t["before"]["garbage"]
    return rows

if __name__=="__main__":
    run("original",ORIGINAL,sys.argv[1])
