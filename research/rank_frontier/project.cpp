// Ex post reconstruction of the moving top-56, using every true refill
// from #78 A. No counters here are from the prospective CPU experiment.
#include "../rolling_graph/graph.hpp"
#include "archive.hpp"
using graph::BW;
using graph::command;
constexpr U high=~U(0);
U key(U v){return v&~graph::first_mask;}
U packed(const Position& s){return graph::pack(s.board,s.held,s.digs,s.first,s.score);}
int rebind_code(int t,const Position& s,int raw){
    return t==0?100*raw+99:t==1?100*(s.first/100)+raw:s.first;
}
void children(vector<U>& out,const Position& s,const Input& a,int t,int tag){
    Cert x;generate(x,context(s,a,t),INF);
    for(int i=0;i<x.n;++i){
        const auto& e=x.edge[i];
        assert(s.digs+e.dig<a.g);
        int trail=tag<0?rebind_code(t,s,e.cmd):128*tag+e.cmd;
        out.push_back(graph::pack(e.board,e.held,s.digs+e.dig,trail,e.cost-86*s.digs));
    }
}
void collapse(vector<U>& v){
    sort(v.begin(),v.end());
    v.erase(unique(v.begin(),v.end(),[](U a,U b){return key(a)==key(b);}),v.end());
}
string hexboard(U b){
    string s;
    do{s.push_back("0123456789abcdef"[b&15]);b>>=4;}while(b);
    reverse(s.begin(),s.end());return s;
}
static ofstream example("target/witness.txt");
constexpr int extras[]={0,1,2,4,8,16,32};
void compare(int game,int step,int t,const Input& a,const Input& b,
             const Profile& prev,const Profile& cur){
    cout<<game<<','<<step<<','<<a.g<<','<<t+1<<',';
    if(!prev.used[t+1] || !cur.used[t] ||
        (prev.n[t+1] && prev.kept[t+1][0].digs==a.g)){
        cout<<(!prev.used[t+1]?"past":!cur.used[t]?"absent":"hit");
        for(int i=0;i<18+3*int(size(extras));++i)cout<<',';
        cout<<'\n';return;
    }
    int m=prev.n[t],n=t?cur.n[t-1]:1,oldb=prev.n[t+1],keep=cur.n[t];
    const auto* left=prev.kept[t];
    Position root{b.board,b.z,b.hold,0,-1,0};
    const auto* right=t?cur.kept[t-1]:&root;
    int live[BW],common=0;fill_n(live,m,-1);
    vector<U> old,added;
    for(int j=0;j<n;j++){
        int i=0;
        for(;i<m;i++)if(left[i].board==right[j].board && left[i].held==right[j].held){
            assert(live[i]==-1 && left[i].digs==right[j].digs);
            live[i]=j;common++;break;
        }
        if(i==m)children(added,right[j],b,t,-1);
    }
    assert(t || common==1);
    for(int i=0;i<m;i++)children(old,left[i],a,t+1,i);
    sort(old.begin(),old.end());
    collapse(added);
    // An old state has one source per incoming parent (min raw command).
    // For every global rank retain best current binding, and, separately,
    // a counterfactual retaining only the old winning source.
    vector<U> live_all,one;
    vector<U> tail[BW];
    int ranks=0,sources=0,head=0;
    U cutoff=0,c56=0,c112=0,c224=0;
    for(size_t j=0;j<old.size();){
        U q=key(old[j]);int last=-1,win=8192,tied=8192,bind=8192;
        ++ranks;
        if(ranks==oldb)cutoff=q;
        if(ranks==56)c56=q;
        if(ranks==112)c112=q;
        if(ranks==224)c224=q;
        while(j<old.size() && key(old[j])==q){
            int c=command(old[j++]),i=c/128,raw=c%128;
            if(last==i)continue;
            last=i;++sources;
            if(ranks<=oldb)head++;else tail[i].push_back(q);
            int prior=rebind_code(t+1,left[i],raw);
            int now=live[i]<0?8192:rebind_code(t,right[live[i]],raw);
            if(prior<win){win=prior;tied=now;}
            bind=min(bind,now);
        }
        if(ranks<=oldb)assert((q|win)==packed(prev.kept[t+1][ranks-1]));
        if(bind<8192)live_all.push_back(q|bind);
        if(tied<8192)one.push_back(q|tied);
    }
    assert(oldb==min(ranks,t==3?1:BW));
    if(ranks<=oldb)cutoff=high;
    if(ranks<=56)c56=high;
    if(ranks<=112)c112=high;
    if(ranks<=224)c224=high;
    // Independent comparison against complete current ordered beam.
    vector<U> merged;
    merge(added.begin(),added.end(),live_all.begin(),live_all.end(),back_inserter(merged));
    merged.erase(unique(merged.begin(),merged.end(),[](U x,U y){return key(x)==key(y);}),merged.end());
    assert(keep==min(int(merged.size()),BW));
    for(int i=0;i<keep;i++)assert(merged[i]==packed(cur.kept[t][i]));
    auto through=[&](U q){
        return int(upper_bound(merged.begin(),merged.begin()+keep,q|graph::first_mask)-merged.begin());
    };
    int g=through(cutoff),lost=0,wrong=0,carried=0;
    auto find=[](const vector<U>& v,U q){
        auto it=lower_bound(v.begin(),v.end(),q);
        return it!=v.end() && key(*it)==q?*it:high;
    };
    for(int j=0;j<g;j++){
        U q=key(merged[j]),fresh=find(added,q),single=find(one,q);
        U trial=min(fresh,single);
        carried+=find(live_all,q)!=high;
        if(trial==merged[j])continue;
        bool gone=trial==high;
        lost+=gone;wrong+=!gone;
        static bool printed[4][2];
        if(!printed[t][gone]){
            printed[t][gone]=true;
            auto s=graph::unpack(merged[j]);
            example<<"game "<<game<<" lock "<<step<<" depth "<<t+1<<" rank "<<j+1
                   <<" board "<<hexboard(s.board)<<" hold "<<pc[s.held]<<" digs "<<s.digs
                   <<" score "<<s.score<<" correct "<<s.first<<" single "<<(gone?-1:command(trial))<<'\n';
            auto it=lower_bound(old.begin(),old.end(),q);
            for(;it!=old.end() && key(*it)==q;++it){
                int c=command(*it),i=c/128,raw=c%128;
                example<<"  old parent "<<i+1<<" old code "<<rebind_code(t+1,left[i],raw)
                       <<" raw "<<raw<<" current parent "<<live[i]+1<<" current code "
                       <<(live[i]<0?-1:rebind_code(t,right[live[i]],raw))<<'\n';
            }
            if(fresh!=high)example<<"  new source code "<<command(fresh)<<'\n';
        }
    }
    int affected=0,extra=0,worst=0;
    const U limit=keep==BW?key(merged[BW-1]):high;
    for(int i=0;i<m;i++)if(live[i]>=0){
        int u=upper_bound(tail[i].begin(),tail[i].end(),limit)-tail[i].begin();
        affected+=u>0;extra+=u;worst=max(worst,u);
    }
    bool full=g==BW || cutoff==high || !common;
    cout<<"ok,"<<m<<','<<n<<','<<common<<','<<keep<<','<<ranks<<','<<sources<<','<<head
        <<','<<g<<','<<full<<','<<carried<<','<<lost<<','<<wrong
        <<','<<through(c56)<<','<<through(c112)<<','<<through(c224)
        <<','<<affected<<','<<extra<<','<<worst;
    for(int k:extras){
        U first_missing=high;
        int stored=head;
        for(int i=0;i<m;i++){
            auto& v=tail[i];
            stored+=min(k+1,int(v.size())); // includes one key-only sentinel
            if(live[i]>=0 && k<int(v.size()))first_missing=min(first_missing,v[k]);
        }
        int safe=lower_bound(merged.begin(),merged.begin()+keep,first_missing)-merged.begin();
        bool done=first_missing==high || safe==BW;
        assert(safe>=g && done==(k>=worst));
        cout<<','<<safe<<','<<done<<','<<stored;
    }
    cout<<'\n';
}
int main(int argc,char** argv){
    assert(argc==2);
    setup();graph::prepare();load_trials(atoi(argv[1]));
    assert(int(::data.size())==atoi(argv[1]));
    cout<<"game,lock,before,depth,status,oldparents,newparents,common,kept,oldstates,edges,head,global,full,carried,lost,wrong,b56,b112,b224,affected,extra,worst";
    for(int k:extras)cout<<",safe"<<k<<",full"<<k<<",stored"<<k;
    cout<<'\n';
    int game=0;
    for(auto& tasks : ::data){
        ++game;graph::fresh();
        Profile profiles[2];
        for(int j=0;j<int(tasks.size());++j){
            auto& q=tasks[j];
            auto& cur=profiles[j%2];cur=Profile{};
            auto r=graph::run<4>(q.a,150,&cur);
            assert(q.cmd==r.cmd && q.bak==r.backup && q.work==r.work && q.read==r.read);
            if(q.event){
                assert(j>0 && tasks[j-1].d==q.d && tasks[j-1].a.g>=3);
                for(int t=0;t<4;t++)compare(game,j+1,t,tasks[j-1].a,q.a,profiles[1-j%2],cur);
            }
        }
    }
}
