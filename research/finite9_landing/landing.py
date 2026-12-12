from pathlib import Path
import gzip,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"finite9_duel"))
from forks import check_pair,pairs,deltas
from duel import ex,audit_game,checksum
from cohort import CASES
DATA=HERE/"data"
VALID=[(t,s+i) for i in range(20) for t,s in (("fresh9",13117318001),("cap9",13163822001))]
assert not set(s for _,s in VALID)&set(s for _,s in CASES)

def run(tag,jobs,out,*,data_dir=DATA):
    assert checksum(ex.ROOT/"models/spatial_bc4.txt")==ex.PLAN["bc4_sha256"]
    file=data_dir/(tag+".jsonl.gz")
    if out!="audit":
        folder=Path(out)/tag
        folder.mkdir(exist_ok=True,parents=True)
        def path(i):
            return folder/f"{i}.json"
        def worker(i):
            t,s,a,w,l=jobs[i]
            if not path(i).exists():
                if a in ("always","model","expanded"):
                    args=["--placement",t,s,"always" if a=="always" else DATA/("expanded.json" if a=="expanded" else "weights.json")]
                else:
                    args=["--9l-diversity",t,s,a,*([w,l] if l else ["actual"])]
                g=ex.call("game",args)
                audit_game(g)
                g.update(suffix=w,lock=l,arm=a)
                ex.save(path(i),g)
        for batch in (range(min(4,len(jobs))),range(4,len(jobs))):
            if batch:
                ex.execute(batch,worker,4)
                cpu=sum(json.loads(path(i).read_text())["cpu_ticks"] for i in batch)/100
                print(tag,len(batch),cpu,flush=True)
                assert cpu<=8*len(batch)
        with gzip.open(file,"wt") as f:
            for i in range(len(jobs)):
                print(path(i).read_text().strip().replace("\n",""),file=f)
    rows=ex.load(file)
    for g,(t,s,a,w,l) in zip(rows,jobs,strict=True):
        assert (g["task"],g["seed"],g["arm"],g["suffix"],g["lock"])==(t,s,a,w,l)
        assert g["variant"]==("placement" if a in ("always","model","expanded") else a)
        audit_game(g)
        assert g["profile"]=="screen" and g["reveal"]=="atomic"
        stop=False
        for j,u in enumerate(g["turns"],1):
            b=u["performance"]["searches"][0]["branches"]
            other=(a in ("always","model","expanded") and not stop) or (a=="once_plain160" and j==l)
            assert b["beam_width"]==(160 if other else 80)
            assert not b["dedicated_endgame"] and not b["wide_endgame"] and not u["added"]
            assert b["planned_remaining"]==b["actual_remaining"]==b["branch_remaining"]==u["before"]["garbage"]
            if "placement" in u:
                assert not stop and a in ("always","model","expanded")
                stop=True
    return rows

def train_pairs(out):
    base=[g for g in ex.load(HERE.parent/"finite9_branches/data/trial.jsonl.gz") if g["variant"]=="base"]
    alt=run("train",[(t,s,"always",0,0) for t,s in CASES],out)
    return list(zip(base,alt,strict=True))

if __name__=="__main__":
    train_pairs(sys.argv[1])
