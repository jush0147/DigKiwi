"""slow_check.py DIR SPLIT OUT     The boards of the second set (`headroom_check`) as input of `slow_race .. boards`, in random order in SPLIT files OUT/i.tsv. Their own word is that of a
weaker player, so V2 Wide 48 Net's word a192 takes its place and the lock it likes best comes first.
slow_check.py DIR grade OUT..     What the choices printed by `slow_race .. boards` save there, priced on the 48 measured futures, which the player never saw."""
import sys, os, random, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, hidden
S = sys.argv[1].rstrip('/') + '/'; W = w.words([S + 'cwords.tsv']); B = hidden.measured(S + 'check.csv')
def order(k, n): a = np.nan_to_num(W[k]['a192'], nan=99.); i = np.argsort(a, kind='stable'); return [int(j) for j in i if a[j] - a[i[0]] <= 1.], a - a[i[0]]
if sys.argv[2] != 'grade':
    out = []
    for l in open(S + 'cmany.tsv'):
        s, t, v, o = l.rstrip('\n').split('\t'); k = s, int(t); v = v.split(';')
        if len(v) < 2 or k not in W: continue
        i, a = order(k, len(v)); out.append('\t'.join([s, t, ';'.join(','.join(v[j].split(',')[:3] + [f'{a[j]:.3f}']) for j in i), o]) + '\n')
    random.seed(6); random.shuffle(out); n = int(sys.argv[2]); [open(f'{sys.argv[3]}/{i}.tsv', 'w').writelines(out[i::n]) for i in range(n)]; print(len(out), 'boards')
else:
    g, name, c, plays, sec, bad = [], [], 0, 0, 0., 0
    for f in sys.argv[3:]:
        for l in open(f):
            s, t, j, p, e = l.split('\t'); k = s, int(t); i, _ = order(k, 0); a, b = B[k][1][i[0]], B[k][1][i[int(j)]]; m = min(len(a), len(b)); g.append((a[:m] - b[:m]).mean()); name.append(s); c += int(j) > 0; plays += int(p); sec += float(e)
    # Boards with one lock only save nothing: 1528 of 2003 had a choice.
    at, k, R = w.weigh(name, 4000); g = np.array(g); v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE * 1528 / 2003
    print(f'{len(g)} boards with a choice: saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}] of the pace over all boards, another lock on {100 * c / len(g):.1f}%, {plays / len(g):.1f} plays and {sec / len(g):.1f} s a board')
