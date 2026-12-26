// Offline hindsight only. The actual sequence is an input to this diagnostic.
// Lower: executable moves. Outer: all grounded placements, no height limit.
#include "base.h"
struct Retro {
    Engine e[12];
    int total,due[12],h[12],q[12],at;
    Move path[12];
    long long nodes=0;
    bool cutoff=false,outer=false,tight=false;
    bool blocked(const Cap& c,int t,int d){
        int floor[10]{},y=0,k=0,gaps=0;
        for(int j=d;j<total;j++){
            int col=h[j];
            y=max(y,floor[col]);
            while(y<c.n && (c.b[y]>>col&1))++y;
            floor[col]=y+1;
            while(k<y){
                gaps+=10-(k<c.n?popcount(c.b[k]):0);
                ++k;
            }
            if(gaps>4*(due[j]-t+d)+3*(j-d))return true;
        }
        return false;
    }
    bool visit(const Pos& a,int g,int t,int d){
        if(d==total){at=t;return true;}
        if(++nodes>20000000){cutoff=true;return false;}
        int spare=due[d]-t+d;
        if(spare<0||blocked(a.c,t,d))return false;
        assert(spare<=6&&t<12);
        Engine& w=e[d];
        Pos s{a.c,9-spare,6,a.h};
        if(w.dead(s))return false;
        bool found=false;
        w.each(s,q[t],g,[&](Move m,const Pos& n,int ng){
            if((!outer||tight) && n.c.n+ng>20)return false;
            if(tight){
                int nd=d+n.d-6;
                if(nd<total && blocked(n.c,t+1,nd))return false;
                Motion b{a.c,g,h[d]};
                if(!b.spawns(q[t])||!b.spawns(m.p)){
                    if(!outer)return false;
                }else if(w.reachable(s,g,q[t],m)<(outer?1:2))return false;
            }
            path[t]=m;
            if(visit(n,ng,t+1,d+n.d-6)){
                Motion b{a.c,g,h[d]};
                if(tight||outer||(n.c.n+ng<=20 && b.spawns(q[t])&&b.spawns(m.p)&&w.reachable(s,g,q[t],m)==2)){
                    found=true;
                    return true;
                }
            }
            return cutoff;
        });
        return found;
    }
    void solve(){
        int early,end,start,d,g,n;
        string holes,src;
        char held;
        while(cin>>early>>end>>start>>d>>holes>>src>>held>>g>>n){
            Pos a{{},0,0,int(types.find(held))};
            a.c.n=n;
            for(int i=0;i<n;i++)cin>>a.c.b[i];
            total=holes.size();
            assert(6<=total&&total<=9&&src.size()==12&&start<=7&&d<total);
            for(int i=0;i<12;i++)q[i]=types.find(src[i]);
            for(int j=0;j<total;j++){
                due[j]=(j<early?end-early:j<5?2:12-total);
                h[j]=e[j].hole[6]=holes[j]-'0';
                e[j].reverse=false;
            }
            outer=true;nodes=0;cutoff=false;
            bool possible=visit(a,g,start,d);
            cout<<(possible?1:cutoff?-1:0)<<" "<<nodes;
            if(possible||cutoff){
                outer=false;nodes=0;cutoff=false;
                bool ok=visit(a,g,start,d);
                cout<<" "<<(ok?1:cutoff?-1:0)<<" "<<nodes;
                if(ok)for(int i=start;i<at;i++)cout<<" "<<token(path[i]);
            }
            cout<<"\n";
        }
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    Retro r{};
    r.tight=argc>1;
    r.solve();
}
