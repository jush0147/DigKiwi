"""From-start certificates at the first 9-row refill, including negative edges."""
from native import invoke, query
from cases import dump, trim
import sys
import re
from pathlib import Path

sys.path.insert(0, '../multi_return')
from replay import pad, run

# name, bags, setup commands, top holes, board before the test,
# expected sorted second-hole masks (unrestricted / first-contact only).
examples = [
    ('three', 'OJSTILZ', ['H>!', '<!'], 4, 1, [16,48,16,24,8], [964,961,968], [964,961,968]),
    ('entry', 'OJLTISZ', ['Hlll>l!', 'r!'], 0, 2, [113,67], [904,896,896], [0,896,0]),
    ('escapeJ', 'ISZJTOLLOJITSZ',
     ['Hlll<!','lll!','lll2!','lll2!','llll!','2!','rrrr<r!','Hrr!'],
     1, 6, [523,575,775,487,2,7,3,3], [0,128], [0,0]),
    ('escapeL', 'IZSLTOJJOLITZS',
     ['Hrrrr>!','rrrr!','rrrr2!','rrrr2!','rrrr!','r2!','lll>l!','Hll!'],
     8, 3, [833,1009,899,926,256,896,768,768], [0,4], [0,0]),
    ('flat', 'OZLJITS', ['H>!', '>!'], 4, 3, [48,32,48,16,16], None, None),
    ('tall', 'OZLJITS', ['Hlll<!', 'l2!'], 0, 6, [7,30], None, None),
    ('ell', 'OJSLITZ', ['Hlll>l!', 'r>!'], 0, 3, [65,99,32], None, None),
]


def one(b, g, x, p):
    # Stacker closure vs the separate scalar BFS. Include rejected D exits.
    rows = list(invoke('contact-transfer', [[b,g,p]], 'witness', str(x)))[0]
    a = [(v,k,f) for d,v,k,f in rows if d]
    native = list(invoke('native', [query(b,g,x,p,cut) for cut in (False, True)]))
    for cut, tab in enumerate(native):
        assert sorted(v for d,v in tab if d) == sorted(v for v,k,f in a if not cut or f)
    return sorted(a)


def scenario(spec):
    name, bag, prefix, h, x, b, masks, early = spec
    if name in ('three', 'escapeJ'):
        file = 'TWO.md' if name == 'three' else 'CONTACT.md'
        rows = [1023^(1<<x)]+b
        expected = [(str(i), ''.join('#' if rows[i]>>j&1 else '.' for j in range(10)))
                    for i in reversed(range(len(rows)))]
        assert re.findall(r'^(\d)  ([#.]{10})$',Path(file).read_text(),re.M)==expected
    n = len(prefix)
    p = bag[n+1]
    slots = one(b, 9, x, p)
    assert not one(b, 9, x, 'O')
    items, table = [], []
    for i, (v,k,f) in enumerate(slots):
        tail = []
        m = 0
        for y in range(10):
            if x == y:
                continue
            if masks:
                a = one(v,8,y,'I')
                assert not one(v,8,y,'O')
                tail.append([y,a])
                if not a:
                    continue
                m |= 1<<y
                keys = [k,a[0][1]]
            else:
                keys = [k]
            pieces, holes = pad(bag,str(h)+str(x)+str(y))
            items.append(dict(tag=f'{name}-{i}-{y}',pieces=pieces,garbage=holes,keys=prefix+keys))
            if not masks:
                break
        trace = next(invoke('native', [query(b,9,x,p,False)],k))
        lows = [min(i for i,j in cells) for _,_,cells in trace]
        if name.startswith('escape') and not f:
            assert 0 in lows[:-1] and max(lows[lows.index(0):])>0 and lows[-1]==0
        table.append(dict(board=v, keys=k, first=f, seconds=tail, mask=m, trace=trace))
    if masks:
        assert [r['mask'] for r in table] == masks
        assert [r['mask'] if r['first'] else 0 for r in table] == early
    else:
        assert len(table) == 1
    steps = run(items)
    for item in items:
        tag = item['tag']
        path = steps[tag]
        i = int(tag.split('-')[1])
        assert [r[1] for r in path][:3] == [9,8,9] and [r[1] for r in path[n:n+2]] == [9,8]
        assert [r[8] for r in path[:-1]] == [1]+[0]*(n-1)+([1,1] if masks else [1])
        assert path[1][7] == 0 and path[n][3:5] == ['O',p]
        assert trim(path[n][2][:]) == b and trim(path[n+1][2][:]) == table[i]['board']
        if masks:
            y = int(tag.split('-')[2])
            assert path[n+1][3:5] == ['O','I']
            assert trim(path[n+2][2][:]) == dict(table[i]['seconds'])[y][0][0]
        item['path'] = path
    print(name, 'from-start paths', len(items), 'choices', [(r['keys'],r['first'],r['mask']) for r in table])
    return dict(name=name, b=b, x=x, piece=p, choices=table, replays=items)


if __name__ == '__main__':
    with open('target/examples','w') as f:
        for spec in examples:
            dump(f,scenario(spec))
