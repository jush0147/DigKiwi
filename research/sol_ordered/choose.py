from bench import *
totals=Counter()
for i in (1,2):
    d=json.load(gzip.open(DATA/f'dev{i}.json.gz'))
    audit(d)
    for r in d['runs']:
        totals[r['mode']]+=r['ns']
winner='B' if totals['B']<totals['A'] else min('ALH',key=totals.get)
print(winner,totals)
result=json.dumps(dict(cpu_ns=totals,candidate=winner),indent=2)+'\n'
path=BASE/'choice.json'
if '--write' in sys.argv:
    path.write_text(result)
else:
    assert result==path.read_text()
