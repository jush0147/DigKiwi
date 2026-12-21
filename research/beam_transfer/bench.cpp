#include "beam.hpp"
#include <ctime>
#include "target/control.hpp"
#include "target/blind.hpp"
struct Task {Input x;int cmd,bak,work,read,event;};
vector<vector<Task>> dataSet;
void load_trials(int count){
    string tag,arm,src,holes,board,tape;
    while(int(dataSet.size())<count && cin>>tag>>arm>>src>>holes){
        assert(tag=="S");
        vector<Task> game;
        for(int i=0;i<6;i++){
            int n,d;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");
            getline(cin,tape);
            if(arm!="F"){for(int j=0;j<n;j++)getline(cin,tape);continue;}
            int pos=0,prior=9;
            for(int j=0;j<n;j++){
                Task q{};
                auto& a=q.x;
                int ign,lines,dig;
                cin>>a.g>>a.hold>>board>>q.cmd>>q.bak>>q.work>>ign>>ign>>q.read>>lines>>dig;
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                q.event=prior<9 && a.g==9;
                prior=a.g;
                pos+=dig;
                game.push_back(q);
            }
        }
        dataSet.push_back(game);
    }
}
bool same_layer(const Profile& x,const Profile& y,int i){
    if(x.n[i]!=y.n[i])return false;
    for(int j=0;j<x.n[i];j++){
        auto& a=x.kept[i][j];auto& b=y.kept[i][j];
        if(a<b || b<a || a.height!=b.height)return false;
    }
    return true;
}
void audit(int margin){
    long long locks=0,layers=0,states=0,repaired=0,altered=0,err=0,moves=0,
        reserves=0,events=0,eerr=0,emoves=0;
    static Layer saved[5];
    int id=0;
    for(const auto& game:dataSet){
        reset_beam();id++;
        int index=0;
        for(auto& q:game){
            index++;locks++;events+=q.event;
            Profile ref,actual,raw,bad;
            auto a=reference<0,false>(q.x,5,q.x.g,&ref);
            assert(q.cmd==a.first && q.bak==a.second && q.work==a.work && q.read==a.read);
            memcpy(saved,store,sizeof(saved));
            auto b=blind<true>(q.x,margin,4,&bad);
            memcpy(store,saved,sizeof(saved));
            auto c=transfer<true>(q.x,margin,4,&actual,&raw);
            assert(a.first==c.cmd && a.second==c.backup && a.work==c.work && a.read==c.read);
            bool diff=false;
            for(int i=0;i<5;i++){
                assert(same_layer(ref,actual,i));
                layers+=actual.used[i];states+=actual.n[i];
                if(raw.used[i]){
                    repaired++;
                    altered+=!same_layer(raw,actual,i);
                }
                diff|=!same_layer(ref,bad,i);
            }
            err+=diff;eerr+=diff*q.event;
            if(b.cmd!=c.cmd){
                if(!moves || (!emoves && q.event))
                    cout<<"witness game "<<id<<" lock "<<index<<" refill "<<q.event<<" exact "<<c.cmd<<" blind "<<b.cmd<<endl;
                assert(diff);
                moves++;emoves+=q.event;
            }
            reserves+=b.backup!=c.backup;
        }
    }
    cout<<"locks "<<locks<<" layers "<<layers<<" states "<<states<<" repaired "<<repaired<<" changed "<<altered
        <<" blind_different "<<err<<" first "<<moves<<" second "<<reserves<<" events "<<events<<" e_different "<<eerr<<" e_first "<<emoves<<endl;
}
int main(int argc,char**argv){
    setup();
    load_trials(atoi(argv[1]));
    cerr<<"Page "<<sizeof(Cert)<<" Layer "<<sizeof(Layer)<<" tab "<<sizeof(tab)<<" steps "<<dataSet.size()<<endl;
    if(argc==2){audit(160);return 0;}
    for(int i=2;i<argc;i++){
        int arg=atoi(argv[i]);
        double t=double(clock())/CLOCKS_PER_SEC;
        long long total=0,work=0,emitted=0,repairs=0,rebuild=0,layers=0,from[5]={},ev=0,parents=0,empty=0;
        for(const auto& game:dataSet){
            reset_beam();
            for(auto& q:game){
                Trace r;
                if(arg==-1||arg==-2){
                    auto base=arg==-1?solve<2>(q.x,5,q.x.g):solve<0>(q.x,5,q.x.g);
                    r.cmd=base.first;r.backup=base.second;r.read=base.read;r.work=base.work;
                }else{
                    r=arg>=0?transfer<true>(q.x,arg%10000,arg>=10000?1:4):transfer<false>(q.x,-arg);
                }
                if(q.cmd!=r.cmd || q.bak!=r.backup || q.work!=r.work || q.read!=r.read){
                    cerr<<"fail "<<total<<" g "<<q.x.g<<" cmd "<<q.cmd<<" "<<r.cmd<<" back "<<q.bak<<" "<<r.backup<<" work "<<q.work<<" "<<r.work<<" read "<<q.read<<" "<<r.read<<endl;
                    return 1;
                }
                total++;work+=r.work;emitted+=r.emitted;repairs+=r.repair;rebuild+=r.reeval;
                layers+=r.layers;parents+=r.parents;empty+=r.empty;
                for(int j=0;j<=4;j++)from[j]+=r.from[j];
                ev+=q.event;
            }
        }
        cout<<arg<<" us "<<1e6*(double(clock())/CLOCKS_PER_SEC-t)/total<<" total "<<total<<" repairs "<<repairs<<"/"<<layers<<" generated "<<from[0]+rebuild<<" of "<<work<<" emitted "<<emitted<<" ages";
        for(auto n:from)cout<<" "<<n;
        cout<<" null "<<empty<<"/"<<parents<<endl;
    }
}
