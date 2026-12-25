// A public-input solver for the joint event, with a fixed-prefix witness.
// Baseline geometry and piece order follow Attainable. No archived labels.
#define LIB_FRONT
#include "../attainable/front.cpp"
#include "motion.h"


using Clock=chrono::steady_clock;
struct Range { Bits lo=0,hi=0; };
struct Root {
    Move move;
    Bits best=0,combined=0;
    array<Move,3> path{};
    int low()const{return popcount(best);}
    int high()const{return popcount(combined);}
};
struct Counters{
    long long states=0,placements=0,checks=0,bfs=0,prefixes=0;
};
string token(Move m) {
    return to_string(m.p)+","+to_string(m.r)+","+to_string(m.x)+","+to_string(m.y);
}
struct Engine:Solver {
    Counters work;
    Move path[10]{};
    bool early=false,reverse=true;
    bool pauseFirst=false,finding=false,delayed=false;
    int skipped=-1,refined=0;
    bool universal=false;
    int initialG;
    Pos root;
    vector<Root> table;
    array<array<Move,10>,24> witness{};
    int lengths[24]{};
    bool emit=false;
    bool read(){
        string src,holes,bag;
        if(!(cin>>src>>holes>>bag))return false;
        setup(src,holes,bag);
        direct=false;
        root=Pos{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;++j){
            cin>>root.c.b[j];
            if(root.c.b[j])root.c.n=j+1;
        }
        cin>>initialG;
        assert(cin && initialG>=7 && initialG<=9);
        return true;
    }
    static int spare(const Pos& s){return (s.d<6?2:3)-s.t+s.d;}
    bool dead(const Pos& s)const{
        int avail=spare(s),h=hole[s.d],gaps=0;
        for(int j=0;s.c.b[j]>>h&1;j++){
            if(slices[s.c.b[j]]>avail)return true;
            gaps+=10-popcount(s.c.b[j]);
        }
        return gaps>4*avail;
    }
    // Once only one preparation is left, every blocked bottom row
    // must be completed by this placement, including its lowest row.
    template<class F>
    bool each(const Pos& s,int now,int g,F action) {
        int h=hole[s.d],budget=spare(s);
        U top=s.c.window(0);
        for(int p:{now,s.h}){
            int held=p==now?s.h:now;
            auto offer=[&](Form f,int y,U mask){
                work.placements++;
                int gain=(y==-1);
                Pos next{s.c.put(max(y,0),mask),s.t+1,s.d+gain,held};
                int ng=g;
                if(gain)ng=max(3,g-1);
                else{
                    bool clear=false;
                    for(int i=y;mask;i++,mask>>=10){
                        if(i+g>=20)return false;
                        if(((s.c.b[i]|mask)&row)==row)clear=true;
                    }
                    if(!clear)ng=9;
                }
                if(next.c.n+ng>20)return false;
                Move m{p,f.rot,f.x,y};
                path[s.t]=m;
                return action(m,next,ng);
            };
            for(auto f:digs[p][h])if(!(top&(f.m>>10)) && offer(f,-1,f.m>>10))return true;
            if(budget>0){
                if(budget==1 && (top>>h&1)){
                    U need=row^(top&row);
                    for(auto f:shapes[p])if((f.m&row)==need && !(top&f.m) && offer(f,0,f.m))return true;
                }else for(auto f:shapes[p]){
                    for(int y=0;y<=s.c.n;y++){
                        if(s.c.window(y)&f.m)continue;
                        U below=y?s.c.window(y-1):((top<<10)|(row^(U(1)<<h)));
                        if((below&f.m) && offer(f,y,f.m))return true;
                    }
                }
            }
            if(now==s.h)break;
        }
        return false;
    }
    int reachable(const Pos& s,int g,int cur,Move m){
        work.checks++;
        Motion v{s.c,g,hole[s.d]};
        if(v.straight(m))return 2;
        if(!v.spawns(m.p)||!v.spawns(cur))return 0;
        if(reverse){int v0=v.reverseCheck(m);if(v0>=0)return v0;}
        work.bfs++;
        if(v.walk(m,false,cur==m.p?39:38))return 2;
        return v.walk(m,true,2048)?1:0;
    }
    Range solve(const Pos& s,int g,Bits needed){
        if(s.d==7)return {needed,needed};
        if(dead(s))return {};
        work.states++;
        Range out;
        auto accept=[&](int cur,Bits mask){
            each(s,cur,g,[&](Move m,const Pos& n,int ng){
                Bits pending=mask&~out.lo;
                Range hits=solve(n,ng,pending);
                if(!(hits.hi&~out.hi) && !hits.lo)return false;
                int level=reachable(s,g,cur,m);
                if(level)out.hi|=hits.hi;
                if(level==2){
                    if(emit)for(Bits b=hits.lo;b;b&=b-1){
                        int i=countr_zero(b);
                        witness[i][s.t]=m;
                        if(n.d==7)lengths[i]=n.t;
                    }
                    out.lo|=hits.lo;
                }
                return (out.lo&mask)==mask;
            });
        };
        if(s.t<6)accept(q[s.t],needed);
        else for(int p:bag){
            Bits v=needed&prob[s.t-6][p];
            if(v)accept(p,v);
        }
        return out;
    }
    bool visit(Root& a,const Pos& s,int g,bool lower){
        if(dead(s))return false;
        work.states++;
        return each(s,q[s.t],g,[&](Move m,const Pos& n,int ng){
            if(dead(n))return false;
            if(s.t<2){
                int level=reachable(s,g,q[s.t],m);
                return level && visit(a,n,ng,lower&&level==2);
            }
            // Delay only the action that joins a restricted prefix to a
            // fully known word. Its turn is *still* before the third reveal.
            int level=delayed?-1:reachable(s,g,q[s.t],m);
            if(!level)return false;
            work.prefixes++;
            Range v=solve(n,ng,ALL);
            if(!v.hi)return false;
            if(delayed)level=reachable(s,g,q[s.t],m);
            if(!level)return false;
            a.combined|=v.hi;
            if(level==2 && lower && popcount(v.lo)>a.low()){
                a.best=v.lo;
                copy_n(path,3,a.path.begin());
            }
            return (early && a.best==ALL) || (finding && a.best);
        });
    }
    int run(){
        if(dead(root))return -1;
        work.states++;
        struct Candidate{ Move m; Pos n; int ng; };
        vector<Candidate> starts;
        each(root,q[0],initialG,[&](Move m,const Pos& n,int ng){
            if(!dead(n))starts.push_back({m,n,ng});
            return false;
        });
        stable_partition(starts.begin(),starts.end(),[](const Candidate& a){return a.m.y<0;});
        Candidate saved{};
        for(auto& cand:starts){
            auto& [m,n,ng]=cand;
            int level=reachable(root,initialG,q[0],m);
            if(!level)continue;
            path[0]=m;
            finding=pauseFirst && skipped<0 && level==2;
            table.push_back(Root{m});
            if(visit(table.back(),n,ng,level==2)){
                if(table.back().best==ALL){universal=true;return int(table.size())-1;}
                assert(finding);
                skipped=int(table.size())-1;
                saved=cand;
            }
        }
        if(skipped>=0){
            bool enough=true;
            for(int j=0;j<int(table.size());j++)
                if(j!=skipped && table[j].high()>table[skipped].low())enough=false;
            if(enough)return skipped;
            // The initial witness was insufficient. Complete the deferred
            // root, charging any repeated work in all counters.
            finding=false;
            refined=1;
            path[0]=saved.m;
            visit(table[skipped],saved.n,saved.ng,true);
        }
        int best=-1,largest=0;
        for(auto& a:table)largest=max(largest,a.high());
        if(!largest)return -1;
        for(int i=0;i<int(table.size());i++){
            if(!table[i].low())continue;
            bool ok=true;
            for(int j=0;j<int(table.size());j++)if(i!=j&&table[j].high()>table[i].low())ok=false;
            if(ok&&(best<0||table[i].low()>table[best].low()))best=i;
        }
        return best<0?-2:best;
    }
    void traces(const Root& a,int id){
        Pos s=root;
        int g=initialG;
        for(auto target:a.path){
            Pos next{};
            int newG=0;
            bool found=each(s,q[s.t],g,[&](Move m,const Pos& n,int ng){
                if(token(m)!=token(target))return false;
                next=n;newG=ng;return true;
            });
            assert(found);
            s=next;g=newG;
        }
        emit=true;
        Range v=solve(s,g,a.best);
        assert(v.lo==a.best);
        for(Bits b=a.best;b;b&=b-1){
            int i=countr_zero(b);
            cout<<"! "<<id<<' '<<words[i];
            for(auto m:a.path)cout<<' '<<token(m);
            assert(lengths[i]>=7&&lengths[i]<=10);
            for(int t=3;t<lengths[i];t++)cout<<' '<<token(witness[i][t]);
            cout<<'\n';
        }
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    assert(argc>=2);
    readRules();
    string mode=argv[1];
    int id=0;
    assert(mode=="forward"||mode=="reverse"||mode=="full"||mode=="cap"||mode=="defer");
    for(;;){
        Engine e;
        if(!e.read())break;
        e.reverse=mode!="forward";
        e.delayed=mode!="forward"&&mode!="reverse";
        e.early=mode=="cap"||mode=="defer";
        e.pauseFirst=mode=="defer";
        auto start=Clock::now();
        int winner=e.run();
        long dt=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
        auto w=e.work;
        cout<<"# "<<id<<' '<<dt<<' '<<w.states<<' '<<w.placements<<' '<<w.checks<<' '<<w.bfs<<' '<<w.prefixes
            <<' '<<(winner<0?(winner==-1?"zero":"open"):token(e.table[winner].move))
            <<' '<<(winner<0?0:e.table[winner].best)<<' '<<e.table.size()<<' '<<e.skipped<<' '<<e.refined<<' '<<e.universal<<'\n';
        if(argc>2){
            for(auto& a:e.table)if(a.combined)cout<<"+ "<<id<<' '<<token(a.move)<<' '<<a.low()<<' '<<a.high()<<'\n';
            if(winner>=0)e.traces(e.table[winner],id);
        }
        ++id;
    }
}
