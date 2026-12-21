// Extract prefix-consistent direct-drop witnesses for all efficient score pairs.
#define LIB_FRONT
#include "front.cpp"

struct Build : Solver {
    array<vector<Move>,24> route;
    void finish(Pos s,int w,Score goal) {
        if(goal==Score{0,0}) return;
        const int cur=s.t<6?q[s.t]:int(types.find(words[w][s.t-6]));
        bool found=actions(s,cur,[&](Move m,const Pos& n){
            Hits h=award(s,n,suffix(n));
            Bits cover=goal.first ? (goal.second?h.both:h.a) : h.b;
            if(!(cover>>w&1))return false;
            route[w].push_back(m);
            if(n.d==6)goal.first=0;
            if(n.d==7)goal.second=0;
            finish(n,w,goal);
            return true;
        });
        assert(found);
    }
    void construct(Pos s,int group,Score goal) {
        if(goal==Score{0,0})return;
        if(s.t==3) {finish(s,group,goal);return;}
        int size=24/groups(s.t);
        bool found=actions(s,q[s.t],[&](Move m,const Pos& n) {
            Policy child;
            if(n.t==3)child.hits=suffix(n);
            else child=early(n);
            if(!child.hits.any()) return false;
            int deg=groups(n.t)/groups(s.t);
            // Record one decomposition of the desired nondominated sum.
            map<Score,Set> choices{{{0,0},{}}};
            for(int j=group*deg;j<(group+1)*deg;j++) {
                auto opts=n.t==3?realized(child.hits,j):child.f[j];
                map<Score,Set> combined;
                for(auto& [score,parts]:choices) for(auto [a,b]:opts) {
                    Score total={score.first+a,score.second+b};
                    if(total.first>goal.first||total.second>goal.second)continue;
                    auto& pick=combined[total];
                    pick=parts;
                    pick.emplace_back(a,b);
                }
                choices=move(combined);
                if(choices.empty())return false;
            }
            if(!choices.count(goal))return false;
            for(int i=group*size;i<(group+1)*size;i++)route[i].push_back(m);
            for(int k=0;k<deg;++k) construct(n,group*deg+k,choices.at(goal)[k]);
            return true;
        });
        assert(found);
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    init();
    int i,t;
    string src,holes,tail;
    while(cin>>i>>t>>src>>holes>>tail) {
        Build s; s.direct=true;
        s.setup(src,holes,tail);
        Pos root{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;j++) {
            cin>>root.c.b[j];
            if(root.c.b[j]) root.c.n=j+1;
        }
        int k;cin>>k;
        while(k-->0){
            Score goal;
            cin>>goal.first>>goal.second;
            assert(cin);
            s.construct(root,0,goal);
            int actual_a=0,actual_b=0;
            for(int w=0;w<24;w++){
                int d=0,lock=0;
                cout<<i<<' '<<t<<' '<<goal.first<<' '<<goal.second<<' '<<s.words[w];
                for(auto m:s.route[w]) {
                    cout<<' '<<m.p<<','<<m.r<<','<<m.x<<','<<m.y;
                    ++lock;
                    if(m.y<0) {
                        d++;
                        if(d==6 && lock<=8)actual_a++;
                        if(d==7 && lock<=10)actual_b++;
                    }
                }
                cout<<'\n';
                s.route[w].clear();
            }
            assert(Score(actual_a,actual_b)==goal);
        }
        cout<<flush;
    }
}
