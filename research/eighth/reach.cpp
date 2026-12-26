// A feasibility decision for exactly one further dig within a deadline.
// Use countdown ("10-left") in place of the lock index in Engine::each.
#include "base.h"
struct Reach:Engine {
    int level=2;
    string supply;
    array<Move,10> result{};
    int end=0;
    unordered_set<State,Hash> failed;
    bool visit(const Pos& s,int g){
        if(dead(s))return false;
        if(s.t<=7&&!failed.insert({s.c,s.t,g,s.h,0}).second)return false;
        work.states++;
        int now=types.find(supply[supply.size()-(10-s.t)]);
        bool won=each(s,now,g,[&](Move m,const Pos& n,int ng){
            if(n.d==6&&!visit(n,ng))return false;
            // Only ask for movement along a geometrically winning suffix.
            // A shifted spawn outside the deployment model is not a witness.
            // For the upper bound, allow the whole edge in that case.
            Motion pos{s.c,g,hole[6]};
            if(!pos.spawns(now)||!pos.spawns(m.p)){
                if(level==2)return false;
            }else if(reachable(s,g,now,m)<level)return false;
            if(n.d==7)end=n.t;
            result[s.t]=m;
            return true;
        });
        if(won&&s.t<=7)failed.erase({s.c,s.t,g,s.h,0});
        return won;
    }
};
#ifndef LIB_REACH
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int h,g,level,n;
    char held;
    string supply;
    while(cin>>level>>h>>held>>supply>>g>>n){
        int t=10-int(supply.size());
        assert(t>=0&&t<10);
        Pos s{{},t,6,int(types.find(held))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        Reach test;
        test.level=level;
        test.reverse=argc==1;
        test.supply=supply;
        test.hole[6]=h;
        bool ok=test.visit(s,g);
        cout<<ok<<" "<<test.work.states;
        if(ok)for(int i=t;i<test.end;i++)cout<<" "<<token(test.result[i]);
        cout<<"\n";
    }
}
#endif
