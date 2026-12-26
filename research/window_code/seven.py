"""Find one shared response for each leave-one-out subfamily. Test the full intersection."""
from pairs import *
V=set([1,3,4,5,6,7,9])


def example():
    i,j,w,h=18669,1471,'SLJZTIO','128'
    a=json.loads(Path('target/roots').read_text().splitlines()[j])
    return i,j,w,h,a


def main():
    i,j,w,h,a=example()
    v=instance(w,h,a)
    upper=table(score((j,w,h,a),'free'))
    masks0=[sorted(set(d)&V) for d in upper.values()]
    print('relaxed masks',masks0)
    assert all(set(l)!=V for l in masks0)
    p=subprocess.run(['target/release/second-hole','lazy','2','trace'],
                     input=json.dumps(v),capture_output=True,text=True,check=True)
    actions=defaultdict(dict)
    for line in p.stderr.splitlines():
        (x,*tag),mask,path=json.loads(line)
        if mask==X or x!=0:continue
        if not w[5:].startswith(''.join(P[t] for t in tag if t!=7)):continue
        for y in V:
            if mask>>y&1:
                actions[tuple(path[0])].setdefault(y,path)
    items=[]
    for omit in sorted(V):
        choice=next(k for k,d in actions.items() if set(d)==V-{omit})
        for y,path in sorted(actions[choice].items()):
            items.append(dict(v,idx=i,x=0,y=y,policy=str(omit),goal=2,path=path,tail=w[5:]))
    replay(items)
    rows=list(map(json.loads,open('target/replay')))
    for omit in sorted(V):
        options=[(y,steps[1]) for _,key,x,y,t,steps in rows if key==str(omit)]
        b=options[0][1]
        assert all(move==b for y,move in options)
        print('except',omit,b,sorted(y for y,move in options))


if __name__=='__main__':main()
