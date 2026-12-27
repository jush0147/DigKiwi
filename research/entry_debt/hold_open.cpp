// Preserve the OPTION to satisfy all live obligations for 1..6 locks.
// Every edge is a landing. Histories sharing a state can be merged.
// Information travels from a child back to a parent in reveal blocks.
#include "joint_impl.h"
#include <bitset>
#include <ctime>
using Mask=bitset<210>;
using Profile=array<Mask,7>;
struct Branch {
    int grade;
    Move m;
    Pos s;
    int g;
    vector<Branch> kids;
};
struct Test:Joint{
    int limit=6,at=9;
    Engine freeEngine[6];
    vector<string> words;
    Mask by[3][7],all;
    vector<Mask> blocks[3];
    long nodes,branches;
    struct Route{
        int len;
        array<Move,9> path;
        const Branch* release;
    };
    Route trace[10][8][210]{};
    bool emit;
    int mode;
    void expand(string prefix,unsigned pool){
        if(prefix.size()==3){words.push_back(prefix);return;}
        if(!pool)pool=127;
        for(int j=0;j<7;j++)if(pool>>j&1)expand(prefix+types[j],pool^(1u<<j));
    }
    void setup(int pool){
        words.clear();all.reset();
        expand("",pool);
        assert(words.size()<=210);
        for(int t=0;t<3;t++){
            for(auto& x:by[t])x.reset();
            blocks[t].clear();
            for(int i=0;i<int(words.size());i++){
                all.set(i);
                if(!i||words[i].compare(0,t,words[i-1],0,t))blocks[t].emplace_back();
                blocks[t].back().set(i);
                by[t][types.find(words[i][t])].set(i);
            }
        }
    }
    void update(Mask& a,const Mask& b,int t,int j,Move m,bool last){
        Mask gained;
        if(t>=3){
            gained=b&~a;
            a|=b;
        }else for(const auto& x:blocks[t])if((b&x).count()>(a&x).count()){
            a=(a&~x)|(b&x);
            gained|=b&x;
        }
        if(!emit||level!=2||gained.none())return;
        for(int i=0;i<int(words.size());i++)if(gained[i]){
            auto& r=trace[t][j][i];
            r=last?Route{t+1,{},nullptr}:trace[t+1][j][i];
            r.path[t]=m;
        }
    }
    void output(Mask mask,int j){
        for(int i=0;i<int(words.size());i++)if(mask[i]){
            auto& r=trace[0][j][i];
            assert(r.len>=6&&r.len<=9);
            cout<<"W "<<j<<" "<<words[i];
            for(int a=0;a<r.len;a++)cout<<" "<<token(r.path[a]);
            cout<<" /";
            if(j>0&&j<7){
                auto* b=r.release;
                assert(b&&(b->s.t==j||b->s.d==target));
                while(b->s.d<target){
                    auto it=find_if(b->kids.begin(),b->kids.end(),[](const Branch& x){return x.grade==2;});
                    assert(it!=b->kids.end());
                    b=&*it;
                    cout<<" "<<token(b->m);
                }
            }
            cout<<"\n";
        }
    }
    int grade(Engine& w,const Pos& a,int g,int cur,Move m){
        Motion v{a.c,g,w.hole[6]};
        if(!v.spawns(cur)||!v.spawns(m.p))return 1;
        return w.reachable(a,g,cur,m);
    }
    // Enumerate ALL feasible prefixes, retaining delayed-release options
    // even on routes which enter an already known terminal state.
    int tree(Branch& b){
        int t=b.s.t,d=b.s.d;
        if(d<due[t])return 0;
        if(d==target)return 2;
        int slack=6;
        for(int u=t+1;u<=6;u++)if(due[u]>d)slack=min(slack,u-t-(due[u]-d));
        if(slack<0)return 0;
        assert(slack<=2&&t<6);
        auto& w=e[t];w.hole[6]=holes[d]-'0';
        int cur=types.find(q[t]);
        Pos s{b.s.c,9-slack,6,b.s.h};
        if(w.dead(s))return 0;
        int high=0;
        w.each(s,cur,b.g,[&](Move m,const Pos& a,int ng){
            Branch v{0,m,{a.c,t+1,d+a.d-6,a.h},ng,{}};
            int completion=tree(v);
            if(!completion)return false;
            v.grade=min(completion,grade(w,s,b.g,cur,m));
            if(v.grade){
                high=max(high,v.grade);
                b.kids.push_back(std::move(v));
            }
            return false;
        });
        return high;
    }

