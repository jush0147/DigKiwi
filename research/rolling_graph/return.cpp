// Supplementary diagnostic on the frozen A transcript. Reconstruct all actual
// expanded parents and, only at gaps, recompute a missing parent's prior rank.
#include "graph.hpp"
#include "restrict.hpp"
#include <sstream>
struct Frame { Input a; int d,cmd; Profile log; };
bool equal_key(const Position& x,const Position& y){
    return x.board==y.board && x.held==y.held;
}
int earlier_rank(const Frame& f,int t,const Position& target,int absdig){
    // Rank is 1-based. A parent at depth t is present only if expanded.
    if(!f.log.used[t])return 0;
    for(int i=0;i<f.log.n[t-1];i++){
        const auto& x=f.log.kept[t-1][i];
        if(equal_key(x,target)){assert(x.digs+f.d==absdig);return i+1;}
    }
    return 0;
}
int full_rank(const Frame& f,int t,const Position& target,int absdig){
    if(!f.log.used[t+1])return -1;
    vector<Position> all;
    for(int i=0;i<f.log.n[t-1];i++){
        auto& s=f.log.kept[t-1][i];
        Cert group;
        generate(group,context(s,f.a,t),INF);
        for(int j=0;j<group.n;j++){
            Edge& e=group.edge[j];
            assert(s.digs+e.dig<f.a.g);
            all.push_back({e.board,e.z,e.held,s.digs+e.dig,0,e.cost-86*s.digs});
        }
    }
    sort(all.begin(),all.end());
    all.erase(unique(all.begin(),all.end(),equal_key),all.end());
    for(int i=0;i<int(all.size());++i)if(equal_key(all[i],target)){
        assert(all[i].digs+f.d==absdig);
        assert(i>=56);
        return i+1;
    }
    return 0;
}
string hexboard(U b){
    string s;
    do{s.push_back("0123456789abcdef"[b&15]);b>>=4;}while(b);
    reverse(s.begin(),s.end());return s;
}
int main(){
    setup();graph::prepare();
    string tag,src,holes,board,line;
    uint64_t seed;
    int game=0,locks=0,returns=0;
    static Frame last[5];
    ofstream out("target/prefix.csv");
    out<<"game,lock,before,kept,shared,from_first,backup_rank,chosen_rank,first,backup,chosen,full,reached,cleared,restricted\n";
    cout<<"game,lock,refill,depth,since,abs_dig,board,hold,old_rank,previous_rank,rank,first,selected_first,previous_first,previous_g,g\n";
    while(cin>>tag>>seed>>src>>holes){
        ++game;assert(tag=="S");
        bool played=false;
        for(int arm_id=0;arm_id<8;arm_id++){
            int n,d;char arm;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");getline(cin,line);
            if(arm!='A'){for(int j=0;j<n;j++)getline(cin,line);continue;}
            graph::fresh();int pos=0;played=true;
            for(int j=0;j<n;j++){
                Frame& f=last[j%5];
                auto& a=f.a;
                a.board=0;a.z=0;f.d=pos;
                fill_n(f.log.used,5,false);fill_n(f.log.n,5,0);
                int v[25],lines,dig;
                cin>>a.g>>a.hold>>board;
                for(int& x:v)cin>>x;
                cin>>lines>>dig;
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                auto r=graph::run<4>(a,150,&f.log);
                f.cmd=r.cmd;locks++;
                assert(r.cmd==v[0] && r.backup==v[1] && r.work==v[2] && r.read==v[3]);
                assert(r.actual==v[4] && r.gap==v[8] && r.gap_nodes==v[9]);
                if(j>0 && a.g==9 && last[(j-1)%5].a.g<9){
                    const auto& prev=last[(j-1)%5];
                    assert(prev.a.g>=3 && f.d==prev.d);
                    const int old=prev.log.n[1],m=f.log.n[0];
                    int k=0,match=0,rank=0,backup=0;
                    // Recover the old winning backup by walking to the
                    // last nonempty kept layer. The trace stores top 1 there.
                    int pair=-1;
                    for(int l=0;l<5;l++)if(prev.log.n[l])pair=prev.log.kept[l][0].first;
                    assert(pair/100==prev.cmd && pair%100!=99);
                    for(int i=0;i<m;i++){
                        const auto& v=f.log.kept[0][i];
                        int cmd=v.first/100;
                        if(cmd==f.cmd)rank=i+1;
                        if(cmd==pair%100)backup=i+1;
                        for(int u=0;u<old;u++){
                            const auto& x=prev.log.kept[1][u];
                            if(!equal_key(x,v))continue;
                            assert(i==k && x.digs==v.digs && v.score==x.score);
                            ++k;
                            if(x.first/100==prev.cmd){
                                ++match;
                                assert(x.first%100==cmd);
                            }
                        }
                    }
                    int witness=0;
                    for(int i=0;i<old;i++)witness+=prev.log.kept[1][i].first/100==prev.cmd;
                    assert(match==witness && rank && backup && backup<=k);
                    assert(rerank(a,f.log,m)==f.cmd);
                    int limited=rerank(a,f.log,k);
                    assert(rank<=k || limited!=f.cmd);
                    out<<game<<","<<j+1<<","<<prev.a.g<<","<<m<<","<<k<<","<<match
                       <<","<<backup<<","<<rank<<","<<prev.cmd<<","<<pair%100<<","<<f.cmd
                       <<","<<(k==m)<<","<<(rank<=k)<<","<<lines<<","<<limited<<"\n";
                }
                if(r.gap_nodes){
                    assert(j>=2);
                    int count=0;
                    auto& prev=last[(j-1)%5];
                    for(int t=1;t<=2;t++)if(f.log.used[t]){
                        for(int i=0;i<f.log.n[t-1];i++){
                            auto& x=f.log.kept[t-1][i];
                            int dabs=f.d+x.digs;
                            if(earlier_rank(prev,t+1,x,dabs))continue;
                            for(int age=2;age<=min(j,4-t);age++){
                                int rank=earlier_rank(last[(j-age)%5],t+age,x,dabs);
                                if(!rank)continue;
                                ++count;++returns;
                                int mid=full_rank(prev,t,x,dabs);
                                bool event=prev.a.g<9 && f.a.g==9;
                                cout<<game<<","<<j+1<<","<<event<<","<<t<<","<<age<<","<<dabs
                                    <<","<<hexboard(x.board)<<","<<x.held<<","<<rank<<","<<mid<<","<<i+1
                                    <<","<<x.first/100<<","<<r.cmd<<","<<prev.cmd<<","<<prev.a.g<<","<<a.g<<"\n";
                                break;
                            }
                        }
                    }
                    assert(count==r.gap_nodes);
                }
                pos+=dig;
            }
            assert(pos==d);
        }
        assert(played);
    }
    cerr<<"games "<<game<<" locks "<<locks<<" returned "<<returns<<endl;
}
