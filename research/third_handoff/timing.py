"""Let the decoder see the transmitted coordinate in full after d locks."""
from cells import *

def main():
    base={(i,j):int(a,16) for i,j,a,c,m,v in map(json.loads,open('target/contexts'))}
    overall={(j,d):ALL for j in range(3) for d in range(1,5)}
    freq=Counter()
    with open('target/staged','w') as out:
        for i,c,s,l,r,n in roots():
            if not l:continue
            g=Game(c,s,l)
            st=g.stages(g.l)
            for j in range(3):
                prev=ALL
                for d in range(1,5):
                    if d==4:a=base.get((i,j),ALL)
                    else:
                        f=masks(g,j,d,st)
                        a=ALL
                        for v in f:a&=v
                    assert prev&a==a
                    prev=a
                    overall[j,d]&=a
                    freq[j,d,len(covers(a))]+=1
                    if a!=ALL:
                        print(json.dumps([i,j,d,hex(a),covers(a)],separators=(',',':')),file=out)
    for (j,d),m in sorted(overall.items()):
        print('xyz'[j],d,'global',len(covers(m)),covers(m),'local histogram',
              [freq[j,d,k] for k in range(1,11)])
if __name__=='__main__':main()
