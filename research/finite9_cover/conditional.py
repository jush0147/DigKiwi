"""Prioritize the prespecified same-sign sources under the remaining CPU budget."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from replicate import ARMS, HERE, call, cpu, old, req, validate

WIN = [9,13,16,22,29]
LOSE = [0,5,7]
TARGET = WIN+LOSE


def load_pilot():
    with gzip.open(HERE/'data/repeat0.jsonl.gz') as f:
        return {r['i']:r['pairs'] for r in map(json.loads,f)}


def verify(r,pairs):
    ref=r['pairs'][0]
    for p in pairs:
        for a in ARMS:
            g=p[a]
            assert g['entry']==ref[a]['entry']==g['finite'][0]['before']
            assert g['finite'][0]['inputs']==ref[a]['finite'][0]['inputs']
            assert sum(t['dug'] for t in g['finite'])==9
            assert not g['continuation']
    # Reuse the common piece and bag checks in replicate.validate.
    validate(r,pairs,finite_only=True)


def run():
    start=cpu()
    used=float((HERE/'data/repeat_cpu.txt').read_text().split()[-1])
    rows=[r for lo in range(0,32,4) for r in old(lo)]
    assert [r['i'] for r in rows]==list(range(32))
    todo=[rows[i] for i in TARGET if i>=4]
    todo.extend(r for r in rows[4:] if r['i'] not in TARGET)
    with ThreadPoolExecutor(4) as pool:
        for r in todo:
            i=r['i']
            if used+cpu()-start>=990:
                raise SystemExit('CPU stop')
            count=4 if i in TARGET else 2
            requests=[dict(req(r,j,a),finite_only=True) for j in range(count) for a in ARMS]
            games=iter(list(pool.map(call,requests)))
            pairs=[{a:next(games) for a in ARMS} for _ in range(count)]
            verify(r,pairs)
            with gzip.open(HERE/f'data/check{i}.json.gz','wt') as f:
                json.dump(pairs,f)
            print(i,used+cpu()-start,flush=True)


if __name__=='__main__':
    run()
