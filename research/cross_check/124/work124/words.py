# straight drops on an empty board, own geometry; ordered dig pairs for holes a then b
S={'I':[(0,0),(1,0),(2,0),(3,0)],'J':[(0,0),(1,0),(1,1),(1,2)],'L':[(0,2),(1,0),(1,1),(1,2)],'S':[(0,0),(0,1),(1,1),(1,2)],'Z':[(0,1),(0,2),(1,0),(1,1)],'T':[(0,1),(1,0),(1,1),(1,2)],'O':[(0,0),(0,1),(1,0),(1,1)]}
def rots(c):
  o=set()
  for _ in range(4):
    c=[(x,-y) for y,x in c];my=min(y for y,x in c);mx=min(x for y,x in c);o.add(frozenset((y-my,x-mx) for y,x in c))
  return o
def digs(cap,h,p):   # cap: set of (row>=0,col) over garbage row whose hole is h
  for r in rots(S[p]):
    low=[x for y,x in r if y==0]
    if len(low)!=1: continue
    cells={(y-1,x+h-low[0]) for y,x in r}
    if any(not 0<=x<10 for _,x in cells): continue
    if any((yy,x) in cap for y,x in cells for yy in range(y,30)): continue
    yield {c for c in cells if c[0]>=0}|cap
def n(a,b): return sum(any(True for c in digs(set(),a,p) for _ in digs(c,b,q)) for p in S for q in S)
for a in range(10): print([n(a,b) if a!=b else 0 for b in range(10)])
