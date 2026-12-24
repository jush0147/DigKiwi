"""Is it forgetting or a biased book? cel4 goes on learning with and without its own games. Usage: mix.py COMMIT > jobs.json"""
import json, sys
B = 'cargo build --locked --release -p blockfish --features exit-study --example exit_value'
R = 'cp $PWD/../batch/research/batch/results/see-whole-cel4/net.bin cel4.bin; SEE=cel4 bash research/legal_limit/nn/mix.sh $PWD/cel4.bin 100 0.7'
old = dict(commit=sys.argv[1], data='51248020200', pattern='data-third-*', build=B, run=R)
print(json.dumps([dict(old, name='mix-fit-cel4', more='51514921381', more_pattern='data-own-cel4-*'), dict(old, name='more-fit-cel4')], indent=1))
