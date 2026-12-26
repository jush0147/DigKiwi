// Post hoc audit. Up to four holes and five sources, all already known.
// Each frontier entry has its own path. Do not splice them together.
#include "base.h"
struct Window{
    Engine solver[4];
    string q;
    Move route[5];
    int level,end;
    bool visit(const Pos& s,int g,int used,int d,int goal,int spare){
        Engine& w=solver[d];
        Pos u{s.c,9-spare,6,s.h};
        if(w.dead(u))return false;
        int cur=types.find(q[used]);
        return w.each(u,cur,g,[&](Move m,const Pos& n,int ng){
            int dig=n.d-6;
            if(d+dig<goal && !visit(n,ng,used+1,d+dig,goal,spare-1+dig))return false;
            Motion pos{s.c,g,w.hole[6]};
            if(!pos.spawns(cur)||!pos.spawns(m.p)){
                if(level==2)return false;
            }else if(w.reachable(u,g,cur,m)<level)return false;
            if(d+dig==goal)end=used+1;
            route[used]=m;
            return true;
        });
    }
    int maximum(const Pos& s,int g,int k,int lvl,int floor){
        level=lvl;
        for(int goal=min(k,4);goal>floor;--goal)
            if(visit(s,g,0,0,goal,k-goal))return goal;
        return floor;
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    string holes,src;
    char held;
    int g,n;
    while(cin>>holes>>src>>held>>g>>n){
        assert(holes.size()==4&&src.size()==5&&g>=4);
        Pos root{{},0,0,int(types.find(held))};
        root.c.n=n;
        for(int j=0;j<n;j++)cin>>root.c.b[j];
        Window w;
        w.q=src;
        for(int j=0;j<4;j++){
            w.solver[j].hole[6]=holes[j]-'0';
            w.solver[j].reverse=argc==1;
        }
        for(int k=1;k<=5;k++){
            int lo=w.maximum(root,g,k,2,0);
            cout<<lo;
            if(lo)for(int j=0;j<w.end;j++)cout<<" "<<token(w.route[j]);
            cout<<" | "<<w.maximum(root,g,k,1,lo)<<"\n";
        }
        cout<<flush;
    }
}
