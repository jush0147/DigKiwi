"""The first eight split systems must give the probabilities published with #88, digit for digit."""
import json
worst = 0
for l in list(open('systems.txt'))[:8]:
    s = l.split()[1]
    p = json.load(open(f'../mean_vs_tail/results/systems/wide_v2-{s}.json'))['p']
    rows = [json.loads(x) for x in open(f'results/systems/{s}.jsonl')]
    for t, v in p.items():
        if int(t) > max(166, 0):
            continue
        q = sum(x['mass'] for x in rows if x['locks'] <= int(t))
        worst = max(worst, abs(q - v) / v if v else abs(q))
    print(s, 'published', p['161'], 'here', sum(x['mass'] for x in rows if x['locks'] <= 161))
print('largest relative difference up to 166 locks:', worst)
