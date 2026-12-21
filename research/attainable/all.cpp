// List every supported route that obtains both hits for selected words.
// This second traversal has no memoization or score pruning.
#define LIB_FRONT
#include "front.cpp"
int main(){
    init();
    int i,t;
    string src,holes,tail;
    while(cin>>i>>t>>src>>holes>>tail) {
        Solver s;
        s.direct=false;
        s.setup(src,holes,tail);
        Pos root{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;j++) {
            cin>>root.c.b[j];
            if(root.c.b[j]) root.c.n=j+1;
        }
        Bits mask;
        cin>>mask;
        for(int w=0;w<24;w++) if(mask>>w&1) {
            vector<Move> path;
            auto dfs=[&](auto&& rec,const Pos& pos)->void{
                if(pos.d==7) {
                    cout<<i<<' '<<t<<' '<<s.words[w];
                    for(auto m:path) cout<<' '<<m.p<<','<<m.r<<','<<m.x<<','<<m.y;
                    cout<<'\n';
                    return;
                }
                if(pos.t==10||(pos.t-pos.d>2&&pos.d<6))return;
                int p=pos.t<6?s.q[pos.t]:types.find(s.words[w][pos.t-6]);
                s.actions(pos,p,[&](Move m,const Pos& n) {
                    path.push_back(m);rec(rec,n);path.pop_back();return false;
                });
            };
            dfs(dfs,root);
        }
    }
}
