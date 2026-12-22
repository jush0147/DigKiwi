"""Find a reachable seam ending with no ordinary cells. Discovery only."""
from construct import *
from analyze import pairs
import lzma
def preps():
    for p,s in shapes.items():
        b=s['coords']
        w=s['width']
        seen=set()
        for rot in ('','>','2','<'):
            low=min(i for i,j in b)
            for off in range(-min(j for i,j in b),10-max(j for i,j in b)):
                cells=tuple(sorted((i-low,j+off) for i,j in b))
                if cells in seen:continue
                seen.add(cells)
                d=off-s['spawn'][1]
                yield p,cells,rot+'l'*(-d)+'r'*d+'!'
            b=[(w-j-1,i) for i,j in b]
def complete(b,g,last):
    if not g:
        if not any(b):yield '','',[]
        return
    for p,x,c,m in digs(b):
        if x==last:continue
        for tail,h,moves in complete(c,g-1,x):
            yield p+tail,str(x)+h,[m]+moves

def patterns(b,g,prev):
    b=tuple(b[:3])
    for p,cells,cmd in preps():
        y=max([k-i+1 for i,j in cells for k,row in enumerate(b) if row>>j&1]+[0])
        if max(i for i,j in cells)+y>=3:continue
        v=list(b)
        for i,j in cells:v[y+i]|=1<<j
        if 1023 in v:continue
        for tail,h,moves in complete(tuple(v),g,-1):
            if h[0]==prev:continue
            if y==0 and sum(i==0 for i,j in cells)==1 and int(h[0])==cells[0][1]:continue
            yield p+tail,h,[cmd]+moves

def sources(pattern,hold,residual):
    def rec(seq,c,r):
        if not seq:
            # retain I and T as the next two choices
            if c in 'IT' and ('T' if c=='I' else 'I') in r:
                draw='T' if c=='I' else 'I'
                yield draw+''.join(sorted(r-{draw})),[]
            return
        p=seq[0]
        for q in sorted(r):
            rest=r-{q} or set(shapes)
            if p==q:
                for ts,hs in rec(seq[1:],c,rest):yield q+ts,['']+hs
            if p==c and p!=q:
                for ts,hs in rec(seq[1:],q,rest):yield q+ts,['H']+hs
    return rec(pattern,hold,residual)
def search():
    data={}
    for name in ('trial','obs'):
        n=0
        with lzma.open('../bag_certificates/'+name+'.xz') as f:
            for l in f:
                r=json.loads(l)
                if 'status' in r:
                    n+=1;continue
                o=r['observation']
                if not o['locked']:prefix=''
                if o['hold'] is None:prefix+=o['current']
                else:
                    if len(prefix)==o['locked']:prefix+=previous['next'][0]
                    prefix+=o['current']
                assert len(prefix)==o['locked']+1+int(o['hold']!=None)
                data[f"{name}.{n}.{o['locked']}"]=o,prefix[:-1]
                previous=o
                assert all(len(set(prefix[i:i+7]))==len(prefix[i:i+7]) for i in range(0,len(prefix),7))
    for a,_ in sorted(pairs("old"),key=lambda pair:int(pair[0]["id"].split(".")[-1])):
        g=len(a['holes'])
        n=sum(k.bit_count() for k in a['pile'])
        if (n+4+g*3)%10 or any(a['pile'][3:]):continue
        k=a['id']
        o,prefix=data[k]
        prior=data[k.rsplit('.',1)[0]+'.'+str(o['locked']-1)][0]
        while prior['remaining']==o['remaining']:
            prior=data[k.rsplit('.',1)[0]+'.'+str(prior['locked']-1)][0]
        prev=str((1023^prior['rows'][prior['garbage_rows']-1]).bit_length()-1)
        r=set(shapes)-set(prefix[len(prefix)//7*7:])
        for pieces,h,m in patterns(a['pile'],g,prev):
            for tape,holds in sources(pieces,o['hold'],r):
                print(k,a,prev,prefix,tape,o['hold'],pieces,h,[c+d for c,d in zip(holds,m)])
                return
if __name__=='__main__':search()
