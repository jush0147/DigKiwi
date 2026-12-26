// Separate audit for the 24-word example. Enumerate *all* first three
// moves. Once the third lock is played, the last letter follows by exclusion.
#include "base.h"
struct Third {
    Engine e[7];
    unsigned by[4][7]{};
    int q[6],h[7],roof,level;
    string fixed;
    Move moves[3];
    unsigned visit(const Pos& a,int t,int d,int g,unsigned needed){
        if(d==7)return needed;
        int room=3+d-t;
        assert(room>=0&&t<10);
        Pos s{a.c,9-room,6,a.h};
        auto& w=e[d];
        if(w.dead(s))return 0;
        unsigned won=0;
        auto place=[&](int p,unsigned mask){
            w.each(s,p,g,[&](Move m,const Pos& n,int ng){
                if(n.c.n>roof || (t==0&&token(m)!=fixed))return false;
                auto legal=[&](){
                    Motion v{a.c,g,h[d]};
                    if(!v.spawns(p)||!v.spawns(m.p))return level==1;
                    return w.reachable(s,g,p,m)>=level;
                };
                if(t<3){
                    if(!legal())return false;
                    moves[t]=m;
                    unsigned child=visit(n,t+1,d+n.d-6,ng,needed);
                    if(t==2&&child)cout<<roof<<" "<<level<<" "<<token(moves[0])<<" "<<token(moves[1])<<" "<<token(moves[2])<<" "<<child<<"\n";
                    won|=child;
                    return false;
                }
                unsigned child=visit(n,t+1,d+n.d-6,ng,mask&~won);
                if(child&&legal())won|=child;
                return !(mask&~won);
            });
        };
        if(t<6)place(q[t],needed);
        else for(int p=0;p<7;p++)if(needed&by[t-6][p])place(p,needed&by[t-6][p]);
        return won;
    }
    void run(){
        string holes,src,z;
        char held;
        int g,n;
        cin>>holes>>src>>held>>g>>n;
        Pos root{{},6,6,int(types.find(held))};
        root.c.n=n;
        for(int j=0;j<n;j++)cin>>root.c.b[j];
        cin>>fixed;
        for(int i=0;i<7;i++){
            h[i]=e[i].hole[6]=holes[i]-'0';
            e[i].reverse=false;
            if(i<6)q[i]=types.find(src[i]);
        }
        for(int i=0;i<24;i++){
            cin>>z;assert(cin&&z.size()==4);
            for(int j=0;j<4;j++)by[j][types.find(z[j])]|=1u<<i;
        }
        for(roof=4;roof<=8;roof++)for(level=1;level<=2;level++)visit(root,0,0,g,(1u<<24)-1);
    }
};
int main(){readRules();Third solver{};solver.run();}
