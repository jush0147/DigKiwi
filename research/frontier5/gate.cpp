// After freeze. Find all eligible replacements and their primary rank keys
// without constructing the entire state profile for every candidate.
#include "schedule.h"
#include <ctime>
struct State5 { Pos root; int g; };
struct Gate:Schedule {
    int h[H];
    State5 readState(){
        int g,n;
        char held;
        string holes,src;
        cin>>holes>>src>>held>>g>>n;
        assert(cin && holes.size()==H && src.size()==H);
        Pos r{{},0,0,int(types.find(held))};
        r.c.n=n;
        for(int i=0;i<n;i++)cin>>r.c.b[i];
        for(int i=0;i<H;i++){
            q[i]=types.find(src[i]);
            h[i]=e[i].hole[6]=holes[i]-'0';
        }
        return {r,g};
    }
    bool ask(const State5& s,int a,int mode){
        goal=0;
        level=mode;
        for(int j=0;j<H;j++)if(a>>(4-j)&1)by[goal++]=j+1;
        return visit(s.root,s.g,0,0);
    }
    void compare(vector<State5>& v,vector<unsigned>& accepted){
        auto& base=v[0];
        // Only candidates which can dig four could improve a three-plus base.
        vector<int> shortList;
        for(int j=1;j<int(v.size());j++)if(ask(v[j],15,2))shortList.push_back(j);
        if(shortList.empty())return;
        // All possible base scores at five are handled by these three cases.
        int high=ask(base,15,1)?(ask(base,31,1)?5:4):3;
        if(high==5)return;
        if(high==4)erase_if(shortList,[&](int j){return !ask(v[j],31,2);});
        if(shortList.empty()||!ask(base,7,2))return;
        unsigned disproved=0,proved=0;
        for(int j:shortList){
            unsigned lo=high==4?~0u:adaptive(v[j].root,v[j].g,H,2,weaker[15]);
            // The complement of lo is upward closed. Test just its minima
            // on the base. In the only nontrivial case no four can succeed.
            bool lost=false;
            for(int a=16;a<M;a++){
                unsigned bit=1u<<a;
                if((lo|disproved)&bit || popcount(unsigned(a))>high)continue;
                if((weaker[a]&~lo)!=bit)continue;
                if((proved&bit)||ask(base,a,1)){proved|=bit;lost=true;break;}
                disproved|=bit;
            }
            if(!lost)accepted[j]=lo;
        }
    }
};
long now(){
    timespec ts;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts);
    return ts.tv_sec*1000000000L+ts.tv_nsec;
}
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    initOrder();
    for(auto& v:tree)cin>>v.test>>v.no>>v.yes>>v.leaf;
    Gate w;
    int n;
    while(cin>>n){
        vector<State5> group;
        vector<unsigned> accepted(n);
        int holes[H],pieces[H];
        for(int j=0;j<n;j++){
            group.push_back(w.readState());
            if(!j){
                copy_n(w.h,H,holes);
                copy_n(w.q,H,pieces);
            }
            assert(equal(w.h,w.h+H,holes)&&equal(w.q,w.q+H,pieces));
        }
        long t=now();
        w.compare(group,accepted);
        cout<<now()-t;
        for(auto x:accepted)cout<<" "<<x;
        cout<<"\n";
    }
}
