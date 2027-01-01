"""Independent post-trial check of terminal counts and causal key scripts."""
from recheck import games,ready,advance,holes,emit,TYPES,sys,json,permutations,Counter

def selected(path):
    f=iter(map(json.loads,open(path)))
    for i,s,tr,end,data in games():
        for v in data:
            if v['m']!=4:continue
            for j,a in enumerate(v['scores']):
                for h in a['holds']:
                    if h not in v['pool']:continue
                    item=next(f)
                    assert (item['i'],item['t'],item['h'],item['clean'])==(i,v['t'],h,j)
                    yield tr[v['t']]['observation'],v,item
    assert next(f,None) is None

def jobs(path):
    for n,(o,v,item)in enumerate(selected(path)):
        a=o['rows'][o['garbage_rows']:]
        while a and not a[-1]:a.pop()
        q=o['current']+''.join(o['next'])
        assert len(item['answers'])==6
        for j,x in enumerate(item['answers']):
            yield str(n)+'_'+str(j),o['hold'],a,holes(o)[:9],q+x['word']

def check(path,log):
    stats=Counter()
    rows=[]
    bounds=iter(open(log))
    for n,(o,v,item) in enumerate(selected(path)):
        line=list(map(int,next(bounds).split()))
        minimum=item['minimum']
        assert n==line[0] and 1<=line[-1]<=item['oracle']<=minimum<=6
        h=item['h']
        coords=holes(o)
        by_prefix={}
        allw=set()
        ends=set()
        for x in item['answers']:
            assert x['word'][0]==h and x['word']in x['keys']
            for w,inputs in x['keys'].items():
                assert w not in allw and w.replace(h,'')==x['word'][1:]
                allw.add(w)
                assert len(inputs)==10
                q=o['current']+''.join(o['next'])+w+TYPES
                a=o
                for j,keys in enumerate(inputs):
                    assert by_prefix.setdefault((j,w[:j]),keys)==keys
                    p=a['hold'] if keys[0]=='Hold' else a['current']
                    assert TYPES[x['path'][j][0]]==p
                    a=advance(a,keys,q[j:],coords[o['remaining']-a['remaining']:])
                    stats['locks']+=1
                assert a['hold']==h and o['remaining']-a['remaining']==8
                if item['clean']:assert ready(a)
                g=a['garbage_rows']
                cap=a['rows'][g:]
                while cap and not cap[-1]:cap.pop()
                assert ','.join(map(str,[h,g,*cap]))==x['end']
                ends.add(x['end'])
        assert len(ends)==minimum and allw==set(map(''.join,permutations(v['pool'])))
        stats['orders']+=len(allw)
        rows.append(dict(game=item['i'],t=item['t'],hold=h,clean=item['clean'],pool=v['pool'],
                         geometric=line[-1],oracle=item['oracle'],causal=minimum,triples=item['triples']))
    assert next(bounds,None) is None
    return dict(**stats,rows=rows)

if __name__=='__main__':
    if sys.argv[1]=='input':emit(jobs(sys.argv[2]))
    else:print(json.dumps(check(*sys.argv[2:]),indent=2))
