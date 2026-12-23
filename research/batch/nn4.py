"""Jobs that train deeper networks with skip connections on the third recording (run 51248020200)."""
import json
COMMIT = 'a61bec4993c2c48f6b623e926f8ee7bf6b7d5c7f'
jobs = []
for env, arch in (('', '1024,256,256,256,256,64'), ('', '1024,512,512,512,64'), ('', '2048,512,512,512,512,64'), ('TABLES=none', '1024,512,512,512,64')):
    jobs.append(dict(name=f"nn4-{'none-' if env else ''}{arch.replace(',', '-')}", commit=COMMIT, data='51248020200', pattern='data-third-*',
                     build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
                     run=f'{env} bash research/legal_limit/nn/run3.sh {arch} 150 0.7'.strip()))
json.dump(jobs, open('research/batch/jobs.json', 'w'), indent=1)
print([j['name'] for j in jobs])
