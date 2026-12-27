// From the 114-lock observation maximize over every digging first
// placement, then every second placement per (a,p), before (y,q).
#include "peek_impl.h"

struct Early : Peek {
    Engine one,two;
    void game(string h,string source){
        holes=h;
        q=source;
        target=4;limit=6;perfect=false;
        all=1023^(1u<<(holes.back()-'0'));
        Pos s{{},9,6,2};
        s.c.b[0]=31;s.c.b[1]=4;s.c.n=2;
        one.hole[6]=8;
        two.hole[6]=1;
        one.each(s,1,3,[&](Move m,const Pos& v,int g){
            assert(m.p==2&&g==3&&v.h==1&&(v.c.b[0]&2));
            Pos first{v.c,6,6,v.h};
            int b1=one.reachable(s,3,1,m);
            assert(b1==2);
            two.each(first,0,g,[&](Move n,const Pos& a,int ng){
                assert(a.d==6&&(ng==3||ng==9));
                int b2=two.reachable(first,g,0,n);
                if(!b2)return false;
                visits=0;
                auto res=run(a.c,a.h,ng,0,0,all);
                cout<<h<<" "<<source<<" "<<token(m)<<" "<<token(n)<<" "<<b2<<" "<<ng<<" "<<res.mask<<" "<<res.score()<<" "<<visits;
                if(level==2)for(unsigned z=res.mask;z;z&=z-1){
                    int x=countr_zero(z);
                    cout<<" | "<<x;
                    for(auto f:res.paths[x]) cout<<" "<<token(f);
                }
                cout<<"\n";
                return false;
            });
            return false;
        });
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Early p;
    assert(argc==2);
    p.level=stoi(argv[1]);
    string h,q;
    while(cin>>h>>q)p.game(h,q);
}
