"""Post-hoc check. Enumerate supported geometry, then look for executable paths."""
from audit import *
from check import RULES,coords,FULL,PIECES
from collections import deque
from functools import lru_cache
import signal


def controls(rows,p):
    board=sum(x<<(10*i) for i,x in enumerate(rows))
    shapes=[coords(p,r) for r in range(4)]

    @lru_cache(None)
    def pose(y,x,r):
        bits=0
        for i,j in shapes[r]:
            if not (0<=y+i<24 and 0<=x+j<10):
                return 0
            bits|=1<<(10*(y+i)+x+j)
        return bits if not bits&board else 0

    start=(*RULES[p]['spawn'],0)
    assert pose(*start)
    queue=deque([(start,[])])
    seen={start}
    plans={}
    while queue:
        (y,x,r),path=queue.popleft()
        h=y
        while pose(h-1,x,r):
            h-=1
        plans.setdefault(pose(h,x,r),path+['HD'])
        def add(k,s):
            if s not in seen and pose(*s):
                queue.append((s,path+[k]))
                seen.add(s)
        add('SD',(h,x,r))
        add('Left',(y,x-1,r))
        add('Right',(y,x+1,r))
        for key,d in [('CW',1),('CCW',-1),('Rot180',2)]:
            t=(r+d)%4
            if d==2:
                offsets=[(0,0)] if p=='O' else [(0,0),[(1,0),(0,1),(-1,0),(0,-1)][r]]
            else:
                offsets=RULES[p]['kicks'].get(('>' if d==1 else '<')+str(t),[(0,0)])
            for i,j in offsets:
                if pose(y+i,x+j,t):
                    add(key,(y+i,x+j,t))
                    break
    return plans


def refill(post,g,d,l,step=1):
    add=9-g if l==0 else int(d and g<3)
    for _ in range(add):
        hole=(((FULL^post[0]).bit_length()-1)+step)%10
        post=[FULL^(1<<hole)]+post
    return tuple(post),g+add


def supported(a,board):
    return bool(a & FULL or (a>>10)&board)


def diagnose(row, *, at_most=False):
    o=row['o']
    c=row['set'][row['choice'][0]]
    goal=c['lb']
    post,hold,d,l,z=apply(o,c['cmd'])
    origin,g=refill(post,o['g']-d,d,l)
    stats=Counter()

    @lru_cache(None)
    def search(rows,g,h,i,s,physical):
        stats['keys' if physical else 'geometry']+=1
        if i==6:
            return []
        if physical and len(rows)>16:
            return None
        if len(rows)>20:
            return ['height']
        board=sum(x<<(10*j) for j,x in enumerate(rows))
        cur=o['q'][i]
        for p,held in dict.fromkeys(((cur,h),(h,cur))):
            keys=None
            top=g if not s and p!=1 else len(rows)+1
            for y in range(g-1,top):
                cost=int(y>=g and p!=1)
                for shape in PIECES[BAG[p]]:
                    a=shape<<(10*y)
                    if a&board or not supported(a,board):
                        continue
                    new=board|a
                    if new.bit_length()>200:
                        if not physical:
                            return ['height']
                        continue
                    data=[(new>>(10*j))&FULL for j in range((new.bit_length()+9)//10)]
                    l=data.count(FULL)
                    d=int(y<g)
                    after,ng=refill([x for x in data if x!=FULL],g-d,d,l)
                    if physical and len(after)>16:
                        continue
                    suffix=search(after,ng,held,i+1,s-cost,False)
                    if suffix is None:
                        continue
                    if not physical:
                        return suffix
                    if keys is None:
                        keys=controls(rows,BAG[p])
                    if a not in keys:
                        continue
                    suffix=search(after,ng,held,i+1,s-cost,True)
                    if suffix is not None:
                        return [(['Hold'] if p!=cur else [])+keys[a]]+suffix
        return None

    possible=search(origin,g,hold,1,goal-z,False)
    answer=dict(lb=goal,inc_lb=row['set'][0]['lb'],stats=stats)
    if possible is None:
        return dict(answer,status='EXCLUDED')
    keys=search(origin,g,hold,1,goal-z,True)
    if keys is None:
        return dict(answer,status='UNKNOWN',reason='height' if possible else 'no input witness')
    path=[c['cmd']]+keys
    for step in (1,7):
        rows,g,h=o['rows'],o['g'],o['h']
        total=0
        for i,cmd in enumerate(path):
            post,h,d,l,cost=apply(dict(o,rows=rows,g=g,h=h,q=o['q'][i:]),cmd)
            rows,g=refill(post,g-d,d,l,step)
            total+=cost
        assert (total<=goal if at_most else total==goal) and len(path)==6
    return dict(answer,status='FOUND',path=path)


def timeout(*_):
    raise TimeoutError


if __name__=='__main__':
    assert __debug__
    signal.signal(signal.SIGPROF,timeout)
    results={}
    for i in range(1,17):
        r=json.load(gzip.open(file('val',i)))
        row=r['prefix'][-1]
        if not row['choice']:
            continue
        start=time.process_time()
        signal.setitimer(signal.ITIMER_PROF,10)
        try:
            a=diagnose(row)
        except TimeoutError:
            a=dict(status='UNKNOWN',reason='CPU')
        finally:
            signal.setitimer(signal.ITIMER_PROF,0)
        a['cpu']=time.process_time()-start
        print(i,a['status'],a.get('stats'),a['cpu'],flush=True)
        results[r['seed']]=a
    path=HERE/'attainment.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(results,indent=2)+'\n')
    else:
        saved=json.loads(path.read_text())
        assert set(saved)==set(map(str,results))
        for i,v in results.items():
            assert v==dict(saved[str(i)],cpu=v['cpu'])
