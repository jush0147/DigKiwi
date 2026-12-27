// Dig the first unseen garbage row of a short stack. The taller twin can
// see it immediately. Stop before any later hole could affect the score.
#include "base.h"
using PlanList=vector<Move>;
struct Result {
    unsigned mask=0;
    PlanList paths[10];
    int score()const{return 2*popcount(mask)-int(mask&1)-int((mask>>9)&1);}
};
struct Peek {
    Engine e[7];
    string holes,q;
    unsigned all;
    int target,limit,level;
    bool perfect;
    bool defer=false;  // Diagnostic only. Suppress the last target hole until move four.
    long long visits;
    Move path[7];
    Result run(const Cap& c,int held,int g,int t,int d,unsigned pending) {
        ++visits;
        Result best;
        if(d==target){
            best.mask=pending;
            for(unsigned u=pending;u;u&=u-1)best.paths[countr_zero(u)].assign(path,path+t);
            return best;
        }
        int spare=limit-target-t+d;
        assert(spare>=0&&spare<=2&&t<6);
        Pos s{c,9-spare,6,held};
        int cur=types.find(q[t]);
        bool known=perfect||(defer?t>0:g+d>=target);
        auto extend=[&](int x,unsigned mask){
            Engine& w=e[t];
            w.hole[6]=x;
            if(w.dead(s))return;
            w.each(s,cur,g,[&](Move m,const Pos& a,int ng){
                unsigned need=known?(mask&~best.mask):mask;
                if(!need)return true;
                path[t]=m;
                auto child=run(a.c,a.h,ng,t+1,d+a.d-6,need);
                if(!child.mask||(!known&&child.score()<=best.score()))return false;
                Motion v{s.c,g,x};
                int grade=(!v.spawns(cur)||!v.spawns(m.p))?1:w.reachable(s,g,cur,m);
                if(grade<level)return false;
                if(known){
                    for(unsigned b=child.mask;b;b&=b-1){
                        int j=countr_zero(b);
                        best.paths[j]=move(child.paths[j]);
                    }
                    best.mask|=child.mask;
                }else best=move(child);
                return best.mask==pending;
            });
        };
        if(d==target-1){
            assert(known);
            for(unsigned b=pending;b;b&=b-1)extend(countr_zero(b),b&-b);
        }else extend(holes[d]-'0',pending);
        return best;
    }
    void first(const Cap& c,int held,int g){
        // For the O/T example only. With three occupied cells no preparation
        // can clear, so the next observation always discloses the missing hole.
        assert(c.n==1&&c.b[0]==100&&holes.substr(0,2)=="17"&&q.substr(0,4)=="LSJO");
        assert(target==4&&held==0&&(g==3||g==8));
        level=2;
        perfect=false;
        visits=0;
        Pos s{c,9-(limit-target),6,held};
        int cur=types.find(q[0]);
        e[0].hole[6]=1;
        e[0].each(s,cur,g,[&](Move m,const Pos& a,int ng){
            assert(ng+a.d-6>=target);
            path[0]=m;
            auto child=run(a.c,a.h,ng,1,a.d-6,all);
            if(!child.mask||e[0].reachable(s,g,cur,m)<2)return false;
            cout<<g<<" "<<limit<<" "<<types[m.p]<<"/"<<m.y<<"/"<<(model[m.p][m.r].shape<<m.x)<<" "<<child.mask;
            for(unsigned b=child.mask;b;b&=b-1){
                int z=countr_zero(b);
                cout<<" | "<<z;
                for(auto p:child.paths[z])cout<<" "<<token(p);
            }
            cout<<"\n";
            return false;
        });
    }
    void solve(bool menus){
        int g,n;char held;
        while(cin>>holes>>q>>held>>g>>n){
            Cap c;c.n=n;
            for(int j=0;j<n;j++)cin>>c.b[j];
            target=int(holes.size())+1;
            assert(target<=6&&q.size()==6&&g==8);
            all=1023^(1u<<(holes.back()-'0'));
            for(auto& w:e)w.reverse=false;
            for(limit=target;limit<=6;limit++){
                if(menus){first(c,0,3);first(c,0,8);continue;}
                for(int mode=0;mode<3;mode++){
                    perfect=mode==1;
                    for(level=2;level>=1;level--){
                        visits=0;
                        Result v=run(c,types.find(held),mode==2?g:target-1,0,0,all);
                        cout<<limit<<" "<<mode<<" "<<level<<" "<<v.mask<<" "<<v.score()<<" "<<visits;
                        if(level==2)for(unsigned b=v.mask;b;b&=b-1){
                            int z=countr_zero(b);
                            cout<<" | "<<z;
                            for(auto m:v.paths[z])cout<<" "<<token(m);
                        }
                        cout<<"\n";
                    }
                }
            }
            cout<<"@\n";
        }
    }
};
int main(int argc,char**){ios::sync_with_stdio(false);readRules();Peek p{};p.solve(argc>1);}
