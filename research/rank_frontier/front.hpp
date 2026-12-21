// Streaming rank selection. The horizon, packed representation, collision
// test, execution model and geometry bounds come from the frozen #78.
#include "../rolling_graph/graph.hpp"
#include <immintrin.h>
namespace front {
using namespace graph;
constexpr int EDGE=68*BW;
struct Measure{
    int buckets=0,fin=0,sent=0,sorted=0,kept=0,wait=0,opened=0,late=0;
};
struct Result: Measure {
    Stats r;
};
#include "support.hpp"
struct Parent {
    Node *x;
    int cold;
};

// Each material edge occurs in exactly one bucket. Two events per
// parent represent deferred geometry and the list of scored cold edges.
template<int bits>
struct Queue {
    static constexpr int K=8192>>bits;
    static_assert(bits>=1 && bits<=7);
    uint64_t mask[K/64],top;
    unsigned short head[K],link[EDGE+BW*2+1];
    U values[EDGE+1];
    int n;
    void start(){top=0;n=0;memset(mask,0,sizeof(mask));}
    void push(int s,int id){
        int b=(s+offset)>>bits;
        assert(0<=b && b<K);
        auto& m=mask[b>>6];
        uint64_t bit=1ULL<<(b&63);
        top|=1ULL<<(b>>6);
        link[id]=(m&bit)?head[b]:0;
        head[b]=id;m|=bit;
    }
    void send(U v){
        values[++n]=v;
        push(score_of(v),n);
    }
    int low(){
        int a=__builtin_ctzll(top);
        return (a<<6)+__builtin_ctzll(mask[a]);
    }
    int detach(int b){
        int ix=b>>6;
        auto& m=mask[ix];m&=m-1;
        if(!m)top&=top-1;
        return head[b];
    }
};
template<int bits,bool support=false,bool final_support=false>
Result run(const Input& a,int predict=60,Profile* log=nullptr){
    if constexpr(support)assert(0<=predict && predict<=8192);
    ++now;
    Result result;
    auto& r=result.r;
    Position cur[BW],next[BW];
    cur[0]={a.board,a.z,a.hold,0,-1,0};
    int n=1,best=-1;
    static Queue<bits> queue;
    static U tmp[EDGE];
    Parent par[BW];
    for(int t=0;t<5;t++){
        Slab& layer=slab[(now+t)%5];
        const int theta=t?cur[0].score+150:INF;
        int incumbent=(t>0 && t<4)?(support?-INF:cur[0].score+predict):INF;
        U win=~U(0),last=~U(0);
        r.parents+=n;int start_work=r.actual;
        queue.start();
        auto emit=[&](int i,int lo,int hi){
            const auto& x=*par[i].x;
            const auto& s=cur[i];
            int base=t==1?(s.first/100)*100:s.first;
            U shift=(U(s.digs)<<13)-(U(86*s.digs)<<99);
            r.emitted+=hi-lo;
            for(int j=lo;j<hi;j++){
                U e=x.edge[j];
                int cmd=t==0?100*command(e)+99:t==1?base+command(e):base;
                U v=(e&~first_mask)|cmd;
                if(x.after<0 && (e>>13&1))win=min(win,v+(U(s.digs)<<13));
                else if(t==4)last=min(last,v+shift);
                else queue.send(v+shift);
            }
        };
        for(int i=0;i<n;i++){
            const auto& s=cur[i];bool missing;
            Node& x=layer.lookup(s.board,s.held,missing);
            if(missing){
                build<4>(x,context(s,a,t),theta+86*s.digs,s,r,final_support && t==4?-INF:incumbent,t);
                r.fresh+=x.attempts;++r.newnodes;
            }else{
                assert(t!=4);
                if(x.after<0 && s.digs+1<a.g)reopen(x,a.holes[s.digs+1],r);
                if(x.pending!=INF && x.pending-86*s.digs<=incumbent)
                    complete(x,context(s,a,t),s,theta+86*s.digs,r);
            }
            x.last=now;r.work+=x.attempts;
            r.read=max(r.read,s.digs+1+(x.digs>0 && x.after>=0));
            par[i]={&x,68-x.n+x.hot};
            emit(i,0,x.hot);
            if(t==4){
                if(win!=~U(0))incumbent=-INF;
                else if(last!=~U(0))incumbent=score_of(last);
            }else{
                if(x.pending!=INF){queue.push(x.pending-86*s.digs,EDGE+1+i);result.wait++;}
                if(x.lower!=INF){queue.push(x.lower-86*s.digs,EDGE+1+BW+i);result.wait++;}
            }
        }
        if(t==4)result.fin+=r.actual-start_work;
        if(win!=~U(0)){
            auto w=unpack(win);
            if(log)log->record(t,1,&w);
            best=w.first;break;
        }
        if(t==4){
            for(int i=0;i<n;++i){
                auto& x=*par[i].x;
                if(x.lower!=INF && x.lower-86*cur[i].digs<=incumbent)
                    emit(i,par[i].cold,68);
            }
            if(final_support){
                int begin=r.actual;
                for(int i=0;i<n;i++){
                    auto& x=*par[i].x;
                    incumbent=last==~U(0)?INF:score_of(last);
                    if(x.pending!=INF && x.pending-86*cur[i].digs<=incumbent){
                        int start=x.hot;
                        auto k=context(cur[i],a,t);
                        if(incumbent==INF)complete(x,k,cur[i],INF,r);
                        else refine(x,cur[i],k,incumbent,result);
                        emit(i,start,x.hot);
                    }
                }
                result.fin+=r.actual-begin;
            }
            if(last==~U(0)){if(log)log->record(t,0,next);break;}
            auto w=unpack(last);
            if(log)log->record(t,1,&w);
            best=w.first;break;
        }
        int m=0;
        while(queue.top && m<BW){
            int b=queue.low(),k=0;
            ++result.buckets;
            do{
                int j=queue.detach(b);
                while(j){
                    int nxt=queue.link[j];
                    if(j<=EDGE)tmp[k++]=queue.values[j];
                    else{
                        int i=j-1-EDGE;
                        result.opened++;
                        if(i>=BW){
                            i-=BW;emit(i,par[i].cold,68);
                        }else{
                            auto& x=*par[i].x;
                            int start=x.hot;
                            if(support){
                                int end=((b+1)<<bits)-offset-1+predict;
                                refine(x,cur[i],context(cur[i],a,t),end,result);
                                if(x.pending!=INF){
                                    queue.push(x.pending-86*cur[i].digs,EDGE+1+i);
                                    ++result.wait;
                                }
                            }else complete(x,context(cur[i],a,t),cur[i],INF,r);
                            emit(i,start,x.hot);
                            result.late+=m>0;
                        }
                    }
                    j=nxt;
                }
#ifdef VERIFY
                assert(!queue.top || queue.low()>=b);
#endif
            }while(queue.top && queue.low()==b);
            if(k==0)continue;
            result.sorted+=k;
            if(k>1)sort(tmp,tmp+k);
            for(int j=0;j<k && m<BW;j++){
                if(j && (tmp[j]>>13)==(tmp[j-1]>>13))continue;
                next[m++]=unpack(tmp[j]);
            }
        }
        result.sent+=queue.n;result.kept+=m;
        if(log)log->record(t,m,next);
        if(!m)break;
        memcpy(cur,next,m*sizeof(Position));
        n=m;best=cur[0].first;
    }
    slab[now%5].clear();
    if(best>=0){
        r.cmd=best/100;r.backup=best%100;
        if(r.backup==99)r.backup=-1;
    }
    return result;
}
}
