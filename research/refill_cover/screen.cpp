#include "geom.hpp"
array<vector<State>,1000> terminal;
vector<int> touched;
unordered_map<B,M> memo;
M optimistic(B b,int used){
    B key=b*64+used;
    auto [it,ok]=memo.try_emplace(key);
    if(ok){
        M s=0;
        for(auto [p,x,m]:forms)if(!(used>>p&1)&&!(m&b)){
            B n=collapse(b|m);
            int ymask=0;
            for(auto [q,y,w]:forms)if(p!=q&&!(used>>q&1)&&!(n&w)&&x!=y)ymask|=1<<y;
            s|=M(ymask)<<(10*x);
        }
        it->second=s;
    }
    return it->second;
}
void visit(int t,B b,int used,int old,int prev){
    if(t==3){
        if(terminal[old].empty())touched.push_back(old);
        terminal[old].push_back({b,used});
        return;
    }
    for(auto [p,x,m]:forms){
        if((prev&~(1<<x)) && !(used>>p&1) && !(b&m))
            visit(t+1,collapse(b|m),used|1<<p,10*old+x,1<<x);
    }
}
int main(){
    init();
    auto roots=inputs();
    uint64_t rows=0,single=0,both=0;
    array<int,82>hist{};
    int best=0;
    for(auto [b,prev]:roots){
        visit(0,b,0,0,prev);
        for(int old:touched){
            ++rows;
            int h=old%10;
            auto &list=terminal[old];
            B common=F;
            for(auto z:list)common&=z.b;
            if(!(common&~(1<<h))){
                ++single;
                M possible=0;
                for(auto z:list)possible|=optimistic(z.b,z.used);
                int n=bc(possible&need(h));
                hist[n]++;
                if(n>best){cerr<<"best "<<n<<" "<<b<<" "<<old<<"\n";best=n;}
                if(n==81)++both;
                if(n>=73)cout<<b<<" "<<old<<" "<<n<<"\n";
            }
            list.clear();
        }
        touched.clear();
    }
    cerr<<"roots "<<roots.size()<<" live "<<rows<<" common "<<single<<" full "<<both<<" cache "<<memo.size()<<"\n";
    for(int i=70;i<=81;++i)cerr<<i<<" "<<hist[i]<<"\n";
}
