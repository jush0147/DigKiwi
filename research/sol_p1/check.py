"""Independent finite-domain verifier. No search, Stacker or generator imports."""
import json
from pathlib import Path
from functools import lru_cache
from collections import defaultdict

if not __debug__:
    raise RuntimeError("assertions required")

ROOT = Path(__file__).resolve().parents[2]
RULES = json.loads((ROOT/'support/guideline.json').read_text())['minos']
BAG = 'IOTSZJL'
FULL = 1023


def support(o):
    assert o['hold'] and o['hold'] in BAG and len(o['hold']) == 1
    q = o['current_and_next_five']
    assert len(q) == 6 and set(q) <= set(BAG)
    k = o['revealed'] % 7
    last = q[6-k:]
    assert len(set(last)) == k
    tail = ''.join(c for c in BAG if c not in last)
    assert o['bag_mask'] == sum(1 << BAG.index(c) for c in tail)
    return [a+b for a in tail for b in (tail.replace(a, '') or BAG)]


def domain(o):
    support(o)
    rows, g = o['board_bottom_up'], o['garbage']
    assert g == 6 and len(rows) >= g and not o['deadline'].strip()
    assert all(len(r) == 10 and '.' in r and set(r) <= set(BAG+'G.') for r in rows)
    assert all(r.count('G') == 9 for r in rows[:g])
    assert all('G' not in r for r in rows[g:])
    assert all(a != b for a,b in zip(rows, rows[1:g]))
    assert g + max(3,len(rows)-g) + 4*(8-g) < 20


def coords(p, rot):
    shape = RULES[p]
    cells = shape['coords']
    for _ in range(rot % 4):
        cells = [(shape['width']-1-x,y) for y,x in cells]
    return cells


def lock(rows, held, current, keys):
    """Only the low-board subset. Nonempty Hold consumes one queued piece per lock."""
    assert len(rows) < 19 and held and keys[-1] == 'HD'
    if keys[0] == 'Hold':
        current, held = held, current
        keys = keys[1:]
    y,x = RULES[current]['spawn']
    r = 0

    def cells(i,j,t):
        return [(i+a,j+b) for a,b in coords(current,t)]

    def legal(i,j,t):
        return all(a>=0 and 0<=b<10 and (a>=len(rows) or rows[a][b]=='.')
                   for a,b in cells(i,j,t))

    assert legal(y,x,r)
    for key in keys[:-1]:
        if key in ('Left','Right'):
            x += 1 if key=='Right' else -1
        elif key == 'SD':
            while legal(y-1,x,r):
                y -= 1
        else:
            t = (r+{'CW':1,'CCW':-1,'Rot180':2}[key])%4
            if key=='Rot180':
                kicks = [(0,0)]
                if current!='O':
                    kicks.append([(1,0),(0,1),(-1,0),(0,-1)][r])
            else:
                kicks = RULES[current]['kicks'].get(('>' if key=='CW' else '<')+str(t),[(0,0)])
            dy,dx = next((a,b) for a,b in kicks if legal(y+a,x+b,t))
            y,x,r = y+dy,x+dx,t
        assert legal(y,x,r)
    while legal(y-1,x,r):
        y -= 1
    out = list(rows)
    for a,b in cells(y,x,r):
        assert a < 20
        while len(out)<=a:
            out.append('.'*10)
        out[a] = out[a][:b]+current+out[a][b+1:]
    return [s for s in out if '.' in s], held


def compile_tree(worlds, paths):
    # Fallback is defined at the first unsupported observation, never in advance.
    assert set(paths) <= set(worlds)
    nodes = {}
    for s,path in paths.items():
        assert 2 <= len(path) <= 8
        for i in range(2):
            assert nodes.setdefault(s[:i],path[i]) == path[i], 'anticipative branch'
        nodes[s] = path[2:]
    return nodes


