// Query deployment movement only on geometrically live branches. Send placement
// histories, never hidden source words, to the movement checker. Two bounds:
// explicit taps and full drops (lower), arbitrary single falls (upper).
#define LIB_FRONT
#include "../attainable/front.cpp"
#include <fstream>

struct Pair {Bits lo=0,hi=0;};
struct Physical:Solver {
    Move path[10];
    void print(int n){
        for(int i=0;i<n;i++){
            auto m=path[i];
            cout<<' '<<m.p<<','<<m.r<<','<<m.x<<','<<m.y;
        }
    }
    int motion(int t) {
        cout<<"?";print(t);cout<<endl;
        int v=-1;cin>>v;
        assert(cin && 0<=v && v<=2);
        return v;
    }
    Pair solve(Pos s,Bits needed,bool strict){
        if (s.d==7) {
            if(strict){
                cout<<"! "<<needed;
                print(s.t);cout<<'\n';
            }
            return {strict?needed:0,needed};
        }
        Pair out;
        auto run=[&](int cur,Bits w){
            w&=needed;
            if(!w)return;
            actions(s,cur,[&](Move m,const Pos& n){
                if(n.d<6 && n.t-n.d>2)return false;
                Bits bits=w & ~(strict?out.lo:out.hi);
                if(!bits)return true;
                auto h=award(s,n,suffix(n));
                bits&=s.d<6?h.both:h.b;
                if(!bits)return false;
                path[s.t]=m;
                int v=motion(n.t);
                if(!v)return false;
                bool next=strict && v==2;
                if(!next)bits&=~out.hi;
                if(bits){
                    Pair child=solve(n,bits,next);
                    out.lo|=child.lo;
                    out.hi|=child.hi;
                }
                return !(w & ~(strict?out.lo:out.hi));
            });
        };
        if(s.t<6)run(q[s.t],needed);
        else for(int p:bag)run(p,prob[s.t-6][p]);
        return out;
    }
    void prefix(Pos pos,const string& a,const string& b,const string& c,Bits expected){
        bool strict=true;
        for(const string& name:{a,b,c}){
            Pos result{};
            bool found=actions(pos,q[pos.t],[&](Move m,const Pos& n){
                if(to_string(m.p)+","+to_string(m.r)+","+to_string(m.x)+","+to_string(m.y)!=name)return false;
                result=n;
                path[pos.t]=m;
                return true;
            });
            assert(found);
            pos=result;
            int v=motion(pos.t);
            if(!v){cout<<"= 0 0 "<<a<<" "<<b<<" "<<c<<"\n";return;}
            if(v==1)strict=false;
        }
        assert(suffix(pos).both==expected);
        Pair out=solve(pos,expected,strict);
        assert(!(out.lo & ~out.hi) && !(out.hi & ~expected));
        cout<<"= "<<out.lo<<' '<<out.hi;
        print(3);cout<<'\n';
    }
};
int main(int argc,char** argv) {
    assert(argc==2);
    ifstream file(argv[1]);
    // init() reads only the standard shape table. Restore the response
    // stream before asking the movement process any questions.
    auto old=cin.rdbuf(file.rdbuf());
    init();
    cin.rdbuf(old);
    int i,t;
    string src,holes,tail;
    while(file>>i>>t>>src>>holes>>tail) {
        Physical s;
        s.direct=false;
        s.setup(src,holes,tail);
        Pos root{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;j++) {
            file>>root.c.b[j];
            if(root.c.b[j]) root.c.n=j+1;
        }
        int k;file>>k;
        assert(file);
        cout<<"@ "<<i<<' '<<t<<endl;
        while(k--){
            string a,b,c;Bits bits;
            file>>a>>b>>c>>bits;
            assert(file);
            s.prefix(root,a,b,c,bits);
        }
    }
    assert(file.eof());
}
