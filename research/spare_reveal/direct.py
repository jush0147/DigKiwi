def mass(worlds,g,groups):
    # Straight tree through the last necessary public decision. A symbol
    # replaces S only before passive disclosure. Full natural R and letters.
    labels=list(range(10))
    for group in groups:
        for s in group:labels[s]=group[0]
    t={}
    for history,w,r,s,jr,js,e,l in worlds:
        a=t
        for m,j,d,age in history:
            obs=(w[:j],r if j>=jr else -1,s if d>=g-1 else labels[s]if j>=js else -1)
            a=a.setdefault(m,{}).setdefault(obs,{})
            if d==g-1:break
        a[None]=l
    def solve(a):
        if None in a:return a[None]
        return max(sum(solve(child)for child in v.values())for v in a.values())
    return solve(t)
