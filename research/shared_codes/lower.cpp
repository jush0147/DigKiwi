// A lower certificate for the number of shared tables.
// A set of roots is rejected only by exhibiting q+1 pairwise incompatible words.
#include "faces.hpp"
#include <map>
using Set=uint64_t;
map<Set,L> proof;
int q,n,r;
int calls=0;
L clash(Set roots){
    M adj[100]={};
    for(auto s=roots;s;s&=s-1){
        const auto &a=rows[order[countr_zero(s)]].adj;
        for(int j=0;j<100;++j)adj[j]|=a[j];
    }
    M left=full;
    L wit;
    while(left && int(wit.size())<=q){
        int best=-1,k=-1;
        for(auto s=left;s;s&=s-1){
            int i=first(s),d=pc(adj[i]&left);
            if(d>best)best=d,k=i;
        }
        if(best+int(wit.size())<q)return {};
        wit.push_back(k);left&=adj[k];
    }
    if(int(wit.size())>q)return wit;
    return {};
}
map<Set,bool> status;
bool impossible(Set roots){
    auto it=status.find(roots);
    if(it!=status.end())return it->second;
    auto w=clash(roots);
    if(w.empty())return status[roots]=false;
    // Keep only roots necessary to supply conflicts for this witness.
    Set z=roots;
    for(Set t=roots;t;t&=t-1){
        Set rem=z^(t&-t);
        bool good=true;
        for(int a:w){
            M b=0;
            for(Set s=rem;s;s&=s-1)b|=rows[order[countr_zero(s)]].adj[a];
            if(pc(b)<q){good=false;break;}
            for(int c:w)if(c!=a&&!(b>>c&1)){good=false;break;}
            if(!good)break;
        }
        if(good)z=rem;
    }
    proof[z]=w;
    return status[roots]=true;
}
Set bin[12];
bool visit(int j,int used){
    ++calls;
    if(j==n)return true;
    if(calls>500000)return true;
    for(int i=0;i<min(r,used+1);i++){
        bin[i]|=Set(1)<<j;
        if(!impossible(bin[i])&&visit(j+1,max(used,i+1)))return true;
        bin[i]^=Set(1)<<j;
    }
    return false;
}
int main(int argc,char** argv){
    assert(argc==4);
    input();
    q=stoi(argv[1]);r=stoi(argv[2]);n=stoi(argv[3]);
    assert(n<=64 && r<=12);
    stable_sort(order.begin(),order.end(),[](int i,int j){return rows[i].degree>rows[j].degree;});
    if(visit(0,0))return 1; // A timeout or failure produces no proof.
    cerr<<calls<<" nodes, "<<proof.size()<<" cuts\n";
    for(int i=0;i<n;++i)cout<<(i?" ":"")<<order[i];
    cout<<"\n";
    for(auto& [s,v]:proof){
        cout<<s;
        for(int j:v)cout<<" "<<j;
        cout<<"\n";
    }
}