    // There are at most 3 non-digs. The remaining letters are all known
    // at the fourth placement. New holes cannot pass the first six.
    Mask searchFree(const Pos& a,int g,int t,int d,const Mask& need){
        if(d==limit)return need;
        int spare=at-limit+d-t;
        if(spare<0)return {};
        ++nodes;
        Pos s{a.c,9-spare,6,a.h};
        auto& w=freeEngine[d];
        if(w.dead(s))return {};
        Mask out;
        auto visit=[&](int cur,const Mask& set){
            w.each(s,cur,g,[&](Move m,const Pos& v,int ng){
                Mask pending=t<3?set:(set&~out);
                Mask child=searchFree(v,ng,t+1,d+v.d-6,pending);
                if(child.none()||grade(w,s,g,cur,m)<level)return false;
                update(out,child,t,mode,m,d+v.d-6==limit);
                return (set&~out).none();
            });
        };
        if(t<6)visit(types.find(q[t]),need);
        else for(int p=0;p<7;p++){
            Mask u=need&by[t-6][p];
            if(u.any())visit(p,u);
        }
        return out;
    }
    Profile solve(const Branch& b){
        ++branches;
        Profile z{};
        int t=b.s.t;
        mode=t;
        z[t]=searchFree(b.s,b.g,t,b.s.d,all);
        if(emit&&level==2)for(int i=0;i<int(words.size());i++)
            if(z[t][i])trace[t][t][i].release=&b;
        if(b.s.d==target){
            for(int j=t+1;j<=6;j++){
                z[j]=z[t];
                if(emit&&level==2)copy_n(trace[t][t],words.size(),trace[t][j]);
            }
        }else if(z[t].any()){
            for(auto& child:b.kids)if(child.grade>=level){
                Profile next=solve(child);
                for(int j=t+1;j<=6;j++)update(z[j],next[j],t,j,child.m,false);
            }
        }
        for(int k=t;k<6;k++)
            assert(z[k].count()>=z[k+1].count());
        return z;
    }
    Mask baseline(const Branch& root,Move wide){
        int cur=types.find(q[0]);
        Pos s{root.s.c,6,6,root.s.h};
        auto& w=freeEngine[0];
        Mask result;mode=7;
        w.each(s,cur,root.g,[&](Move m,const Pos& v,int ng){
            if(m.p==wide.p&&m.x==wide.x&&m.y==wide.y&&
               model[m.p][m.r].shape==model[wide.p][wide.r].shape){
                if(grade(w,s,root.g,cur,m)>=level)
                    update(result,searchFree(v,ng,1,v.d-6,all),0,7,m,false);
                return true;
            }
            return false;
        });
        return result;
    }
    void run(){
        int pool,g,n;
        char hold;
        for(auto& w:e)w.reverse=false;
        for(auto& w:freeEngine)w.reverse=false;
        while(cin>>holes>>q>>hold>>pool>>g>>n){
            Cap c;c.n=n;
            for(int j=0;j<n;j++)cin>>c.b[j];
            for(auto& x:due)cin>>x;
            Move wide;cin>>wide.p>>wide.r>>wide.x>>wide.y;
            assert(cin&&g>=6&&q.size()==6&&int(holes.size())>=6);
            for(int d=0;d<6;d++)freeEngine[d].hole[6]=holes[d]-'0';
            setup(pool);target=due[6];nodes=branches=0;
            auto start=clock();
            Branch root{2,{},{c,0,0,int(types.find(hold))},g,{}};
            int ok=tree(root);
            assert(ok==2);
            Profile low{};
            Mask bw{};
            for(level=2;level>=1;level--){
                auto z=solve(root);
                auto fixed=baseline(root,wide);
                assert(fixed.count()<=z[0].count());
                if(level==2){
                    low=z;bw=fixed;
                    if(emit){
                        for(int j=0;j<=6;j++)output(z[j],j);
                        output(fixed,7);
                    }
                }else{
                    cout<<"@ "<<words.size()<<" "<<root.kids.size();
                    for(int j=0;j<=6;j++)assert(low[j].count()<=z[j].count());
                    assert(bw.count()<=fixed.count());
                    for(auto& x:low)cout<<" "<<x.count();
                    cout<<" "<<bw.count();
                    for(auto& x:z)cout<<" "<<x.count();
                    cout<<" "<<fixed.count();
                }
            }
            cout<<" "<<nodes<<" "<<branches<<" "<<clock()-start<<endl;
        }
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Test test;test.emit=argc>1;test.run();
}
