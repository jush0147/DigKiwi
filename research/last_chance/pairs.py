"""Track identical dig targets across one added piece and no deleted rows."""
import json,sys
from collections import Counter,defaultdict

def compare(lines):
    last=None
    summary=Counter()
    examples=[]
    for line in lines:
        i,t,g,h,a,s,tests=json.loads(line)
        now={(p,r,x):d for p,r,x,d in tests}
        if last is not None:
            j,u,v,b,c,old=last
            if (i,t,g,h)==(j,u+1,v,b) and sum(x.bit_count() for x in a)==4+sum(x.bit_count()for x in c):
                assert all(x&a[k]==x for k,x in enumerate(c))
                summary['transitions']+=1
                for p,r,x in sorted(old.keys()&now.keys()):
                    d,e=old[p,r,x],now[p,r,x]
                    key=('closed' if e is None else 'open')+'After'+('Closed' if d is None else 'Open')
                    summary[key]+=1
                    if (d is None)!=(e is None):
                        examples.append([i,u,p,r,x,d,e,p in s])
        last=(i,t,g,h,a,now)
    return dict(counts=summary,changes=examples)
if __name__=='__main__': print(json.dumps(compare(sys.stdin),indent=2))
