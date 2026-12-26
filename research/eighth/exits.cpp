// Public state after three locks. Enumerate full-cap exits at dig seven.
#include "base.h"
using Key=tuple<int,int,int,array<uint16_t,32>>; // locks, hold, garbage height, ordinary rows
using Prefix=array<string,3>;
struct Proof { map<Prefix,int> parents; int level=0; array<Move,10> steps{}; };
struct Exits:Engine {
    int tape[10]{},target=0;
    long long wins=0;
    map<Key,Proof> answer;
    bool read_public(){
        string supply,hs;
        if(!(cin>>supply>>hs))return false;
        int d;
        cin>>d>>initialG;
        assert(d>=1&&d<=3&&supply.size()==8&&int(hs.size())==8-d);
        root=Pos{{},3,d,int(types.find(supply[0]))};
        for(int i=3;i<10;i++)tape[i]=types.find(supply[i-2]);
        for(int i=d;i<7;i++)hole[i]=hs[i-d]-'0';
        target=hs.back()-'0';
        for(int j=0;j<20;j++){
            cin>>root.c.b[j];
            if(root.c.b[j])root.c.n=j+1;
        }
        assert(cin&&root.c.n+initialG<=20);
        return true;
    }
    // A motion check is needed only on a prefix with a geometric completion.
    struct Edge { const Pos *s; int g; Move m; int level; };
    Edge stack[10];
    void visit_all(const Pos& s,int g){
        if(s.d==7){
            wins++;
            int quality=2;
            for(int i=3;i<s.t;i++){
                auto& edge=stack[i];
                if(edge.level<0){
                    Motion pos{edge.s->c,edge.g,hole[edge.s->d]};
                    // Let shifted-spawn edges pass freely in the outer search.
                    edge.level=(!pos.spawns(tape[i])||!pos.spawns(edge.m.p))?1:
                        reachable(*edge.s,edge.g,tape[i],edge.m);
                }
                quality=min(quality,edge.level);
                if(!quality)return;
            }
            auto &a=answer[{s.t,s.h,g,s.c.b}];
            auto& level=a.parents[{token(path[3]),token(path[4]),token(path[5])}];
            level=max(quality,level);
            if(a.level<quality){
                a.level=quality;
                copy_n(path,s.t,a.steps.begin());
            }
            return;
        }
        if(dead(s))return;
        work.states++;
        each(s,tape[s.t],g,[&](Move m,const Pos& n,int ng){
            stack[s.t]={&s,g,m,-1};
            visit_all(n,ng);
            return false;
        });
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int i=0;
    for(;;){
        Exits v;
        if(!v.read_public())break;
        v.reverse=argc<2||string(argv[1])!="forward";
        auto start=Clock::now();
        v.visit_all(v.root,v.initialG);
        auto ns=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
        cout<<"@ "<<i++<<" "<<v.target<<" "<<v.work.states<<" "<<v.wins<<" "<<v.answer.size()<<" "<<ns<<"\n";
        for(auto& [key,a]:v.answer){
            auto& [t,h,g,cap]=key;
            cout<<a.level<<" "<<t<<" "<<types[h]<<" "<<g;
            for(int j=3;j<t;j++)cout<<" "<<token(a.steps[j]);
            cout<<" |";
            for(int j=0;j<20;j++)if(cap[j])cout<<" "<<j<<","<<cap[j];
            cout<<" |";
            for(auto& [key,level]:a.parents)
                cout<<" "<<level<<":"<<key[0]<<":"<<key[1]<<":"<<key[2];
            cout<<"\n";
        }
        cout<<flush;
    }
}
