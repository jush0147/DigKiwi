"""Replays must fail closed on invalid sources and tampered observations."""
import gzip
import json
import subprocess
from experiment import game, here

def check(h, turns, success):
    raw = b"\n".join(json.dumps(r).encode() for r in [h,*turns])
    p = subprocess.run(["prlimit","--core=0:0","--",game,"--replay"],
                       input=raw,stderr=subprocess.PIPE)
    assert (p.returncode==0)==success
    if not success:
        assert b"assertion" in p.stderr

with gzip.open(here/"raw/25-0-alternative.gz") as f:
    h,*turns = map(json.loads,f)
check(h,turns,True)
s = h["stream"]
check(dict(h,stream=s[:7]+s[8]+s[8:]),turns,False)
check(dict(h,stream=s[1]+s[0]+s[2:]),turns,False)
check(dict(h,stream=s[:-7]),turns,False)
check(h,[dict(turns[0],q=turns[0]["q"]+[s[6]]),*turns[1:]],False)
# An ordinary seed-based replay must still work with no conditional header.
with gzip.open(here.parent/"self/train/025-nine.gz") as f:
    h,*turns = map(json.loads,f)
check(h,turns,True)
print("2 valid and 4 invalid replay checks passed")
