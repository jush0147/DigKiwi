"""Serial public RPC on the 521 matched Windows spawns. No actual Windows run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time
import numpy as np

from neon import DEV

ARMS = ('wide', 'relay')
CODES = dict(Left='L', Right='R', CW='C', CCW='W', Rot180='2', SD='S', HD='H', Hold='O')


def verify(m, trace):
    *turns, end = map(json.loads, trace.splitlines())
    assert end['seed'] == m['seed'] and end['status'] == 'finish'
    assert end['pieces'] == len(turns) == m['pieces']
    assert 100-turns[161]['observation']['remaining'] == m['digs_at_161']
    data = ''.join(''.join(CODES[k] for k in t['decision']['inputs'])+'\n' for t in turns)
    assert len(data)-len(turns) == m['keys']
    h = 0xcbf29ce484222325
    for c in data.encode():
        h = ((h ^ c)*0x100000001b3) % (1<<64)
    assert f'{h:016x}' == m['paths_hash']
    return turns


def measure(binary, arm, turns):
    with subprocess.Popen([binary, '--strategy', arm], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as p:
        times = []
        changes = []
        for i,t in enumerate([turns[0], *turns]):
            payload = json.dumps(t['observation']).encode()+b'\n'
            start = time.perf_counter_ns()
            p.stdin.write(payload)
            p.stdin.flush()
            data = p.stdout.readline()
            times.append((time.perf_counter_ns()-start)/1e6)
            decision = json.loads(data)
            assert decision['action']=='play'
            if decision != t['decision']:
                changes.append(i-1)
        p.stdin.close()
        assert p.wait()==0
    return times[1:], changes


def stats(values):
    return dict(mean=float(np.mean(values)),p50_95_99_max=np.quantile(
        values,[.50,.95,.99,1],method='inverted_cdf').tolist(),
        over100=int(sum(values>100)),over250=int(sum(values>250)))


def summary(win, raw):
    x,y = (np.array(raw[a]) for a in ARMS)
    assert len(x)==len(y)==len(win)==521
    return dict(linux={a:stats(np.array(raw[a])) for a in ARMS}, windows_wide=stats(win),
                projected_relay=stats(win*y/x), ratio=float(y.sum()/x.sum()),
                # A single exchange rate is less sensitive to one slow control call.
                pooled_projection=stats(y*win.sum()/x.sum()))


def run(directory, output, cache):
    source = (DEV/'windows.json').read_bytes()
    assert hashlib.sha256(source).hexdigest()=='16938b69f083a5c24ebc1bba11c5f6b0a667d0846b7458adbe976a454c639e48'
    windows = json.loads(source)
    raw = {a:[] for a in ARMS}
    changes = []
    binary = directory/'digkiwi-decide'
    for i, m in enumerate(r for r in windows['matches'] if r['strategy']=='wide_v2'):
        trace = (cache/(m['seed']+'.wide')).read_bytes() if cache else subprocess.check_output(
            [directory/'digkiwi-play','--strategy','wide','--seed',m['seed'],'--trace'])
        turns = verify(m, trace)
        for a in (ARMS if i%2==0 else reversed(ARMS)):
            times, diff = measure(binary,a,turns)
            if a=='wide':
                assert not diff
            else:
                changes.append(diff)
            raw[a].extend(times)
    result = summary(np.array(windows['raw_ms']['wide_v2']),raw)
    print(result, changes)
    result.update(changes=changes,raw=raw,decide_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path)
    run(**vars(p.parse_args()))
