// Input for one conditional comparison. Source indices 0..5 are known at
// the intervention outcome. The remaining two are weighted uniformly over
// the supplied residual-bag words, with no link to the recorded suffix.
#include "base.h"
struct Rescue {
    Engine e[6];
    int q[6],start,goal,pattern,mode;
    U letter[2][7]{},all;
    bool complete=false,geometry=false;
    Move trace[8],proof[42][8];
    int length[42];
    void setup(string holes,string src,int words){
        assert(all_of(src.begin(),src.end(),[](char p){return types.find(p)<7;}));
        for(int k=0;k<=goal;k++)assert(isdigit(holes[k])&&(!k||holes[k]!=holes[k-1]));
        for(int k=0;k<6;k++)q[k]=types.find(src[k]);
        for(int j=0;j<=goal;j++)e[j].hole[6]=holes[j]-'0';
        assert(words>=1 && words<=42);
        all=(U(1)<<words)-1;
        for(int k=0;k<words;k++){
            string v;
            cin>>v;
            assert(v.size()==2);
            for(int j=0;j<2;j++){
                auto p=types.find(v[j]);
                assert(p<7);
                letter[j][p]|=U(1)<<k;
            }
        }
    }
    template<class F>
    bool edges(const Pos& state,int g,int t,int done,int p,F callback){
        Engine& w=e[done];
        // Before lock five the target is an exact bit or a total. Once
        // that total is reached, there is a single final target by eight.
        int need=goal-done;
        bool must=t<5 && (pattern>=0 ? (pattern>>(4-t))&1 : need==5-t);
        bool skip=t<5 && (pattern>=0 ? !(pattern>>(4-t)&1) : need==0);
        int budget=t>=5?7-t:must?0:3;
        // -2 moves the penultimate deadline to six, -3 to seven.
        // Finishing ahead of either deadline is allowed.
        if(pattern<=-2){
            int cut=4-pattern;
            skip=false;
            budget=need?cut-t-need:7-t;
            assert(budget>=0);
            must=!budget;
        }
        Pos u{state.c,9-budget,6,state.h};
        if(!skip && w.dead(u))return false;
        return w.each(u,p,g,[&](Move m,const Pos& next,int ng){
            int dig=next.d-6;
            if(skip && dig)return false;
            assert(!must||dig);
            auto valid=[&](){
                if(geometry)return true;
                Motion v{state.c,g,w.hole[6]};
                if(!v.spawns(p)||!v.spawns(m.p))return mode==1;
                return w.reachable(u,g,p,m)>=mode;
            };
            trace[t]=m;
            return callback(next,ng,done+dig,valid);
        });
    }
    // Relaxed lower bound on the ordinary rows which have to vanish
    // before each target. Each dig leaves a cell above its anchor.
    bool blocked(const Cap& c,int t,int done){
        int cut=pattern>=-1?5:4-pattern;
        int height=0,gaps=0,filled=0;
        int floors[10]{};
        for(int k=done;k<=goal;k++){
            int h=e[k].hole[6];
            height=max(height,floors[h]);
            while((c.b[height]>>h)&1)++height;
            floors[h]=height+1;
            while(filled<height)gaps+=10-popcount(c.b[filled++]);
            int spare=k==goal?7-t-(k-done):cut-t-(goal-done);
            if(gaps>4*spare+3*(k-done))return true;
        }
        return false;
    }
    U walk(const Pos& state,int g,int t,int done,U pending){
        if(done>goal){
            if(mode==2)for(U b=pending;b;b&=b-1){
                int j=countr_zero(b);
                length[j]=t;
                copy(trace+start,trace+t,proof[j]+start);
            }
            return pending;
        }
        assert(t<8 && (t<5||pattern<=-2||done==goal));
        if(e[0].reverse && blocked(state.c,t,done))return 0;
        U out=0;
        auto visit=[&](int p,U bits){
            if(!bits)return;
            edges(state,g,t,done,p,[&](const Pos& next,int ng,int d,auto valid){
                U hit=walk(next,ng,t+1,d,bits&~out);
                if(hit && valid())out|=hit;
                return !(bits&~out);
            });
        };
        if(t<6)visit(q[t],pending);
        else for(int p=0;p<7;p++)visit(p,letter[t-6][p]&pending);
        return out;
    }
    bool emit(const string& id,const Pos& s,int g,int done){
        U hits=walk(s,g,max(start,2),done,all);
        if(!hits)return false;
        cout<<mode<<" "<<id<<" "<<hits<<"\n";
        if(mode==2)for(U b=hits;b;b&=b-1){
            int j=countr_zero(b);
            cout<<"W "<<j;
            for(int r=start;r<length[j];r++)cout<<" "<<token(proof[j][r]);
            cout<<"\n";
        }
        return !complete && hits==all && mode==2;
    }
    void solve(const Pos& s,int g,int done){
        for(mode=2;mode>=1;mode--){
            if(start>=2){emit("-/-",s,g,done);continue;}
            bool perfect=edges(s,g,0,0,q[0],[&](const Pos& a,int ga,int da,auto validA){
                if(!validA())return false;
                return edges(a,ga,1,da,q[1],[&](const Pos& b,int gb,int db,auto validB){
                    if(!validB())return false;
                    return emit(token(trace[0])+"/"+token(trace[1]),b,gb,db);
                });
            });
            if(perfect){
                cout<<"perfect\n";
                break;
            }
        }
        cout<<"@\n";
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int start,pattern,goal,done,g,n,m;
    string holes,src;
    char held;
    while(cin>>start>>pattern>>goal>>done>>holes>>src>>held>>g>>n){
        assert((start==0||start==2||start==3||start==5)&&goal>=4&&goal<=5);
        assert(holes.size()==size_t(goal+1)&&src.size()==6&&g+n<=20&&n>=0);
        assert(types.find(held)<7);
        Rescue s{};
        s.complete=argc>1 && string(argv[1])=="complete";
        s.geometry=argc>1 && string(argv[1])=="geometry";
        s.start=start;s.pattern=pattern;s.goal=goal;
        Pos root{{},0,0,int(types.find(held))};
        root.c.n=n;
        for(int j=0;j<n;j++)cin>>root.c.b[j];
        cin>>m;
        s.setup(holes,src,m);
        for(auto& e:s.e)e.reverse=argc==1;
        s.solve(root,g,done);
    }
}
