// Minimal conflicting families with deadlines j digs in 2j-1 locks.
// Query legal prefixes only. Negative test permits arbitrary gravity.
#include "base.h"
struct Stair {
    Engine e[7];
    Cap root;
    int g,h,k,level,omit,length;
    Move path[7];
    string holes,q;
    bool visit(const Cap& c,int height,int t,int d,int hold){
        int j=d+1;
        if(j==omit)j++;
        if(j>k){length=t;return true;}
        int slack=j-1-t+d;
        if(slack<0)return false;
        assert(t<7&&slack<=3);
        int cur=types.find(q[t]);
        auto& w=e[t];
        int x=w.hole[6]=holes[d]-'0';
        Pos s{c,9-slack,6,hold};
        if(w.dead(s))return false;
        return w.each(s,cur,height,[&](Move m,const Pos& a,int ng){
            path[t]=m;
            if(!visit(a.c,ng,t+1,d+a.d-6,a.h))return false;
            Motion v{c,height,x};
            if(!v.spawns(cur)||!v.spawns(m.p))return level==1;
            return w.reachable(s,height,cur,m)>=level;
        });
    }
    bool test(int skip,int grade){
        omit=skip;level=grade;
        return visit(root,g,0,0,h);
    }
    void run(){
        for(auto& w:e)w.reverse=false;
        char hold;
        while(cin>>k>>holes>>q>>hold>>g>>root.n){
            assert(2<=k&&k<=4&&int(q.size())>=2*k-1&&int(holes.size())>=k);
            root.b.fill(0);
            for(int i=0;i<root.n;i++)cin>>root.b[i];
            h=types.find(hold);
            if(!test(k,2)||test(0,1)){cout<<"-\n";continue;}
            string result="+";
            for(int i=k;i>=1;i--){
                if(!test(i,2)){result="-";break;}
                result+=" |";
                for(int j=0;j<length;j++)result+=" "+token(path[j]);
            }
            cout<<result<<"\n";
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Stair solver;solver.run();
}
