// Geometry only. The O is a preparation and all later locks must dig.
// Check actual ordered motion per surviving path outside this program.
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
using Bits=uint32_t;
constexpr int N=12, full=1023;
using Cap=array<uint16_t,N>;
using Indices=array<unsigned char,N>;
struct Shape{int p,r,x,n,m[4];};
vector<Shape> digs[7][10];
struct Root{
    int game,t,D,h[6],q[6],pool,n,x[30],y[30];
    Cap a;
};
struct Layer{
    Bits touch[10],owner[9];
};
struct Stats{
    uint64_t nodes=0,tests=0,paths=0,weighted=0;
    uint64_t shared=0,splits=0,atStart=0;
};
struct Search{
    const Root &z;
    Stats &s;
    bool emit;
    Shape path[6];
    Layer row[N+1]{};
    Bits active=0;
    uint64_t fingerprint=0;

    template<bool shared> void compact(Cap &a,Indices *ix=nullptr){
        int j=0;
        for(int i=0;i<N;i++)if(a[i]!=full){
            a[j]=a[i];
            if constexpr(shared)(*ix)[j]=(*ix)[i];
            ++j;
        }
        for(;j<N;j++){
            a[j]=0;
            if constexpr(shared)(*ix)[j]=N;
        }
    }
    Cap overlay(Cap a,int i,const Indices &ix){
        for(int j=0;j<N;j++)
            if(ix[j]==z.y[i]||ix[j]==z.y[i]+1)a[j]|=3<<z.x[i];
        compact<false>(a);
        return a;
    }
    void record(Bits set,int d,int mask,int split){
        while(set){
            int i=__builtin_ctz(set);
            set&=set-1;
            s.paths++;
            s.weighted+=__builtin_popcount(mask);
            fingerprint+=uint64_t((d*128+mask)*32+i);
            if(!emit)continue;
            cout<<z.game<<' '<<z.t<<' '<<z.x[i]<<' '<<z.y[i]<<' '<<d<<' '<<mask<<' '<<split;
            for(int j=0;j<d;j++)cout<<' '<<path[j].p<<'/'<<path[j].r<<'/'<<path[j].x<<"/-1";
            cout<<'\n';
        }
    }
    template<bool shared>
    void dfs(Cap a,Indices ix,Bits set,int d,int r,int mask,int split){
        s.nodes++;
        if constexpr(shared)s.shared++;
        if(d>=5)record(set,d,mask,split);
        if(d>=z.D||d>=6)return;
        int h=z.h[d];
        if(a[0]>>h&1)return;
        Bits choices=1<<r;
        choices|=d==5?z.pool:1<<z.q[d+1];
        while(choices){
            int p=__builtin_ctz(choices);
            choices&=choices-1;
            int next=d==5?0:p==r?z.q[d+1]:r;
            int letters=d==5&&p!=r?1<<p:mask;
            for(const auto &f:digs[p][h]){
                s.tests++;
                Cap b=a;
                Bits live=set,separate=0;
                bool cleared=false;
                for(int j=1;j<f.n;j++){
                    const int k=j-1;
                    if(b[k]&f.m[j]){live=0;break;}
                    b[k]|=f.m[j];
                    cleared|=b[k]==full;
                    if constexpr(shared){
                        auto &layer=row[ix[k]];
                        for(int v=f.m[j];v;v&=v-1)live&=~layer.touch[__builtin_ctz(v)];
                        const int gap=full^b[k];
                        if(gap && gap==(3<<__builtin_ctz(gap)))
                            separate|=layer.owner[__builtin_ctz(gap)];
                    }
                }
                if(!live)continue;
                if(emit)path[d]=f;
                if constexpr(shared){
                    // Split only after collision testing the entire piece.
                    separate&=live;
                    live^=separate;
                    for(Bits v=separate;v;v&=v-1){
                        int i=__builtin_ctz(v);
                        ++s.splits;
                        dfs<false>(overlay(b,i,ix),{},1u<<i,d+1,next,letters,d+1);
                    }
                }
                if(live){
                    auto order=ix;
                    if(cleared)compact<shared>(b,&order);
                    dfs<shared>(b,order,live,d+1,next,letters,split);
                }
            }
        }
    }
    template<bool shared> void run(){
        Indices ix{};
        for(int j=0;j<N;j++)ix[j]=j;
        for(int i=0;i<z.n;i++){
            int x=z.x[i],y=z.y[i],m=3<<x;
            bool now=(z.a[y]|m)==full||(z.a[y+1]|m)==full;
            if(!shared||now){
                if(now)s.atStart++;
                Cap a=z.a;
                a[y]|=m;
                a[y+1]|=m;
                if(now)compact<false>(a);
                dfs<false>(a,{},1u<<i,0,z.q[0],z.pool,now?0:-1);
            }else{
                active|=1u<<i;
                for(int j=y;j<=y+1;j++){
                    assert(!row[j].owner[x]);
                    row[j].owner[x]=1u<<i;
                    row[j].touch[x]|=1u<<i;
                    row[j].touch[x+1]|=1u<<i;
                }
            }
        }
        if constexpr(shared)if(active)dfs<true>(z.a,ix,active,0,z.q[0],z.pool,-1);
    }
};

int main(int argc,char **argv){
    assert(argc==3);
    int mode=stoi(argv[1]),repeat=stoi(argv[2]);
    assert((mode==0||mode==1)&&repeat>=0);
    for(int i=0;i<162;i++){
        Shape f{};cin>>f.p>>f.r>>f.x>>f.n;
        for(int j=0;j<f.n;j++)cin>>f.m[j];
        if(__builtin_popcount(f.m[0])==1)digs[f.p][__builtin_ctz(f.m[0])].push_back(f);
    }
    vector<Root> roots;
    Root z{};
    while(cin>>z.game>>z.t>>z.D){
        assert(z.D==5||z.D==6);
        for(int j=0;j<z.D;j++)cin>>z.h[j];
        int n;cin>>n;
        assert(0<=n&&n+2<=N);
        z.a.fill(0);
        for(int j=0;j<n;j++)cin>>z.a[j];
        for(auto &p:z.q)cin>>p;
        cin>>z.pool>>z.n;
        assert(0<z.n&&z.n<=30);
        for(int j=0;j<z.n;j++){
            int &x=z.x[j],&y=z.y[j];
            cin>>x>>y;
            assert(0<=x&&x<9&&0<=y&&y<=n);
            int m=3<<x;
            assert(!(m&(z.a[y]|z.a[y+1])));
            assert(!y||(m&z.a[y-1]));
        }
        assert(cin);
        roots.push_back(z);
    }
    assert(roots.size()==1409);
    for(int rep=0;rep<max(1,repeat);rep++){
        Stats s{};
        uint64_t sum=0;
        auto start=chrono::steady_clock::now();
        for(auto &root:roots){
            Search job{root,s,!repeat,{}};
            if(mode)job.run<true>();else job.run<false>();
            sum+=job.fingerprint;
        }
        if(repeat)cout<<chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-start).count()<<' '<<sum<<'\n';
        else cerr<<s.nodes<<' '<<s.tests<<' '<<s.paths<<' '<<s.weighted<<' '<<s.shared<<' '<<s.splits<<' '<<s.atStart<<' '<<sum<<'\n';
    }
}
