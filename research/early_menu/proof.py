"""Independent finite endpoint test of the interval theorem and a nontrivial real case."""
from itertools import product,combinations
import json,lzma
from collections import Counter,defaultdict
from study import pairs,strength,W

def boxes():
    # Three available responses, two messages, all integer subintervals of [0,2].
    bands=[(i,j) for i in range(3) for j in range(i,3)]
    choices=list(combinations(range(3),2))
    scores=list(product(range(3),repeat=3))
    possible={}
    for ia,a in enumerate(choices):
        for ib,b in enumerate(choices):
            for box in product(bands,repeat=3):
                exact=max(max(s[k]for k in b)-max(s[k]for k in a) for s in scores if all(l<=x<=u for x,(l,u) in zip(s,box)))
                r=max(box[k][0]for k in a)
                clip=max(min(r,box[k][1]) if k in a else box[k][1] for k in b)-r
                assert exact==clip
                possible[ia,ib,box]=exact
    print('one-column tests',len(possible))
    # Two-column optimum menus from cross products of all completions.
    checks=0
    flips=0
    singles=list(product(bands,repeat=3))
    for x,y in product(singles,repeat=2):
        for ia,a in enumerate(choices):
            ok=max(possible[ia,b,x]+2*possible[ia,b,y] for b in range(3))==0
            if ok:
                checks+=1
                L=lambda z:max(z[k][0] for k in a)
                U=lambda z:max(z[k][1] for k in a)
                flips+=(L(x)<U(x) or L(y)<U(y))
    print('two-column robust pairs and those with score unknown',checks,flips)

def study():
    count=Counter()
    example=None
    for idx,(bo,pr) in enumerate(zip(map(json.loads,lzma.open('evidence/bounds.xz')),map(json.loads,lzma.open('evidence/prune.xz')),strict=True)):
        groups=defaultdict(dict)
        for b,j,l,h in bo[1]:groups[j][b]=l,h
        root=Counter()
        for j,d in groups.items():
            # max_B value on a single table constructed from contender A.
            opts=pairs(list(d))
            def grade(arms,mat):return strength(*(mat[b]for b in arms))
            l={b:r[0]for b,r in d.items()}
            u={b:r[1]for b,r in d.items()}
            lo=max(grade(a,l)for a in opts)
            hi=max(grade(a,u)for a in opts)
            fixed=False
            ok=False
            for a in opts:
                if grade(a,l)!=lo:continue
                cap=list(map(max,zip(l[a[0]],l[a[1]])))
                clipped=u.copy()
                for b in a:clipped[b]=list(map(min,cap,u[b]))
                if any(grade(b,clipped)>lo for b in opts):continue
                ok=True
                x,y=a
                if x==y or all(l[x][t]>=u[y][t] or l[y][t]>=u[x][t] for t in range(10)):
                    fixed=True
                    if len(d)==3 and not example and 0<lo<hi and all(l[b]!=u[b] for b in d) and all(grade((b,b),l)<lo for b in d):
                        example=(idx,j,lo,hi,a,d)
                    break
            assert ok or lo<hi
            root.update(menus=ok,mapped=fixed,value_equal=lo==hi)
            if len(d)>2:count.update(groups=1,menus=ok,mapped=fixed,value_equal=lo==hi,mapping_unknown_score=fixed and lo<hi)
            count['all_mappings_unknown_score']+=int(fixed and lo<hi)
        for key,v in root.items():assert pr[1][0][key]==v
    print('more than two rows, except last key',dict(count))
    print('example',json.dumps(example,separators=(',',':')))
if __name__=='__main__':
    boxes()
    study()
