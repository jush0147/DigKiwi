from variant import root
from itertools import combinations
import sys,json
def edits(w):
    h=w[:5]
    code=w[5:]
    for j in [4,3,2,1,0]:
        for c in '0123456789':
            if c==h[j] or (j==0 and c=='6') or (j and c==h[j-1]) or c==h[j+1:j+2]:continue
            yield h[:j]+c+h[j+1:]+code
    for x in '012345678':
        if x!=code[0]:yield h+x+code[1:]
    for i,j in combinations(range(1,7),2):
        p=list(code)
        p[i],p[j]=p[j],p[i]
        yield h+''.join(p)

seen=set()
for line in sys.stdin:
    w,n,*_=line.split()
    if int(n)<4:continue
    for ident in edits(w):
        if ident[6]>ident[7]:ident=ident[:6]+ident[7]+ident[6]+ident[8:]
        if ident in seen:continue
        seen.add(ident)
        print(json.dumps(root(ident[5:],ident[:5]),separators=(',',':')))
