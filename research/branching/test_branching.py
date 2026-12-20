"""Small, offline regression checks for the published position and trial."""
import csv
import gzip
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from rule import proposal
from study import historical, PIECES, unseen

ROOT = Path(__file__).resolve().parent
DEV = ROOT / 'development'
RUN = ROOT / 'results'


def table(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


class TestBranching(unittest.TestCase):
    def test_bag_boundary(self):
        # Hold is nonempty. The first six public sources start at locked+1.
        stream = PIECES + PIECES[::-1] + PIECES
        for t in range(6, 13):
            q = stream[t + 1:t + 7]
            start = t + 7
            used = stream[start - start % 7:start]
            expected = sum(1 << j for j, p in enumerate(PIECES) if p not in used)
            obs = dict(locked=t, hold='I', current=q[0], next=q[1:])
            self.assertEqual(unseen(obs), expected)

    def test_exact_reversal(self):
        obj = json.loads((DEV / 'example.json').read_bytes())
        turn = list(historical(6))[5][63]
        self.assertEqual(obj['observation'], turn['observation'])
        self.assertEqual(turn['decision']['inputs'], ['CCW', 'Right', 'HD'])
        counts = obj['counts']
        for key, expected in [('S6', 40), ('L6', 6), ('S7', 0), ('L7', 29)]:
            self.assertEqual(counts[key + '_relaxed']['upper'], expected)
            self.assertEqual(counts[key + '_direct']['public'], expected)
            self.assertEqual(len(obj['routes'][key]), expected)
        for tag, positive in [('L6_relaxed', 2), ('L7_relaxed', 1)]:
            self.assertEqual(counts[tag]['initial'], 51)
            self.assertEqual(len(counts[tag]['positive']), positive)
        hole = 1023 ^ obj['observation']['rows'][1]
        self.assertEqual(hole, 1 << 7)
        self.assertTrue(all(m & hole for m in counts['S6_relaxed']['first_rows']))
        with gzip.open(DEV / 'pilot.jsonl.gz') as f:
            row = next(x for x in map(json.loads, f) if x['i'] == 5)
        moves = dict(row['scans'])[63]
        self.assertEqual(proposal(moves)[:4], [PIECES.index('S'), 1, 4, -1])
        extended, = [x for x in table(DEV / 'longer.csv') if (x['i'], x['t']) == ('5', '63')]
        self.assertEqual([int(extended[k]) for k in ('best6', 'wide6', 'selected7', 'wide7')],
                         [40, 6, 0, 29])

    def test_registered_pairs(self):
        manifest = json.loads((RUN / 'draw.json').read_bytes())
        self.assertEqual(manifest['freeze'], '4ddd088380af3c5c9aa9033120dbbac47d6462aa')
        self.assertEqual(len(set(manifest['seeds'])), 80)
        results = []
        with ZipFile(RUN / 'games.zip') as z:
            for i, seed in enumerate(manifest['seeds']):
                pair = []
                for arm in ('wide', 'branch'):
                    raw = gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz'))
                    end = json.loads(raw.splitlines()[-1])
                    self.assertEqual((end['seed'], end['strategy'], end['status'], end['cleared']),
                                     (seed, arm, 'finish', 100))
                    pair.append(end['pieces'])
                results.append(pair)
        self.assertEqual(len(results), 80)
        self.assertEqual(sum(b - a for a, b in results), 197)
        self.assertEqual([min(x) for x in zip(*results)], [174, 174])

    def test_window_and_exit_counts(self):
        rows = table(RUN / 'interventions.csv')
        self.assertEqual(len({r['i'] for r in rows}), 73)
        self.assertEqual([sum(int(r[arm + '_hit8']) for r in rows) for arm in ('w', 'b')], [8, 61])
        self.assertTrue(all(int(r['b_hit8']) >= int(r['certified']) for r in rows))
        exits = table(RUN / 'exits.csv')
        self.assertEqual({(r['i'], r['t']) for r in exits},
                         {(r['i'], r['t']) for r in rows if int(r['prior_g']) >= 7 and
                          r['b_hit8'] == r['b_sealed'] == '1'})
        self.assertEqual(len(exits), 40)
        self.assertEqual(sum(r['relaxed'] == '0' for r in exits), 24)


if __name__ == '__main__':
    unittest.main()
