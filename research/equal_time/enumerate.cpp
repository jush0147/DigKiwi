// Complete the next dig on the last lock of a given source string.
// Only use public pieces and the exposed hole. Keep one constructive route
// per complete endpoint and the number of paths to it.
#include "base.h"
using Key=tuple<int,int,int,array<uint16_t,32>>;
struct Receipt{
    unsigned count=0;
    string first;
};
struct Clocked:Engine {
    string src;
    map<Key,Receipt> exits;
    int begin;
    void dfs(const Pos& s,int g){
        if(dead(s))return;
        int cur=types.find(src[s.t-begin]);
        each(s,cur,g,[&](Move m,const Pos& n,int ng){
            bool final=n.t==10;
            if(final!=(n.d==7))return false;
            if(!final && dead(n))return false;
            if(reachable(s,g,cur,m)!=2)return false;
            if(!final)dfs(n,ng);
            else{
                auto& a=exits[{n.h,ng,n.c.n,n.c.b}];
                if(a.count++==0){
                    for(int j=begin;j<10;j++)a.first+=" "+token(path[j]);
                }
            }
            return false;
        });
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int h,g,n;
    char held;
    string supply;
    while(cin>>h>>held>>supply>>g>>n){
        int t=10-int(supply.size());
        assert(t>=4&&t<10);
        Pos s{{},t,6,int(types.find(held))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        Clocked solver;
        solver.begin=t;
        solver.reverse=argc==1;
        solver.src=supply;
        solver.hole[6]=h;
        solver.dfs(s,g);
        cout<<"@ "<<solver.exits.size()<<"\n";
        for(auto& [key,a]:solver.exits){
            auto& [p,height,k,b]=key;
            cout<<types[p]<<" "<<height<<" "<<a.count<<a.first<<" |";
            for(int j=0;j<k;j++)cout<<" "<<b[j];
            cout<<"\n";
        }
    }
}
