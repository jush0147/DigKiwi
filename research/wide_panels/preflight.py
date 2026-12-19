"""Compare the published Windows fixtures, both Linux builds and the offline driver."""
import json
import platform
import struct
import subprocess
import sys
import time
from pathlib import Path

from games import CODES, cpu, load, metrics, run
from panels import BASE, DEPLOY, HERE, save, sha, shard

EXE='examples/wide_panel'
RUST='rustc 1.100.1 (20ddd0171 2026-11-25)'


def capture(*args):
    return subprocess.check_output(args,text=True).strip()


def binaries(b):
    return {k:sha((b/k).read_bytes()) for k in ['digkiwi-play','digkiwi-decide',EXE]}


def env():
    assert capture('rustc','--version')==RUST
    for ref in (BASE,DEPLOY):
        subprocess.check_call(['git','diff','--exit-code',ref,'--','block-stacker','support/guideline.json',
                               'blockfish-engine/src/bin/play.rs','Cargo.lock','models'])
    subprocess.check_call(['git','diff','--exit-code',DEPLOY,'--','blockfish-engine/src','deploy'])
    return dict(cpu=next(s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                         if s.startswith('model name')),platform=platform.platform(),rustc=capture('rustc','-Vv'),
                cargo=capture('cargo','-V'),python=platform.python_version(),
                files={str(k):sha(Path(k).read_bytes()) for k in
                ['Cargo.lock','models/flux.txt','models/spatial_bc4.txt','support/guideline.json',
                 'deploy/v2-windows.json','blockfish-engine/src/decision.rs','blockfish-engine/src/ai/flux/kite.rs',
                 'blockfish-engine/src/bin/play.rs','research/wide_panels/screen.rs']},
                policy=DEPLOY,baseline=BASE,strategy='wide_v2',features='convert-study,block-stacker')


def encode(moves):
    return bytes(CODES[k] for m in moves for k in m['decision']['inputs']).decode()


def projection(records):
    return [{k:r[k] for k in ['observation','decision']} for r in records[:-1]]


def decide(decider,moves):
    lines=b''.join(json.dumps(m['observation']).encode()+b'\n' for m in reversed(moves))
    answers=subprocess.check_output([decider,'--strategy','wide_v2'],input=lines)
    assert list(map(json.loads,answers.splitlines()))==[m['decision'] for m in reversed(moves)]


def verify(root):
    assert __debug__
    start,before=time.time(),cpu()
    builds=[root/k/'release' for k in ['native','generic']]
    report=dict(env=env(),start=start,builds=[binaries(b) for b in builds],flags=['-C target-cpu=native',''])
    windows={m['seed']:m for m in load(Path('deploy/v2-windows.json'))['matches'] if m['strategy']=='wide_v2'}
    assert len(windows)==3
    seeds=list(windows)
    meta=load(HERE/'panels.json')
    cases=b''
    report['hist']={}
    for p in 'AB':
        raw=shard(meta[p],p,0)
        a,b=[subprocess.check_output([d/EXE,'hist'],input=raw) for d in builds]
        assert a==b and len(a)==len(raw)//8
        report['hist'][p]=sha(a)
        ids=[j for j,x in enumerate(a) if x>=234]
        for j in ids[:6]:
            cases+=raw[8*j:8*j+8]
        seeds.append(str(struct.unpack_from('<Q',raw,ids[0]*8)[0]))
    report['tests']=[]
    for seed in seeds:
        inp=struct.pack('<Q',int(seed))
        runs=[run(d/'digkiwi-play',seed)[0] for d in builds]
        answer=metrics(runs[0])
        assert answer==metrics(runs[1])
        moves=projection(runs[0])
        assert moves==projection(runs[1])
        if seed in windows:
            ref=windows[seed]
            assert (answer['pieces'],answer['route'],answer['keys'],answer['d161'])==(
                ref['pieces'],ref['paths_hash'],ref['keys'],ref['digs_at_161'])
        x,y=[subprocess.check_output([d/EXE,'force'],input=inp) for d in builds]
        assert x==y
        r,=json.loads(x[1:])
        assert r.pop('moves')==moves and r.pop('path')==encode(moves) and r['locks']==answer['pieces']
        decide(builds[0]/'digkiwi-decide',moves)
        report['tests'].append(dict(game=answer,windows=seed in windows,forced=r,trace=sha(x)))
        print(seed,answer['pieces'],answer['route'],r['stage'],flush=True)
    x,y=[subprocess.check_output([d/EXE,'screen'],input=cases) for d in builds]
    assert x==y
    report['batch']=dict(words=cases.hex(),sha256=sha(x),records=json.loads(x[len(cases)//8:]))
    assert len(report['batch']['records'])==12
    report.update(end=time.time(),cpu_s=cpu()-before)
    save(root/'check/preflight.json',report)


if __name__=='__main__':
    verify(Path(sys.argv[1]))
