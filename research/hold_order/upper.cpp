// Separate exhaustive upper search. Ignore all motion and height limits.
// For h-first sources, the final h forces every source after it to be played.
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <set>
#include <string>
#include <map>
#include <vector>
using namespace std;
struct Form {vector<int> row; int r,x;};
array<vector<Form>,7> forms;
using Cap=vector<int>;
set<Cap> terminals;
int q[10],hole[9], paths,L,D,target;
bool probe;
string tag;
array<array<int,4>,10> history;
bool fits(const Cap&,int);
void visit(const Cap& a,int t,int d,int hold) {
    if(t==L){
        assert(d==D);
        if(hold!=target)return;
        if(probe&&tag[0]=='@'&&fits(a,2)){
            cerr<<tag;
            for(auto &step:history)for(int v:step)cerr<<' '<<v;
            cerr<<'\n';
        }
        terminals.insert(a);
        ++paths;
        return;
    }
    const int h=hole[d];
    for(int swap=0;swap<2;swap++){
        if(!probe&&t==6&&!swap)continue;
        if(!probe&&t>6&&swap)continue;
        if((probe||t<6)&&swap&&hold==q[t])continue;
        int p=swap?hold:q[t],r=swap?q[t]:hold;
        for(auto &f:forms[p]){
            const auto &m=f.row;
            for(int y=(d<D&&m[0]==(1<<h)?-1:0);y<=(t-d==2?-1:int(a.size()));y++){
                bool ok=true,rest=y<0;
                for(int j=(y<0);j<int(m.size());j++){
                    int k=y+j;
                    if(k<int(a.size())&&(m[j]&a[k])){ok=false;break;}
                    int below=k==0?(1023^(1<<h)):(k<=int(a.size())?a[k-1]:0);
                    if(m[j]&below)rest=true;
                }
                if(!ok||!rest)continue;
                Cap b=a;
                b.resize(max(int(a.size()),y+int(m.size())));
                for(int j=(y<0);j<int(m.size());j++)b[y+j]|=m[j];
                b.erase(remove(b.begin(),b.end(),1023),b.end());
                if(probe)history[t]={p,f.r,f.x,y};
                visit(b,t+1,d+(y<0),r);
            }
        }
    }
}
bool fits(const Cap& a,int p){
    for(auto &f:forms[p]){
        const auto &m=f.row;
        if(m[0]!=(1<<hole[D]))continue;
        bool ok=true;
        for(int i=1;i<int(m.size())&&i<=int(a.size());i++)if(m[i]&a[i-1])ok=false;
        if(ok)return true;
    }
    return false;
}
int main(){
    for(int i=0;i<162;i++){
        int p,r,x,n;
        cin>>p>>r>>x>>n;
        assert(cin&&1<=n&&n<=4);
        Form f;
        f.r=r;f.x=x;
        f.row.resize(n);
        for(int &v:f.row)cin>>v;
        forms.at(p).push_back(f);
    }
    string id;
    int l,d,r,n;
    set<Cap> left;
    map<Cap,int> cover;
    while(cin>>id>>l>>d>>r>>n){
        assert((l==9||l==10)&&d==l-1);
        L=l;D=d-1;
        Cap a(n);
        for(int&v:a)cin>>v;
        for(int j=0;j<d;j++)cin>>hole[j];
        for(int j=0;j<l;j++)cin>>q[j];
        assert(cin);
        paths=0;terminals.clear();
        tag=id;
        // @word logs T witnesses for game 13 (Z). +h/word probes
        // the chosen final Hold with no extra logging.
        probe=id[0]=='@'||id[0]=='+';
        target=probe?int(string("IOTSZJL").find(id[0]=='@'?'Z':id[1])):q[6];
        assert(0<=target&&target<7);
        visit(a,0,0,r);
        assert(paths>0);
        if(probe){
            cout<<id<<' '<<paths<<' '<<terminals.size()<<' ';
            for(int p=0;p<7;p++){
                for(const auto &a:terminals)if(fits(a,p)||fits(a,target)){
                    cout<<"IOTSZJL"[p];
                    break;
                }
            }
            cout<<'-'<<'\n';
        }else if(l==10){
            int k=id.back()-'0';
            if(!k){cover.clear();cout<<id.substr(0,id.size()-2);}
            cout<<' '<<paths<<' '<<terminals.size();
            for(const auto &b:terminals)cover[b]|=1<<k;
            if(k==5){
                set<int> mask;
                for(auto &it:cover)mask.insert(it.second);
                array<int,64> count;
                count.fill(100);count[0]=0;
                for(int i=0;i<63;i++)for(int u:mask)
                    count[i|u]=min(count[i|u],count[i]+1);
                assert(count[63]<=6);
                cout<<' '<<count[63]<<'\n';
            }
        }else if(id.back()=='0'){
            cout<<id.substr(0,id.size()-2)<<' '<<paths<<' '<<terminals.size();
            left=terminals;
        }else{
            size_t common=0;
            for(auto &b:terminals)common+=left.count(b);
            cout<<' '<<paths<<' '<<terminals.size()<<' '<<common<<'\n';
        }
    }
}
