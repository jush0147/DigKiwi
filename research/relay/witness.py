"""Published high-scoring openings, kept separate from the prospective study."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import subprocess

from neon import DEV
from timing import verify


def summarize(turns, end):
    x=[]
    for t in (100,140,161):
        x.append(end['cleared'] if end['pieces']<=t else 100-turns[t]['observation']['remaining'])
    return dict(pieces=end['pieces'],status=end['status'],progress=x,
                keys=sum(len(t['decision']['inputs']) for t in turns))


def main(binary,host,cache):
    win=json.loads((DEV/'windows.json').read_bytes())
    seed=win['legacy']['uniform']
    flux=subprocess.check_output([binary,'--strategy','flux','--uniform','--seed',seed,'--trace'])
    *turns,end=map(json.loads,flux.splitlines())
    old=DEV.parents[1]/'flux/evidence/159.tsv'
    with old.open() as f:
        expected=list(csv.DictReader(f,delimiter='\t'))
    assert all(100-t['observation']['remaining']==int(ref['cleared_before'])
               for t,ref in zip(turns,expected,strict=True))
    summary={'flux159':summarize(turns,end)}
    saved=(DEV.parents[2]/'deploy/evidence/flux-2pps.jsonl').read_bytes()
    legacy=[r['decision'] for r in map(json.loads,saved.splitlines()) if r['event']=='decision']
    summary['legacy_flux_keys']=sum(len(d['inputs']) for d in legacy)
    summary['changed_at']=[t for t,(d,move) in enumerate(zip(legacy,turns,strict=True))
                           if d!=move['decision']]
    assert summary['legacy_flux_keys']==729 and summary['changed_at']==[49,50]
    assert summary['flux159']['pieces']==159 and summary['flux159']['keys']==731
    reference=next(m for m in win['matches'] if m['strategy']=='wide_v2' and m['pieces']==165)
    seed=reference['seed']
    trace=(cache/(seed+'.wide')).read_bytes() if cache else subprocess.check_output(
        [binary,'--strategy','wide','--seed',seed,'--trace'])
    control=verify(reference,trace)
    summary['wide165']=summarize(control,json.loads(trace.splitlines()[-1]))
    plays=subprocess.check_output([binary,'--strategy','relay','--seed',seed,'--trace'])
    *relay,result=map(json.loads,plays.splitlines())
    summary['relay']=summarize(relay,result)
    change=next(i for i,(x,y) in enumerate(zip(control,relay)) if x['decision']!=y['decision'])
    summary['first_change_locked']=change
    job=dict(seed=seed,control=[t['decision']['inputs'] for t in control[:141]])
    data=subprocess.check_output([host],input=json.dumps(job).encode())
    (DEV/'witness-pairs.jsonl.gz').write_bytes(gzip.compress(data,mtime=0))
    subprocess.run(['node',DEV.parent/'check_pairs.mjs',DEV/'witness-pairs.jsonl.gz'],check=True)
    summary['forks']=[]
    for fork in json.loads(data):
        t=fork['locked']
        assert fork['path'][0][0]==control[t]['observation']
        assert (t==change)==(fork['log'][0]==2)
        rem=control[t]['observation']['remaining']
        summary['forks'].append(dict(t=t,log=fork['log'],
            wide=rem-control[t+21]['observation']['remaining'],
            forced=rem-fork['path'][-1][2],relay=rem-relay[t+21]['observation']['remaining']))
    print(summary)
    (DEV/'witness.json').write_text(json.dumps(summary,indent=2)+'\n')
    content=''.join(json.dumps({k:v for k,v in t.items() if k!='wall_us'},separators=(',',':'))+'\n'
                    for t in [*relay,result])
    (DEV/'relay-on-165.jsonl.gz').write_bytes(gzip.compress(content.encode(),mtime=0))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('binary',type=Path)
    p.add_argument('host',type=Path)
    p.add_argument('--cache',type=Path)
    main(**vars(p.parse_args()))
