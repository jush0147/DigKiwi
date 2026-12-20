"""One challenger. Nothing below takes a seed or unseen tape."""
from forms import PIECES,RULES

def rank(move):
    _,_,_,_,d,m,_,live,_,_=move
    sky=m|(m>>10)
    sky|=sky>>20
    sky|=sky>>40
    return (live.bit_count(),d,-(sky^m).bit_count(),-(m>>20).bit_count(),-m.bit_count())

def proposal(v):
    if not v: return None
    ref,= [a for a in v['moves'] if a[-1]]
    pick=max(v['moves'],key=rank)
    diff=pick[7].bit_count()-ref[7].bit_count()
    if diff*4<v['valid'].bit_count(): return None
    return pick

def decision(o,pick):
    p,r,x,y=pick[:4]
    piece=PIECES[p]
    spec=RULES[piece]
    cells=spec['coords']
    for _ in range(r): cells=[(spec['width']-1-j,i) for i,j in cells]
    delta=x-spec['spawn'][1]-min(j for _,j in cells)
    keys=['Hold'] if piece!=o['current'] else []
    if r: keys.append(['','CW','Rot180','CCW'][r])
    keys+=['Left' if delta<0 else 'Right']*abs(delta)
    return dict(action='play',column=x,row=y+o['garbage_rows'],piece=piece,rotation=r,inputs=keys+['HD'])

class Policy:
    """Change at most one eight-lock window. Preserve Wide's move on ties."""
    def __init__(self,ask):
        self.ask=ask
        self.initial=None
        self.events=[]
        self.done=False
        self.valid=None

    def respond(self,o,wide):
        if self.done: return None
        t=o['locked']
        if self.initial is None:
            if not 6<=t<110: return None
            v=self.ask(o,wide)
            if not v: return None
            pick=proposal(v)
            self.events.append([t,v,None if pick is None else pick[:4]])
            if pick is None: return None
            self.initial=o
            self.valid=v['valid']
            return decision(o,pick)
        if self.initial['remaining']-o['remaining']>=6 or t>=self.initial['locked']+8:
            self.done=True
            return None
        v=self.ask(o,wide,(self.initial,self.valid))
        self.valid=v['valid']
        if not v['moves']:
            self.done=True
            self.events.append([t,v,None])
            return None
        def matches(m):
            return (PIECES[m[0]],m[2],m[3]+o['garbage_rows'])==(wide['piece'],wide['column'],wide['row']) and (
                m[1]==wide['rotation'] or (wide['piece'] in 'ISZ' and m[1]%2==wide['rotation']%2) or wide['piece']=='O')
        def key(m):
            k=rank(m)
            return k[0],matches(m),*k[1:]
        pick=max(v['moves'],key=key)
        self.events.append([t,v,pick[:4]])
        return None if matches(pick) else decision(o,pick)
