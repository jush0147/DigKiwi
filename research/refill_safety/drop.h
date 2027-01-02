using namespace std;
using B=uint64_t;
using W=__uint128_t;
const string alphabet="IJLOSTZ";
constexpr int full=1023, O=3, T=5;
struct Move{B m; int x;};
vector<Move> ds[7], forms[7];
B block(B b){return b|b>>10|b>>20|b>>30|b>>40|b>>50;}
void init(int p,B m,int x){
    forms[p].push_back({m,int(block(m)&full)});
    if(x>=0)ds[p].push_back({m>>10,x});
}
B clear(B b){
    B out=0;
    for(int i=0;b;i+=10,b>>=10){
        if((b&full)==full){i-=10;continue;}
        out|=(b&full)<<i;
    }
    return out;
}
int masks(B b,int p){
    int out=0;
    B sh=block(b);
    for(auto [m,x]:ds[p])if(!(m&sh))out|=1<<x;
    return out;
}
W end2(B b,int k,int u,int forbid){
    W out=0;
    B sh=block(b);
    for(auto [m,x]:ds[k])if(x!=forbid && !(m&sh)){
        out|=W(masks(clear(b|m),u)&~(1<<x))<<(10*x);
    }
    return out;
}
vector<B> zs(B b,int p,int lim){
    vector<B>res;
    for(auto [m,x]:forms[p]){
        int i=0;
        while((block(b>>i)&x)!=0)i+=10;
        if(i>lim-10||m>>(lim-i))continue;
        B v=b|(m<<i);
        if(clear(v)==v)res.push_back(v);
    }
    return res;
}
