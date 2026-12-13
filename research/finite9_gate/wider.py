from gate import *


def find(p):
    t=call(dict(p['req'],world=14117001001+p['i'],gate=True,arm='plain160'))
    known=[r['id'] for r in p['trace']['rows']]
    extra=[r for r in t['rows'] if r['inputs'] and r['id'] not in known]
    return dict(i=p['i'],wide=t,choice=extra[0] if extra else None)


if __name__=='__main__':
    plans=json.loads((DATA/'plans.json').read_text())
    with ThreadPoolExecutor(2) as pool:
        wide=list(pool.map(find,plans))
        (DATA/'wide.json').write_text(json.dumps(wide,indent=2))
        ids=[m['i'] for m in wide if m['choice']]
        print(ids,flush=True)
        def worker(pair):
            i,j=pair
            r=call(dict(plans[i]['req'],world=14127001001+4*i+j,forced=wide[i]['choice']['inputs']))
            return dict(i=i,j=j,arm='wide',**r)
        with gzip.open(DATA/'wide.jsonl.gz','wt') as f:
            for group in (ids[:4],ids[4:]):
                if not group:
                    continue
                rows=list(pool.map(worker,[(i,j) for i in group for j in range(4)]))
                cpu=sum(r['ticks'] for r in rows)/100
                print(len(rows),cpu,flush=True)
                assert cpu<15*len(rows)
                for r in rows:
                    print(json.dumps(r,separators=(',',':')),file=f)
