// Can all still-attainable four-in-six deadlines share a continuation?
#include "base.h"
struct Joint {
    Engine e[6];
    Move path[6];
    int due[7],target,level,stop;
    string holes,q;
    bool search(const Cap& c,int g,int t,int d,int hold){
        if(d<due[t])return false;
        if(d==target){stop=t;return true;}
        int slack=6;
        for(int u=t+1;u<=6;u++)if(due[u]>d)slack=min(slack,u-t-(due[u]-d));
        if(slack<0)return false;
        assert(slack<=2&&t<6);
        int cur=types.find(q[t]);
        auto& w=e[t];
        int x=w.hole[6]=holes[d]-'0';
        Pos s{c,9-slack,6,hold};
        if(w.dead(s))return false;
        return w.each(s,cur,g,[&](Move m,const Pos& a,int ng){
            path[t]=m;
            if(!search(a.c,ng,t+1,d+a.d-6,a.h))return false;
            Motion v{c,g,x};
            if(!v.spawns(cur)||!v.spawns(m.p))return level==1;
            return w.reachable(s,g,cur,m)>=level;
        });
    }
    void run(){
        for(auto& w:e)w.reverse=false;
        int g;
        char hold;
        Cap c;
        while(cin>>holes>>q>>hold>>g>>c.n){
            c.b.fill(0);
            for(int j=0;j<c.n;j++)cin>>c.b[j];
            for(auto& x:due)cin>>x;
            target=due[6];
            assert(cin&&target>0&&int(holes.size())>=target&&g>=target);
            for(level=2;level>=1;level--)if(search(c,g,0,0,types.find(hold)))break;
            cout<<level;
            if(level==2)for(int i=0;i<stop;i++)cout<<" "<<token(path[i]);
            cout<<"\n";
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Joint solver;solver.run();
}
