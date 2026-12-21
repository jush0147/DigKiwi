// Fixed-width rolling DAG. Each slab represents a single absolute lock time.
#include "../beam_transfer/beam.hpp"
namespace graph {
constexpr int BW=56, Max=4*BW+1;
constexpr int offset=1024;
constexpr U first_mask=8191;
constexpr U board_mask=(U(1)<<80)-1;
// Ascending unsigned order encodes (score, board, hold, digs, first two).
// An unbound edge has a relative cost, dig bit and raw action in these slots.
static inline U pack(U b,int held,int d,int cmd,int score){
    return (U(score+offset)<<99)|(b<<19)|(held<<16)|(d<<13)|cmd;
}
static inline int score_of(U u){return int(u>>99)-offset;}
static inline U board_of(U u){return (u>>19)&board_mask;}
static inline int command(U u){return int(u&first_mask);}
static inline Position unpack(U v){
    U b=board_of(v);
    int h=0;
    for(U a=b;a;a>>=10)++h;
    return {b,h,int(v>>16&7),int(v>>13&7),command(v),score_of(v)};
}
struct Node {
    U board;
    int hold,born,last,n,hot,lower,attempts;
    // The second hole changes at most once, from unknown to known.
    int after; // -1 if its current top hole is the last visible one
    int digs,pending;
    uint64_t todo[2];
#ifdef CHECK
    Key context;
    int total;
#endif
    // Partitioned into kept and deferred items, not sorted.
    U edge[68];
};
struct Slab {
    short table[512];
    int n;
    Node node[Max];
    void clear(){n=0;memset(table,0,sizeof(table));}
    Node& lookup(U b,int hold,bool& inserted){
        uint64_t a=uint64_t(b)^(uint64_t(b>>64)*0x9e3779b97f4a7c15ULL);
        int h=((a+41*hold)*0xbf58476d1ce4e5b9ULL)>>55;
        while(table[h]){
            Node& x=node[table[h]-1];
            if(x.board==b && x.hold==hold){inserted=false;return x;}
            h=(h+1)&511;
        }
        inserted=true;
        assert(n<Max);
        table[h]=++n;
        return node[n-1];
    }
};
static Slab slab[5];
static int now;
static inline void fresh(){for(auto& s:slab)s.clear();now=0;}
struct Stats {
    int cmd=-1,backup=-1,work=0,read=0;
    int fresh=0,parents=0,newnodes=0,gap=0,gap_nodes=0,oldroot=0,patches=0,repriced=0;
    int actual=0,deferred=0,later=0,must=0,same=0,
        emitted=0,second=0,cold=0,revived=0,age[5]={};
};
// A row can only be completed if its missing cells equal one
// translated row of the footprint. Precompute this necessary condition.
static uint64_t fits[7][1024],tip[7][10];
static int row_limit[7],envelope[7];
static inline int gain(Mask m){
    unsigned below=0;
    int potential=0;
    while(m){
        unsigned row=m&ROW;
        unsigned left=row&~(row<<1),right=row&~(row>>1);
        potential+=__builtin_popcount(left);
        potential-=__builtin_popcount((left>>1)&below);
        potential-=__builtin_popcount((right<<1)&below);
        below|=row;
        m>>=10;
    }
    return potential;
}
#ifdef CHECK
static long long deferred_legal,visited,last_level;
#endif
void prepare(){
    for(int p=0;p<7;++p){
        assert(anypos[p].size()<=34);
        int i=0;
        for(auto& t:anypos[p]){
            uint64_t bit=1ULL<<i++;
            if(__builtin_popcount(t.m&ROW)==1)tip[p][__builtin_ctz(t.m&ROW)]|=bit;
            int runs=0;
            for(uint64_t m=t.m;m;m>>=10){
                int row=m&ROW;
                fits[p][row]|=bit;
                runs+=__builtin_popcount(row&~(row<<1));
            }
            envelope[p]=max(envelope[p],gain(t.m));
            row_limit[p]=max(row_limit[p],runs);
        }
    }
}
static inline uint64_t exceptions(U b,int p,int h){
    uint64_t bits=tip[p][h];
    // Traversing top-down is unnecessary: allowing covered gaps is safe.
    while(b){
        unsigned gap=ROW^(unsigned(b)&ROW);
        bits|=fits[p][gap];
        b>>=10;
    }
    return bits;
}
static inline void insert(Node& x,const Position& s,int h,int held,int sw,
                          const Tile& tile,int limit){
    Position v;
    if(!add(s,h,held,0,tile,v))return;
    int b=v.digs;
    x.digs+=b;
    bool terminal=b && x.after<0;
    if(!terminal)v.score+=blocked(v,b?x.after:h)-86*b;
    U e=pack(v.board,held,b,40*sw+10*tile.r+tile.x,v.score);
    if(terminal || v.score<=limit)x.edge[x.hot++]=e;
    else{x.lower=min(x.lower,v.score);x.edge[67-x.n+x.hot]=e;}
    ++x.n;
}
template<int policy>
static inline void build(Node& x,const Key& k,int limit,const Position& s,
                         Stats& r,int incumbent,int t){
    x.board=k.board;x.hold=k.hold;x.after=k.next;
    x.born=now;x.n=0;x.hot=0;x.lower=INF;x.attempts=0;x.digs=0;
    x.todo[0]=x.todo[1]=0;x.pending=INF;
    Position parent{k.board,s.height,k.hold,0,-1,0};
    for(int sw=0;sw<=1;sw++){
        int p=sw?(k.hold==7?k.extra:k.hold):k.cur;
        if(sw && p==k.cur && k.hold!=7)continue;
        int held=sw?k.cur:k.hold;
        int count=anypos[p].size();
        x.attempts+=count;
        if(policy>=3 && t>0){
            int lower=s.score+holdcost[held]-holdcost[s.held]-4-10*(policy==7?row_limit[p]:envelope[p]);
            if(lower>incumbent){
                auto need=exceptions(k.board,p,k.h);
                x.todo[sw]=((1ULL<<count)-1)^need;
#ifdef CHECK
                // The diagnostic explicitly evaluates everything the lazy
                // version is trying to defer. No such access during play.
                for(uint64_t z=x.todo[sw];z;z&=z-1){
                    auto& tile=anypos[p][__builtin_ctzll(z)];
                    Position v;
                    ++visited;
                    if(t==4)++last_level;
                    if(!add(parent,k.h,held,0,tile,v))continue;
                    ++deferred_legal;
                    assert(!v.digs);
                    auto cells=[](U b){return __builtin_popcountll(b)+__builtin_popcountll(b>>64);};
                    assert(cells(v.board)==4+cells(k.board));
                    int score=v.score+blocked(v,k.h)-86*s.digs;
                    int sharp=s.score+holdcost[held]-holdcost[s.held]-4-10*gain(tile.m);
                    assert(score>=sharp && sharp>=lower && lower>incumbent);
                }
#endif
                if(x.todo[sw])x.pending=min(x.pending,lower+86*s.digs);
                r.deferred+=__builtin_popcountll(x.todo[sw]);
                r.must+=__builtin_popcountll(need);
                while(need){
                    int j=__builtin_ctzll(need);need&=need-1;
                    insert(x,parent,k.h,held,sw,anypos[p][j],limit);
                }
                continue;
            }
        }
        for(const Tile& tile:anypos[p])insert(x,parent,k.h,held,sw,tile,limit);
    }
    r.actual+=x.attempts-__builtin_popcountll(x.todo[0])-__builtin_popcountll(x.todo[1]);
}
static inline void complete(Node& x,const Key& k,const Position& s,int limit,Stats& r){
    Position parent{k.board,s.height,k.hold,0,-1,0};
    for(int sw=0;sw<2;sw++){
        uint64_t need=x.todo[sw];
        if(!need)continue;
        int p=sw?(k.hold==7?k.extra:k.hold):k.cur;
        int held=sw?k.cur:k.hold;
        r.actual+=__builtin_popcountll(need);
        if(x.born<now)r.later+=__builtin_popcountll(need);
        else r.same+=__builtin_popcountll(need);
        while(need){
            int j=__builtin_ctzll(need);need&=need-1;
            insert(x,parent,k.h,held,sw,anypos[p][j],limit);
        }
        x.todo[sw]=0;
    }
    x.pending=INF;
}
// All old terminal edges went to the front, regardless of their score.
// Only those edges get a different cost. No geometric edge is rebuilt.
static inline void reopen(Node& x,int after,Stats& r){
    x.after=after;
    ++r.patches;
    r.repriced+=x.digs;
    if(!x.digs)return;
    for(int j=0;j<x.hot;++j){
        U& e=x.edge[j];
        if(e>>13&1){
            Position v=unpack(e);
            e+=U(blocked(v,after)-86)<<99;
        }
    }
}
static inline int choose(U* tmp,int k,Position* out,bool last){
    if(!k)return 0;
    if(last){out[0]=unpack(*min_element(tmp,tmp+k));return 1;}
    int n=0;
    U prev=~U(0);
    for(int start=0;start<k && n<BW;){
        int end=min(k,start+BW+8);
        if(end<k)nth_element(tmp+start,tmp+end,tmp+k);
        sort(tmp+start,tmp+end);
        for(int j=start;j<end && n<BW;j++){
            if(tmp[j]>>13==prev)continue;
            prev=tmp[j]>>13;
            out[n++]=unpack(tmp[j]);
        }
        start=end;
    }
    return n;
}
// policy 0 builds from scratch, 1 discards nodes absent last decision,
// 2 retains nodes until expiry. 3 adds deferral for the deepest layer;
// 4 extends deferral to all non-root layers. 5 and 6 are as 4 with
// lifetimes 0 and adjacent only. 7 is as 4 with a weaker estimate.
template<int policy>
Stats run(const Input& a,int margin,Profile* log=nullptr,int predict=80){
    ++now;
    Stats r;
    Position current[BW],next[BW];
    current[0]={a.board,a.z,a.hold,0,-1,0};
    static U tmp[BW*68];
    struct Use {Node* x;int first,d;};
    Use uses[BW];
    int n=1,best=-1;
    for(int t=0;t<5;++t){
        Slab& layer=slab[(now+t)%5];
        if(policy==0 || policy==5)layer.clear();
        int theta=t?current[0].score+margin:INF;
        int k=0,bound=INF,incumbent=INF;
        if(policy>=4 && t && t<4)incumbent=current[0].score+predict;
        U win=~U(0);
        r.parents+=n;
        auto emit=[&](const Use& use,int lo,int hi){
            const auto& x=*use.x;
            const int base=t==1?(use.first/100)*100:use.first;
            const U shift=(U(use.d)<<13)-(U(86*use.d)<<99);
            for(int j=lo;j<hi;j++){
                U e=x.edge[j];
                int cmd=t==0?100*command(e)+99:t==1?base+command(e):base;
                U v=(e&~first_mask)|cmd;
                if(x.after<0 && (e>>13&1))win=min(win,v+(U(use.d)<<13));
                else tmp[k++]=v+shift;
            }
        };
        for(int i=0;i<n;i++){
            const auto& s=current[i];
            bool add_new;
            Node& x=layer.lookup(s.board,s.held,add_new);
            bool missing=add_new || ((policy==1 || policy==6) && x.last+1<now);
            if(missing){
                Key key=context(s,a,t);
                build<policy>(x,key,theta+86*s.digs,s,r,incumbent,t);
#ifdef CHECK
                x.context=key;x.total=s.digs+real_progress;
#endif
                r.fresh+=x.attempts;++r.newnodes;
            }else{
                if(x.last+1<now){r.gap+=x.attempts;++r.gap_nodes;}
                if(t==0)r.oldroot+=x.attempts;
                if(x.after<0 && s.digs+1<a.g)
                    reopen(x,a.holes[s.digs+1],r);
                if(policy>=3 && x.pending!=INF && x.pending-86*s.digs<=incumbent)
                    complete(x,context(s,a,t),s,theta+86*s.digs,r);
#ifdef CHECK
                Key key=context(s,a,t);
                x.context.next=x.after;
                assert(key==x.context && x.total==s.digs+real_progress);
#endif
            }
            x.last=now;
            r.age[now-x.born]+=x.attempts;
            r.work+=x.attempts;
            r.read=max(r.read,s.digs+1+(x.digs>0 && x.after>=0));
            if(policy>=4 && t<4 && x.pending!=INF)bound=min(bound,x.pending-86*s.digs);
            if(x.lower!=INF)bound=min(bound,x.lower-86*s.digs);
            uses[i]={&x,s.first,s.digs};
            int old=k;
            emit(uses[i],0,x.hot);
            if(policy>=3 && t==4){
                for(int j=old;j<k;++j)incumbent=min(incumbent,score_of(tmp[j]));
                if(win!=~U(0))incumbent=-INF;
            }
        }
        r.emitted+=k;
        if(win!=~U(0)){
            auto w=unpack(win);
            if(log)log->record(t,1,&w);
            best=w.first;break;
        }
        int need=t==4?1:BW;
        int m=choose(tmp,k,next,t==4);
        int cut=m==need?next[m-1].score:INF;
        if(bound!=INF && bound<=cut){
            ++r.second;
            int old=k;
            for(int i=0;i<n;i++){
                auto& u=uses[i];auto& x=*u.x;
                if(policy>=4 && t<4 && x.pending!=INF && x.pending-86*u.d<=cut){
                    int before=x.hot;
                    complete(x,context(current[i],a,t),current[i],theta+86*u.d,r);
                    emit(u,before,x.hot);
                }
                if(x.lower!=INF && x.lower-86*u.d<=cut){
                    if(x.born<now)r.revived+=x.n-x.hot;
                    emit(u,68-(x.n-x.hot),68);
                }
            }
            r.emitted+=k-old;r.cold+=k-old;
            // choose permutes the first k entries but never drops an item.
            m=choose(tmp,k,next,t==4);
        }
        if(log)log->record(t,m,next);
        if(!m)break;
        memcpy(current,next,m*sizeof(Position));
        n=m;best=current[0].first;
    }
    slab[now%5].clear();
    if(best>=0){
        r.cmd=best/100;r.backup=best%100;
        if(r.backup==99)r.backup=-1;
    }
    return r;
}
}
