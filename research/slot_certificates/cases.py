"""Enumerate formal variants of game #52, keeping the prefix's inputs unchanged."""
from itertools import permutations
import sys
for i in [0,8,1,7,6,5,4,2,3]:
    b=8
    k=int(i in (2,3))
    a=b|((3+3072)<<(i+10*k))
    for j in range(10):
        if j==6 or (a>>j)&1:continue
        for p in permutations("LJSTIZ"):
            seq=''.join(p)
            print(str(i)+seq,j,a,seq,'IJLOSTZ')
