from replay import *
def request(g,t,events,target=False):
    def read(n):
        o=g[n]['observation']
        m=o['garbage_rows']
        return (o['rows'][m:m+9],o['hold'],(1023^o['rows'][m-1]).bit_length()-1,m,o['current']+o['next'][0])
    b,h,x,m,w=read(t)
    return dict(b=b,hold=h,h=x,g=m,tape=w,end=read(t+2)[:2] if target else None,events=events)

def test():
    data=[]
    req=[]
    for name,num,g in games():
        s=events(g)
        starts=positions(g,s)
        t=starts[-1]
        if s[:t].count('D')!=91 or s[:starts[-2]].count('D')<=82:continue
        if s[t]=='C':begin=t-1
        elif s[t-2]=='C':begin=t-2
        else:continue
        code=s[begin:begin+2]
        data.append((name,num,g,begin,code))
        req.extend([request(g,begin,code[::-1],True),request(g,len(g)-1,'ZD')])
    result=subprocess.check_output(['target/release/two'],text=True,input=''.join(json.dumps(a)+'\n' for a in req))
    rows=list(map(json.loads,result.splitlines()))
    options=[]
    for (name,num,g,t,code),u,v in zip(data,rows[::2],rows[1::2],strict=True):
        print(name,num,t,code,u[:2],v[:2])
        if u[1] and v[1]:options.append((name,num,g,t,code,u[2][1],v[2][1]))
    return options

def summary(path):
    s=''.join(event(a) for a in path[:-1])
    starts=[j for j,r in enumerate(path) if r[1]==9 and (not j or path[j-1][1]<9)]
    digs=[0]+[i+1 for i,e in enumerate(s) if e=='D']
    assert len(digs)==101
    d=[path[i][0] for i in starts]
    end=[digs[j+9] for j in d]
    w=[v-u for u,v in zip(starts,end)]
    gap=sum(c!='D' and not any(x<=i<y for x,y in zip(starts,end)) for i,c in enumerate(s))
    overlaps=[sum(c!='D' for c in s[x:y]) for x,y in zip(starts[1:],end[:-1])]
    assert len(s)==100+sum(z-9 for z in w)-sum(overlaps)+gap
    return dict(events=s,anchors=starts,depth=d,durations=w,uncovered=gap,overlaps=overlaps,total=len(s))
def prove():
    solutions=test()
    with open('target/twins','w') as f:
        for name,num,g,t,code,swap,delay in solutions:
            a=prefix(name,num,g,len(g),'A')
            b=dict(a,keys=a['keys'].copy(),tag='B')
            early,late=(a,b) if code=='ZC' else (b,a)
            b['keys'][t:t+2]=swap
            late['keys'][-1:]=delay
            assert len(late['keys'])==len(early['keys'])+1
            paths=run([early,late])
            x,y=paths[early['tag']],paths[late['tag']]
            assert x[-1][:2]==y[-1][:2]==[100,0]
            assert x[t+2:-2]==y[t+2:-3] and x[-2][:6]==y[-3][:6]
            e,z=summary(x),summary(y)
            assert e['events'][t:t+2]=='ZC' and z['events'][t:t+2]=='CZ'
            assert e['depth']==z['depth'] and e['durations']==z['durations']
            assert e['uncovered']==z['uncovered']
            assert e['overlaps'][:-1]==z['overlaps'][:-1] and e['overlaps'][-1]==z['overlaps'][-1]+1
            print('twin',name,num,t,code,len(e['depth']),e['total'],z['total'],e['uncovered'],e['overlaps'][-1],z['overlaps'][-1],early['keys'][t:t+2],late['keys'][t:t+2],early['keys'][-1:],late['keys'][-2:])
            dump(f,[name,num,t,early,late,e,z,x,y])
if __name__=='__main__':prove()