def choose(nodes, revealed, step):
    assert len(revealed) == min(step,2)
    action = nodes.get(revealed)
    if action is None:
        return ['HD']
    return action if step<2 else action[step-2]


def replay(o, nodes, s):
    rows,h = o['board_bottom_up'],o['hold']
    history = ''
    q = o['current_and_next_five']
    commands = []
    for i in range(8):
        keys = choose(nodes,history,i)
        commands.append(keys)
        rows,h = lock(rows,h,q[i],keys)
        if i<2:
            history += s[i]
            q += s[i]
        if not any('G' in row for row in rows):
            break
    return dict(success=not any('G' in r for r in rows),commands=commands,
                cells=rows,hold=h)


def masks(p):
    # Full board integer masks. Translate every rotation into every fitting column.
    out = set()
    for r in range(4):
        shape = coords(p,r)
        m,n = min(y for y,x in shape),min(x for y,x in shape)
        for col in range(10-max(x-n for y,x in shape)):
            out.add(sum(1<<(10*(y-m)+x-n+col) for y,x in shape))
    return sorted(out)


PIECES = {p:masks(p) for p in BAG}


def upper(o, first=None, budget=8, compatible=False, reachable=None):
    """Clairvoyant relaxation. Union worlds only for an upper bound."""
    domain(o)
    assert 1 <= budget <= 8
    worlds = support(o)
    rows,h = o['board_bottom_up'],o['hold']
    q = o['current_and_next_five']
    if first:
        rows,h = lock(rows,h,q[0],first)
    board = sum((v!='.')<<(10*i+j) for i,row in enumerate(rows) for j,v in enumerate(row))
    g = sum('G' in row for row in rows)
    by_depth = [defaultdict(int) for _ in range(budget)]
    for j,s in enumerate(worlds):
        for i,p in enumerate((q+s)[:budget]):
            by_depth[i][p] |= 1<<j
    all_bits = (1<<len(worlds))-1

    histories = defaultdict(int)
    for j,s in enumerate(worlds):
        histories[s[0]] |= 1<<j
    root_bounds = []

    @lru_cache(None)
    def visit(b,g,h,i):
        if not g:
            return all_bits
        if budget-i < g:
            return 0
        possible = 0
        best = defaultdict(int)
        for cur,group in by_depth[i].items():
            for p,reserve in dict.fromkeys(((cur,h),(h,cur))):
                active = None
                for mask in PIECES[p]:
                    # Every hole below the top garbage row is isolated.
                    top = g if budget-i==g else (b.bit_length()+9)//10+1
                    for y in range(g-1,top):
                        a = mask<<(10*y)
                        if b&a or (y and not b&(a>>10)):
                            continue
                        new = b|a
                        # Only rows touched by the tetromino can clear.
                        for k in range(y+3,y-1,-1):
                            shift = 10*k
                            if (new>>shift)&FULL == FULL:
                                new = (new&((1<<shift)-1)) | ((new>>(shift+10))<<shift)
                        hit = group & visit(new,g-int(y<g),reserve,i+1)
                        if hit and reachable is not None:
                            if active is None:
                                active = reachable(b,p)
                            if a not in active:
                                continue
                        if compatible and i==1:
                            # At the second lock only the first reveal is visible.
                            for a,subset in histories.items():
                                if (hit & subset).bit_count()>best[a].bit_count():
                                    best[a] = hit & subset
                            continue
                        if compatible and i==0:
                            root_bounds.append(dict(piece=p,placed=str(a),successes=hit.bit_count()))
                            if hit.bit_count()>possible.bit_count():
                                possible = hit
                            continue
                        possible |= hit
                        if possible==all_bits:
                            return possible
        return sum(best.values()) if compatible and i==1 else possible

    bits = visit(board,g,h,int(bool(first)))
    n = visit.cache_info().misses
    visit.cache_clear()
    if compatible:
        return bits.bit_count(),n,root_bounds
    return [s for j,s in enumerate(worlds) if (bits>>j)&1],n
