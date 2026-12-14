"""Every actual lock must have a matching relaxed transition, even after refill."""
from verify import *


def band(rows,g):
    return (rows[g:]+[0]*4)[:4]


def matches(rows,g,next_rows,next_g,piece,dug):
    before=rows[g-1]+sum(x<<(10*(i+1)) for i,x in enumerate(band(rows,g)))
    cap=band(next_rows,next_g)
    for shape in PIECES[piece]:
        for y in range(6):
            placed=shape<<(10*y)
            if placed&before:
                continue
            after=before|placed
            if (after&FULL==FULL)!=bool(dug):
                continue
            tracked=[(after>>(10*i))&FULL for i in range(1,5)]
            kept=[v for v in tracked if v!=FULL]
            if kept==cap[:len(kept)]:
                return True
    return False


def projection():
    count=0
    for f in sorted((ROOT/'research/wp_phase5_compat').glob('cert_*pcs.csv')):
        rows=list(csv.DictReader(f.open()))
        for u,v in zip(rows,rows[1:]):
            def board(a):
                return [int(x,16) for x in a['board_hex_after'].split(':')],int(a['g_rows_after'])
            assert matches(*board(u),*board(v),v['piece'],int(v['ds']))
            count+=1
    print('Witness transitions',count)
    count=0
    for game in map(json.loads,gzip.open(ROOT/'research/visible100_baseline/data/primary.jsonl.gz')):
        if game['scope']!='A':
            continue
        turns=game['turns']
        for t,u in zip(turns,turns[1:]):
            def board(v):
                b=v['before']
                return [sum((c!='.')<<i for i,c in enumerate(row)) for row in b['board_bottom_up']],b['garbage']
            b=t['before']
            piece=(b['hold'] or b['current_and_next_five'][1]) if 'Hold' in t['inputs'] else b['current_and_next_five'][0]
            assert matches(*board(t),*board(u),piece,t['dug'])
            count+=1
    print('A transitions',count)


if __name__=='__main__':
    assert __debug__
    projection()
    # The sixth example requires a genuinely multi-lock certificate.
    v=json.load(gzip.open(D/'pair6.json.gz'))['cut']['log'][-1][0]
    print('Trace 6, relaxed prefixes open at depths 1..6:',[possible(v,i)[0] for i in range(1,7)])
    assert not possible(v,6)[0]
