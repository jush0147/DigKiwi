// Y disclosure ablations. Neither a fabricated disclosure nor its
// counterfactual value is used by the legal player.
#include "peek_impl.h"
struct Timing: Peek {
    Engine one,two;
    void compare(string a,string letters){
        Pos root{{},6,6,2};
        root.c.n=2;
        root.c.b[0]=31;root.c.b[1]=4;
        one.hole[6]=8;
        one.each(root,1,3,[&](Move m,const Pos& v,int g){
            if(m.y>=0&&token(m)!="1,0,5,0")return false;
            assert(one.reachable(root,3,1,m)==2);
            bool dig=m.y<0;
            Pos init{v.c,7,6,v.h};
            two.hole[6]=dig?1:8;
            two.each(init,0,g,[&](Move n,const Pos& u,int ng){
                if(two.reachable(init,g,0,n)<level)return false;
                int d=dig+(n.y<0);
                assert(d<=1);
                target=5-d;limit=6;
                q=letters;holes=(string("817")+a).substr(d);
                all=1023^(1u<<(a[0]-'0'));
                visits=0;
                perfect=true;defer=false;
                auto visible=run(u.c,u.h,ng,0,0,all);
                perfect=false;defer=true;
                auto hidden=run(u.c,u.h,ng,0,0,all);
                assert(!(hidden.mask&~visible.mask));
                cout<<a<<" "<<q<<" "<<token(m)<<" "<<token(n)<<" "<<ng<<" "<<visible.mask<<" "<<hidden.mask;
                for(auto* z:{&visible,&hidden})if(level==2){
                    cout<<" #";
                    for(unsigned b=z->mask;b;b&=b-1){
                        int x=countr_zero(b);
                        cout<<" | "<<x;
                        for(auto f:z->paths[x])cout<<" "<<token(f);
                    }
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
    static Timing p;
    assert(argc==2);
    p.level=stoi(argv[1]);
    for(auto& w:p.e)w.reverse=false;
    p.one.reverse=p.two.reverse=false;
    string a,q;
    while(cin>>a>>q)p.compare(a,q);
}
