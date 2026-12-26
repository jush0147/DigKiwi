"""Recover clocks from the last nine visible rows, detecting intervening three-row refills."""
import json,sys,lzma
from collections import Counter
from pathlib import Path
sys.path.insert(0,'../prep_timing')
from positions import rows
files=[Path('../visible_bridges/fresh.xz'),Path('../prep_timing/fresh.xz')]
it=rows(files)
c=Counter()
for src in files:
    game=0
    for line in lzma.open(src):
        rec=json.loads(line)
        if 'status' in rec:
            game+=1
            continue
        o=rec['observation']
        if o['garbage_rows']!=9:
            old=o
            continue
        if o['locked'] and old['garbage_rows']<9:
            g=old['garbage_rows']
            if 3<=g<=5 and old['hold'] and not any(old['rows'][g+5:]):
                a=next(it)
                assert a['id']==f'{src.stem}.{game}.{o["locked"]-1}'
                spent=o['locked']-nine['locked']
                dug=nine['remaining']-o['remaining']
                assert dug>=9-g and spent>dug
                a.update(age=spent,dug=dug,source=src.parent.name)
                c[g,dug-(9-g),spent-dug]+=1
                print(json.dumps(a,separators=(',',':')))
        old=nine=o
assert next(it,None) is None
print(sorted(c.items()),file=sys.stderr)
