// Three residual deadlines with zero, one, two preparations respectively.
// Use the old Engine placement and motion kernel, with separate schedules.
#include "base.h"
struct Three {
    Engine step[5];
    int goals[3],spare[5],last;
    Move path[7],proof[7][7];
    int len[7];
    int holes[5],q[6];
    unsigned pool;

    unsigned visit(const Pos& a,int g,int t,int d,unsigned pending) {
        if(d==last){
            for(unsigned b=pending;b;b&=b-1){
                int j=countr_zero(b);
                len[j]=t;
                copy(path,path+t,proof[j]);
            }
            return pending;
        }
        Engine& e=step[d];
        int room=spare[d]-(t-d);
        assert(t<7&&room>=0);
        Pos s{a.c,9-room,6,a.h};
        if(e.dead(s))return 0;
        auto play=[&](int p,unsigned mask){
            unsigned hit=0;
            e.each(s,p,g,[&](Move m,const Pos& n,int ng){
                path[t]=m;
                unsigned ok=visit(n,ng,t+1,d+n.d-6,mask&~hit);
                if(ok){
                    Motion v{a.c,g,holes[d]};
                    if(v.spawns(p)&&v.spawns(m.p)&&e.reachable(s,g,p,m)==2)hit|=ok;
                }
                return hit==mask;
            });
            return hit;
        };
        if(t<6)return play(q[t],pending);
        unsigned hit=0;
        for(unsigned b=pending;b;b&=b-1)hit|=play(countr_zero(b),b&-b);
        return hit;
    }
    void run(const Pos& s,int g,int flags){
        last=0;
        for(int k=0;k<3;k++)if(flags>>k&1){
            while(last<goals[k])spare[last++]=k;
        }
        // At root the entire pool must work for one and the same move.
        Engine& e=step[0];
        Pos u{s.c,9-spare[0],6,s.h};
        e.each(u,q[0],g,[&](Move m,const Pos& n,int ng){
            Motion v{s.c,g,holes[0]};
            if(!v.spawns(q[0])||!v.spawns(m.p)||e.reachable(u,g,q[0],m)!=2)return false;
            path[0]=m;
            if(visit(n,ng,1,n.d-6,pool)!=pool)return false;
            cout<<flags<<" "<<token(m);
            for(unsigned b=pool;b;b&=b-1){
                int j=countr_zero(b);
                cout<<" | "<<types[j];
                for(int t=0;t<len[j];t++)cout<<" "<<token(proof[j][t]);
            }
            cout<<"\n";
            return false;
        });
    }
};
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    Three v{};
    string h,src;
    char hold;
    int g,n;
    while(cin>>v.goals[0]>>v.goals[1]>>h>>src>>hold>>v.pool>>g>>n){
        assert(0<v.goals[0]&&v.goals[0]<v.goals[1]&&v.goals[1]<5&&g>=5&&h.size()==5);
        v.goals[2]=5;
        Pos s{{},0,0,int(types.find(hold))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        for(int k=0;k<6;k++){
            v.q[k]=types.find(src[k]);
            if(k<5){
                v.holes[k]=v.step[k].hole[6]=h[k]-'0';
                v.step[k].reverse=false;
            }
        }
        for(int flags:{3,5,6,7})v.run(s,g,flags);
        cout<<"@\n";
    }
}
