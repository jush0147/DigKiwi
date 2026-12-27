// All exits at the first lock meeting the remaining targets. Distinguish
// time, public Hold, refill height, and *all* ordinary rows.
#include "joint_impl.h"
struct Menu:Joint{
    using Key=tuple<int,int,int,array<uint16_t,32>>;
    map<Key,pair<int,string>> exits;
    long long all;
    // Delay expensive SRS checks until there is a complete candidate.
    int legal[6];
    Pos src[6];
    int height[6],column[6];
    void accept(int t,const Cap& c,int g,int held){
        all++;
        Key key{t,g,held,c.b};
        auto old=exits.find(key);
        if(old!=exits.end()&&old->second.first==2)return;
        int grade=2;
        for(int j=0;j<t;j++){
            if(legal[j]<0){
                Motion v{src[j].c,height[j],column[j]};
                int cur=types.find(q[j]);
                legal[j]=(!v.spawns(cur)||!v.spawns(path[j].p))?1:e[j].reachable(src[j],height[j],cur,path[j]);
            }
            grade=min(grade,legal[j]);
            if(!grade)return;
        }
        string moves;
        for(int j=0;j<t;j++)moves+=" "+token(path[j]);
        exits[key]={grade,moves};
    }
    void visit(const Cap& c,int g,int t,int d,int hold){
        if(d<due[t])return;
        if(d==target){accept(t,c,g,hold);return;}
        int slack=6;
        for(int u=t+1;u<=6;u++)if(due[u]>d)slack=min(slack,u-t-(due[u]-d));
        if(slack<0)return;
        assert(slack<=2&&t<6);
        int cur=types.find(q[t]);
        auto& w=e[t];
        column[t]=w.hole[6]=holes[d]-'0';
        src[t]=Pos{c,9-slack,6,hold};
        height[t]=g;
        if(w.dead(src[t]))return;
        w.each(src[t],cur,g,[&](Move m,const Pos& a,int ng){
            path[t]=m;
            legal[t]=-1;
            visit(a.c,ng,t+1,d+a.d-6,a.h);
            return false;
        });
    }
    void run(int budget){
        for(auto& w:e)w.reverse=false;
        int g;
        char hold;
        Cap c;
        while(cin>>holes>>q>>hold>>g>>c.n){
            c.b.fill(0);
            for(int j=0;j<c.n;j++)cin>>c.b[j];
            for(auto& x:due)cin>>x;
            target=due[6];all=0;
            assert(cin&&target>0&&int(holes.size())>=target&&g>=target);
            exits.clear();
            visit(c,g,0,0,types.find(hold));
            int actual=0;
            for(const auto& kv:exits)actual+=kv.second.first==2;
            assert(actual>0);
            cout<<all<<" "<<actual<<" "<<exits.size();
            if(actual<=budget&&actual==int(exits.size())){
                for(const auto& [key,v]:exits){
                    const auto& [t,ng,h,rows]=key;
                    cout<<" | "<<t<<" "<<ng<<" "<<types[h];
                    for(auto x:rows)if(x)cout<<" "<<x;
                    cout<<" /"<<v.second;
                }
            }
            cout<<"\n";
        }
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    assert(argc==2);
    static Menu solver;solver.run(stoi(argv[1]));
}
