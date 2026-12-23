"""Jobs that train dense networks on the third recording (run 51248020200)."""
import json
COMMIT = 'f283e576b864b29ec188ae0fe22d1216b1b894ef'
SETS = [('START=nn-1024-256-64', '1024,256,64', x) for x in (.5, .7, .9)]
SETS += [('', '2048,256,64', .7), ('', '1024,512,64', .7), ('TABLES=none', '1024,256,64', .7), ('TABLES=none', '2048,256,64', .7)]
jobs = []
for env, arch, lam in SETS:
    kind = 'none-' if 'none' in env else ''
    jobs.append(dict(name=f"nn3-{kind}{arch.replace(',', '-')}-l{lam}", commit=COMMIT, data='51248020200', pattern='data-third-*',
                     build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
                     run=f'{env} bash research/legal_limit/nn/run3.sh {arch} 150 {lam}'.strip()))
json.dump(jobs, open('research/batch/jobs.json', 'w'), indent=1)
print([j['name'] for j in jobs])
