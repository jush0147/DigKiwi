import csv,statistics,sys,json
from pathlib import Path
from collections import Counter,defaultdict

def read(path):
    return list(csv.DictReader(open(path)))
def now(r):
    return (r["seed"],int(r["target"]))
src=read('../inc_fast_srs/blind_128.csv')
old={now(r):r for r in src}
assert len(old)==len(src)==256
if len(sys.argv)>1:
    rerun=read(sys.argv[1])
    assert len(rerun)==len(src)
    assert {now(x) for x in rerun}==set(old)
    for r in rerun:
        for k in r:
            if not k.endswith('_us'):
                assert old[now(r)][k]==r[k],(k,r)
    print('replay: every non-time field matches',len(src),'rows')
for t in [159,161]:
    entries=[x for x in src if int(x['target'])==t]
    print('original',t,'finished',sum(r['status']=='finish' for r in entries),'prod',sum(int(r['prod_lock']) for r in entries)/128)
    for m in ['st8k','inc4k','inc8k','inc16k']:
        print(m, 'stop / saved ms / cert ms / net ms / earlier',
              sum(int(r[m+'_lock']) for r in entries)/128,
              *[sum(int(r[m+suffix]) for r in entries)/128000 for suffix in ['_saved_us','_cert_us']],
              sum(int(r[m+'_saved_us'])-int(r[m+'_cert_us']) for r in entries)/128000,
              sum(int(r[m+'_lock'])<int(r['prod_lock']) for r in entries))
    print('Inc8 minus stateless cert ms',sum(int(r['inc8k_cert_us'])-int(r['st8k_cert_us']) for r in entries)/128000)
