"""Exact answer check and scalar work counts."""

import json


def load(name):
    return map(json.loads,open("target/"+name))


for name in ("cold","scalar"):
    count = total = cross = 0
    for packed,other in zip(load("packed"),load(name),strict=True):
        assert packed[:-1] == other[:-1]
        count += 1
        for a,b in zip(packed[-1],other[-1],strict=True):
            assert a[:-1] == b[:-1]
            total += b[-1]["lanes"]
            if packed[2] < 5:
                cross += b[-1]["lanes"]
    assert count == 2200
    print(name,total,cross)
