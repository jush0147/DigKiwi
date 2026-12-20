"""Independent direct-drop oracle using column heights and tuple rows.
No production-placement code, C++ bit shifts or fast row deletion.
"""
import json,gzip,sys
from functools import cache
from collections import Counter
from itertools import permutations,product
from pathlib import Path
from forms import PIECES,ROOT
from study import historical
from rule import proposal

def shapes():
    data=json.loads((ROOT/'support/test/srs-shape-table.json').read_text())
    for p,info in data['shapes'].items():
        seen=set()
        for r in info['rs']:
            m=data['matrices'][r['m']]
            f=tuple(sum((v=='x')<<j for j,v in enumerate(row)) for row in m['data'].split())
            if f in seen: continue
            seen.add(f)
            bottom=tuple(min(i for i,b in enumerate(f) if b>>j&1) for j in range(m['cols']))
            for x in range(11-m['cols']):
                yield p,x,tuple(a<<x for a in f),bottom
FORMS={p:[] for p in PIECES}
for p,x,rows,bottom in shapes(): FORMS[p].append((x,rows,bottom))
assert sum(map(len,FORMS.values()))==162

def check(turn,record):
    o=turn['observation']
    q=o['current']+''.join(o['next'])
    g=o['garbage_rows']
    cap=tuple(o['rows'][g:g+6])
    holes=o['rows'][:g][::-1]
    # Compute the conditional draw list from only the occupied partial bag.
    used=(o['locked']+7)%7
    bag=set(PIECES)-set(q[-used:] if used else '')
    draws=list(permutations(sorted(bag),2)) if len(bag)>1 else list(product(bag,PIECES))
    def bit(a,b): return 1<<(7*PIECES.index(a)+PIECES.index(b))
    mask=sum(bit(a,b) for a,b in draws)
    assert record['valid']==mask
    def land(board,index,p,strict):
        top=holes[index]
        heights=[0 if top>>x&1 else -1 for x in range(10)]
        for y,r in enumerate(board):
            for x in range(10):
                if r>>x&1: heights[x]=y+1
        for x,rows,bottom in FORMS[p]:
            if strict and (bottom.count(0)!=1 or top>>(x+bottom.index(0))&1): continue
            y=max(heights[x+j]-v for j,v in enumerate(bottom))
            if strict and y!=-1: continue
            if y+len(rows)>6: continue
            b=[top,*board]
            for j,row in enumerate(rows): b[y+1+j]|=row
            d=int(b[0]==1023)
            kept=[v for v in b[1:] if v!=1023]
            yield tuple(kept+[0]*(6-len(kept))),index+d,x,y
    @cache
    def visit(board,h,t,d):
        if d==6: return mask
        if t-d>2 or t==8: return 0
        result=0
        for p in (q[t],) if t<6 else PIECES:
            u=0
            for now,left in {(p,h),(h,p)}:
                for after,nd,_,_ in land(board,d,now,t-d==2):
                    u |= visit(after,left,t+1,nd)
                    if u==mask: break
                if u==mask: break
            if t<6:return u
            allowed=sum(bit(a,b) for a,b in draws if (a,b)[t-6]==p)
            result|=allowed&u
        return result

    def values(board,h,d):
        options=[0]
        for now,left in {(q[1],h),(h,q[1])}:
            for b,dd,_,_ in land(board,d,now,False):
                options.append(visit(b,left,2,dd))
        oracle=0
        for w in options: oracle|=w
        public=sum(max(sum(bool(v&bit(a,b)) for a,b in draws if a==first)
                       for v in options) for first in bag)
        return max(v.bit_count() for v in options),public,oracle
    roots={}
    for p,h in {(q[0],o['hold']),(o['hold'],q[0])}:
        for b,d,x,y in land(cap,0,p,False):
            key=PIECES.index(p),x,y,d,sum(r*1024**j for j,r in enumerate(b))
            roots[key]=values(b,h,d)
    count=len(roots)
    for p,r,x,y,d,m,f,l,u,ref in record['moves']:
        k=p,x,y,d,m
        if ref and not record['matched']:
            assert k not in roots
            roots[k]=values(tuple(m>>10*j&1023 for j in range(6)),
                            o['hold'] if q[0]==PIECES[p] else q[0],d)
        assert roots.pop(k)==(f.bit_count(),l.bit_count(),u)
    assert not any(v[2] for v in roots.values())
    visit.cache_clear()
    return count

def main(folder):
    games=list(historical(36))
    results=[]
    counts=Counter()
    for line in gzip.open(folder/'pilot.jsonl.gz'):
        case=json.loads(line)
        for t,v in case['scans']:
            f,l,u=[max(m[j].bit_count() for m in v['moves']) for j in (6,7,8)]
            group='adaptive' if f<l else 'fusion' if l<u else 'extra' if not v['matched'] else 'zero' if not u else 'switch' if proposal(v) else 'other'
            counts[group]+=1
            if counts[group]>2 and group not in ('adaptive','fusion'):continue
            i=case['i']
            n=check(games[i][t],v)
            results.append(dict(i=i,t=t,group=group,roots=n))
            print(i,t,n,flush=True)
    print(counts)
    (folder/'reference.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]))
