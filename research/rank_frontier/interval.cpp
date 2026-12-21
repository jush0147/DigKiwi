// Full comparison with direct drops on all static boards of height <=2.
#include "../rolling_graph/graph.hpp"
#include "interval.hpp"
static int cost(U b,int h){
    int v=0,below=ROW;
    for(;b;b>>=10){
        int r=b&ROW;
        v+=7+rowcost[r]+50*__builtin_popcount(r&~below);
        if((r>>h)&1)v+=56-4*__builtin_popcount(r);
        below=r;
    }
    return v;
}
struct Sample {Position s;int prev[10];};
int main(){
    setup();graph::prepare();
    long long boards=0,sky=0,tests=0,feasible=0,legal=0,tight=0,fixed=0,largest=0,gap=0;
    int witness[8]{};
    #pragma omp parallel for schedule(dynamic,16) num_threads(4) reduction(+:boards,sky,tests,feasible,legal,tight,fixed) reduction(max:largest,gap)
    for(int top=0;top<ROW;top++){
        for(int bottom=0;bottom<ROW;bottom++){
            if(top&bottom)continue; // mandatory bottom cells
            ++sky;
            int height[10];
            for(int i=0;i<10;i++)height[i]=(top>>i&1)?2:(bottom>>i&1);
            vector<Sample> cases;
            for(int subset=top;;subset=(subset-1)&top){
                int first=bottom|subset;
                if(first!=ROW){
                    U b=(top<<10)|first;
                    Sample a{{b,top?2:int(first>0),7,0,0,0},{}};
                    for(int h=0;h<10;h++)a.prev[h]=cost(b,h);
                    cases.push_back(a);
                }
                if(!subset)break;
            }
            boards+=cases.size();
            for(int p=0;p<7;p++)for(const Tile& tile:anypos[p])for(int h=0;h<10;h++){
                ++tests;
                int lo=0,hi=0,fast=0;
                bool ok=interval::range(height,tile,h,lo,hi,fast);
                int a=INF,b=-INF,arow=0,brow=0;
                for(const auto& u:cases){
                    Position child;
                    assert(add(u.s,h,7,0,tile,child));
                    if(child.digs || __builtin_popcountll(child.board)!=4+__builtin_popcountll(u.s.board))continue;
                    ++legal;
                    int d=child.score+blocked(child,h)-u.prev[h];
                    if(d<a){a=d;arow=u.s.board;}
                    if(d>b){b=d;brow=u.s.board;}
                }
                assert(ok==(a!=INF));
                if(!ok)continue;
                assert(a==lo && b==hi);
                ++feasible;
                tight+=fast==lo;fixed+=lo==hi;
                largest=max(largest,1LL*b-a);
                gap=max(gap,1LL*a-fast);
                if(b-a>=40 && a-fast>0){
                    #pragma omp critical
                    {
                        if(!witness[0] || top<witness[0]){
                            int w[]={top,arow,brow,p,tile.r,tile.x,h,fast};
                            copy_n(w,8,witness);
                        }
                    }
                }
            }
        }
    }
    assert(boards==1023*1023 && sky==59049-2);
    cout<<"boards "<<boards<<" skylines "<<sky<<" tests "<<tests<<" feasible "<<feasible
        <<" legal drops "<<legal<<" fast tight "<<tight<<" fixed "<<fixed
        <<" widest "<<largest<<" largest improvement "<<gap<<'\n';
    if(witness[0]){
        auto [top,arow,brow,p,r,x,h,fast]=witness;
        cout<<"example "<<pc[p]<<" r "<<r<<" x "<<x<<" h "<<h<<" fast "<<fast<<'\n';
        for(int u:{arow,brow})for(auto& tile:anypos[p])if(tile.r==r && tile.x==x){
            Position v;
            assert(add({U(u),2,7,0,0,0},h,7,0,tile,v));
            cout<<"top "<<top<<" bottom "<<(u&ROW)<<" delta "<<cost(v.board,h)-cost(u,h)<<'\n';
        }
    }
}
