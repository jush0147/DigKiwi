"""Regression: all fixed queues can succeed, no single policy can cover them all."""
from join import *


def main():
    c=json.loads(blob(S,'research/sol_p1/data/13718432008.json'))
    o=c['entry']
    worlds=c['support']
    assert len(set(worlds))==len(worlds)==42
    jobs=[request(s,o['board_bottom_up'],o['hold'],o['current_and_next_five']+s) for s in worlds]
    write(D/'control_in.jsonl',jobs)
    if len(sys.argv)>1:
        subprocess.run([sys.argv[1],'--eval-jsonl',D/'control_in.jsonl',D/'control_out.jsonl','2000'],check=True)
    routes={}
    for job,cert in zip(jobs,map(json.loads,(D/'control_out.jsonl').read_text().splitlines()),strict=True):
        v=validate(job,cert)
        if v:
            routes[cert['case_id']]=v
    old=c['single_witnesses']
    assert len(old)==42
    from check import compile_tree
    for s,path in old.items():
        assert replay(o,compile_tree(worlds,{s:path}),s)['success']
    subset=best(routes,0)
    solved=sum(replay(o,c['nodes'],s)['success'] for s in worlds)
    bound,_,roots=upper(o,compatible=True)
    assert solved==bound==40 and len(subset)<=bound and len(roots)==70
    result=dict(offline=len(old),neon_found=len(routes),neon_compatible=len(subset),
                policy_L=solved,U=bound)
    dump('control.json',result)
    print(result)


if __name__=='__main__':
    main()
