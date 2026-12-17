"""Perturb preview order only. This measures sensitivity, not move quality."""
import gzip
import json
import subprocess
from statistics import mean
from races import here,weights,game
from experiment import history

solver=game.parent/"known_window"


def cases():
    for i in range(120):
        with gzip.open(here.parent/"test"/f"{i:03}-base.gz") as f:
            h,*turns,end=map(json.loads,f)
        assert end["status"]=="finish"
        raw=b"\n".join(json.dumps(x).encode() for x in [h,*turns,end])
        verify=subprocess.check_output([game,"--training-replay"],input=raw)
        states=list(map(json.loads,verify.splitlines()))
        for t,(obs,child,src) in enumerate(zip(turns,states,history(turns),strict=True)):
            if child["after_g"]==0:
                continue
            # With empty hold, q[0] may be placed immediately. Leave it fixed.
            # Swap adjacent entries inside the old three-piece availability mask.
            start=int(obs["hold"] is None)
            j=next(k for k in (start,start+1) if (len(src)-5+k)%7!=6)
            pos=len(src)-5+j
            assert pos>=2 and src[pos]!=src[pos+1]
            q=obs["q"].copy()
            q[j],q[j+1]=q[j+1],q[j]
            assert sorted(q)==sorted(obs["q"]) and pos//7==(pos+1)//7
            step=dict(obs=obs,**{k:child[k] for k in ("swap","after_rows","after_g")})
            yield i,t,j,step,dict(step,obs=dict(obs,q=q)),len(turns)-t-1


def compare(batch):
    payload=b"\n".join(json.dumps(s).encode() for _,_,_,a,b,_ in batch for s in (a,b))
    rows=[dict(i=i,turn=t+1,swap_index=j,hold=a["obs"]["hold"],target=target)
          for i,t,j,a,b,target in batch]
    for arm,path in weights.items():
        raw=subprocess.check_output([solver,"--nine-features",path],input=payload)
        it=iter(map(json.loads,raw.splitlines()))
        for r in rows:
            k,a=next(it)
            l,b=next(it)
            assert k==l and len(a)==len(b)
            if arm!="ordered":
                assert a==b
            else:
                for x,y in zip(a,b):
                    assert x[0]==y[0] and x[1]!=y[1]
                    assert [v for v in x[1] if v<1952]==[v for v in y[1] if v<1952]
            x=[s[2] for s in a]
            y=[s[2] for s in b]
            r[arm]=dict(hit=x[k]==min(x),mae=abs(x[k]-r["target"]),
                        changed=x.index(min(x))!=y.index(min(y)),
                        max_shift=max(abs(u-v) for u,v in zip(x,y)))
        assert next(it,None) is None
    return rows


if __name__=="__main__":
    batch=list(cases())
    rows=[]
    for t in range(0,len(batch),64):
        rows.extend(compare(batch[t:t+64]))
    summary=dict(count=len(rows))
    for arm in weights:
        summary[arm]=dict(**{key:sum(r[arm][key] for r in rows) for key in ("hit","changed")},
                          mae=mean(r[arm]["mae"] for r in rows),
                          mean_max_shift=mean(r[arm]["max_shift"] for r in rows))
    print(summary)
    (here/"swap.json").write_text(json.dumps(summary,indent=2)+"\n")
    (here/"swap.jsonl.gz").write_bytes(gzip.compress(b"".join(json.dumps(r).encode()+b"\n" for r in rows),mtime=0))
