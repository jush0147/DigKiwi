"""Generate all 81 new-hole pairs for each of three reachable contexts."""
import sys
from graph import inputs,source
from native import save,read,run,worlds
from concurrent.futures import ThreadPoolExecutor

# Tag, original file/lock, bag permutation (None for the unmodified start),
# index of the zero-clear refill, visible fifth preview after that lock.
EX=[('history',3,43,346,16,'I'),('rise',3,43,535,15,'L'),('roof',15,137,None,35,'I')]

def items():
    base=inputs('routes')
    stress=inputs('cases')
    cases={i:(us,roots) for a,i,us,roots,_ in source('cases') if i in (346,535)}
    original=next((us,roots) for a,k,us,roots,_ in source('routes') if (a,k)==(15,137))
    for tag,a,k,i,z,u in EX:
        left,w,h=base[a,k] if i is None else stress[a,i]
        us,roots=original if i is None else cases[i]
        yield tag,a,k,i,z,u,left,w,h,us,roots[z]

def generate():
    sys.path[:0]=['../sixth_preview','../one_pause']
    from examples import opening
    starts=[]
    for tag,a,k,i,z,u,left,w,h,us,(p,saved,after,_) in items():
        steps,pieces,holes,b=opening(a,k,False)
        if i is not None:
            assert pieces[-7:]=='OTJSZIL' and w[0]=='O' and steps[-1][3]
            pieces=pieces[:-7]+w
        assert holes[-3:]==h and len(holes)==103-left and pieces[-6:]==w[1:]
        n=len(pieces)%7
        assert ''.join(sorted(set('IJLOSTZ')-set(pieces[len(pieces)-n:])))==us
        steps.append([3,h[0],p,p!=w[1],b,False,after])
        assert len(after)<=5
        starts.append([tag,steps,pieces,holes,saved+w[2:]])
        save(tag+'.in',([str(xy),steps,saved+w[2:],us,h+list(divmod(xy,10)),left]
                        for xy in worlds(h)))
    save('starts',starts)
    def search(tag):
        run('witness',tag+'.in',tag+'.out')
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(search,[x[0] for x in EX]))
    save('found',([tag,*row] for tag,*_ in EX for row in read(tag+'.out')))

if __name__=='__main__':
    generate()
