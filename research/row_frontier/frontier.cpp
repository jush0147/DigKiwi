// Extends ../last_chance/solve.cpp. Fixed evaluation tapes only.
// Every negative answer is in a superset of player motion.
// Positive answers still need a discrete key replay with spawn and garbage.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <vector>
#include <string>
using namespace std;
using U=uint64_t;
constexpr unsigned full=1023;
constexpr int N=32;
struct Shape{int p,r,x,n;unsigned m[4];};
struct Move{Shape f;int y;};
vector<Shape> prep[7],dig[7][10];
#include "../last_chance/reverse.h"
int deep,shallow,reserve;
bool cacheFull,stockTest;
U unreachable;
int h[N],q[N],D,L,K;
struct Pattern{U cells; bool crosses; const Shape *form;};
vector<Pattern> masks[6][7][6][10];  // k,p,y+1,hole for dig, 0 for preparation
// Only cells in the tracked prefix matter for occupancy. Different shapes
// with equal masks may have different approach paths, so keep both.
void patterns(){
    for(int k=1;k<=K;k++)for(int p=0;p<7;p++)for(int y=-1;y<k;y++){
        for(int h=0;h<(y<0?10:1);h++){
            for(auto &f:y<0?dig[p][h]:prep[p]){
                U m=0;
                for(int i=(y<0);i<f.n&&y+i<k;i++)m|=U(f.m[i])<<(10*(y+i));
                masks[k][p][y+1][h].push_back({m,y+f.n>k||y<0,&f});
            }
        }
    }
}
Move path[N];
U nodes,maximum,solutions,stop;
U budget=0,work=0;
int omit[4];  // Optional, separately established historical successor.
bool excludeFirst;
struct Cut{};
struct Board{int n;unsigned row[4*N+20];};
struct Entry{U tag;};
vector<Entry> mem[6];
#ifdef SMALL
constexpr int bits[]={0,13,14,15,16,16};
#else
constexpr int bits[]={0,19,23,26,27,26};
#endif
U tries[6],hits[6],cuts[6],nprune;
U key(U m,int t,int d,int hold){
    return (((m<<5|t)<<5|d)<<3)|hold;
}
U hash1(int k,U x){return (x*0x9e3779b97f4a7c15ULL)>>(64-bits[k]);}
constexpr U mask(int k){return (1ULL<<(10*k))-1;}
// The zero-row game. Even arbitrary row contents cannot make O dig.
// This table uses exact remaining pieces and Hold but ignores all obstacles.
bool supply[N][N][7];
void load_supply(){
    for(int t=L;t>=0;t--)for(int d=D;d>=0;d--)for(int r=0;r<7;r++){
        bool win=d==D||(!stockTest && L-t>=D-d);
        if(!win&&stockTest&&t<L&&L-t>=D-d)for(int k=0;k<2;k++){
            int p=k?r:q[t],next=k?q[t]:r;
            if(supply[t+1][d][next]||(!dig[p][h[d]].empty()&&supply[t+1][d+1][next]))win=true;
        }
        supply[t][d][r]=win;
    }
}
// Clearing the last known row hands off to the zero-row game.
// A placement above a shorter losing prefix cannot repair it.
bool possible(U a,int k,int t,int d,int hold){
    if(!supply[t][d][hold])return false;
    if(!k||d==D)return true;
    const int s=L-t-(D-d);
    const U tag=key(a,t,d,hold);
    auto &b=mem[k][hash1(k,tag)];
    tries[k]++;
    if((b.tag>>1)==tag){hits[k]++;return b.tag&1;}
    if(++work>budget)throw Cut{};
    bool win=false;
    const int hole=h[d];
    int need=0;
    for(int i=0;i<k&&(a>>(10*i+hole)&1);++i)need+=10-__builtin_popcount((a>>(10*i))&full);
    if(need>4*s)goto done;
    if(k>=2&&!possible(a&mask(k-1),k-1,t,d,hold))goto done;
    for(int use=0;use<2;++use){
        if(use&&hold==q[t])break;
        int p=use?hold:q[t],left=use?q[t]:hold;
        // The entire preparation may lie in untracked rows.
        if(s&&possible(a,k,t+1,d,left)){win=true;break;}
        int top=s?k-1:-1;
        for(int j=1;j<=top;j++)if(!possible(a&mask(j),j,t+1,d,left))top=j-1;
        const U below=(a<<10)|(full^(1<<hole));
        for(int y=-1;y<=top;++y){
            if(!supply[t+1][d+(y<0)][left])continue;
            for(const auto &f:masks[k][p][y+1][y<0?hole:0]){
                if((a&f.cells)||(!f.crosses&&!(below&f.cells)))continue;
                U x=a|f.cells;
                int n=k;
                for(int z=k-1;z>=max(0,y);--z){
                    if(((x>>(10*z))&full)==full){
                        x=(x&mask(z))|((x>>10)&~mask(z));
                        --n;
                    }
                }
                if(possible(x,n,t+1,d+(y<0),left)){
                    if(k>=2){
                        unsigned rows[5];
                        for(int i=0;i<k;i++)rows[i]=(a>>(10*i))&full;
                        if(!reachable(rows,k,hole,*f.form,y,true))continue;
                    }
                    win=true;goto done;
                }
            }
        }
    }
done:
    b.tag=(tag<<1)|win;
    return win;
}
bool escape(const Board &prev,int d,Move v){
    if(prev.n>20)return true;
    if(reachable(prev.row,prev.n,h[d-(v.y<0)],v.f,v.y))return true;
    unreachable++;
    return false;
}
using Wide=__uint128_t;
vector<Wide> dead;
#ifdef SMALL
constexpr int deadBits=15;
#else
constexpr int deadBits=25;
#endif
U reuse=0, checked=0;
U stat[N][3];
void dfs(const Board &a,int t,int d,int hold,const Board *prev){
    if(++nodes>maximum)throw Cut{};
    stat[t][0]++;
    if(d==D){
        if(!escape(*prev,d,path[t-1]))return;
        cout<<"R";
        for(int i=0;i<t;i++){
            auto &v=path[i];
            cout<<' '<<v.f.p<<' '<<v.f.r<<' '<<v.f.x<<' '<<v.y;
        }
        cout<<'\n';
        if(++solutions>=stop)throw Cut{};
        return;
    }
    const int hole=h[d],s=L-t-(D-d);
    int need=0;
    for(int i=0;i<a.n&&(a.row[i]>>hole&1);i++)need+=10-__builtin_popcount(a.row[i]);
    if(need>4*s){nprune++;return;}
    const int levels=(s<=reserve?deep:shallow);
    U x=0;
    for(int k=1;k<=levels;k++){
        if(k<=a.n)x|=U(a.row[k-1])<<(10*(k-1));
        if((t||!excludeFirst)&&!possible(x,k,t,d,hold)){cuts[k]++;return;}
    }
    // Test the incoming move lazily, once the child survives the cheaper bounds.
    if(t&&!escape(*prev,d,path[t-1]))return;
    // Complete caps of at most eleven rows use 4+110+13 bits at most.
    // Store only an exhausted subtree with zero geometric solutions.
    Wide sig=(t*32+d)*8+hold;
    U bucket=0,base=solutions;
    stat[t][1]++;
    if(cacheFull&&a.n<=11){
        for(int i=0;i<a.n;i++)sig=(sig<<10)|a.row[i];
        sig=sig<<4|a.n;
        bucket=U((U(sig)^U(sig>>64)*0xcc9e2d51ULL)*0x9e3779b97f4a7c15ULL)>>(64-deadBits);
        if(dead[bucket]==sig+1){reuse++;return;}
    }
    checked++;stat[t][2]++;
    for(int use=0;use<2;++use){
        if(use&&hold==q[t])break;
        int p=use?hold:q[t],left=use?q[t]:hold;
        int top=s?a.n:-1;
        // If the unchanged prefix would already lose after spending this
        // piece, no preparation entirely above it needs enumeration.
        for(int k=1;(t||!excludeFirst)&&k<=levels&&k<=top;k++){
            if(!possible(x&mask(k),k,t+1,d,left))top=k-1;
        }
        for(int y=-1;y<=top;y++){
            if(!supply[t+1][d+(y<0)][left])continue;
            for(auto &f:y<0?dig[p][hole]:prep[p]){
                if(!t&&excludeFirst&&p==omit[0]&&f.r==omit[1]&&f.x==omit[2]&&y==omit[3])continue;
                bool support=y<0,ok=true;
                for(int j=(y<0);j<f.n;j++){
                    int i=y+j;
                    if(i<a.n&&(a.row[i]&f.m[j])){ok=false;break;}
                    unsigned below=i==0?(full^(1u<<hole)):i<=a.n?a.row[i-1]:0;
                    if(below&f.m[j])support=true;
                }
                if(!ok||!support)continue;
                Board b;
                b.n=0;
                for(int i=0;i<max(a.n,y+f.n);i++){
                    unsigned r=(i<a.n?a.row[i]:0);
                    if(i>=y&&i-y<f.n)r|=f.m[i-y];
                    if(r!=full)b.row[b.n++]=r;
                }
                path[t]={f,y};
                dfs(b,t+1,d+(y<0),left,&a);
                if(!t)cout<<"F "<<p<<" "<<f.r<<" "<<f.x<<" "<<y<<" "<<nodes<<" "<<work<<" "<<solutions<<endl;
            }
        }
    }
    if(cacheFull&&a.n<=11&&solutions==base)dead[bucket]=sig+1;
}
int main(int argc,char **argv){
    // k for high slack, k for low slack, switch point, cache, supply,
    // full and projected limits, witness limit, optional move handled separately.
    assert(argc==9||argc==13);
    shallow=stoi(argv[1]);deep=stoi(argv[2]);reserve=stoi(argv[3]);
    cacheFull=stoi(argv[4]);stockTest=stoi(argv[5]);
    maximum=stoull(argv[6]);budget=stoull(argv[7]);stop=stoull(argv[8]);
    excludeFirst=(argc==13);
    if(excludeFirst)for(int i=0;i<4;i++)omit[i]=stoi(argv[9+i]);
    setup();
    K=max(shallow,deep);
    assert(min(shallow,deep)>=0&&K<=5);
    for(int i=0;i<162;i++){
        Shape f{};cin>>f.p>>f.r>>f.x>>f.n;
        assert(cin&&f.p>=0&&f.p<7&&f.r>=0&&f.r<4&&f.n>=1&&f.n<=4);
        for(int j=0;j<f.n;j++){cin>>f.m[j];assert(f.m[j]&&f.m[j]<full);}
        prep[f.p].push_back(f);
        if(__builtin_popcount(f.m[0])==1)dig[f.p][__builtin_ctz(f.m[0])].push_back(f);
    }
    patterns();
    string id;
    while(cin>>id>>L>>D){
        int hold;
        Board a;
        cin>>hold>>a.n;
        assert(a.n>=0&&a.n<=20&&L<N&&D<=L&&D>0&&hold>=0&&hold<7);
        for(int i=0;i<a.n;i++){cin>>a.row[i];assert(a.row[i]<full);}
        for(int i=0;i<D;i++){cin>>h[i];assert(0<=h[i]&&h[i]<10&&(!i||h[i]!=h[i-1]));}
        for(int i=0;i<L;i++){cin>>q[i];assert(0<=q[i]&&q[i]<7);}
        assert(cin);
        for(int k=1;k<=K;k++)mem[k].assign(1<<bits[k],{~U(1)});
        if(cacheFull)dead.assign(1<<deadBits,0);
        load_supply();
        work=checked=reuse=0;
        for(auto &v:stat)fill_n(v,3,0);
        nodes=solutions=nprune=unreachable=0;
        fill_n(tries,6,0);fill_n(hits,6,0);fill_n(cuts,6,0);
        cout<<"B "<<id<<endl;
        if(excludeFirst)cout<<"X "<<omit[0]<<" "<<omit[1]<<" "<<omit[2]<<" "<<omit[3]<<endl;
        bool complete=true;
        try{dfs(a,0,0,hold,nullptr);}catch(Cut&){complete=false;}
        for(int i=0;i<L;i++)if(stat[i][0])
            cout<<"T "<<i<<" "<<stat[i][0]<<" "<<stat[i][1]<<" "<<stat[i][2]<<'\n';
        cout<<"M "<<checked<<" "<<reuse<<" "<<work<<'\n';
        cout<<"E "<<id<<" "<<nodes<<" "<<solutions<<" "<<complete<<" "<<nprune<<" "<<unreachable;
        for(int i=1;i<=K;i++)cout<<" "<<cuts[i]<<" "<<tries[i]-hits[i];
        cout<<endl;
    }
}
