"""One native lock trace for each (extra history, world) actually needed."""
import json
from collections import Counter

rows = list(map(json.loads,open("target/data")))
hist = Counter()
total = longest = 0
with open("target/inputs") as inp, open("target/traces") as logs:
    for case, (tag, plays, last) in zip(map(json.loads,inp),map(json.loads,logs),strict=True):
        w,j,t,n = map(int,tag.split("."))
        assert tag==case["tag"] and n==len(plays)==len(case["keys"])
        assert 6<t<n<=9 and last[0]==7
        assert plays[t-1][0]==5 and plays[t][0]==6 and plays[-1][0]==6
        for k,(piece,d,b,g,h) in enumerate(rows[j][2]):
            assert plays[k][6]==piece and plays[k][8]==d
            assert plays[k+1][1:4]==[g,b+[0]*(15-len(b)),h]
        longest=max(longest,*map(len,case["keys"]))
        total+=n
        hist[t,n]+=1
        if tag=="386.2918.8.9":
            for i,turn in enumerate(plays):
                print(i+1,"before",turn[0],turn[1],turn[2][:6],turn[3],turn[4],
                      "play",case["keys"][i],turn[6],"lines",turn[7],"dig",turn[8])
            print("after",last[:4])
assert sum(hist.values())==311 and longest<=40
print("native",sorted(hist.items()),"locks",total,"max keys",longest)
