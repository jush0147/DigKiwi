"""Build shared case manifest. No chooser imports the manifest or source identifiers."""
import hashlib
from verify import read
from certificates import *


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    entries=[]
    for group in ('development','validation'):
        for g,r,t in load(group):
            s=r['seed']
            if s not in (*SEEDS,13718432008,13762741001):
                continue
            c=read(s)
            assert c['entry']==g['turns'][r['prefix']]['before']
            n=len(c['support'])
            best=read('recovered') if s==13762741001 else c.get('free',c)
            old=c['forced']
            cap=g['task']=='cap9'
            start=len(g['roll_in'])
            dug=sum(t['dug'] for t in g['roll_in'])
            real=dict(n=start,r=100-dug,w=61-start+dug) if cap else None
            entries.append(dict(source=s,group=group,original_task=g['task'],history=(STACK if cap and group=='development'
                else TWO/'base.jsonl.gz').relative_to(ROOT).as_posix(),arm='base',roll_in=start,
                live_before_freeze=real,finite_prefix=r['prefix'],live_at_query=None,
                task='finite6',z=2,deadline_locks=8,case=f'{s}.json',policy='recovered.json' if s==13762741001 else f'{s}.json',
                conditional=f'conditional_{s}.json',worlds=n,forced_bounds=[old['L'],old['U']],
                free_bounds=[best['L'],best['U']],strict_gap_numerator=max(0,best['L']-old['U']),
                old_gate=len(t['tree'])==n))
    assert len(entries)==5
    files=[ROOT/p for p in ('support/guideline.json','block-stacker/src/ruleset.rs',
           'block-stacker/src/stacker.rs','models/spatial_bc4.txt','research/finite9_agree/data/fit.json',
           'blockfish-engine/examples/cert_replay.rs','research/finite9_cert/geometry.py',
           'research/finite9_two/two.py','research/finite9_two/repair.py',
           'research/route_review/data/projection.jsonl.gz')]+[STACK]+sorted(TWO.glob('*.gz'))
    files+=sorted(DATA.parent.glob('*.py'))+[p for p in sorted(DATA.glob('*.json')) if p.name!='index.json']
    manifest=dict(contract='sol-p1-v1',reference='79151d2955d6cb86149d1c9d0117061f21dc77c7',
        rules='Jstris 180 simulation, empty deadline, nonempty Hold; no refill for finite queries',
        chance='uniform remainder after ordered Next-5, then uniform new 7-bag; full two draws',
        entries=entries,live_trace='projection.json',costs='usage.jsonl',
        sha256={p.relative_to(ROOT).as_posix():digest(p) for p in files})
    (DATA/'index.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for e in entries:
        print(e['source'],e['live_before_freeze'],e['forced_bounds'],e['free_bounds'])


if __name__=='__main__':
    main()
