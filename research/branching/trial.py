"""Paired full continuations. The simulation seed is isolated from the client."""
import json,sys,time,gzip,subprocess
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

from forms import ROOT
from study import player
from rule import Policy

@contextmanager
def simulator(host,solver):
    with player(solver) as ask,subprocess.Popen([host],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        def play(seed):
            print(seed,file=proc.stdin,flush=True)
            policy=Policy(ask)
            costs={}
            while True:
                packet=json.loads(proc.stdout.readline())
                if type(packet)==dict: break
                o,wide=packet
                start=time.perf_counter_ns()
                act=policy.respond(o,wide)
                costs[o['locked']]=(time.perf_counter_ns()-start)//1000
                print(json.dumps(act),file=proc.stdin,flush=True)
            base=json.loads(proc.stdout.readline())
            for arm,game in [('wide',base),('branch',packet)]:
                end=game['end']
                assert end['strategy']==arm and end['seed']==seed and end['pieces']<=240
            for t,c in costs.items():packet['turns'][t]['wall_us']+=c
            return base,packet,dict(events=policy.events,costs=costs)
        yield play
        proc.stdin.close()
        assert proc.wait()==0

def result(game):
    return b''.join(json.dumps(t,separators=(',',':')).encode()+b'\n' for t in [*game['turns'],game['end']])

def build(host,solver):
    return {k:sha256(Path(v).read_bytes()).hexdigest() for k,v in [('host',host),('solver',solver)]}

def pilot(host,solver,folder):
    from study import historical
    folder.mkdir(exist_ok=True)
    seeds=json.loads((ROOT/'research/reserve/results/draw.json').read_bytes())['seeds']
    with simulator(host,solver) as play:
        for i,g in enumerate(historical(3)):
            a,b,data=play(seeds[i])
            assert len(a['turns'])==len(g)
            assert all(dict(x,wall_us=0)==dict(y,wall_us=0) for x,y in zip(a['turns'],g))
            for f,out in [('wide',a),('branch',b)]:
                (folder/f'{i:03}-{f}.jsonl.gz').write_bytes(gzip.compress(result(out),mtime=0))
            (folder/f'{i:03}.json').write_text(json.dumps(data))
            print(i,len(g),len(b['turns']),len(data['events']),flush=True)

if __name__=='__main__':pilot(sys.argv[1],sys.argv[2],Path(sys.argv[3]))
