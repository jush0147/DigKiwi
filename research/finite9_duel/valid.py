from duel import VALID,run,sys,ex,DATA,json
from forks import pairs,check_pair,deltas
from analyze_duel import part

def test(out):
    jobs=[(i,a,0,0) for i in range(len(VALID)) for a in ("base","first_placement")]
    rows=run("valid",jobs,out)
    result=part(rows)
    result["stats"]=ex.paired_stats(deltas(rows))
    result["events"]=[]
    for x,y in pairs(rows):
        l=check_pair(x,y)
        widths=[t["performance"]["searches"][0]["branches"]["beam_width"] for t in y["turns"]]
        n=widths.count(160)
        assert n and widths==[160]*n+[80]*(len(widths)-n)
        if l:
            assert l==n
            a,b=[g["turns"][l-1] for g in (x,y)]
            assert ("Hold" in a["inputs"])==("Hold" in b["inputs"])
        result["events"].append(dict(seed=x["seed"],compared=n,changed=l,delta=ex.objective(y)-ex.objective(x)))
    print(result)
    file=DATA/"valid.json"
    if out=="audit":
        assert json.loads(file.read_text())==json.loads(json.dumps(result))
    else:
        ex.save(file,result)

if __name__=="__main__":
    test(sys.argv[1])
