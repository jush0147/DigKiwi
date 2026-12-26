"""A bitset covers pairs of distinct messages incompatible in one context."""
from cover import *
import csv

labels=[f'{x}{y}{p}' for x in range(10) for y in range(10) if x!=y for p in P]
index={(int(s[:2]),s[2]):i for i,s in enumerate(labels)}
def graph(rows):
    groups={}
    for i,v in rows.items():
        groups[v]=groups.get(v,0)|(1<<i)
    edges={}
    for u in groups:
        edges[u]=sum(m for v,m in groups.items() if not u&v)
    return sum((edges[u] & ((1<<i)-1)) << (630*i) for i,u in rows.items())


def usable(a):
    keys,rows=collect(a)
    return {index[k]:v for k,v in rows.items()}


def verify(full):
    missing=[]
    for i in range(630):
        for j in range(i):
            if not (full>>(630*i)&(1<<j)):
                missing.append([labels[j],labels[i]])
    return missing
