"""Check every root with a changed scalar response using the original string-carrying BFS."""
from pathlib import Path
import lzma,json,sys,subprocess
from itertools import zip_longest
old=Path(sys.argv[1])
cmd=old if old.is_file() else old/'target/ref/research/second_hole/target/release/second-hole'
src=Path('target/ref/research')
with lzma.open('../window_code/scores.xz') as prior, lzma.open('corrected/rows.xz') as current, open(src/'second_hole/target/roots','rb') as roots, open(src/'second_hole/target/main','rb') as refs:
    for i,(before,after,line,expected) in enumerate(zip_longest(prior,current,roots,refs)):
        if json.loads(before)==json.loads(after):continue
        z=subprocess.check_output([cmd,'lazy'],input=line)
        assert json.loads(z)==json.loads(expected),i
        print(i,json.loads(z)['stats']['calls'],flush=True)
