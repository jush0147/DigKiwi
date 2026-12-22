"""Exact conditional distribution for the known T,I,O,S,T,Z,J endpoint.
The rounded transition law is idealized, not the empirical seed law.
"""
from itertools import permutations
from fractions import Fraction as F
from collections import Counter
import csv

def w(x):
    return 1 if x in "09" else 2

def holes(h):
    p = F(1)
    for a,b in zip("8"+h, h):
        assert a!=b
        p *= F(w(b),18-w(a))
    return p

def main():
    exact, late = Counter(), Counter()
    with open("policy.csv") as src:
        plans = list(csv.DictReader(src))
    assert len(plans) == len({r["holes"] for r in plans}) == 729
    for row in plans:
        h = row["holes"]
        p = holes(h)
        if h!="989":
            n=int(row["worst"])
            assert 3<=n<=7
            exact[n]+=p
            late[n]+=p
        else:
            for q,r,s in permutations("ILOSTZ",3):
                n = 7 if q in "ILST" else (9 if q+r=="OZ" else 8)
                exact[n]+=p/120
                late[n+(q+r=="ZO")]+=p/120
    print("P(989)",holes("989"))
    def report(k,d):
        assert sum(d.values()) == 1
        for n in sorted(d):
            print(k,n,d[n],float(d[n]))
        e=sum(n*p for n,p in d.items())
        print(k,"mean",e,float(e))
        return e
    a = report("optimal",exact)
    b = report("no-branch",late)
    print("difference",b-a)
    assert b-a==F(1,65280)

if __name__=="__main__":
    main()
