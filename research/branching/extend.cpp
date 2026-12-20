// Diagnostic only. Reuse the frozen six-in-eight state solver by offsetting
// its time and hole origin by one. The root is fixed before any new draw.
#define main original_rpc
#include "branch.cpp"
#undef main

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int i,r,x,h;
    U m;
    for(int j=0;j<162;j++) {
        cin>>i>>r>>x>>h>>m;
        assert(cin && i>=0 && i<7);
        forms[i].push_back({r,x,h,m});
        if(h>=0) dig[i][h].push_back(m>>10);
    }
    string queue,hs;
    int mask,k;
    while(cin>>queue>>hs>>mask>>k) {
        vector<Step> roots(k);
        for(auto& s:roots) cin>>s.cap>>s.d>>s.hand;
        vector<int> scores(k);
        int count=0;
        Solver start;
        start.holes[0]=hs[0]-'0';
        for(int a=0;a<7;++a) if(mask>>a&1) {
            // Public after the first lock: only a. Next unknowns are b,c.
            Solver w;
            int left=mask^(1<<a);
            if(!left) left=127;
            for(int b=0;b<7;++b) if(left>>b&1) {
                int tail=left^(1<<b);
                w.n[b]=tail?tail:127;
                w.valid|=U(w.n[b])<<(7*b);
            }
            count+=__builtin_popcountll(w.valid);
            for(int t=1;t<=5;t++) w.q[t]=pieces.find(queue[t+1]);
            w.q[6]=a;
            for(int d=0;d<6;d++) w.holes[d]=hs[d+1]-'0';
            // Two placements before (b,c) have both reached the preview.
            // In the shifted solver, gain = actual digs minus one. A negative
            // value only occurs while we still have to dig the original hole.
            auto visit=[&](U cap,int d,int hand,int p,auto emit) {
                if(d>=0) w.step(cap,d,hand,p,true,emit);
                else start.step(cap,0,hand,p,true,[&](Step s){
                    s.d--;
                    return emit(s);
                });
            };
            for(int j=0;j<k;j++) {
                const Step& s=roots[j];
                int best=0;
                visit(s.cap,s.d-1,s.hand,w.q[1],[&](Step u){
                    U public_set=0;
                    visit(u.cap,u.d,u.hand,w.q[2],[&](Step v){
                        if(v.d<0) return false; // three preps already
                        U cover=w.solve(2,v.cap,v.d,v.hand);
                        for(int b=0;b<7;b++) if(w.n[b]) {
                            U rowmask=U(127)<<(7*b);
                            if(__builtin_popcountll(cover&rowmask)>__builtin_popcountll(public_set&rowmask))
                                public_set=(public_set&~rowmask)|(cover&rowmask);
                        }
                        return public_set==w.valid;
                    });
                    best=max(best,__builtin_popcountll(public_set));
                    return best==__builtin_popcountll(w.valid);
                });
                scores[j]+=best;
            }
        }
        cout<<count;
        for(auto v:scores) cout<<" "<<v;
        cout<<'\n'<<flush;
    }
}
