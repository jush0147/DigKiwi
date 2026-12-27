// Score the board on the lock of the final required dig, using only
// rows and garbage holes visible at entry to this decision.
#include "joint_impl.h"

using Features=vector<int>;
Features features(const Cap& c,int held,const string& visible) {
    int a=0,seen=0,under=0,closed=0,runs=0,height[10]={};
    for(int i=c.n-1;i>=0;i--){
        int b=c.b[i];
        a+=popcount(c.b[i]);
        under+=popcount(unsigned(seen&~b));
        closed+=!!(seen&~b);
        runs+=slices[b];
        for(int x=0;x<10;x++)if((b>>x&1)&&!height[x])height[x]=i+1;
        seen|=b;
    }
    int bump=0,deep=0;
    for(int x=0;x<10;x++){
        if(x) bump+=abs(height[x]-height[x-1]);
        int l=x?height[x-1]:20,r=x<9?height[x+1]:20;
        deep+=max(0,min(l,r)-height[x]-1);
    }
    Features f{c.n,a,under,closed,runs,bump,deep,popcount(c.b[0]),slices[c.b[0]]};
    for(int j=0;j<7;j++)f.push_back(held==j);
    // Minimum number of row identities consumed by successive digs.
    int y=0,floor[10]={},gaps=0,k=0;
    for(int j=0;j<4;j++){
        if(j>=int(visible.size())){ f.insert(f.end(),10,0);continue; }
        int x=visible[j]-'0';
        y=max(y,floor[x]);
        while(c.b[y]>>x&1)y++;
        floor[x]=y+1;
        while(k<y)gaps+=10-popcount(c.b[k++]);
        int free=0,stored=0;
        for(int p=0;p<7;p++){
            bool good=false;
            for(auto m:digs[p][x])if(!(c.window(0)&(m.m>>10)))good=true;
            if(good){free++;stored|=p==held;}
        }
        f.insert(f.end(),{1,min(x,9-x),height[x],(c.b[0]>>x)&1,
                          (c.b[1]>>x)&1,y,gaps,max(0,(gaps-3*j+3)/4),free,stored});
    }
    return f;
}

struct Select:Joint {
    vector<long long> weights;
    long long score(const Cap& c,int held,const string& visible)const{
        auto f=features(c,held,visible);
        assert(f.size()==weights.size());
        long long cost=0;
        for(int i=0;i<int(f.size());i++)cost+=f[i]*weights[i];
        return cost;
    }
    struct Result{
        long long best;
        int end;
        array<Move,6> plan;
    };
    long long leaves;
    // Validate a candidate edge lazily, once an improving suffix exists.
    Result choose(const Cap& c,int g,int t,int d,int held,long long minimum){
        Result best{minimum,0,{}};
        if(d<due[t])return best;
        if(d==target){
            ++leaves;
            long long v=score(c,held,holes.substr(d))-540000LL*t;
            if(v>minimum)best={v,t,{}};
            return best;
        }
        int slack=6;
        for(int u=t+1;u<=6;u++)if(due[u]>d)slack=min(slack,u-t-(due[u]-d));
        if(slack<0)return best;
        assert(slack<=2&&t<6);
        int cur=types.find(q[t]);
        auto& w=e[t];
        int x=w.hole[6]=holes[d]-'0';
        Pos s{c,9-slack,6,held};
        if(w.dead(s))return best;
        w.each(s,cur,g,[&](Move m,const Pos& a,int ng){
            auto v=choose(a.c,ng,t+1,d+a.d-6,a.h,best.best);
            if(!v.end)return false;
            Motion motion{c,g,x};
            if(!motion.spawns(cur)||!motion.spawns(m.p)||w.reachable(s,g,cur,m)!=2)return false;
            best=v;best.plan[t]=m;
            return false;
        });
        return best;
    }
    void run(bool fit){
        for(auto& w:e)w.reverse=false;
        if(!fit){
            weights.resize(features({},0,"").size());
            for(auto& w:weights)cin>>w;
        }
        Cap c;
        int g;
        char hold;
        while(cin>>holes>>q>>hold>>g>>c.n){
            c.b.fill(0);
            for(int j=0;j<c.n;j++)cin>>c.b[j];
            int h=types.find(hold);
            if(fit){
                for(int x:features(c,h,holes))cout<<x<<" ";
                cout<<"\n";
                continue;
            }
            for(auto& x:due)cin>>x;
            target=due[6];
            assert(cin&&target>0&&holes.size()==size_t(g)&&g>=target);
            leaves=0;
            Result v=choose(c,g,0,0,h,-(1LL<<50));
            assert(v.end);
            cout<<leaves<<" "<<v.best;
            for(int j=0;j<v.end;j++)cout<<" "<<token(v.plan[j]);
            cout<<"\n";
        }
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Select solver;solver.run(argc>1);
}
