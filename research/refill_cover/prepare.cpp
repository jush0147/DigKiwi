#include "geom.hpp"
set<tuple<B,int,int>> queries;
set<pair<B,int>> seen;
void visit(int t,B b,int used,int old){
    if(t>=3 && !seen.emplace(b,used).second)return;
    int h=t==0?old/100:t==1?old/10%10:old%10;
    for(auto [p,x,m]:forms){
        if((t<3&&x!=h)||(used>>p&1)||(b&m))continue;
        queries.emplace(b,p,9-t);
        if(t<4)visit(t+1,collapse(b|m),used|1<<p,old);
    }
}
int main(){
    init();
    int old,ub;B b;
    while(cin>>b>>old>>ub)visit(0,b,0,old);
    for(auto [v,p,g]:queries)cout<<v<<" "<<p<<" "<<g<<"\n";
}
