// Public cost for a finite ordered list of visible garbage holes.
// Input per line: holes, reserve followed by known sources, cap depth and row masks.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
using Board=array<unsigned short,20>;
constexpr string_view pieces="IOTSZJL";
struct Form {int p,height; Board rows;};
vector<Form> masks[10];
int slots[]={4,0,2,2,2,2,2},odd[1024];
void prepare(){
    auto add=[](int p,int a,int b,int c){
        for(int h=0;h<10;h++){
            Form f{p,c/10+1,{}};
            bool ok=true;
            for(int v:{a,b,c}){
                int col=h+v%10-4;
                if(col<0||col>9){ok=false;break;}
                f.rows[v/10]|=1<<col;
            }
            if(ok)masks[h].push_back(f);
        }
    };
    add(0,4,14,24);
    add(2,4,5,14);add(2,3,4,5);add(2,3,4,14);
    add(3,3,4,13);add(4,4,5,15);
    add(5,4,14,15);add(5,2,3,4);
    add(6,4,13,14);add(6,4,5,6);
    for(int i=0;i<1024;i++){
        int bit=0;
        for(int j=0;j<10;j++){
            if(i>>j&1)bit=0;
            else odd[i]+=(bit^=1)?1:-1;
        }
    }
}
struct Solver {
    int holes[9],n,known[9],k;
    long long calls=0;
    bool walk(Board a,int t,int d,int hold,int spare,int area,int points){
        calls++;
        int h=holes[d];
        bool free=t>=k;
        int cur=free?0:known[t];
        // Each repeated target needs a fresh bottom-row vacancy.
        // Before its j-th use we must erase the rows below vacancy j.
        int need[10]={},depth=0,missing=0,odds=0;
        for(int j=d;j<n;j++){
            int x=holes[j],r=need[x];
            while(r<20&&(a[r]>>x&1))r++;
            need[x]=r+1;
            if(r<=depth)continue;
            while(depth<r&&depth<20){
                missing+=10-popcount(a[depth]);
                odds+=odd[a[depth++]];
            }
            if(missing>area+4*spare+3*(j-d)||odds>points+4*spare+3*(j-d))return false;
        }
        // Once supply is free, frontload every remaining preparation as I.
        if(free){area+=4*spare;points+=4*spare;spare=0;}
        for(const auto& f:masks[h]){
            if(!free&&f.p!=cur&&f.p!=hold)continue;
            if(match(a,t,d,f.p==cur?hold:cur,spare,area,points,f,0))return true;
        }
        if(!spare)return false;
        // Unconstrained tail. An I supplies the most odd slices and all
        // future pieces can be chosen independently, whatever is retained.
        if(walk(a,t+1,d,hold,spare-1,area+4,points+slots[cur]))return true;
        return !free&&cur!=hold&&walk(a,t+1,d,cur,spare-1,area+4,points+slots[hold]);
    }
    bool match(Board a,int t,int d,int hold,int spare,int area,int points,const Form& f,int i){
        // Try retaining this row, then erasing it. Higher erasures commute
        // until a later dig first needs to touch them.
        int m=a[i];
        if(!(m&f.rows[i])){
            if(i+1==f.height&&d+1==n)return true;
            a[i]|=f.rows[i];
            if(i+1==f.height){
                if(walk(a,t+1,d+1,hold,spare,area,points))return true;
            }else if(match(a,t,d,hold,spare,area,points,f,i+1))return true;
        }
        if(!m||area<10-popcount(unsigned(m))||points<odd[m])return false;
        for(int j=i;j<19;j++)a[j]=a[j+1];
        a[19]=0;
        return match(a,t,d,hold,spare,area-10+popcount(unsigned(m)),points-odd[m],f,i);
    }
    int price(const string& w,const string& u,Board a){
        assert(w.size()<=9&&u.size()>=1&&u.size()<=9);
        n=int(w.size());k=int(u.size())-1;
        if(!n)return 0;
        for(int i=0;i<n;i++){
            holes[i]=w[i]-'0';
            assert(holes[i]>=0&&holes[i]<10);
        }
        for(int i=0;i<k;i++){
            known[i]=pieces.find(u[i+1]);assert(known[i]>=0&&known[i]<7);
        }
        int h=pieces.find(u.front());assert(h>=0&&h<7);
        for(int p=0;p<5;p++){
            if(walk(a,0,0,h,p,0,0))return n+p;
        }
        return n+5;
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int left=argc>1?stoi(argv[1]):2147483647;
    prepare();
    string w,u;int n;
    while(left-->0&&cin>>w>>u>>n){
        Board a{};
        assert(n>=0&&n<=17);
        for(int j=0;j<n;j++){cin>>a[j];assert(a[j]>0&&a[j]<1023);}
        Solver s;
        auto st=chrono::steady_clock::now();
        int value=s.price(w=="-"?"":w,u,a);
        auto us=chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-st).count();
        cout<<value<<' '<<s.calls<<' '<<us<<'\n';
    }
}
