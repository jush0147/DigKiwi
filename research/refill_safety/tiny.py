"""Exhaustive audit for three worlds and three named physical actions."""
from itertools import product
from safety import exchanges,pair_block,maximal
from collections import Counter

def closure(menu):
    costs={}
    for n in (1,2,3):
        for seq in product(menu,repeat=n):
            mask=0
            for w in seq:mask|=w
            costs.setdefault(mask,n)
    # Keep the exact single-message menu. It is already an antichain.
    return costs

def brute(menus,restricted):
    # A layer stores (covered worlds, already used restricted actions).
    layer={(0,0)}
    out=[]
    for _ in range(3):
        add=set()
        for worlds,used in layer:
            for i,menu in enumerate(menus):
                if used>>i&1:continue
                for option in menu:add.add((worlds|option,used|((1<<i)&restricted)))
        layer|=add
        out.append(maximal(m for m,_ in layer))
    return tuple(out)

def main():
    menus=sorted({maximal(m for m in range(1,8) if i>>(m-1)&1)for i in range(1,128)})
    assert len(menus)==18
    tables={m:closure(m)for m in menus}
    counts=Counter()
    for choices in product(menus,repeat=3):
        tab={i:tables[m]for i,m in enumerate(choices)}
        unrestricted=brute(choices,0)
        for mask in range(1,8):
            active={i for i in tab if mask>>i&1}
            _,rest=exchanges(tab,active)
            ok=not rest or pair_block(tab,rest)
            agrees=brute(choices,mask)==unrestricted
            assert not ok or agrees
            counts['singles' if not rest else 'pair' if ok else 'miss' if agrees else 'unsafe']+=1
    print('three-world menus',len(menus),'tests',sum(counts.values()),dict(sorted(counts.items())))
if __name__=='__main__':main()
