"""Track all originally guaranteed opportunities, including overlapping ones."""
from classes import *

@dataclass
class Joint(Act):
    old:int
    possible:int
    joint:int
    upper:int

def parse_joint(text):
    for line in text.splitlines():
        orig,tok,status,l,h,g,old,can,ll,hh,*cap=line.split()
        a=Joint(int(orig),tok,int(status),int(l),int(h),int(g),tuple(map(int,cap)),
                int(old),int(can),int(ll),int(hh))
        assert a.old<=a.possible and a.joint&~a.upper==0 and a.upper&~a.hi==0
        assert not a.joint or a.old
        yield a

def anchors(tape,data):
    groups=data.split('@\n')
    assert groups.pop()==''
    for (o,d),raw in zip(visits(tape),groups,strict=True):
        acts=list(parse(raw))
        w,=[a for a in acts if a.wide]
        if w.lo==request(o,d)[5]:yield o['locked'],w.dig

def stages(tape,starts):
    for t,_ in starts:
        for j in range(1,7):
            if t+j>=len(tape):break
            o=tape[t+j]['observation']
            d=tape[t+j]['decision']
            need=5-(tape[t]['observation']['remaining']-o['remaining'])
            if need<=0 or 7-j<need:break
            assert need<=o['garbage_rows']
            yield (t,j),(o,d,need,7-j)

def records(tape,starts,raw):
    g=raw.split('@\n')
    assert g.pop()==''
    dead=set()
    for ((t,j),job),text in zip(stages(tape,starts),g,strict=True):
        if t in dead:continue
        acts=list(parse_joint(text))
        w,=[a for a in acts if a.wide]
        if w.old:continue
        dead.add(t)
        yield (t,j),job,acts,w

def archive(build,src,dst,flags=()):
    dst.mkdir(exist_ok=True,parents=True)
    def one(job):
        i,tape=job
        a=list(anchors(tape,gzip.decompress((src/f'{i:02}.gz').read_bytes()).decode()))
        raw=solve(build,[r for k,r in stages(tape,a)],flags)
        dump(dst/f'{i:02}.gz',raw.encode())
    with ThreadPoolExecutor(4) as pool:list(pool.map(one,tapes(OLD)))

def events(src,dst):
    for i,tape in tapes(OLD):
        a=list(anchors(tape,gzip.decompress((src/f'{i:02}.gz').read_bytes()).decode()))
        raw=gzip.decompress((dst/f'{i:02}.gz').read_bytes()).decode()
        yield from ((i,*r) for r in records(tape,a,raw))

if __name__=='__main__':archive(*map(Path,sys.argv[1:]))
