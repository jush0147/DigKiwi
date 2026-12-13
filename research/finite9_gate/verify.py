from gate import DATA,OLD,json,load,call,proposal


def stable(r):
    return json.loads(json.dumps(r),object_hook=lambda d:{k:v for k,v in d.items()
        if k not in ('ticks','rss','peak_rss_kib','search_us') and not k.endswith('_ns')})


if __name__=='__main__':
    plan=json.loads((DATA/'plans.json').read_text())[0]
    wide=json.loads((DATA/'wide.json').read_text())[0]
    g=load(OLD/'batch0.jsonl.gz')[0]
    assert proposal(g)==plan
    assert call(dict(plan['req'],world=14200000001,gate=True))==plan['trace']
    assert call(dict(plan['req'],world=14200000002,gate=True,arm='plain160'))==wide['wide']
    rows=load(DATA/'batch0.jsonl.gz')+load(DATA/'wide.jsonl.gz')
    for arm,keys in dict(plan['choices'],wide=wide['choice']['inputs']).items():
        r=next(x for x in rows if x['i']==0 and x['j']==0 and x['arm']==arm)
        new=call(dict(plan['req'],world=14127001001,forced=keys))
        assert stable(new)==stable({k:v for k,v in r.items() if k not in ('i','j','arm')})
        print(arm,'verified')
