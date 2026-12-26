// Every legal four-letter suffix, including partial bags and seams.
// After lock four, all ten sources have entered the public preview.
#include "base.h"
#include <bitset>
#include <ctime>
using Mask=bitset<840>;
struct Wins { Mask legal,unionOfPaths; };
struct Ten {
    Engine kernel[7];
    int q[6],h[7],spare[7],level;
    int goal;
    bool full=false,emit=false;
    vector<string> words;
    vector<Mask> blocks[4];
    Mask by[4][7],all;
    Move path[11][840][10];
    int length[11][840];
    long long nodes,work=0;
    int side=0;
    bool stopped=false;
    bool stop(){
        if(side && work>=500000)stopped=true;
        return stopped;
    }

    void expand(string prefix,unsigned pool){
        if(prefix.size()==4){words.push_back(prefix);return;}
        if(!pool)pool=127;
        for(int j=0;j<7;j++)if(pool>>j&1)expand(prefix+types[j],pool^(1u<<j));
    }
    void setup(int pool){
        words.clear();
        all.reset();
        expand("",pool);
        assert(words.size()<=840);
        for(int t=0;t<4;t++){
            for(auto& b:by[t])b.reset();
            blocks[t].clear();
            for(int i=0;i<int(words.size());i++){
                all.set(i);
                if(!i||words[i].compare(0,t,words[i-1],0,t))blocks[t].emplace_back();
                blocks[t].back().set(i);
                by[t][types.find(words[i][t])].set(i);
            }
        }
    }
    bool blocked(const Cap& c,int t,int d){
        int floor[10]{},y=0,k=0,gaps=0;
        for(int j=d;j<goal;j++){
            int x=h[j];y=max(y,floor[x]);
            while(c.b[y]>>x&1)++y;
            floor[x]=y+1;
            while(k<y)gaps+=10-popcount(c.b[k++]);
            if(gaps>4*(spare[j]-t+d)+3*(j-d))return true;
        }
        return false;
    }
    int grade(const Pos& s,int g,int cur,int d,Move m){
        Motion v{s.c,g,h[d]};
        if(!v.spawns(cur)||!v.spawns(m.p))return 1;
        auto before=kernel[d].work.bfs;
        int v0=kernel[d].reachable(s,g,cur,m);
        work+=60+1000*(kernel[d].work.bfs-before);
        return v0;
    }
    void save(int t,Move m,const Mask& set,bool last){
        if(!emit||level!=2)return;
        for(int j=0;j<int(words.size());j++)if(set[j]){
            path[t][j][t]=m;
            length[t][j]=last?t+1:length[t+1][j];
            for(int k=t+1;k<length[t][j];k++)path[t][j][k]=path[t+1][j][k];
        }
    }
    // Before the fourth reveal choose one move per public prefix,
    // even if successes under competing actions are disjoint.
    Wins visit(const Pos& a,int g,int t,int d,const Mask& need){
        ++nodes;
        ++work;
        if(stop())return {};
        int extra=spare[d]-t+d;
        if(extra<0)return {};
        assert(extra<=3 && t<10);
        Pos s{a.c,9-extra,6,a.h};
        auto& w=kernel[d];
        if(w.dead(s)||(!full&&blocked(a.c,t,d)))return {};
        Wins out;
        auto tryPiece=[&](int p,const Mask& mask){
            w.each(s,p,g,[&](Move m,const Pos& n,int ng){
                int j=d+n.d-6;
                // Before full disclosure a move that covers only already
                // covered words can still win more often in one block.
                Mask pending=t<4?mask:(mask&~out.legal);
                bool done=j==goal;
                Wins child=done?Wins{pending,pending}:visit(n,ng,t+1,j,pending);
                if(stopped && child.unionOfPaths.none())return true;
                if(child.unionOfPaths.none()||grade(s,g,p,d,m)<level)return false;
                out.unionOfPaths|=child.unionOfPaths;
                if(t>=4){
                    out.legal|=child.legal;
                    save(t,m,child.legal,done);
                }else for(const auto& b:blocks[t]){
                    work+=20;
                    Mask z=child.legal&b;
                    if(z.count()>(out.legal&b).count()){
                        out.legal=(out.legal&~b)|z;
                        save(t,m,z,done);
                    }
                }
                return stop()||(mask&~out.legal).none();
            });
        };
        if(t<6)tryPiece(q[t],need);
        else for(int p=0;p<7;p++){
            Mask b=need&by[t-6][p];
            if(b.any())tryPiece(p,b);
        }
        return out;
    }
    void write(Mask m){
        string s=m.to_string();
        cout<<" "<<s.substr(s.size()-words.size());
    }
    void solve(const Pos& s,int g,string select){
        nodes=work=0;
        stopped=false;
        side=select[0]=='U'?1:select[0]=='L'?2:0;
        auto start=clock();
        kernel[0].each(s,q[0],g,[&](Move m,const Pos& n,int ng){
            string tok=token(m);
            if(select!="*"&&select.find(":"+tok+":")==string::npos)return false;
            int status=grade(s,g,q[0],0,m);
            if(status==0)return false;
            if(side){
                level=side;
                auto v=status>=level?visit(n,ng,1,n.d-6,all):Wins{};
                stop();
                cout<<tok<<" "<<v.legal.count()<<" "<<stopped<<" "<<work<<"\n";
                return true;
            }
            Wins scores[3];
            for(level=2;level>=1;level--){
                if(status>=level)scores[level]=visit(n,ng,1,n.d-6,all);
                if(level==2 && scores[level].legal==all){scores[1]=scores[2];break;}
            }
            auto [legal,oracle]=scores[2];
            auto [upper,optimistic]=scores[1];
            assert(legal.count()<=upper.count() && (legal&~oracle).none() &&
                  (upper&~optimistic).none() && (oracle&~optimistic).none());
            if(optimistic.none())return false;
            cout<<tok;
            for(auto& b:{legal,upper,oracle,optimistic})write(b);
            cout<<"\n";
            if(emit)for(int i=0;i<int(words.size());i++)if(legal[i]){
                cout<<"W "<<words[i]<<" "<<tok;
                for(int k=1;k<length[1][i];k++)cout<<" "<<token(path[1][i][k]);
                cout<<"\n";
            }
            return false;
        });
        cout<<"@ "<<words.size()<<" "<<nodes<<" "<<clock()-start<<"\n";
    }
    void run(){
        int pool,g,n,early,k,mid;
        string holes,src,selected;
        char held;
        while(cin>>early>>k>>mid>>goal>>holes>>src>>held>>pool>>g>>n){
            assert(6<=goal&&goal<=7&&int(holes.size())==goal&&g>=goal&&g<=9);
            assert(0<=early&&early<=5&&early<=k&&k-early<=2&&0<=mid&&mid<=5);
            assert(src.size()==6&&0<pool&&pool<=127&&n>=0&&g+n<=20);
            setup(pool);
            for(int j=0;j<goal;j++){
                spare[j]=j<early?k-early:(j<mid?2:3);
                h[j]=kernel[j].hole[6]=holes[j]-'0';
                kernel[j].reverse=!full;
            }
            for(int j=0;j<6;j++)q[j]=types.find(src[j]);
            Pos root{{},6,6,int(types.find(held))};
            root.c.n=n;
            for(int i=0;i<n;i++)cin>>root.c.b[i];
            cin>>selected;
            assert(cin&&root.h>=0&&root.h<7);
            solve(root,g,selected);
        }
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    static Ten v;
    for(int i=1;i<argc;i++){
        if(string(argv[i])=="proof")v.emit=true;
        else{assert(string(argv[i])=="full");v.full=true;}
    }
    v.run();
}
