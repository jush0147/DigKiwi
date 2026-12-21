// A certificate for the children of a previously expanded beam state.
#include "../refill_windows/reuse.hpp"
#include <climits>
constexpr int W=96, INF=1000000;
static int width=56;
struct Key {
    U board;
    int hold,cur,extra,h,next;
    bool operator==(const Key& o) const {
        return board==o.board && hold==o.hold && cur==o.cur &&
               extra==o.extra && h==o.h && next==o.next;
    }
};
struct Edge {
    U board;
    short cost;
    unsigned char z,held,dig,cmd;
};
struct Cert {
    Key key;
    int n,lower,age,tried,read;
    Edge edge[68];
};
struct Layer {
    Cert cert[W];
    // One slot per previous parent. Collisions simply force regeneration.
    unsigned char index[256];
    int n=0;
    static int hash(const Key& k) {
        uint64_t a=uint64_t(k.board)^(uint64_t(k.board>>64)*0x9e3779b97f4a7c15ULL);
        return ((a+41*k.hold+11*k.h)*0xbf58476d1ce4e5b9ULL)>>56;
    }
    void clear(){n=0;memset(index,255,sizeof(index));}
    const Cert* match(const Key& k)const{
        int i=index[hash(k)];
        if(i>=n || !(cert[i].key==k))return nullptr;
        return &cert[i];
    }
    void save(int i,const Cert& c){
        Cert& x=cert[i];
        memcpy(&x,&c,offsetof(Cert,edge)+c.n*sizeof(Edge));
        index[hash(c.key)]=i;
        n=i+1;
    }
};
struct Trace {
    int cmd=-1,backup=-1,work=0,read=0;
    int from[5]={},emitted=0,reeval=0,repair=0,layers=0,partial=0,proven=0;
    int redo[5]={},parents=0,empty=0;
};
static Layer store[5];
void reset_beam(){
    for(auto& layer:store)layer.clear();
    generation+=2;
}
static inline Key context(const Position& s,const Input& a,int t){
    int u=t+(s.held!=7 && a.hold==7);
    return {s.board,s.held,a.q[u],s.held==7?a.q[t+1]:7,a.holes[s.digs],
            s.digs+1==a.g?-1:int(a.holes[s.digs+1])};
}
static inline void generate(Cert& x,const Key& k,int threshold){
    x.key=k;x.n=0;x.lower=INF;x.age=0;x.tried=0;x.read=1;
    Position s{k.board,0,k.hold,0,-1,0};
    for(U b=k.board;b;b>>=10)s.height++;
    for(int sw=0;sw<=1;sw++){
        int p=sw?(k.hold==7?k.extra:k.hold):k.cur;
        if(sw && p==k.cur && k.hold!=7)continue;
        int held=sw?k.cur:k.hold;
        x.tried+=anypos[p].size();
        for(const Tile& tile:anypos[p]){
            Position v;
            if(!add(s,k.h,held,0,tile,v))continue;
            const bool terminal=v.digs && k.next<0;
            if(!terminal){
                if(v.digs)x.read=2;
                v.score+=blocked(v,v.digs?k.next:k.h)-86*v.digs;
                if(v.score>threshold){x.lower=min(x.lower,v.score);continue;}
            }
            assert(x.n<68);
            Edge& e=x.edge[x.n++];
            e.board=v.board;e.z=v.height;e.cost=v.score;
            e.dig=v.digs;e.held=v.held;e.cmd=40*sw+10*tile.r+tile.x;
        }
    }
}
// theta is the previous layer's best score plus a margin. Its prediction
// only affects speed. The exact omitted bound decides whether to repair.
static inline int select_beam(Position* tmp,int k,Position* out,bool last){
    if(!k)return 0;
    if(last){out[0]=*min_element(tmp,tmp+k);return 1;}
    int n=0;
    for(int start=0;start<k && n<width;){
        int end=min(k,start+width+8);
        if(end<k)nth_element(tmp+start,tmp+end,tmp+k);
        sort(tmp+start,tmp+end);
        for(int j=start;j<end && n<width;j++){
            const auto& v=tmp[j];
            if(n && out[n-1].board==v.board && out[n-1].digs==v.digs &&
                    out[n-1].held==v.held)continue;
            out[n++]=v;
        }
        start=end;
    }
    return n;
}
struct Profile {
    int n[5]{};
    bool used[5]{};
    Position kept[5][W];
    void record(int t,int count,const Position* p){
        used[t]=true;
        n[t]=count;
        memcpy(kept[t],p,sizeof(Position)*count);
    }
};
template<bool reuse> Trace transfer(const Input& a,int margin,int life=4,Profile* log=nullptr,Profile* raw=nullptr){
    Trace stats;
    Position current[W],next[W];
    current[0]={a.board,a.z,a.hold,0,-1,0};
    int n=1,best=-1;
    // Process in ascending depth: the score record at old depth t+1 is
    // consumed before that layer is replaced with the new one.
    static Position tmp[W*68];
    for(int t=0;t<5;t++){
        Layer& layer=store[(t+1)%5];
        Layer& write=store[t];
        write.clear();
        const int theta=t==0?INF:current[0].score+margin;
        int bound=INF,k=0,chosen=0;
        bool found=false;
        Position win{};
        ++stats.layers;
        stats.parents+=n;
        auto emit=[&](const Cert& x,const Position& s){
            for(int j=0;j<x.n;j++){
                const Edge& e=x.edge[j];
                int cmd=t==0?100*e.cmd+99:t==1?(s.first/100)*100+e.cmd:s.first;
                Position v{e.board,e.z,e.held,s.digs+e.dig,cmd,e.cost};
                if(v.digs==a.g){
                    if(!found || v<win)win=v;
                    found=true;
                }else{
                    v.score-=86*s.digs;
                    tmp[k++]=v;
                }
            }
        };
        for(int i=0;i<n;i++){
            const auto& s=current[i];
            Key key=context(s,a,t);
            const Cert* prior=reuse && t>0 && t<4 ? layer.match(key) : nullptr;
            if(prior && prior->age>=life)prior=nullptr;
            Cert scratch;
            if(!prior)generate(scratch,key,theta+86*s.digs);
            const Cert& r=prior?*prior:scratch;
            int age=prior?prior->age+1:0;
            assert(age<=4);
            stats.work+=r.tried;
            stats.read=max(stats.read,s.digs+r.read);
            stats.from[age]+=r.tried;
            stats.empty+=prior && !r.n;
            if(r.lower!=INF)bound=min(bound,r.lower-86*s.digs);
            emit(r,s);
            write.save(i,r);
            write.cert[i].age=age;
        }
        stats.emitted+=k;
        if(found){if(log)log->record(t,1,&win);best=win.first;break;}
        if(bound!=INF)++stats.partial;
        chosen=select_beam(tmp,k,next,t==4);
        const int cutoff=chosen==(t==4?1:width)?next[chosen-1].score:INF;
        if(bound!=INF && bound<=cutoff){
            if(raw)raw->record(t,chosen,next);
            ++stats.repair;
            k=0;
            for(int i=0;i<n;i++){
                const Position& s=current[i];
                Cert& x=write.cert[i];
                if(x.lower!=INF && x.lower-86*s.digs<=cutoff){
                    auto key=x.key;
                    stats.redo[x.age]+=x.tried;
                    generate(x,key,INF);
                    stats.reeval+=x.tried;
                }
                emit(x,s);
            }
            stats.emitted+=k;
            assert(!found);
            chosen=select_beam(tmp,k,next,t==4);
        }else if(bound!=INF)++stats.proven;
        if(log)log->record(t,chosen,next);
        if(!chosen)break;
        n=chosen;
        memcpy(current,next,n*sizeof(Position));
        best=current[0].first;
    }
    // Anything not visited by this call is stale, including after an early goal.
    for(int t=stats.layers;t<5;t++)store[t].clear();

    if(best!=-1){
        stats.cmd=best/100;stats.backup=best%100;
        if(stats.backup==99)stats.backup=-1;
    }
    return stats;
}
