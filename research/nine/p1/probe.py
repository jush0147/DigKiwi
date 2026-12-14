"""Reproduce one frozen Deep ranking. Restoration runs are offline diagnostics only."""
from export_case import here,bin,read,json,gzip,same,complete,subprocess,check_bags
import os,sys
assert not any(k.startswith(('P1_','NINE_')) for k in os.environ)
case=json.loads((here/'case.json').read_text())
_,*original,end=map(json.loads,gzip.open(here.parent/'layers/rescue/19-M.gz'))
root=original[5]
h,*_,end=read('extra-40-1.gz')
def trial(force,salt):
    stream=complete(case['history'],salt)
    check_bags(stream)
    env=dict(os.environ,P1_TARGETS=(here/'targets.json').read_text(),P1_RESCUE=str(force),NINE_LAYER="M")
    r=subprocess.run(['prlimit','--cpu=20:20','--as=805306368:805306368','--',bin/'p1_trace',*h['args']],
      env=env,input=json.dumps(dict(stream=stream,prefix=case['replay_only']['prefix'])).encode(),capture_output=True)
    if r.returncode:raise RuntimeError(r.stderr[-500:])
    header,*moves=map(json.loads,r.stdout.splitlines())
    assert len(moves)==6 and all(same(t,o) for t,o in zip(moves,original))
    lines=r.stderr.splitlines()
    assert lines[-1].startswith(b'LAYER ') and all(x.startswith(b'TRACE ') for x in lines[:-1])
    layer=json.loads(lines[-1][6:])
    events=[json.loads(x[6:]) for x in lines[:-1]]
    if not force:
        assert layer==root['layer'] and moves[-1]['path']==root['path'] and moves[-1]['nodes']==root['nodes']
    assert layer['queues']==root['layer']['queues']
    scores=next(x['scores'] for x in layer['roots'] if x['id']==40)
    print(force,salt,moves[-1]['nodes'],layer['rank'][:2],scores,flush=True)
    return dict(events=events,layer=layer,decision=moves[-1])
if __name__=='__main__':
    for a in sys.argv[2:]:
        force=int(a)
        out=trial(force,'p1-old-0')
        if not force:
            assert complete(case['history'],'p1-old-0')[12]!=complete(case['history'],'p1-old-2')[12]
            assert out==trial(0,'p1-old-2')
        (here/f'trace-{force}.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
