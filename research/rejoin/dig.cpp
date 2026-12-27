// All possible digging landings from the root, scores use only public inputs.
#include "base.h"
int main(){
    ios::sync_with_stdio(false);
    readRules();
    Engine e;
    e.reverse=false;
    char a,b;
    int g,n,h;
    while(cin>>a>>b>>h>>g>>n){
        Pos s{{},9,6,int(types.find(b))};
        s.c.n=n;
        for(int j=0;j<n;j++)cin>>s.c.b[j];
        e.hole[6]=h;
        int cur=types.find(a);
        Motion v{s.c,g,h};
        e.each(s,cur,g,[&](Move m,const Pos& p,int ng){
            int grade=v.spawns(cur)&&v.spawns(m.p)?e.reachable(s,g,cur,m):1;
            if(grade)cout<<grade<<":"<<token(m)<<" ";
            assert(ng==max(3,g-1)&&p.d==7);
            return false;
        });
        cout<<"\n";
    }
}
