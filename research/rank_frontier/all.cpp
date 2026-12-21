// Post-trial replay of F vs full enumeration without persistent geometry,
// score threshold, support bounds, partial candidate sets or bucket ranking.
#include "front.hpp"
int main(){
    setup();front::prepare();
    string tag,src,holes,board,line;
    uint64_t seed;
    long long work=0,entries=0,actual=0;
    int games=0,locks=0,layers=0;
    while(cin>>tag>>seed>>src>>holes){
        ++games;assert(tag=="S");
        int played=0;
        for(int arm_id=0;arm_id<6;++arm_id){
            int n,d;char arm;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");getline(cin,line);
            if(arm!='F'){for(int j=0;j<n;j++)getline(cin,line);continue;}
            graph::fresh();reset_beam();++played;
            int pos=0;
            for(int j=0;j<n;j++){
                Input a;
                int v[24],lines,dig;
                cin>>a.g>>a.hold>>board;
                for(int& x:v)cin>>x;
                cin>>lines>>dig;
                assert(cin);
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                Profile ref,cur;
                auto all=transfer<false>(a,INF,4,&ref);
                auto r=front::run<3,true,true>(a,16,&cur).r;
                assert(!all.partial && !all.repair && all.work==all.from[0]);
                assert(all.cmd==v[0] && all.backup==v[1] && all.work==v[2] && all.read==v[3]);
                assert(r.cmd==v[0] && r.backup==v[1] && r.work==v[2] && r.read==v[3] && r.actual==v[4]);
                for(int t=0;t<5;t++){
                    assert(ref.n[t]==cur.n[t] && ref.used[t]==cur.used[t]);
                    layers+=ref.used[t];entries+=ref.n[t];
                    for(int i=0;i<ref.n[t];i++){
                        auto& x=ref.kept[t][i];auto& y=cur.kept[t][i];
                        assert(!(x<y) && !(y<x) && x.height==y.height);
                    }
                }
                pos+=dig;++locks;work+=all.work;actual+=r.actual;
            }
            assert(pos==d);
        }
        assert(played==1);
    }
    assert(games==360 && locks==83641);
    cout<<"games "<<games<<" locks "<<locks<<" layers "<<layers<<" retained "<<entries
        <<" full "<<work<<" F "<<actual<<" mismatches 0\n";
}
