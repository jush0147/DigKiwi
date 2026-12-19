"""Audit Neon Wide on the same 40 development openings and check fixed witnesses."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from paired_diagnostics.corpus import neon_seeds

CASES=[('flux','15818451016100473251',159),('wide','18526576308197504',166),
       ('pivot','13435937666463390727',167)]


def forty(out):
    wanted=list(map(str,neon_seeds()[:40]))
    orig={r['seed']:r for r in map(json.loads,gzip.open(HERE.parent/'paired_eval/shards/shard_00.jsonl.gz'))
          if r['strategy']=='wide'}
    new=list(map(json.loads,(out/'wide40.jsonl').read_bytes().splitlines()))
    by_id={r['seed']:r for r in new}
    assert len(new)==len(by_id) and set(by_id)==set(wanted)
    new=[by_id[k] for k in wanted]
    base=[orig[s] for s in wanted]
    assert all(r['strategy']=='wide' for r in base+new)
    a,b=[np.array([r['pieces'] for r in part]) for part in (base,new)]
    d=b-a
    row=dict(v0_mean_pieces=float(a.mean()),v2_mean_pieces=float(b.mean()),
             mean_diff_v2_minus_v0=float(d.mean()),
             diverged_path_games=sum(x['paths_hash']!=y['paths_hash'] for x,y in zip(base,new)),
             diverged_piece_games=int((d!=0).sum()))
    neon=json.loads((HERE.parent/'reach_audit/results/global_fix_eval.json').read_bytes())
    assert all(neon['paired_40_seeds_v0_vs_v2']['wide'][k]==v for k,v in row.items())
    reps=np.random.default_rng(3614).integers(40,size=(10000,40))
    row.update(ci95=np.quantile(d[reps].mean(1),[.025,.975]).tolist(),
               piece_changes={str(i):int(v) for i,v in enumerate(d) if v})
    ok0,ok2=[np.array([r['status']=='finish' for r in part]) for part in (base,new)]
    same=ok0&ok2
    common=d[same]
    ix=np.random.default_rng(3614).integers(len(common),size=(10000,len(common)))
    row['completed']=dict(v0=int(ok0.sum()),v2=int(ok2.sum()),both=len(common),
                          v0_mean=float(a[ok0].mean()),v2_mean=float(b[ok2].mean()),
                          common_mean=float(common.mean()),common_ci95=np.quantile(common[ix].mean(1),[.025,.975]).tolist(),
                          common_better=int((common<0).sum()),common_worse=int((common>0).sum()),
                          penalized_delta=float((np.where(ok2,b,241)-np.where(ok0,a,241)).mean()))
    row['incomplete']=[dict(i=i,seed=wanted[i],v0=[x['status'],x['pieces'],x['cleared']],
                            v2=[y['status'],y['pieces'],y['cleared']])
                       for i,(x,y) in enumerate(zip(base,new)) if not same[i]]
    return row


def reference(binaries):
    cases={}
    for a,seed,n in CASES:
        defs={}
        for label,binary in zip(('v0','v2','ledge'),binaries,strict=True):
            mode=['--uniform'] if a=='flux' else []
            *turns,last=map(json.loads,subprocess.check_output(
                [binary,'--strategy',a,'--seed',seed,'--trace',*mode]).splitlines())
            assert last['status']=='finish'
            if label=='v0':
                baseline=turns
            def changed(func):
                return [i for i,(x,y) in enumerate(zip(baseline,turns)) if func(x)!=func(y)]
            r=dict(locks=len(turns),keys=sum(len(t['decision']['inputs']) for t in turns),
                   public=changed(lambda x:x['observation']),
                   placements=changed(lambda x:tuple(x['decision'][k] for k in ('piece','row','column','rotation'))),
                   actions=changed(lambda x:x['decision']['inputs']))
            if label in ('v0','v2'):
                assert len(turns)==n
                assert r['actions']==r['placements']==([49,50] if a=='flux' and label=='v2' else [])
            defs[label]=r
        cases[a]=defs
    cases['topout']={}
    for label,binary in zip(('v0','v2','ledge'),binaries,strict=True):
        raw=subprocess.check_output([binary,'--strategy','wide','--seed','2219400493472933352'])
        cases['topout'][label]=json.loads(raw.splitlines()[-1])
    assert cases['topout']['v0']['status']=='topout' and cases['topout']['v2']['status']=='finish'
    return cases


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binaries',nargs=3,type=Path)
    args=p.parse_args()
    data={'neon40':forty(args.folder),'witnesses':reference(args.binaries)}
    (args.folder/'review.json').write_text(json.dumps(data,indent=2)+'\n')
