// Oracle cut diagnostic only. All post-refill non-root requests count,
// even if already cached. Neither the interval nor the cutoff guides play.
#include "../rolling_graph/graph.hpp"
#include "interval.hpp"
#include "archive.hpp"
struct Counts {
    long long all=0,must=0,legal=0,equal=0,fixed=0,coarse=0,fast=0,sharp=0,real=0,sure=0;
    void add_from(const Position& s,const Key& k,int cut){
        int h[10]{},z=0;
        for(U a=s.board;a;a>>=10){
            ++z;
            for(int i=0;i<10;i++)if(a>>i&1)h[i]=z;
        }
        for(int sw=0;sw<=1;sw++){
            int p=sw?(k.hold==7?k.extra:k.hold):k.cur;
            if(sw && p==k.cur && k.hold!=7)continue;
            int held=sw?k.cur:k.hold;
            int delta=holdcost[held]-holdcost[s.held];
            const auto mask=graph::exceptions(s.board,p,k.h);
            for(int j=0;j<int(anypos[p].size());++j){
                ++all;
                if(mask>>j&1){++must;continue;}
                auto& tile=anypos[p][j];
                int lo=0,hi=0,quick=0;
                int base=s.score+delta;
                coarse+=base-4-10*graph::envelope[p]<=cut;
                bool ok=interval::range(h,tile,k.h,lo,hi,quick);
                Position v;
                bool valid=add(s,k.h,held,0,tile,v);
                assert(valid==ok);
                if(!valid){
                    // The fast filter does not reject by height. Recompute
                    // just its numeric value using the algebraic expression.
                    int y=0,nz=0,nh=0,wall=0,pieces=0;
                    int low[10];fill_n(low,10,4);
                    for(Mask m=tile.m;m;m>>=10,++nz){
                        nh+=(m>>k.h)&1;wall+=(m&1)+((m>>9)&1);
                        for(int x=0;x<10;x++)if(m>>x&1){
                            low[x]=min(low[x],nz);y=max(y,h[x]-nz);
                        }
                    }
                    assert(y+nz>8);
                    for(int x=0;x<10;x++)pieces+=low[x]<4 && h[x]<y+low[x];
                    quick=-4-10*graph::gain(tile.m)+7*(y+nz-z)+50*pieces+24*nh+5*wall;
                }
                fast+=base+quick<=cut;
                if(!valid)continue;
                assert(v.digs==s.digs);
                int actual=v.score+blocked(v,k.h)-86*v.digs;
                assert(base+lo<=actual && actual<=base+hi);
                ++legal;equal+=quick==lo;fixed+=lo==hi;
                sharp+=base+lo<=cut;
                real+=actual<=cut;
                sure+=base+hi<=cut;
            }
        }
    }
    void print(int game,int t){
        assert(sure<=real && real<=sharp && sharp<=fast && fast<=coarse && coarse<=all-must);
        cout<<game<<','<<t+1<<','<<all<<','<<must<<','<<legal<<','<<equal<<','<<fixed<<','
            <<coarse<<','<<fast<<','<<sharp<<','<<real<<','<<sure<<'\n';
    }
};
int main(){
    setup();graph::prepare();load_trials(320);
    assert(::data.size()==320);
    cout<<"game,depth,total,exceptions,legal,equal,fixed,coarse,fast,sharp,real,sure\n";
    int game=0,events=0;
    for(auto& tasks : ::data){
        ++game;graph::fresh();
        Counts c[5];
        for(auto& q:tasks){
            Profile l;
            auto r=graph::run<4>(q.a,150,&l);
            assert(r.cmd==q.cmd && r.backup==q.bak && r.work==q.work && r.read==q.read);
            if(!q.event)continue;
            ++events;
            long long attempts=0;
            for(int t=1;t<5;t++)if(l.used[t]){
                int m=l.n[t];
                int cut=m==(t==4?1:graph::BW)?l.kept[t][m-1].score:INF;
                long long before=c[t].all;
                for(int i=0;i<l.n[t-1];++i){
                    auto& s=l.kept[t-1][i];
                    c[t].add_from(s,context(s,q.a,t),cut);
                }
                attempts+=c[t].all-before;
            }
            assert(attempts<r.work && attempts+68>=r.work);
        }
        for(int t=1;t<5;t++)c[t].print(game,t);
    }
    assert(events==14948);
}
