from run import out, offline, json, ThreadPoolExecutor

if __name__=="__main__":
    ids = [r["index"] for p in sorted((out/"fixed").glob("*.json"))
           if (r:=json.loads(p.read_text()))["tests"][0][1]=="PROVED-UNSAT"]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda i:offline(i,True),ids))
    assert all(r["route"] is None for r in rows)
    (out/"without-roof.json").write_text(json.dumps(rows,indent=2)+"\n")
