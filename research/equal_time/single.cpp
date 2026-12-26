// Ask which single-piece alternatives match Wide's exact dig, Hold and area.
// The baseline cell set is reconstructed from its normalized geometry.
#include "base.h"
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int h,g,n,p,r,x,y;
    char held,cur;
    while(cin>>h>>held>>cur>>g>>n){
        // spare=2 bypasses final-prep pruning. Consider every grounded move.
        Pos s{{},7,6,int(types.find(held))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        cin>>p>>r>>x>>y;
        Engine v;
        v.reverse=argc==1;
        v.hole[6]=h;
        bool found=false;
        int now=types.find(cur);
        v.each(s,now,g,[&](Move m,const Pos& a,int ng){
            if(m.p!=p||((y==-1)!=(m.y==-1)))return false;
            bool orig= m.y==y && m.x==x && model[p][r].shape==model[p][m.r].shape;
            if(orig){assert(!found);found=true;}
            if(orig||v.reachable(s,g,now,m)==2){
                cout<<orig<<" "<<token(m)<<" "<<ng;
                for(int j=0;j<a.c.n;j++)cout<<" "<<a.c.b[j];
                cout<<"\n";
            }
            return false;
        });
        cout<<"@ "<<found<<"\n";
    }
}
