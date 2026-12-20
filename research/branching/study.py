from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile
import gzip,json,time,sys,subprocess
from forms import PIECES,geometry,forms,ROOT

def unseen(o):
    mask=127
    for t,c in enumerate([o['current'],*o['next']],o['locked']+int(o['hold'] is not None)):
        bit=1<<PIECES.index(c)
        assert mask&bit
        mask^=bit
        if t%7==6: mask=127
    return mask

def request(o,d):
    g=o['garbage_rows']
    if not o['hold'] or g<6 or any(o['rows'][g+6:]): return
    h=''.join(str((1023^r).bit_length()-1) for r in reversed(o['rows'][:g]))[:6]
    y=d['row']-g
    cap=sum(m<<(10*i) for i,m in enumerate(o['rows'][g:g+6]))
    rows=o['rows'][g-1:g+6]
    for dy,dx in geometry(d['piece'],d['rotation']):
        if dy+y>=6: return
        i=dy+y+1
        bit=1<<(dx+d['column'])
        assert i>=0 and not (bit&rows[i])
        rows[i]|=bit
    post=sum(m<<(10*i) for i,m in enumerate(r for r in rows[1:] if r!=1023))
    q=o['hold']+o['current']+''.join(o['next'])
    return q,h,unseen(o),cap,PIECES.index(d['piece']),d['rotation'],d['column'],y,post,int(y==-1)

@contextmanager
def player(binary):
    with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        for row in forms(): print(*row,file=proc.stdin)
        def ask(o,d,follow=None):
            if follow is None:
                req=request(o,d)
                if req is None: return
                packet=(0,*req)
            else:
                initial,valid=follow
                t=o['locked']-initial['locked']
                gain=initial['remaining']-o['remaining']
                assert 1<=t<=7 and 0<=t-gain<=2 and gain<6
                g=o['garbage_rows']
                assert not any(o['rows'][g+6:])
                cap=sum(m<<(10*i) for i,m in enumerate(o['rows'][g:g+6]))
                gh=initial['garbage_rows']
                hs=''.join(str((1023^r).bit_length()-1) for r in reversed(initial['rows'][:gh]))[:6]
                queue=o['hold']+initial['current']+''.join(initial['next'])
                actual=o['current']+''.join(o['next'])
                # Initial current is tape[0]. At t=7 the first unknown piece
                # has already left the preview, so use the retained bit mask.
                if t<=6:
                    a=PIECES.index(actual[6-t])
                    valid&=127<<(7*a)
                    if t>=2: valid&=1<<(7*a+PIECES.index(actual[7-t]))
                assert valid and (t==1 or valid.bit_count()==1)
                if t<6: assert o['current']==queue[t+1]
                packet=(t,queue,hs,0,cap,PIECES.index(o['current']),0,0,0,valid,gain)
            start=time.perf_counter_ns()
            print(*packet,file=proc.stdin,flush=True)
            fields=proc.stdout.readline().split()
            us=(time.perf_counter_ns()-start)//1000
            valid,matched=map(int,fields[:2])
            entries=[list(map(int,token.split(','))) for token in fields[2:-1]]
            if follow is None: assert sum(r[-1] for r in entries)==1
            return dict(valid=valid,matched=matched,moves=entries,nodes=int(fields[-1]),us=us)
        yield ask
        proc.stdin.close()
        assert proc.wait()==0

def historical(count):
    with ZipFile(ROOT/'research/reserve/results/games.zip') as z:
        for i in range(count):
            yield [json.loads(line) for line in gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz')).splitlines()[:-1]]

def inspect(binary,count):
    with player(binary) as ask:
        for i,g in enumerate(historical(count)):
            for t in range(6,110):
                b=g[t]
                v=ask(b['observation'],b['decision'])
                if v: print(json.dumps([i,t,v],separators=(',',':')))
            sys.stdout.flush()
if __name__=='__main__': inspect(sys.argv[1],int(sys.argv[2]))
