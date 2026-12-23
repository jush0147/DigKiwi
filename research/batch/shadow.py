"""The shadow conjecture: four networks that differ only in what they may see.
In small letters they give the whole value of a board. Usage: shadow.py COMMIT > jobs.json"""
import json, sys
print(json.dumps([dict(name=f'see-whole-{k}', commit=sys.argv[1], data='51248020200', pattern='data-third-*',
                       build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
                       run=f'WHOLE=1 SEE={k} TABLES=none bash research/legal_limit/nn/run3.sh 1024,256,64 150 0.7')
                  for k in ('cel4', 'sha2', 'sha4', 'cel2')], indent=1))
