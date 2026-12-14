"""Independent low-height physical upper bound on a fixed sequence, after root."""
import time
from collections import Counter
from functools import lru_cache
from exchange import *
from check import PIECES, FULL


def reachable(board,piece):
    shapes=[coords(piece,r) for r in range(4)]

    @lru_cache(None)
    def pose(y,x,r):
        value=0
        for dy,dx in shapes[r]:
            if y+dy<0 or not 0<=x+dx<10:
                return 0
            value |= 1<<(10*(y+dy)+x+dx)
        return 0 if value&board else value

    # Enter the bottom region from arbitrary sky poses. A single Down or kick
    # cannot descend more than two origin rows. Sonic drop factors into Downs.
    top=min(18,(board.bit_length()+9)//10+1)
    seen=set()
    todo=[]
    def add(y,x,r):
        if y<=top and (y,x,r) not in seen and pose(y,x,r):
            seen.add((y,x,r))
            todo.append((y,x,r))

    for y in [top-1,top]:
        for r in range(4):
            for x in range(-3,10):
                add(y,x,r)
    grounded=set()
    while todo:
        y,x,r=todo.pop()
        if not pose(y-1,x,r):
            grounded.add(pose(y,x,r))
        add(y-1,x,r)
        add(y,x+1,r)
        add(y,x-1,r)
        for d in (-1,1,2):
            t=(r+d)%4
            if d==2:
                offsets=[(0,0),[(1,0),(0,1),(-1,0),(0,-1)][r]]
            else:
                offsets=RULES[piece]['kicks'].get(('>' if d==1 else '<')+str(t),[(0,0)])
            for i,j in offsets:
                if pose(y+i,x+j,t):
                    add(y+i,x+j,t)
                    break
    return grounded


def check_negative(req):
    rows=req['board_rows_bottom_up']
    g=req['garbage_rows']
    queue=req['queue']
    assert g<=len(queue) and req['hold'] in BAG
    assert all(s.count('G')==9 and s.count('.')==1 for s in rows[:g])
    assert all(x!=y for x,y in zip(rows[:g],rows[1:g]))
    assert all('G' not in row for row in rows[g:])
    assert max(len(rows),g+3)+4*(len(queue)-g)<=20
    b=sum(v<<(10*i) for i,v in enumerate(bits(rows)))
    stats=Counter()

    @lru_cache(None)
    def visit(b,g,h,i):
        stats['states']+=1
        if not g:
            return True
        if g>len(queue)-i:
            return False
        cur=queue[i]
        for p,held in dict.fromkeys(((cur,h),(h,cur))):
            active=None
            top=g if g==len(queue)-i else (b.bit_length()+9)//10+1
            for y in range(g-1,top):
                for shape in PIECES[p]:
                    a=shape<<(10*y)
                    if b&a or (y and not b&(a>>10)):
                        continue
                    new=b|a
                    for k in range(y+3,y-1,-1):
                        pos=k*10
                        if new>>pos & FULL==FULL:
                            new=(new&((1<<pos)-1))|((new>>(pos+10))<<pos)
                    # Test physical reach only on edges whose suffix could work.
                    if visit(new,g-int(y<g),held,i+1):
                        if active is None:
                            stats['bfs']+=1
                            active=reachable(b,p)
                        if a in active:
                            return True
                        stats['blocked']+=1
        return False

    possible=visit(b,g,req['hold'],0)
    visit.cache_clear()
    return dict(case_id=req['case_id'],status='UNKNOWN' if possible else 'UNSAT',**stats)


if __name__=='__main__':
    import signal
    def expired(*args):
        raise TimeoutError
    signal.signal(signal.SIGPROF,expired)
    with (D/'negative.jsonl').open('w') as f:
        for line,cert in zip((D/'requests.jsonl').read_text().splitlines(),
                             (D/'neon.jsonl').read_text().splitlines(),strict=True):
            if json.loads(cert)['status']!='UNSAT':
                continue
            req=json.loads(line)
            t=time.process_time()
            signal.setitimer(signal.ITIMER_PROF,19)
            try:
                result=check_negative(req)
            except TimeoutError:
                result=dict(case_id=req['case_id'],status='UNKNOWN',reason='cpu')
            finally:
                signal.setitimer(signal.ITIMER_PROF,0)
            result['cpu']=time.process_time()-t
            print(json.dumps(result),file=f,flush=True)
