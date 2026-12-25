// All three-lock prefixes with at least one joint success in either action model.
#define LIB_FRONT
#include "../attainable/front.cpp"

struct Prefix : Solver {
    array<Move,3> path;
    void enumerate(Pos s) {
        if (s.t-s.d>2 || impossible(s)) return;
        if (s.t==3) {
            Bits mask=suffix(s).both;
            if (mask) {
                for(auto m:path) cout<<m.p<<','<<m.r<<','<<m.x<<','<<m.y<<' ';
                cout<<mask<<'\n';
            }
            return;
        }
        actions(s,q[s.t],[&](Move m,const Pos& n){
            path[s.t]=m;
            enumerate(n);
            return false;
        });
    }
};
int main(int argc,char** argv) {
    assert(argc==2);
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    init();
    int i,t;
    string src,holes,tail;
    while(cin>>i>>t>>src>>holes>>tail) {
        Prefix s;
        s.direct=string(argv[1])=="direct";
        s.setup(src,holes,tail);
        Pos root{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;j++) {
            cin>>root.c.b[j];
            if(root.c.b[j]) root.c.n=j+1;
        }
        assert(cin);
        cout<<"@ "<<i<<" "<<t<<"\n";
        s.enumerate(root);
        cout<<flush;
    }
}
