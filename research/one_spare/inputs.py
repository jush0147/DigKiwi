"""Keep the actual observed return, replace all new holes. U,V denote yet unseen pieces."""
import sys, json
from collections import Counter
sys.path.insert(0,'../multi_return')
from history import games,positions,root,events

def read():
    for name,i,g in games():
        s=events(g)
        for t in positions(g,s)[1:]:
            r=root(name,i,g,s,t,[],[])
            n=g[t-1]['observation']['garbage_rows']
            if 3<=n<=5:
                assert s[t-1]=='Z' and r['hold'] and r['height']<=9
                assert r['holes'][:n]==''.join(str((1023^q).bit_length()-1)
                    for q in g[t-1]['observation']['rows'][:n][::-1])
                yield [r['id'],r['holes'][:n],r['pile'][:r['height']],
                       r['hold']+r['tape'],r['bag'],r['left']]

if __name__=='__main__':
    items=list(read())
    assert len(items)==1842
    for r in items:print(json.dumps(r,separators=(',',':')))
    print(sorted(Counter((len(h),len(b)) for _,h,b,*_ in items).items()),file=sys.stderr)
