// The root is the 114-lock board. A non-dig necessarily reveals both
// unknown target holes. At lock two only the last source is outstanding.
#include "base.h"
struct Late {
    Engine e[8];
    string h,q;
    int level;
    Move path[8],cert[7][8];
    int lengths[7];
    long long nodes;
    int grade(const Pos& s,int t,int g,int cur,Move m) {
        Motion v{s.c,g,e[t].hole[6]};
        if(!v.spawns(cur)||!v.spawns(m.p))return 1;
        return e[t].reachable(s,g,cur,m);
    }
    unsigned visit(const Cap& c,int held,int g,int t,int d,unsigned need){
        ++nodes;
        if(d==5){
            for(unsigned u=need;u;u&=u-1){
                int j=countr_zero(u);
                lengths[j]=t;
                copy_n(path,t,cert[j]);
            }
            return need;
        }
        int slack=3-t+d;
        assert(t<8&&slack>=0&&slack<=1+(d>0));
        Pos s{c,9-slack,6,held};
        Engine& w=e[t];
        w.hole[6]=h[d]-'0';
        if(w.dead(s))return 0;
        unsigned got=0;
        auto extend=[&](int cur,unsigned mask){
            w.each(s,cur,g,[&](Move m,const Pos& n,int ng){
                path[t]=m;
                unsigned children=visit(n.c,n.h,ng,t+1,d+n.d-6,mask&~got);
                if(children&&grade(s,t,g,cur,m)>=level)got|=children;
                return !(mask&~got);
            });
        };
        if(t<7)extend(types.find(q[t]),need);
        else for(unsigned u=need;u;u&=u-1)extend(countr_zero(u),u&-u);
        return got;
    }
    void game(){
        for(int j=0;j<8;j++)e[j].reverse=false;
        Pos root{{},6,6,2};
        root.c.n=2;
        root.c.b[0]=31;
        root.c.b[1]=4;
        e[0].hole[6]=8;
        e[1].hole[6]=8;
        int cur=types.find(q[6]);
        unsigned all=127^(1u<<1)^(1u<<5)^(1u<<cur);
        assert(popcount(all)==4);
        e[0].each(root,1,3,[&](Move m,const Pos& a,int g){
            if(m.y==-1||grade(root,0,3,1,m)<level)return false;
            assert(g==9);
            path[0]=m;
            Pos first{a.c,7,6,a.h};
            unsigned best=0;
            string proof;
            nodes=0;
            e[1].each(first,0,g,[&](Move x,const Pos& b,int ng){
                path[1]=x;
                unsigned mask=visit(b.c,b.h,ng,2,b.d-6,all);
                if(popcount(mask)>popcount(best)&&grade(first,1,g,0,x)>=level){
                    best=mask;
                    if(level==2){
                        proof.clear();
                        for(unsigned v=mask;v;v&=v-1){
                            int j=countr_zero(v);
                            proof+=" | ";proof+=types[j];
                            for(int k=0;k<lengths[j];k++)proof+=" "+token(cert[j][k]);
                        }
                    }
                }
                return best==all;
            });
            cout<<h<<" "<<q<<" "<<token(m)<<" "<<best<<" "<<nodes<<proof<<"\n";
            return false;
        });
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Late p;
    assert(argc==2);
    p.level=stoi(argv[1]);
    while(cin>>p.h>>p.q)p.game();
}
