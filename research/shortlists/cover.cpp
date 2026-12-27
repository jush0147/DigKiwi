// One bit per ordered pair of final previews. Only visible sources are
// varied. A prefix can contribute to several pairs on different routes.
#include "base.h"
struct Wins {
    U lo=0,hi=0;
};
struct Cover {
    Engine e[6];
    Cap root;
    int g0,held,src[6],holes[4];
    U rowMask[7],colMask[7];
    U all,actual;
    long nodes;
    bool read(){
        string h,q;char hold;
        if(!(cin>>h>>q>>hold>>all>>g0>>root.n))return false;
        assert(h.size()==4&&q.size()==6&&root.n+g0<=20&&g0>=4);
        fill(root.b.begin(),root.b.end(),0);
        for(int i=0;i<root.n;i++)cin>>root.b[i];
        held=types.find(hold);
        for(int i=0;i<4;i++)holes[i]=h[i]-'0';
        for(int i=0;i<6;i++)src[i]=types.find(q[i]);
        actual=U(1)<<(7*src[4]+src[5]);
        assert(cin && (actual&all));
        return true;
    }
    Cover(){
        for(auto& w:e)w.reverse=false;
        for(int i=0;i<7;i++){
            rowMask[i]=127ull<<(7*i);
            colMask[i]=0;
            for(int j=0;j<7;j++)colMask[i]|=1ull<<(7*j+i);
        }
    }
    template<class Record>
    Wins visit(const Cap& c,int saved,int g,int t,int d,U need,Record& record){
        if(d==4)return {need,need};
        ++nodes;
        int left=2-t+d;
        assert(left>=0&&t<6);
        Pos s{c,9-left,6,saved};
        Engine& w=e[t];
        int h=w.hole[6]=holes[d];
        if(w.dead(s))return {};
        Wins out;
        auto go=[&](int cur,U mask){
            if(!mask)return;
            w.each(s,cur,g,[&](Move m,const Pos& p,int ng){
                Wins v=visit(p.c,p.h,ng,t+1,d+p.d-6,mask,record);
                if(v.hi){
                    Motion model{c,g,h};
                    int level=(!model.spawns(cur)||!model.spawns(m.p))?1:w.reachable(s,g,cur,m);
                    if(level<2)v.lo=0;
                    if(level==0)v.hi=0;
                }
                if(t==0 && v.hi)record(m,v);
                out.lo|=v.lo;out.hi|=v.hi;
                if(t!=0)mask&=~v.lo;
                return !mask;
            });
        };
        if(t<4)go(src[t],need);
        else for(int i=0;i<7;i++)go(i,need&(t==4?rowMask[i]:colMask[i]));
        return out;
    }
    struct Option {
        Move move;
        U support;
    };
    struct Menu {
        Option opts[49];
        int n=0;
        U best=0;
        int left=-1,right=-1;
        void optimize(){
            // First try all singletons. Preserve order on equal coverage.
            for(int i=0;i<n;i++)if(popcount(opts[i].support)>popcount(best)){
                left=i;best=opts[i].support;
            }
            for(int i=0;i<n;i++)for(int j=i+1;j<n;j++){
                U a=opts[i].support|opts[j].support;
                if(popcount(a)>popcount(best)){
                    left=i;right=j;best=a;
                }
            }
        }
        void emit(){
            cout<<"*";
            for(int j=0;j<n;j++)cout<<" "<<token(opts[j].move)<<"="<<opts[j].support;
            cout<<" | "<<left<<" "<<right<<" "<<best;
        }
    };
    // Mode 0 solves only the observed word. Mode 1 stops at two new
    // contributions. Mode 2 refines just the owners of uncovered words.
    Menu select(int mode) {
        nodes=0;
        Menu ans;
        U need=mode==0?actual:all;
        Pos s{root,7,6,held};
        auto empty=[](Move,Wins){};
        Engine& w=e[0];
        int h=w.hole[6]=holes[0],cur=src[0];
        if(w.dead(s))return ans;
        w.each(s,cur,g0,[&](Move m,const Pos& p,int ng){
            U fresh=visit(p.c,p.h,ng,1,p.d-6,need,empty).lo;
            if(!fresh)return false;
            Motion model{root,g0,h};
            if(!model.spawns(cur)||!model.spawns(m.p)||w.reachable(s,g0,cur,m)<2)return false;
            U support=fresh;
            if(mode==2 && need!=all)
                support|=visit(p.c,p.h,ng,1,p.d-6,all^need,empty).lo;
            ans.opts[ans.n++]={m,support};
            need^=fresh;
            return !need || (mode==1 && ans.n==2);
        });
        ans.optimize();
        return ans;
    }
    void report(){
        for(int j=0;j<3;j++){
            auto v=select(j);
            v.emit();
            cout<<" "<<nodes<<"\n";
        }
    }
    void bench(int iter){
        for(int k=0;k<iter;k++)for(int j=0;j<3;j++){
            int r=(k+j)%3;
            auto t=Clock::now();
            auto v=select(r);
            U selected=0;
            for(int ix:{v.left,v.right})if(ix>=0&&(v.opts[ix].support&actual)){
                selected=ix+1;
                break;
            }
            auto dt=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-t).count();
            cout<<k<<" "<<r<<" "<<dt<<" "<<selected<<" "<<v.best<<" "<<nodes<<"\n";
        }
    }
    void solve(){
        nodes=0;
        auto record=[](Move m,Wins v){cout<<" "<<token(m)<<"="<<v.lo;if(v.lo!=v.hi)cout<<"/"<<v.hi;};
        cout<<"*";
        Wins z=visit(root,held,g0,0,0,all,record);
        cout<<" | "<<nodes<<" "<<z.lo<<" "<<z.hi<<"\n";
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Cover c;
    if(argc>1)for(auto& w:c.e)w.reverse=true;
    string mode=argc>1?argv[1]:"full";
    while(c.read()){
        if(mode=="scan")c.report();
        else if(mode=="bench")c.bench(stoi(argv[2]));
        else c.solve();
    }
}
