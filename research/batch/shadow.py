"""The shadow conjecture: four networks that differ only in what they may see. Usage: shadow.py COMMIT > jobs.json"""
import json, sys
print(json.dumps([dict(name=f'see-{k}', commit=sys.argv[1], data='51248020200', pattern='data-third-*',
                       build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
                       run=f'SEE={k} TABLES=none bash research/legal_limit/nn/run3.sh 1024,256,64 150 0.7')
                  for k in ('DENS', 'SHA2', 'SHA4', 'CEL2')], indent=1))
