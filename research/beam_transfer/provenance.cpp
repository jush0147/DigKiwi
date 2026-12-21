// Audit the exact T implementation. Does the imported edge supply the new
// winner's second command? It is executed only if the next replanning agrees.
#include "beam.hpp"
struct History {
    int cmd,d,event,hold,backup;
    U board;
    bool twice_used;
    Profile prof;
};
struct Totals {int at_event=0,selected=0,played=0,old_prefix=0,old_kept=0;};
int main(){
    setup();
    string tag,src,holes,board,line;
    uint64_t seed;
    int game=0,locks=0,pairs=0,events=0,old_event=-10,repeat=0;
    Totals used[4][3]{};
    long long doubles=0;
    int starts[3]{},prefix[3][6]{},originated=0,follow[3]{},played_origin=0;
    while(cin>>tag>>seed>>src>>holes){
        ++game;
        assert(tag=="S");
        for(int i=0;i<7;i++){
            int n,d;char arm;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");
            getline(cin,line);
            if(arm!='T'){for(int j=0;j<n;j++)getline(cin,line);continue;}
            reset_beam();
            History saved[6];
            int prev_g=9,pos=0,expected=-1;
            old_event=-10;
            Totals* pending=nullptr;
            bool two=false;
            for(int j=0;j<n;j++){
                Input a{};
                int v[18],lines,dig;
                cin>>a.g>>a.hold>>board;
                for(int& x:v)cin>>x;
                cin>>lines>>dig;
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                auto& snap=saved[j%6];
                snap.d=pos;snap.cmd=v[0];snap.event=(a.g==9 && prev_g<9);
                snap.backup=v[1];snap.board=a.board;snap.hold=a.hold;snap.twice_used=false;
                ++locks;events+=snap.event;
                // Compare each actual five-lock walk to the beam *before*
                // its first lock. Both true refills come early enough to
                // guarantee there is a sixth observation in this data.
                if(j>=5 && saved[(j-4)%6].event){
                    auto& start=saved[(j-5)%6];
                    const auto& prof=start.prof;
                    int kind=saved[(j-2)%6].event?2:1;
                    ++starts[kind];
                    follow[kind]+=start.backup==saved[(j-4)%6].cmd;
                    for(int k=1;k<=5;k++){
                        auto& obs=saved[(j-5+k)%6];
                        bool ok=false;
                        for(int u=0;u<prof.n[k-1];u++){
                            auto& y=prof.kept[k-1][u];
                            ok|=y.board==obs.board && y.held==obs.hold &&
                                y.digs==obs.d-start.d &&
                                y.first==100*start.cmd+(k==1?99:saved[(j-4)%6].cmd);
                        }
                        if(!ok)break;
                        ++prefix[kind][k];
                        if(k==5)assert(start.backup==saved[(j-4)%6].cmd);
                        if(k==5 && kind==2 && saved[(j-2)%6].twice_used){
                            played_origin+=saved[(j-2)%6].backup==saved[(j-1)%6].cmd;
                            if(!originated)cout<<"five-lock witness game "<<game<<" start "<<j-4<<endl;
                            originated++;
                        }
                    }
                }
                if(pending && expected==v[0]){
                    ++pending->played;
                    if(two && ++repeat==1)
                        cout<<"played across two refills game "<<game<<" locks "<<j-3<<" to "<<j+1
                            <<" last pair "<<saved[(j-1)%6].cmd<<" "<<v[0]<<endl;
                }
                pending=nullptr;two=false;
                for(int t=0;t<5;t++)snap.prof.n[t]=0;
                auto r=transfer<true>(a,160,4,&snap.prof);
                assert(r.cmd==v[0] && r.backup==v[1] && r.work==v[2] && r.read==v[3]);
                for(int k=1;k<=3;k++)assert(r.from[k]==v[4+k] && r.redo[k]==v[14+k]);
                bool twice=snap.event && j-old_event==2;
                if(twice)doubles+=r.from[3]-r.redo[3];
                if(snap.event)old_event=j;
                if(r.backup>=0){
                    ++pairs;
                    int p=-1;
                    for(int q=0;q<snap.prof.n[0];q++)
                        if(snap.prof.kept[0][q].first/100==r.cmd){assert(p==-1);p=q;}
                    assert(p>=0 && p<store[1].n);
                    const auto& c=store[1].cert[p];
                    const Edge* edge=nullptr;
                    for(int k=0;k<c.n;k++)if(c.edge[k].cmd==r.backup){
                        assert(!edge);edge=&c.edge[k];
                    }
                    assert(edge);
                    int age=c.age;
                    assert(age<=j && age<=3);
                    int crossed=0;
                    for(int k=0;k<age;k++)crossed+=saved[(j-k)%6].event;
                    assert(crossed<2 || (twice && age==3));
                    if(age>0){
                        auto& x=used[age][crossed];
                        ++x.selected;x.at_event+=snap.event;
                        pending=&x;expected=r.backup;two=crossed==2;snap.twice_used=two;
                        // Recover the beam parent at the original generation.
                        auto& origin=saved[(j-age)%6];
                        const Position* old=nullptr;
                        for(int k=0;k<origin.prof.n[age];k++){
                            auto& y=origin.prof.kept[age][k];
                            if(y.board==c.key.board && y.held==c.key.hold){
                                assert(!old);old=&y;
                            }
                        }
                        assert(old && old->digs+origin.d==pos+snap.prof.kept[0][p].digs);
                        x.old_prefix+=old->first==100*origin.cmd+saved[(j-age+1)%6].cmd;
                        for(int k=0;k<origin.prof.n[age+1];k++){
                            auto& y=origin.prof.kept[age+1][k];
                            if(y.board==edge->board && y.held==edge->held &&
                                y.digs==old->digs+edge->dig && y.first==old->first){
                                ++x.old_kept;break;
                            }
                        }
                    }
                }
                pos+=dig;prev_g=a.g;
            }
            assert(pos==d);
        }
    }
    cout<<"games "<<game<<" locks "<<locks<<" pairs "<<pairs<<" events "<<events<<" double_attempts "<<doubles<<endl;
    assert(starts[1]+starts[2]==events);
    for(int k:{1,2}){
        cout<<"pattern "<<k<<" starts "<<starts[k]<<" follows "<<follow[k]<<" kept";
        for(int l=1;l<=5;l++)cout<<" "<<prefix[k][l];
        cout<<endl;
    }
    cout<<"double_origin_winner "<<originated<<" also_played "<<played_origin<<endl;
    cout<<"age crossed selected at_event played old_prefix old_child_retained"<<endl;
    for(int i=1;i<=3;i++)for(int k=0;k<=2;k++){
        auto& x=used[i][k];
        cout<<i<<" "<<k<<" "<<x.selected<<" "<<x.at_event<<" "<<x.played<<" "<<x.old_prefix<<" "<<x.old_kept<<endl;
    }
}
