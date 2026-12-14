"""Recompute a simulator tail ledger or collect a new fixed-size cohort."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path

from experiment import execute,read

def bounds(status,n,cap,t):
    # Give lower and upper counts, not a point estimate for censored data.
    if status=='finish':
        hit=int(n<=t)
        return hit,hit
    if status=='topout' or (status=='excluded' and cap is not None and t<=cap):
        return 0,0
    return 0,1

def validate(stem,job):
    if job['status']:
        return 'error',None,None
    h,*turns,end=read(stem.with_suffix('.gz'))
    cap=h['limit']
    assert not h['audit'] and h['policy']=='bc4-h10-b36-v1'
    assert (h['cache'],h['seed'],h['source'])==(job['mode'],job['seed'],job['kernel'])
    assert job['arm']==('full' if cap is None else str(cap))
    status=end['status']
    assert status in ('finish','topout','excluded','censored','unknown')
    if status=='excluded':
        stop=turns.pop()['stop']
        assert stop['remaining']==100-end['cleared'] and stop['turn']==end['pieces']
        assert stop['non_o_upper']<stop['remaining']
    if status=='finish':assert end['cleared']==100
    assert len(turns)==end['pieces']
    prev=100
    for j,t in enumerate(turns+([stop] if status=='excluded' else [])):
        r=t['remaining']
        assert t['turn']==j and (prev-r in (0,1) if j else r==100)
        prev=r
        if cap is None:continue
        # Independently count unavoidable O pieces among B+1 available pieces.
        b=cap-j
        visible=([t['hold']] if t['hold'] else [])+[t['cur']]+t['q']
        more=max(0,b+1-len(visible))
        rem=t['mask'].bit_count()
        forced=visible[:b+1].count('O')+int(more>=rem and bool(t['mask']&2))+max(0,more-rem)//7
        assert t['non_o_upper']==min(b,b+1-forced)
        if j<len(turns):assert t['non_o_upper']>=r
    return status,end['pieces'],cap

def report(root):
    groups=defaultdict(list)
    for path in sorted(root.glob('*.json')):
        job=json.loads(path.read_text())
        if job['arm']=='audit':continue
        result=validate(path,job)
        groups[job['kernel'],job['arm'],job['mode']].append((job,result))
    assert groups
    manifest=root/'manifest'
    if manifest.exists():
        plan=json.loads(manifest.read_text())
        assert len(groups)==1
        assert set(plan['seeds'])=={j['seed'] for j,_ in next(iter(groups.values()))}
    for (source,arm,mode),rows in groups.items():
        n=len(rows)
        assert n==len({j['seed'] for j,_ in rows})
        cpu=sum(j['cpu'] for j,_ in rows)
        thresholds={161,165,170,175,180,185,190}
        if arm!='full':thresholds.add(int(arm))
        counts={t:[sum(z) for z in zip(*(bounds(*r,t) for _,r in rows))] for t in sorted(thresholds)}
        lo,hi=counts[161]
        yield dict(image=(root/'sha256').read_text().strip(),source=source,limit=arm,cache=mode,n=n,
            statuses=Counter(r[0] for _,r in rows),finished=Counter(r[1] for _,r in rows if r[0]=='finish'),
            cpu_s=cpu,cpu_per_attempt=cpu/n,tail_count_bounds=counts,
            observed_hits_per_cpu_hour=3600*lo/cpu if hi==lo and cpu else None)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    ap.add_argument('--collect',type=Path,help='release digkiwi-hunt executable')
    ap.add_argument('--family')
    ap.add_argument('--count',type=int)
    ap.add_argument('--source',choices=('uniform','reject'),default='uniform')
    ap.add_argument('--limit',default='161')
    ap.add_argument('--cache',choices=('off','on'),default='off')
    args=ap.parse_args()
    dst=args.directory
    if args.collect:
        assert args.family and args.count and args.count>0
        assert args.limit=='full' or (100<=int(args.limit)<=260 and str(int(args.limit))==args.limit)
        seeds=[str(int.from_bytes(hashlib.sha256(f'DigKiwi/tail/{args.family}/{i}'.encode()).digest()[:8],'big'))
               for i in range(args.count)]
        exe=args.collect.resolve()
        dst.mkdir()
        (dst/'sha256').write_text(hashlib.sha256(exe.read_bytes()).hexdigest()+'\n')
        (dst/'manifest').write_text(json.dumps(dict(seeds=seeds,config=vars(args)),default=str)+'\n')
        for i,seed in enumerate(seeds):
            execute(dst,exe,i,seed,args.source,args.limit,args.cache)
    print(json.dumps(list(report(dst)),indent=2))
