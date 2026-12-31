"""All five-lock prefixes still meeting the O-only bound on the 19 late failures."""
from surface import placements, simple, csv, json, sys, gzip, LIFE


def prefixes(a, hold, q, h, need, length):
    if not length:
        assert need == 1
        yield ()
        return
    for p, left in sorted({(q[0],hold),(hold,q[0])}):
        for dig in (0,1):
            if dig+simple(left,q[1:]) < need:
                continue
            for b, action in placements(a,h[0],p,dig):
                for suffix in prefixes(b,left,q[1:],h[dig:],need-dig,length-1):
                    yield (action,)+suffix


for row in csv.DictReader(open(sys.argv[1])):
    if not int(row['n5']):
        continue
    i,t = int(row['game']),int(row['t'])
    with gzip.open(LIFE.parent/'return_path'/'blind'/f'{i:02}.jsonl.gz') as f:
        o = json.loads(next(line for j,line in enumerate(f) if j==t))['observation']
    assert o['locked']==t
    a = o['rows'][o['garbage_rows']:]
    while a and not a[-1]:
        a.pop()
    options = list(prefixes(tuple(a),row['hold'],row['q'],list(map(int,row['visible'])),int(row['O_cap']),5))
    assert options
    print(json.dumps(dict(game=i,t=t,o=o,target=int(row['O_cap']),options=options)))
