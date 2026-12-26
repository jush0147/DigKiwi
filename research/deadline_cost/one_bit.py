"""One binary choice during the first six moves saves two rows of headroom."""
from witness import *
def test(build,dst):
    i,o,d,c=next(v for v in old() if v[0]==60)
    tok=c['move']
    a=packet(o,7,choices=[tok])
    req=(*a[:10],6,6,*a[10:])
    raw=subprocess.check_output([build/'preview-bit','proof','full'],text=True,input=encode([*rules(),req]))
    result,=parse10(raw)
    v=result.paths[tok]
    assert set(v)==set(suffix(pool(o)))
    compatible(v)
    assert len({tuple(r[:2]) for r in v.values()})==1
    code={};paths={};keys={};states={}
    for (word,route),(steps,g,h) in zip(v.items(),check([(o,w,r) for w,r in v.items()]),strict=True):
        group='IJ' if word[0] in 'IJ' else 'SL'
        assert code.setdefault(group,route[:6])==route[:6]
        assert all(len(s['cap'])<=6 for s in steps)
        assert [k for k,s in enumerate(steps,1) if s['digs']][4:]==[8,9,10]
        keys[word]=[s['keys'] for s in steps]
        paths[word]=route[6:]
        states[group]=[dict(piece=s['piece'],digs=s['digs'],cap=s['cap']) for s in steps[:6]]
    compatible(keys)
    assert code['IJ'][2]!=code['SL'][2]
    print(code,states)
    assert all(r['constructive']==r['upper']=='20' for r in csv.DictReader((dst/'heights.csv').open())
               if int(r['height']) in (6,7) and int(r['fixed'])>=3)
    (dst/'bit.json').write_text(json.dumps(dict(prefix=code,suffix=paths,keys=keys,states=states),indent=2)+'\n')

if __name__=='__main__':test(*map(Path,sys.argv[1:]))
