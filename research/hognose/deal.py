"""deal.py TOOL OUT/*   The pieces and holes of recorded games, for `deal`: NAME, pieces, holes. Checks them and the refill rule against every recorded lock.
Its output holds what was hidden from the player. It stays private and goes to the simulator only."""
import json, sys
sys.path.insert(0, sys.argv[1])
from jstris_replay.rng import AleaPRNG, create_randomizer, PIECE_NAMES
for d in sys.argv[2:]:
    m, E, P, S = (json.load(open(f'{d}/{x}.json')) for x in ('metadata', 'events', 'placements', 'states'))
    assert m['randomizer_type'] == 0
    r = create_randomizer(0, AleaPRNG(m['seed']), 7)
    q = [PIECE_NAMES[r.get_block_id()] for _ in range(420)]
    # First bag: Jstris draws again when it opens with S and Z.
    if set(q[:2]) == {'S', 'Z'}: print('redrawn opening', d, file=sys.stderr)
    H = [e['data'] for e in E if e['action_name'] == 'GARBAGE_ADD']; assert len(H) == 100 and all(h[0] == 1 for h in H)
    holes = [h[1] for h in H]
    # What the player saw: each lock's piece and previews are the queue in order, with at most one piece held.
    held = None; at = 1; cur = q[0]
    for p in P:
        if p['hold_used']:
            if held is None: held, cur = cur, q[at]; at += 1
            else: held, cur = cur, held
        assert p['piece'] == cur, (d, p['placement_index'], p['piece'], cur)
        assert list(p['visible_previews_at_lock'])[:5] == q[at:at + 5], (d, p['placement_index'])
        cur = q[at]; at += 1
    n = 9
    for p in P:
        g, c = p['garbage_height_after_clear'], p['lines_cleared']; want = max(0, 9 - g) if c == 0 else int(p['garbage_lines_cleared_on_turn'] > 0 and g < 3)
        want = min(want, 100 - n); got = p['garbage_added_after_placement']
        assert len(got) == want and [x['hole_column'] for x in got] == holes[n:n + want], (d, p['placement_index'], want, got)
        n += want
    assert n == 100
    print(d.rstrip('/').split('/')[-1], ''.join(q), ''.join(map(str, holes)), sep='\t')
