"""Recover legal opening inputs, independently redo exhaustive continuation,
then replay one final lock per successful route and sixth piece from lock 0."""
import gzip
import json
import subprocess
import sys
from collections import defaultdict
from functools import cache
from pathlib import Path
sys.path.insert(0,"../one_pause")
from observations import view, SHA
from values import union
from codebook import maximal, glob, fmt

def load(name):
    return map(json.loads,open("target/"+name))

def dump(name,rows):
    with open("target/"+name,"w") as f:
        for row in rows:
            print(json.dumps(row,separators=(",",":")),file=f)

@cache
def history(a):
    src=f"{SHA}:research/visible_cost/blind/{a:02d}.jsonl.gz"
    return list(map(json.loads,gzip.decompress(subprocess.check_output(["git","show",src])).splitlines()))

def reflect(b):
    return [int(f"{x:010b}"[::-1],2) for x in b]

def piece(w):
    return w.translate(str.maketrans("JLSZ","LJZS"))

def opening(a,k,mirrored):
    pieces=""
    holes=[]
    steps=[]
    for t, entry in enumerate(history(a)[:k]):
        o=entry["observation"]
        b,w,h=view(o)
        offset=t+int(bool(o["hold"]))
        assert pieces[offset:]==w[1:1+len(pieces)-offset]
        pieces=pieces[:offset]+w[1:]
        d=100-o["remaining"]
        assert holes[d:]==h[:len(holes)-d]
        holes=holes[:d]+h
        if t==k-1:
            break
        mv=entry["decision"]
        q=history(a)[t+1]["observation"]
        after=view(q)[0]
        step=[len(h),h[0],mv["piece"],"Hold"in mv["inputs"],b,q["remaining"]<o["remaining"],after]
        if mirrored:
            step[1]=9-h[0]
            step[2]=piece(step[2])
            step[4]=reflect(b)
            step[6]=reflect(after)
        steps.append(step)
    assert len(pieces)==k+6
    if mirrored:
        return steps,piece(pieces),[9-x for x in holes],reflect(b)
    return steps,pieces,holes,b

def sample():
    params={(a,k):v for a,k,*v in load("input")}
    case={n:data for n,data in enumerate(load("shuffle"))}
    specs=[("A",3,43,24,26,51),("B",3,43,121,32,3),("C",3,43,-24,24,48),
           ("D",61,67,None,16,62),("E",10,137,None,14,74),
           ("F",3,43,1111,1,84),("G",3,43,1664,26,41),("H",3,43,-1664,24,58),
           ("I",3,43,2127,7,57),("K",3,43,-2127,21,42)]
    actual={(a,k):z for a,k,_,z,_ in load("routes")}
    changed={i:z for a,i,u,z,c in load("cases") if i in (24,121)}
    extra={n:(d,ans[3]) for n,d,ans in zip([-24,1111,1664,-1664,2127,-2127],load("extra"),load("extra-out"),strict=True)}
    items=[]
    meta={}
    for tag,a,k,n,i,xy in specs:
        steps,pieces,holes,b=opening(a,k,n is not None and n<0)
        if n is None:
            left,v,w,h,u=params[a,k]
            z=actual[a,k][i]
        elif n in extra:
            (_,_,left,v,w,h,u),roots=extra[n]
            z=roots[i]
        else:
            _,_,left,v,w,h,u=case[n]
            z=changed[n][i]
        p,saved,after,paths=z
        assert b==v and holes[-3:]==h and len(h)==3
        if n is not None:
            assert steps[-1][3] and len(pieces)==49 and sorted(w)==sorted(pieces[-7:])
            pieces=pieces[:-7]+w
        else:
            assert pieces[-6:]==w[1:]
        steps.append([3,h[0],p,p!=w[1],b,False,after])
        holes+=list(divmod(xy,10))
        while len(holes)<100:
            holes.append((holes[-1]+1)%10)
        assert all(l!=r for l,r in zip(holes,holes[1:]))
        word=saved+w[2:]
        items.append([tag,steps,word,u,holes[100-left:105-left],left])
        answers=sorted([[[x,y] for x,y in path]+[m] for path,_,opts in paths for w0,m in opts if w0==xy])
        meta[tag]=dict(game=a,k=k,permutation=n,z=i,xy=xy,bag=u,pieces=pieces,
                       garbage="".join(map(str,holes)),answers=answers)
    dump("witness-input",items)
    return meta

def replay(meta):
    tasks=[]
    expected=[]
    for tag,prefix,results,num,counts in load("witness-output"):
        m=meta[tag]
        u=m["bag"]
        rows=[]
        for moves,ends in results:
            opts=sum(1<<u.index(p) for p,_ in ends)
            rows.append([[p,b]for p,b,_ in moves]+[opts])
            for p,key in ends:
                pieces=m["pieces"]+p
                end=len(pieces)//7*7
                pieces+="".join(sorted(set("IJLOSTZ")-set(pieces[end:])))+"IJLOSTZ"
                assert all(len(set(pieces[j:j+7]))==7 for j in range(0,len(pieces),7))
                keys=prefix+[w for _,_,w in moves]+([key] if key else [])
                name=f"{tag}-{len(tasks)}-{p}"
                tasks.append(dict(tag=name,pieces=pieces,garbage=m["garbage"],keys=keys))
                expected.append((name,len(prefix),moves))
        assert sorted(rows)==m["answers"],(tag,len(rows),len(m["answers"]))
        masks=maximal(glob(x[-1],u)for x in rows)
        print(tag,"U",u,"native tables",num,"visits",counts,"routes",len(rows),"maximal",list(map(fmt,masks)))
    dump("replays",tasks)
    with open("target/replays","rb") as f,open("target/native","wb") as out:
        subprocess.run(["target/release/verify"],stdin=f,stdout=out,check=True)
    locks=0
    for (tag,trace,end),(name,k,moves),case in zip(load("native"),expected,tasks,strict=True):
        assert tag==name and len(trace)==len(case["keys"])
        assert trace[k-1][7]==0 and trace[k][1]==9 and end[0]==trace[k][0]+5
        for j,(p,b,w) in enumerate(moves):
            assert trace[k+j][6]==p
            assert (trace+[end])[k+j+1][2]==b+[0]*(15-len(b))
        locks+=len(trace)
    print("from spawn",len(tasks),locks)

if __name__=="__main__":
    meta=sample()
    if len(sys.argv)>1:
        replay(meta)
