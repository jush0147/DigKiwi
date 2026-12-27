// Individual deadline feasibility per first move. Use the joint kernel
// with only one demand active. All subsequent placements may differ.
#include "joint_impl.h"
struct Defer:Joint{
    void answer(){
        for(auto& w:e)w.reverse=false;
        int g,r;char hold;Cap c;
        while(cin>>holes>>q>>hold>>g>>c.n){
            c.b.fill(0);
            for(int i=0;i<c.n;i++)cin>>c.b[i];
            cin>>r>>target;
            assert(cin&&target>0&&r>=target&&r<=target+2);
            for(int j=0;j<=6;j++)due[j]=(j>=r?target:0);
            int cur=types.find(q[0]);
            Pos s{c,9-(r-target),6,int(types.find(hold))};
            Engine& w=e[0];
            int x=w.hole[6]=holes[0]-'0';
            cout<<"*";
            w.each(s,cur,g,[&](Move m,const Pos& a,int ng){
                for(level=2;level>=1;level--){
                    if(!search(a.c,ng,1,a.d-6,a.h))continue;
                    Motion v{c,g,x};
                    int grade=(!v.spawns(cur)||!v.spawns(m.p))?1:w.reachable(s,g,cur,m);
                    if(!grade)break;
                    int bound=min(grade,level);
                    cout<<" | "<<bound<<" "<<token(m);
                    if(bound==2)for(int j=1;j<stop;j++)cout<<" "<<token(path[j]);
                    break;
                }
                return false;
            });
            cout<<"\n";
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Defer solver;solver.answer();
}
