// Public alternative to a single Wide landing. The NEXT two cycles
// may adapt to the one new piece, first seen after the landing.
#include "cycles.h"
struct Probe:Cycle{
    struct Rec {
        Mask wins;
        bool any=false;
        array<Move,3> sample{};
        array<Path6,7> proof{};
    };
    map<int,Rec> rec;
    struct Exact {
        int code;
        array<Move,3> path;
        Mask mask;
        const Reply* reply;
    };
    vector<Exact> exact;
    void middle(const Pos& a,int g,int t,int d,int code){
        if(t==3){
            auto& entry=rec[code];

            for(int j=0;j<3;j++){
                if(grades[j]<0){
                    kernel[j].hole[6]=holeAt[j];
                    grades[j]=grade(kernel[j],before[j],height[j],src[j],route[j]);
                }
                if(grades[j]<level)return;
            }
            if(!entry.any){
                entry.any=true;
                copy_n(route.begin(),3,entry.sample.begin());
            }
            auto it=cache.find(key(a,g));
            if(it==cache.end()){
                it=cache.try_emplace(key(a,g)).first;
                offset=3;
                it->second.wins=tail(a,g,0,0,all,it->second);
                offset=0;
            }
            if(verbose)for(int j=0;j<7;j++)if(!entry.wins[j]&&it->second.wins[j]){
                auto& path=entry.proof[j];
                copy_n(route.begin(),3,path.begin());
                copy_n(it->second.way[j].begin(),3,path.begin()+3);
            }
            entry.wins|=it->second.wins;
            exact.push_back({code,{route[0],route[1],route[2]},it->second.wins,&it->second});
            return;
        }
        moves(a,g,t,d,src[t],[&](const Pos& v,int ng,Move m,int r,int nd,const Pos& s,Engine& w){
            route[t]=m;
            before[t]=s;height[t]=g;holeAt[t]=w.hole[6];grades[t]=-1;
            middle(v,ng,t+1,nd,(code<<5)|(m.p<<2)|((nd-d)<<1)|r);
            return false;
        });
    }

    static void outputPair(int label,const Rec& r){
        cout<<"C "<<label<<" "<<r.wins.to_ulong();
        for(auto m:r.sample)cout<<" "<<token(m);
        cout<<"\n";
    }
    void runAfter(){
        for(auto& w:kernel)w.reverse=false;
        words.resize(7);
        char held;
        int g,pool;
        Pos root{};
        while(cin>>holes>>q>>held>>pool>>g>>root.c.n){
            root.c.b.fill(0);
            for(int j=0;j<root.c.n;j++)cin>>root.c.b[j];
            assert(cin&&q.size()==5&&holes.size()==5&&root.c.n+g<=20&&pool);
            auto start=clock();nodes=0;cache.clear();rec.clear();exact.clear();
            all=pool;
            for(auto& v:by)for(auto& m:v)m.reset();
            for(int j=0;j<5;j++)src[j]=types.find(q[j]);
            for(int j=0;j<2;j++)by[j][src[3+j]]=all;
            for(int j=0;j<7;j++)by[2][j]=1<<j;
            startCells=cells(root.c);
            root.h=types.find(held);offset=0;
            middle(root,g,0,0,0);
            auto used=clock()-start;
            for(auto& [k,r]:rec)if(r.any){
                outputPair(k,r);
                if(verbose)for(int p=0;p<7;p++)if(r.wins[p]){
                    cout<<"W "<<types[p];
                    for(auto m:r.proof[p])cout<<" "<<token(m);
                    cout<<"\n";
                }
            }
            for(auto& x:exact){
                cout<<"P "<<x.code<<" "<<x.mask.to_ulong();
                for(auto m:x.path)cout<<" "<<token(m);
                cout<<"\n";
                if(verbose)for(int j=0;j<7;j++)if(x.mask[j]){
                    cout<<"T "<<types[j];
                    for(auto m:x.reply->way[j])cout<<" "<<token(m);
                    cout<<"\n";
                }
            }
            cout<<"@ "<<nodes<<" "<<used<<"\n";
        }
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);cin.tie(nullptr);readRules();
    static Probe solver;
    solver.verbose=argc>1;
    solver.level=argc>2?1:2;
    solver.runAfter();
}
