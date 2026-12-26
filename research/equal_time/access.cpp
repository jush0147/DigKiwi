// Score a fixed exit by the best two-hole continuation in the visible queue.
// The caller does not execute this lookahead. Search only one preparation.
#include "base.h"
struct NextTwo:Engine {
    string src;
    bool possible(const Pos& s,int g,int done,int goal,int used,int prep){
        if(done==goal)return true;
        if(done+used>=int(src.size()))return false;
        int cur=types.find(src[done+used]);
        // Engine::each takes its prep allowance from an old joint deadline.
        // Set its local clock separately for each dig, without refreshing prep.
        Pos u{s.c,(done?9:7)-(prep-used),5+done,s.h};
        if(dead(u))return false;
        return each(u,cur,g,[&](Move m,const Pos& n,int ng){
            int dig=n.d-u.d;
            if(!possible(n,ng,done+dig,goal,used+1-dig,prep))return false;
            return reachable(u,g,cur,m)==2;
        });
    }
    int grade(const Pos& s,int g){
        for(int goal:{2,1})for(int prep:{0,1})
            if(possible(s,g,0,goal,0,prep))return 2*goal-prep;
        return 0;
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int a,b,g,n;
    char held;
    string supply;
    while(cin>>a>>b>>held>>supply>>g>>n){
        assert(supply.size()>=2&&g>=3);
        Pos s{{},0,0,int(types.find(held))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        NextTwo test;
        test.reverse=argc==1;
        test.hole[5]=a;
        test.hole[6]=b;
        test.src=supply;
        cout<<test.grade(s,g)<<"\n";
    }
}
