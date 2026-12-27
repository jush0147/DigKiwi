// Public information only. All suffixes considered, allowing even
// clairvoyant selection. Work with a shrinking projection of the cap.
#include "ten.h"
struct Projection:Ten {
    struct Entry{ Mask tried,ok; };
    unordered_map<U,Entry> memo[10][7][7];
    int initial,deadline;
    long long visits;
    Mask run(Board a,int t,int d,int held,Mask need){
        ++visits;
        if(d==goal)return need;
        int spare=deadline-t-(goal-d);
        if(spare<0)return {};
        int x=h[d],gaps=0;
        for(U z=a.b; z>>x&1;z>>=10){
            if(slices[z&row]>spare)return {};
            gaps+=10-popcount(z&row);
        }
        if(gaps>4*spare)return {};
        auto& e=memo[t][d][held][a.b|(U(a.n)<<60)];
        Mask out=e.ok&need;
        need&=~e.tried;
        if(need.none())return out;
        e.tried|=need;
        U keep=(U(1)<<(10*a.n))-1;
        U below=(a.b<<10)|(row^(U(1)<<x));
        auto visitPiece=[&](int cur,Mask todo){
            for(int p:{cur,held}){
                int next=cur==p?held:cur;
                auto attempt=[&](U m,int delta){
                    auto ok=run(a.add(m,false),t+1,d+delta,next,todo);
                    out|=ok;todo&=~ok;
                    return todo.none();
                };
                for(auto f:digs[p][x]){
                    U m=(f.m>>10)&keep;
                    if(!(a.b&m)&&attempt(m,1))return;
                }
                if(spare){
                    // A completely hidden placement can spend any piece.
                    if(attempt(0,0))return;
                    for(auto f:shapes[p]){
                        for(int y=0;y<a.n;y++){
                            U m=(f.m<<(10*y))&keep;
                            if(a.b&m)continue;
                            // A cell above the projection can supply support.
                            if(!(below&m)&&!(f.m>>(10*(a.n-y))))continue;
                            if(attempt(m,0))return;
                        }
                    }
                }
                if(cur==held)break;
            }
        };
        if(t<6)visitPiece(q[t],need);
        else for(int p=0;p<7;p++){
            auto v=need&by[t-6][p];
            if(v.any())visitPiece(p,v);
        }
        e.ok|=out;
        return out;
    }
    void test(int layers){
        int pool,k,g,n;
        string holes,src;
        char hold;
        while(cin>>goal>>holes>>src>>hold>>pool>>k>>g>>n){
            int a[20]={};
            for(int j=0;j<n;j++)cin>>a[j];
            assert(cin&&k>=0&&k<=6&&int(holes.size())==goal);
            for(int j=0;j<goal;j++)h[j]=holes[j]-'0';
            for(int j=0;j<6;j++)q[j]=types.find(src[j]);
            setup(pool);
            Board c{0,layers};
            for(int j=0;j<layers;j++)c.b|=U(a[j])<<(10*j);
            for(auto& v:memo)for(auto& z:v)for(auto& cache:z)cache.clear();
            visits=0;deadline=10;
            auto start=clock();
            auto yes=run(c,k,0,types.find(hold),all);
            cout<<words.size();write(yes);
            cout<<" "<<visits<<" "<<clock()-start<<endl;
        }
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    int k=argc>1?stoi(argv[1]):2;
    assert(0<=k&&k<=5);
    static Projection solver;solver.test(k);
}
