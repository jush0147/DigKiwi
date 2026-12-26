// Bits 4..0 request digs by deadlines 1..5. Score through the last supplied hole.
// An answer is an ideal of cumulative dig profiles, one bit per profile.
#include "base.h"
constexpr int H=5, K=5, M=32;
unsigned weaker[M];
void initOrder(){
    for(int a=0;a<M;a++)for(int b=0;b<M;b++){
        bool dominates=true;
        for(int j=0;j<H;j++)if(popcount(unsigned(a>>j))<popcount(unsigned(b>>j)))dominates=false;
        if(dominates)weaker[a]|=1u<<b;
    }
}

struct Node {int test,no,yes;unsigned leaf;};
Node tree[235];
struct Schedule {
    Engine e[K];
    Move path[H];
    int by[K],q[H],level,goal,last;
    bool visit(const Pos& s,int g,int t,int d) {
        // Reuse the engine's allowance counter, with the target set to
        // the next deadline. The other deadlines will be reset on each dig.
        int spare=by[d]-t-1;
        assert(spare>=0);
        Engine& w=e[d];
        Pos u{s.c,9-spare,6,s.h};
        if(w.dead(u))return false;
        return w.each(u,q[t],g,[&](Move m,const Pos& n,int ng){
            int nd=d+n.d-6;
            if(nd<goal && !visit(n,ng,t+1,nd))return false;
            Motion board{s.c,g,w.hole[6]};
            if(!board.spawns(q[t]) || !board.spawns(m.p)){
                if(level==2)return false;
            }else if(w.reachable(u,g,q[t],m)<level)return false;
            path[t]=m;
            if(nd==goal)last=t;
            return true;
        });
    }
    unsigned adaptive(const Pos& s,int g,int k,int mode,unsigned lower) {
        level=mode;
        int i=0;
        while(int a=tree[i].test){
            bool ok=lower>>a&1;
            if(!ok && (k==5||a!=31)){
                goal=0;
                for(int j=0;j<H;j++)if(a>>(H-1-j)&1)by[goal++]=j+1;
                ok=visit(s,g,0,0);
            }
            i=ok?tree[i].yes:tree[i].no;
        }
        return tree[i].leaf;
    }
    unsigned solve(const Pos& s,int g,int k,int mode,unsigned result,ostringstream& out){
        level=mode;
        // Every strict dominator is larger as an integer. A new positive
        // lower query therefore proves exactly one maximal profile.
        for(int a=(k==K?M-1:M-2);a>=1;a--){
            if(result>>a&1)continue;
            goal=0;
            for(int j=0;j<H;j++)if(a>>(H-1-j)&1)by[goal++]=j+1;
            if(!visit(s,g,0,0))continue;
            result|=weaker[a];
            if(level==2){
                int actual=0;
                out<<" | "<<a;
                for(int j=0;j<=last;j++){
                    if(path[j].y==-1)actual|=1<<(H-1-j);
                    out<<" "<<token(path[j]);
                }
                assert(actual==a);
            }
        }
        return result;
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    initOrder();
    bool fast=false,full=false,focus=false;
    for(int a=1;a<argc;a++){
        if(string(argv[a])=="tree")fast=true;
        else if(string(argv[a])=="focus")focus=true;
        else {assert(string(argv[a])=="full");full=true;}
    }
    if(fast)for(auto& v:tree){cin>>v.test>>v.no>>v.yes>>v.leaf;assert(cin);}
    string holes,src;
    char held;
    int g,n;
    Schedule w;
    while(cin>>holes>>src>>held>>g>>n){
        int k=holes.size();
        assert((k==K||k==K-1) && src.size()==H && g>=k && g<=9 && n>=0 && n+g<=20);
        Pos root{{},0,0,int(types.find(held))};
        assert(0<=root.h&&root.h<7);
        root.c.n=n;
        for(int j=0;j<n;j++){cin>>root.c.b[j];assert(root.c.b[j]<1023);}
        for(int j=0;j<H;j++){w.q[j]=types.find(src[j]);assert(0<=w.q[j]&&w.q[j]<7);}
        for(int j=0;j<k;j++){
            assert(isdigit(holes[j]) && (!j || holes[j]!=holes[j-1]));
            w.e[j].hole[6]=holes[j]-'0';
            w.e[j].reverse=!full;
        }
        if(fast){
            unsigned floor=0;
            if(focus){
                // Only compare positions supporting at least three digs.
                w.level=2;
                w.goal=3;
                w.by[0]=3;w.by[1]=4;w.by[2]=5;
                if(!w.visit(root,g,0,0)){cout<<"0 0\n";continue;}
                floor=weaker[7];
            }
            unsigned lo=w.adaptive(root,g,k,2,floor);
            unsigned hi=w.adaptive(root,g,k,1,lo);
            assert((lo&hi)==lo);
            cout<<lo<<" "<<hi<<"\n";
            continue;
        }
        ostringstream out;
        unsigned lo=w.solve(root,g,k,2,1,out);
        unsigned hi=w.solve(root,g,k,1,lo,out);
        cout<<lo<<" "<<hi<<out.str()<<"\n";
    }
}
