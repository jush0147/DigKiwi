// No post-lock observation or future Wide recommendation enters this test.
#include "joint_impl.h"
struct Watch:Joint{
    Move wide;
    int cur,g,hold;
    Cap c;
    bool keeps(int spare){
        auto& w=e[0];
        int x=w.hole[6]=holes[0]-'0';
        Pos s{c,9-spare,6,hold};
        return w.each(s,cur,g,[&](Move m,const Pos& a,int ng){
            if(m.p!=wide.p||m.x!=wide.x||m.y!=wide.y||
               model[m.p][m.r].shape!=model[wide.p][wide.r].shape)return false;
            Motion v{c,g,x};
            return v.spawns(cur)&&v.spawns(m.p)&&w.reachable(s,g,cur,m)==2&&
                   search(a.c,ng,1,a.d-6,a.h);
        });
    }
    void run(){
        for(auto& w:e)w.reverse=false;
        char held;
        level=2;
        while(cin>>holes>>q>>held>>g>>c.n){
            c.b.fill(0);
            for(int j=0;j<c.n;j++)cin>>c.b[j];
            cin>>wide.p>>wide.r>>wide.x>>wide.y;
            cur=types.find(q[0]);hold=types.find(held);
            int want[7]{},live[7]{};
            for(int j=1;j<=6;j++)cin>>want[j];
            assert(cin);
            bool loss=false;
            for(int r=1;r<=6;r++)if(want[r]){
                target=want[r];
                assert(target<=g&&target<=r&&r-target<=2);
                for(int j=0;j<=6;j++)due[j]=j>=r?target:0;
                if(!search(c,g,0,0,hold))continue;
                live[r]=target;
                if(!loss&&!keeps(r-target))loss=true;
            }
            due[0]=0;
            for(int j=1;j<=6;j++)due[j]=max(due[j-1],live[j]);
            target=due[6];
            if(loss&&search(c,g,0,0,hold)){
                for(int j=0;j<=6;j++)cout<<due[j];
                for(int j=0;j<stop;j++)cout<<" "<<token(path[j]);
            }else cout<<"-";
            cout<<"\n";
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Watch solver;solver.run();
}
