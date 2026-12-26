"""Second screen, restricted to edge placements of O, seven old pile patterns."""
from itertools import permutations
import json,sys
spec=[(4,35,8+8192,3),(94,161,24,2),(77,161,260,7),(125,70,576,7),
      (86,7,24+(8<<10),6),(118,105,64+(64<<10),6),(31,56,30,1)]
def first():
    for n,t,b,prev in spec:
        for x in [0,8]:
            if (3<<x)&b:continue
            v=b|(3075<<x)
            for h in range(10):
                if (1<<h)&v or h==prev:continue
                for ps in permutations('LJISTZ'):
                    if ps[0]>ps[1]:continue
                    p=''.join(ps)
                    print(str(x)+p+'_'+str(n),h,v,p,'IJLOSTZ')
def second():
    roots=list(map(json.loads,open('target/both')))
    src={}
    for n,t,b,prev in spec:
        rows=roots[1058:] if n==31 else roots[:1058]
        a=next(o for o in rows if o['id']==f'fresh.{n}.{t}')
        assert sum(v<<(10*j) for j,v in enumerate(a['pile']))==b
        src[n]=a
    for line in sys.stdin:
        code,h,level,*_=line.split()
        if int(level)<4:continue
        seq,num=code.split('_')
        i=int(seq[0])
        a=src[int(num)]
        b=a['pile']+[0]*4
        assert not b[0]&(3<<i)
        b[0]|=3<<i
        b[1]|=3<<i
        t=seq[1]+'O'+seq[2:]
        print(json.dumps(dict(a,id=h+code,holes=h,actual=b,tape=t,carry=t[0]),separators=(',',':')))
if __name__=='__main__':
    if sys.argv[1]=='first':first()
    else:second()
