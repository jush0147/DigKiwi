#include "faces.hpp"
bool accepts(int i,const Table&t){
    for(auto g:t)if(!extend(i,g))return false;
    return true;
}
Table make(const L& ids,int q,int noise){
    array<int,100> priority{};
    for(int j=0;j<100;++j)if(j%11){
        M m=0;
        for(int i:ids)m|=rows[i].adj[j];
        priority[j]=pc(m)*128+(noise?int(rng()%noise):0);
    }
    M left=full;
    Table groups,cap;
    while(left){
        int k=-1;
        for(M z=left;z;z&=z-1){
            int p=first(z);
            if(k<0||priority[p]>priority[k])k=p;
        }
        M b=ONE<<k;
        left^=b;
        int j=-1;
        for(int t=0;t<int(cap.size());++t)if(cap[t]&b){
            if(j<0||pc(cap[t])<pc(cap[j]))j=t;
        }
        if(j<0){
            j=int(groups.size());
            if(j>=q)return {};
            groups.push_back(0);cap.push_back(full);
        }
        groups[j]|=b;
        M prev=cap[j];
        for(int i:ids)cap[j]&=extend(i,groups[j]);
        for(M z=(prev^cap[j])&left;z;z&=z-1)priority[first(z)]+=65536;
    }
    return groups;
}
struct Bin{L ids;Table table;};
using Plan=vector<Bin>;
bool insert_into(Bin& b,int i,int q,int tries){
    if(accepts(i,b.table)){b.ids.push_back(i);return true;}
    b.ids.push_back(i);
    for(int t=0;t<tries;++t){
        auto z=make(b.ids,q,t?128*(1+t%8):0);
        if(!z.empty()){b.table=z;return true;}
    }
    b.ids.pop_back();
    return false;
}
Plan pack(int q,int seed,int tries){
    rng.seed(seed);
    array<int,2000> scores{};
    L ids=order;
    for(int i:ids)scores[i]=rows[i].degree*(seed?100+rng()%100:100);
    stable_sort(ids.begin(),ids.end(),[&](int a,int b){return scores[a]>scores[b];});
    Plan p;
    for(int i:ids){
        bool placed=false;
        for(auto& b:p)if(insert_into(b,i,q,tries)){placed=true;break;}
        if(!placed){
            Table z=make({i},q,0);
            assert(!z.empty());
            p.push_back({{i},z});
        }
    }
    return p;
}
void show(const Plan& p,int seed){
    cout<<seed<<' '<<p.size()<<'\n';
    for(auto& b:p){
        for(int i:b.ids){assert(accepts(i,b.table));cout<<i<<' ';}
        cout<<"|";
        for(M g:b.table){
            cout<<' ';
            string z;
            for(;g;g>>=4)z.push_back("0123456789abcdef"[int(g&15)]);
            reverse(z.begin(),z.end());cout<<z;
        }
        cout<<'\n';
    }
    cout.flush();
}
int main(int argc,char **argv){
    assert(argc==6);
    input();
    int q=stoi(argv[1]),seed=stoi(argv[2]),tries=stoi(argv[3]),epochs=stoi(argv[4]),r=stoi(argv[5]);
    // Penalty for roots outside the requested number of bins.
    auto objective=[&](Plan& p){
        int bad=0;
        for(int j=r;j<int(p.size());++j)for(int i:p[j].ids)bad+=100+rows[i].degree;
        return bad;
    };
    auto repair=[&](Plan p){
        L todo;
        int n=p.size();
        assert(n>r && r>=2);
        {
            // Redistribute the overflow together with some of the first r bins.
            int drop=1+rng()%(r/2);
            for(int i=r;i>1;--i)swap(p[i-1],p[rng()%i]);
            for(int j=r-drop;j<n;++j)todo.insert(todo.end(),p[j].ids.begin(),p[j].ids.end());
            p.resize(r-drop);
        }
        array<double,2000> scores{};
        int noise=rng()%120;
        for(int i:todo)scores[i]=(rows[i].degree+1)*(100+rng()%(noise+1));
        stable_sort(todo.begin(),todo.end(),[&](int a,int b){return scores[a]>scores[b];});
        for(int i:todo){
            bool placed=false;
            for(auto& b:p)if(accepts(i,b.table)){b.ids.push_back(i);placed=true;break;}
            if(placed)continue;
            for(auto& b:p)if(insert_into(b,i,q,tries)){placed=true;break;}
            if(placed)continue;
            p.push_back({{i},make({i},q,0)});
        }
        return p;
    };
    Plan best=pack(q,seed,1);
    int mincost=objective(best);
    if(!mincost){show(best,-1);return 0;}
    Plan plan=best;
    int cost=mincost;
    for(int t=0;t<epochs;++t){
        auto p=repair(plan);
        int val=objective(p);
        if(val<=mincost){
            if(val<mincost)cerr<<t<<" "<<val<<"\n";
            mincost=val;best=p;
            if(!val){show(p,t);return 0;}
        }
        if(val<=cost || (val<cost+1000 && rng()%8==0)){cost=val;plan=p;}
        if(!(t%100)){plan=best;cost=mincost;}
    }
    cerr<<"not found, penalty "<<mincost<<"\n";
    return 1;
}
