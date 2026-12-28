"""Adversarial out-of-corpus test. Re-solve and replay the reflected history, no symmetry assumption."""
from game import *
from commands import prefix,run,event,games,pad,moves
import subprocess

def mirror(s):return s.translate(str.maketrans('JLSZ0123456789','LJZS9876543210'))
def flip(b):return [int(f'{v:010b}'[::-1],2) for v in b]
def cap(v):
    z=flip(v)
    while z and not z[-1]:z.pop()
    return tuple(z)

def rebuild(case):
    (src,num,t),h,b,tape,bag,left=case
    game=next(v for name,j,v in games() if (name,j)==(src,num))
    orig=prefix(src,num,game,t,'root')
    path=run([orig])['root']
    keys=[]
    for k,row in enumerate(path[:-1]):
        digs,g,board,_,_,_,p,_,d,_=row
        x=mirror(orig['garbage'][digs])
        legal=moves(cap(board),g,mirror(p),x)
        key=legal[bool(d),cap(path[k+1][2])]
        keys.append(('H' if orig['keys'][k].startswith('H') else '')+key)
    samples=[]
    for triple in ('727','737'):
        pieces,holes=pad(mirror(orig['pieces'][:t+7]),mirror(orig['garbage'][:100-left+len(h)])+triple)
        samples.append(dict(tag=triple,pieces=pieces,garbage=holes,keys=keys))
    traces=run(samples)
    for tr in traces.values():
        assert tr[-1]==[100-left,9,flip(b)+[0]*(15-len(b)),mirror(tape[0]),
                        mirror(tape[1]),list(mirror(tape[2:]))]
        for a,z in zip(tr[:-1],path[:-1],strict=True):
            assert (a[:2],a[2],a[6:9])==(z[:2],flip(z[2]),[mirror(z[6]),*z[7:9]])
    assert event(path[t-1])=='Z' and path[t-1][1]==5
    return [['reflected',num,t],mirror(h),flip(b),mirror(tape),''.join(sorted(mirror(bag))),left],samples

def main():
    case=list(read('input'))[1740]
    m,samples=rebuild(case)
    print('reached',m,flush=True)
    with open('target/reflected_keys','w') as out:
        for a in samples:print(json.dumps(a,separators=(',',':')),file=out)
    def solve(cmd):
        r=json.loads(subprocess.check_output(cmd,input=json.dumps(m)+'\n',text=True))
        return r
    l=solve(['target/release/third-handoff','audit'])
    with open('target/reflected','w') as out:
        print(json.dumps([m,l],separators=(',',':')),file=out)
    # Only L is needed. Directly form its prefix partitions from raw histories.
    from itertools import groupby
    raw=l[3]
    words=draws(m[-2],3)
    data=[[int(v,16) if v else 0 for v in masks] for h,masks in raw]
    def value(ids,depth,ww,ks):
        if depth==3:
            return sum(max(sum((data[j][w]>>k)&1 for k in ks) for j in ids) for w in ww)
        return max(sum(value(group,depth+1,list(ii),ks) for u,ii in
                   groupby(ww,key=lambda w:words[w][depth]))
                   for _,sub in groupby(ids,key=lambda j:raw[j][0][depth]) for group in [list(sub)])
    def score(ks):return value(range(len(raw)),0,range(len(words)),ks)
    a,b,c=score([727]),score([737]),score([727,737])
    print('positive histories',len(raw),'words',len(words),'727',a,'737',b,'combined',c)
    assert a+b>c
if __name__=='__main__':main()
