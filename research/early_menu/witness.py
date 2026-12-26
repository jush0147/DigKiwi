"""Run inside the repaired second_hole copy. Check both information policies through Stacker."""
import sys,os
os.chdir("target/ref/research/second_hole")
sys.path.insert(0,os.getcwd())
from witness import witness,replay
from score import readlines
import json
a=list(readlines('roots'))[350]
items=[]
for mode in ['lazy','native','free']:
    items+=list(witness(350,a,0,1,'I',mode))
replay(items)
success=[l for l in map(json.loads,open('target/replay')) if l[1]=='Y' and sum(r[4] for r in l[5])==7]
assert success
for item in success:
    assert item[5][1][0]=='S' and item[5][1][3]==2 and item[5][1][7]==[144]
    print(json.dumps(item,separators=(',',':')))
