"""switches.py DECIDE COMMIT   The five locks that the checker of #432 would change in its 160 games: what do our players choose there, without a target and with the same target?"""
import csv, gzip, io, json, subprocess, sys
D, C = sys.argv[1:3]; show = lambda p: subprocess.run(['git', 'show', f'{C}:research/safe_finish/{p}'], capture_output=True, check=True).stdout
def ask(o, *flags): return json.loads(subprocess.run([D, *flags], input=json.dumps(o) + '\n', capture_output=True, text=True, check=True).stdout)
WIDE = ['--strategy', 'wide_v2']; NET = WIDE + '--samples 4 --even --leaf --fill --steady 0 --end-width 4'.split(); LUCK = WIDE + '--samples 4 --leaf --patience 177:2500 --steady 40'.split()
for r in csv.DictReader(io.StringIO(show('results/certs.csv').decode())):
    lines = [json.loads(x) for x in gzip.decompress(show(f"blind/{int(r['i']):02d}.jsonl.gz")).decode().splitlines()]
    o = next(x['observation'] for x in lines if x.get('observation') and x['observation']['locked'] == int(r['t']))
    def name(d):
        if d['action'] != 'play': return d['action']
        k = f"{'IOTSZJL'.index(d['piece'])}/{d['rotation']}/{d['column']}/{d['row'] - o['garbage_rows']}"; return k + (' (the change)' if k == r['alt'] else ' (Wide\'s own)' if k == r['ref'] else ' (another)')
    print(f"start {r['i']}, {r['t']} locked, {o['garbage_rows']} rows, deadline {r['deadline']}, sure for every future: {r['full']}")
    for n, f in (('V2 Wide', WIDE), ('V2 Wide 48 Net', NET), (f"Luck, target {r['deadline']}", LUCK + ['--bound', r['deadline']]), (f"Luck, target {int(r['deadline']) + 1}", LUCK + ['--bound', str(int(r['deadline']) + 1)])): print(f"    {n:18} {name(ask(o, *f))}")
