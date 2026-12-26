"""The 54 swapped locks of #185: the ordinary board after each of the two locks, and what a player saw before."""
import gzip, json, csv, os
D = __import__('sys').argv[1]
cap = lambda o: sum(r << 10 * y for y, r in enumerate(o['rows'][o['garbage_rows']:][:6]))
for r in csv.DictReader(open(D + '/games.csv')):
    if r['changed'] != '1': continue
    i = int(r['i']); a = [json.loads(x) for x in gzip.open(f'{D}/{i:02}.jsonl.gz')]; b = json.loads(gzip.open(f'{D}/{i:02}.json.gz').read())
    t = b[0]['t']; o = a[t]['observation']; x, y = a[t + 1]['observation'], b[1]['trace'][1][0]
    assert o == b[1]['trace'][0][0] and x['hold'] == y['hold'] and x['remaining'] == y['remaining'] == o['remaining'] and x['next'] == y['next'], i
    print(i, cap(x), cap(y), json.dumps(o), sep='\t')
