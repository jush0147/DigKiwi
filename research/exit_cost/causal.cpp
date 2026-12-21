// Bellman decomposition on the same relaxed actions. At t decisions use
// only source[0 .. t+5], so take max over actions BEFORE summing over reveals.
#define LIB_ROUTE
#include "frontier.cpp"

int count_words(int mask,int r) {
    int k=popcount(unsigned(mask)), v=1;
    while(r-->0) {
        v*=k--;
        if(!k) k=7;
    }
    return v;
}
struct Policy {
    Route fixed;
    int end;
    long decisions=0;
    // Zero at a prefix under *all* future permutations remains zero
    // after refinement. Use a single optimistic root oracle to prune.
    Route any;
    int start_mask;
    unordered_map<State,bool,Hash> feasible;
    bool possible(const Cap& c,int t,int d,int h) {
        State s{c,t,d,h,0};
        if(auto found=feasible.find(s);found!=feasible.end()) return found->second;
        // Failed suffixes only. Key contains the bag mask. Prefix never changes.
        any.path.clear();
        any.failed.clear();
        bool ok=any.solve(c,t,d,h,start_mask);
        feasible.emplace(s,ok);
        return ok;
    }
    int best(Cap c,int t,int d,int h,int mask) {
        if(d==7) return count_words(mask,end-(int)fixed.queue.size());
        if(t+7-d>end || (d<6 && t-d>2)) return 0;
        if(int(fixed.queue.size())==end) {
            fixed.failed.clear();
            fixed.path.clear();
            return fixed.solve(c,t,d,h,127);
        }
        // All stochastic decisions in this experiment precede lock seven.
        assert(t<6 && t+6==int(fixed.queue.size()) && d<6);
        if(!possible(c,t,d,h)) return 0;
        decisions++;
        int cur=types.find(fixed.queue[t]),hole=fixed.holes[d]-'0';
        int total=count_words(mask,end-t-6), value=0;
        for(int p:{cur,h}) {
            int keep=p==cur?h:cur;
            auto step=[&](Cap b,int dig) {
                if(!possible(b,t+1,d+dig,keep)) return false;
                value=max(value,expect(b,t+1,d+dig,keep,mask));
                return value==total;
            };
            for(auto s:digs[p][hole]) if(!(c.window(0)&(s.m>>10)))
                if(step(c.put(0,s.m>>10),1)) return total;
            if(t-d<2) for(auto s:shapes[p]) for(int y=0;y<=c.n;y++) {
                U below=y?c.window(y-1):((c.window(0)<<10)|(row^(U(1)<<hole)));
                if(!(below&s.m) || (c.window(y)&s.m)) continue;
                if(step(c.put(y,s.m),0)) return total;
            }
            if(cur==h) break;
        }
        return value;
    }
    int expect(const Cap& c,int t,int d,int h,int mask) {
        if(int(fixed.queue.size())==end) return best(c,t,d,h,mask);
        int sum=0;
        for(int a=0;a<7;++a) if(mask>>a&1) {
            fixed.queue.push_back(types[a]);
            int next=mask^(1<<a);
            sum+=best(c,t,d,h,next?next:127);
            fixed.queue.pop_back();
        }
        return sum;
    }
};
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    init();
    int t,d,mask;
    char hold;
    Cap c;
    while(cin>>t>>d>>hold>>mask>>c.n) {
        Policy p;
        for(int j=0;j<c.n;++j) cin>>c.b[j];
        cin>>p.fixed.queue>>p.fixed.holes>>p.end;
        assert(cin && p.end>=9 && p.end<=12 && c.n<=6);
        p.fixed.limit=p.end;
        p.fixed.direct=false;
        // The pruning oracle fixes exactly the source prefix of this query.
        p.start_mask=mask;
        p.any=p.fixed;
        int h=types.find(hold);
        int r=p.end-p.fixed.queue.size();
        int total=count_words(mask,r);
        int value=(!r || int(p.fixed.queue.size())==t+6)?p.best(c,t,d,h,mask):p.expect(c,t,d,h,mask);
        cout<<value<<" "<<total<<" "<<p.decisions<<" "<<p.any.nodes<<" "<<p.fixed.nodes<<'\n'<<flush;
        c=Cap{};
    }
}
