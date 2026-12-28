#include "geom.hpp"
#include <sstream>
using Edge=pair<int,B>;
using Steps=array<vector<Edge>,6>;
unordered_map<B,Steps> arcs;
const Steps emptySteps;
const Steps &get(B b,int g){
    auto it=arcs.find(b*16+g);
    return it==arcs.end()?emptySteps:it->second;
}
void read_table(){
    ifstream f("target/legal");
    for(string line;getline(f,line);){
        istringstream in(line);
        B b,v;int p,g,m;
        in>>b>>p>>g;
        auto &lst=arcs[16*b+g][p];
        while(in>>m>>v)lst.emplace_back(m,v);
    }
}
unordered_map<B,M> pairs;
M follow(B b,int i,int j){
    if(i==6||j==6)return 0;
    auto [it,added]=pairs.try_emplace(b*64+i*8+j);
    if(added){
        M cover=0;
        for(auto [xs,v]:get(b,6)[i]){
            int mask=0;
            for(auto [ys,w]:get(v,5)[j])mask|=ys;
            for(int x=0;x<10;++x)if(xs>>x&1)
                cover|=row(x)&(M(mask)<<(x*10));
        }
        it->second=cover;
    }
    return it->second;
}
struct Path{B v1,v2,v3;};
using Paths=array<vector<Path>,343>;
void expand(Paths &path,B b,int old){
    int h=old/100,j=old/10%10,k=old%10;
    for(int a=0;a<6;++a)for(auto [u,v1]:get(b,9)[a])if(u>>h&1)
    for(int d=0;d<6;++d)if(d!=a)for(auto [v,v2]:get(v1,8)[d])if(v>>j&1)
    for(int e=0;e<6;++e)if(e!=d&&e!=a)for(auto [w,v3]:get(v2,7)[e])if(w>>k&1)
        path[a*49+d*7+e].push_back({v1,v2,v3});
}
struct Bag{
    string s;
    int pick[8],keep[8],r,l;
    Bag(string str):s(str){
        int w[7];
        for(int i=0;i<7;++i)w[i]=(P+"O").find(s[i]);
        for(int m=0;m<8;++m){
            int t=w[0],code=0;
            for(int i=1;i<=3;++i){
                int p=w[i];
                if(m>>(i-1)&1)swap(p,t);
                code=code*7+p;
            }
            pick[m]=code;keep[m]=t;
        }
        r=w[4];l=w[5];
    }
};
M reach(B b,int t,int r,int l){
    return follow(b,t,r)|follow(b,t,l)|follow(b,r,t)|follow(b,r,l);
}
int main(){
    read_table();
    vector<Bag> bags;
    string s="IJLOSTZ";
    do{if(s[0]<s[1])bags.emplace_back(s);}while(next_permutation(s.begin(),s.end()));
    assert(bags.size()==2520);
    B b;int old,ub;
    uint64_t hist[82]={};
    int best=0;
    while(cin>>b>>old>>ub){
        Paths path;
        expand(path,b,old);
        M target=need(old%10);
        for(auto &bag:bags){
            M cover=0;
            int fixed=0;
            for(int m=0;m<8;++m)for(auto v:path[bag.pick[m]]){
                M now=reach(v.v3,bag.keep[m],bag.r,bag.l)&target;
                cover|=now;
                fixed=max(fixed,bc(now));
            }
            int n=bc(cover);
            assert(n<=ub);
            hist[n]++;
            if(n>best){
                best=n;
                cerr<<"best "<<best<<" "<<b<<" "<<old<<" "<<bag.s<<" "<<fixed<<"\n";
            }
            if(n>=73)cout<<b<<" "<<old<<" "<<bag.s<<" "<<n<<" "<<fixed<<"\n";
        }
    }
    for(int i=0;i<=81;++i)if(hist[i])cerr<<i<<" "<<hist[i]<<"\n";
}
