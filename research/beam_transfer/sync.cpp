// Only this supplementary test uses the generated, reduced-key variant.
#include "target/sync.hpp"
int main(){
    setup();
    string tag,src,holes,hexboard,line;
    int locks=0,events=0,both=0,possible=0,old_g=0,both_games=0;
    long long crossing=0;
    uint64_t seed;
    while(cin>>tag>>seed>>src>>holes){
        game++;
        assert(tag=="S");
        bool checked=false;
        for(int i=0;i<7;i++){
            int n,d;
            char arm;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");
            getline(cin,line);
            if(arm!='T'){for(int j=0;j<n;j++)getline(cin,line);continue;}
            checked=true;
            actual_d=0;reset_beam();
            for(int t=0;t<5;t++)clear_mass(t);
            int prev_event=-10,prior=9,lastdig=0,old_lines=-1;
            bool had=false;
            for(lock_id=1;lock_id<=n;lock_id++){
                Input a{};
                int v[18],lines,dig;
                cin>>a.g>>a.hold>>hexboard;
                for(int& x:v)cin>>x;
                cin>>lines>>dig;
                for(char c:hexboard)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int j=0;j<6;j++)a.q[j]=pc.find(src[lock_id-1+(a.hold!=7)+j]);
                for(int j=0;j<a.g;j++)a.holes[j]=holes[actual_d+j]-'0';
                Trace r=transfer<true>(a,160);
                assert(r.cmd==v[0] && r.backup==v[1] && r.work==v[2] && r.read==v[3]);
                if(prior<9 && a.g==9){
                    assert(old_lines==0 && lock_id-prev_event>=2);
                    ++events;
                    if(lock_id-prev_event==2){
                        assert(lastdig==1 && prior==8);
                        ++possible;
                        // Counts from the frozen arm, not from the changed hash.
                        int net=v[7]-v[17];
                        if(net){
                            if(!both)cout<<"double game "<<game<<" locks "<<lock_id-3<<" to "<<lock_id
                                <<" garbage "<<old_g<<" 9 8 9 attempts "<<net<<endl;
                            both++;crossing+=net;had=true;
                        }
                    }
                    prev_event=lock_id;old_g=prior;
                }
                prior=a.g;lastdig=(a.g==9?dig:lastdig);old_lines=lines;
                actual_d+=dig;locks++;
            }
            assert(actual_d==d);
            both_games+=had;
        }
        assert(checked);
    }
    cout<<"games "<<game<<" locks "<<locks<<" parents "<<parents<<" equal_mass_pairs "<<pairs<<endl;
    cout<<"matches "<<matches<<" reopened "<<reopened<<" with_dig "<<withdig<<" dig_edges "<<changed<<endl;
    cout<<"events "<<events<<" distance_2 "<<possible<<" double_used "<<both<<" games_with_double "<<both_games<<" double_attempts "<<crossing<<endl;
}
