// Given an absolute benchmark, could ANY fresh bag suffice? All unknown
// draws here are within the same bag. This is an existence test only.
#include "base.h"
struct Bags:Engine {
    string rest;
    int level;
    array<Move,10> answer{};
    int end;
    unordered_set<State,Hash> failed;
    bool dfs(const Pos& s,int g,int mask,int first){
        if(dead(s))return false;
        // Before the boundary: ordinary queue & Hold. After it: one free
        // multiset (seven distinct plus a possible duplicate, the old Hold).
        State key{s.c,s.t,g,s.h,mask};
        if(s.t<8&&!failed.insert(key).second)return false;
        int left=10-s.t;
        bool fresh=s.t>=first;
        auto search=[&](int p,unsigned remaining,int bonus){
            Pos q=s;
            if(fresh)q.h=p;
            return each(q,p,g,[&](Move m,Pos n,int ng){
                if(fresh)n.h=bonus;
                if(n.d==6&&!dfs(n,ng,remaining,first))return false;
                // For the constructive side require all possible spawns when
                // using the multiset. The choice of queue is reconstructed later.
                Motion pos{s.c,g,hole[6]};
                bool can=pos.spawns(p)&&pos.spawns(m.p);
                if(fresh)for(int j=0;j<7;j++)can&=pos.spawns(j);
                if(!can){
                    if(level==2)return false;
                }else {
                    // A fresh draw might require Hold. Reserve one input.
                    int now=fresh?(p+1)%7:p;
                    if(reachable(s,g,now,m)<level)return false;
                }
                if(n.d==7)end=n.t;
                answer[s.t]=m;
                return true;
            });
        };
        bool ok=false;
        if(!fresh)ok=search(types.find(rest[rest.size()-(first-s.t)]),mask,0);
        else{
            int choices=mask|(s.h==7?0:1<<s.h);
            for(int a=choices;a;a&=a-1){
                int p=countr_zero(unsigned(a));
                if(search(p,p==s.h?mask:mask^(1<<p),p==s.h?7:s.h)){ok=true;break;}
            }
        }
        if(ok&&left>2)failed.erase(key);
        return ok;
    }
};
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int level,h,g,n,k;
    char held;
    string rest;
    while(cin>>level>>h>>held>>rest>>g>>n){
        if(rest=="-")rest="";
        Pos root{{},0,6,int(types.find(held))};
        root.c.n=n;
        for(int j=0;j<n;j++)cin>>root.c.b[j];
        cin>>k; // number of fresh draws through absolute benchmark
        assert(k>0&&k<=7);
        Bags b;
        b.level=level;
        b.hole[6]=h;
        b.rest=rest;
        root.t=10-k-int(rest.size());
        bool ok=b.dfs(root,g,127,10-k);
        cout<<ok<<" "<<b.work.states;
        if(ok)for(int i=root.t;i<b.end;i++)cout<<" "<<token(b.answer[i]);
        cout<<"\n"<<flush;
    }
}
