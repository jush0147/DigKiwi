import sys; sys.path.insert(0, sys.argv[1]); import sim
sim.tables(sys.argv[2]); n = bad = 0
for O, A, q, at, H in sim.games(sys.argv[3]):
    t0 = next(t for t in range(len(O)) if O[t]['hold']); o = O[t0]; g = sim.Game(o['rows'][o['garbage_rows']:], o['garbage_rows'], o['hold'], q[at[t0]:], H[100 - o['remaining']:], o['remaining'], o['locked'])
    while g.rows and not g.rows[-1]: g.rows.pop()
    for t in range(t0, len(O)):
        if g.see() != O[t]: bad += 1; print(t, g.see(), O[t]) if bad < 3 else None; break
        g.play(A[t]); n += 1
    assert g.left == 0 or bad
print(n, 'locks replayed,', bad, 'games differ')
