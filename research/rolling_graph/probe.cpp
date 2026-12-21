#include <ctime>
static int real_progress;
#include "graph.hpp"
struct Task {Input a;int d,cmd,bak,work,read,event;};
vector<vector<Task>> data;
void load_trials(int count){
    string tag,arm,src,holes,board,line;
    while(int(::data.size())<count && cin>>tag>>arm>>src>>holes){
        assert(tag=="S");
        vector<Task> game;
        for(int i=0;i<7;i++){
            int n,d;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");getline(cin,line);
            if(arm!="T"){for(int j=0;j<n;j++)getline(cin,line);continue;}
            int pos=0,prior=9;
            for(int j=0;j<n;j++){
                Task q{};
                auto& a=q.a;
                int v[18],lines,dig;
                cin>>a.g>>a.hold>>board;
                for(int& z:v)cin>>z;
                cin>>lines>>dig;
                q.cmd=v[0];q.bak=v[1];q.work=v[2];q.read=v[3];q.d=pos;
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                q.event=prior<9 && a.g==9;
                prior=a.g;pos+=dig;
                game.push_back(q);
            }
        }
        ::data.push_back(game);
    }
}
int main(int argc,char**argv){
    setup();graph::prepare();load_trials(atoi(argv[1]));
    assert(int(::data.size())==atoi(argv[1]));
    cerr<<sizeof(graph::Node)<<" bytes per node, "<<sizeof(graph::slab)<<" total"<<endl;
    for(int i=2;i<argc;++i){
        int arg=atoi(argv[i]);
        double t=clock();
        long long total=0,work=0,emitted=0,cold=0,sec=0,gen=0,gap=0,prev=0,repr=0,deferred=0,later=0;
        for(auto& game : ::data){
            graph::fresh();reset_beam();
            for(auto& q:game){
                real_progress=q.d;
                graph::Stats r;
#ifdef CHECK
                Profile ref,cur;
                auto b=transfer<true>(q.a,160,4,&ref);
                assert(b.cmd==q.cmd && b.backup==q.bak);
                r=graph::run<4>(q.a,150,&cur,arg);
                for(int j=0;j<5;j++){
                    assert(ref.n[j]==cur.n[j] && ref.used[j]==cur.used[j]);
                    for(int k=0;k<ref.n[j];k++){
                        auto& x=ref.kept[j][k];auto& y=cur.kept[j][k];
                        assert(!(x<y) && !(y<x) && x.height==y.height);
                    }
                }
#else
                if(arg<0){
                    auto b=transfer<true>(q.a,160);
                    r.cmd=b.cmd;r.backup=b.backup;r.work=b.work;r.read=b.read;
                    r.fresh=b.from[0]+b.reeval;r.emitted=b.emitted;
                }else{
                    r=arg>=70000?graph::run<7>(q.a,150):arg>=60000?graph::run<6>(q.a,150):arg>=50000?graph::run<5>(q.a,150):arg>=39000?graph::run<4>(q.a,150,nullptr,arg-40000):arg>=30000?graph::run<3>(q.a,arg-30000):arg>=20000?graph::run<0>(q.a,arg-20000):arg>=10000?graph::run<1>(q.a,arg-10000):graph::run<2>(q.a,arg);
                }
#endif
                if(r.cmd!=q.cmd||r.backup!=q.bak||r.work!=q.work||r.read!=q.read){
                    cerr<<"diverged "<<total<<" "<<r.cmd<<" "<<q.cmd<<" "<<r.backup<<" "<<q.bak<<" "<<r.work<<" "<<q.work<<" "<<r.read<<" "<<q.read<<endl;return 1;
                }
                total++;work+=r.work;gen+=r.fresh;emitted+=r.emitted;cold+=r.cold;sec+=r.second;
                deferred+=r.deferred;later+=r.later+r.same;gap+=r.gap;prev+=r.oldroot;repr+=r.repriced;
            }
        }
#ifdef CHECK
        (void)t;
        cout<<"checked "<<graph::visited<<" legal "<<graph::deferred_legal<<" deepest "<<graph::last_level<<endl;
        graph::visited=graph::deferred_legal=graph::last_level=0;
        cout<<"predict "<<arg<<" locks "
#else
        cout<<"arg "<<arg<<" us "<<(clock()-t)/CLOCKS_PER_SEC*1e6/total<<" locks "
#endif
<<total<<" fresh "<<gen<<"/"<<work<<" gap "<<gap<<" root "<<prev<<" repriced "<<repr<<" kept "<<emitted<<" cold "<<cold<<" second "<<sec<<" deferred "<<deferred<<" later "<<later<<endl;
    }
}
