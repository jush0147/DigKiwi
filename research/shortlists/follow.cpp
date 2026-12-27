// Post-trial audit, individual realized suffixes without bit masks or
// reverse reachability. Prefer the recorded legal landing at every depth.
// The first solution consequently preserves a longest possible prefix.
#include "base.h"
struct Follow {
    Engine e[6];
    string h,q;
    Move wide[6],path[6];
    int match,stop;
    bool same(Move a,Move b)const{
        return a.p==b.p&&a.x==b.x&&a.y==b.y&&model[a.p][a.r].shape==model[b.p][b.r].shape;
    }
    bool dfs(const Cap& c,int g,int held,int t,int d,int prefix){
        if(d==4){stop=t;match=prefix;return true;}
        int left=2-t+d;
        assert(left>=0&&t<6);
        Pos s{c,9-left,6,held};
        Engine& w=e[t];
        int cur=types.find(q[t]);
        int x=w.hole[6]=h[d]-'0';
        if(w.dead(s))return false;
        for(int keep=prefix==t;keep>=0;keep--){
            if(w.each(s,cur,g,[&](Move m,const Pos& p,int ng){
                if(prefix==t && keep!=same(m,wide[t]))return false;
                path[t]=m;
                if(!dfs(p.c,ng,p.h,t+1,d+p.d-6,prefix+keep))return false;
                Motion v{c,g,x};
                return v.spawns(cur)&&v.spawns(m.p)&&w.reachable(s,g,cur,m)==2;
            }))return true;
        }
        return false;
    }
    void run(){
        for(auto& w:e)w.reverse=false;
        int g;U mask;char held;
        Cap c;
        while(cin>>h>>q>>held>>mask>>g>>c.n){
            c.b.fill(0);
            for(int i=0;i<c.n;i++)cin>>c.b[i];
            for(auto& m:wide)cin>>m.p>>m.r>>m.x>>m.y;
            assert(cin&&q.size()==6);
            if(!dfs(c,g,types.find(held),0,0,0)){cout<<"-1\n";continue;}
            cout<<match;
            for(int i=0;i<stop;i++)cout<<" "<<token(path[i]);
            cout<<"\n";
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Follow solver;solver.run();
}
