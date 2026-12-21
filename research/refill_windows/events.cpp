#include "reuse.hpp"
#include <sstream>
struct Record {Input x;string plans,times;};
Record parse(){
    string h,q,b,plans,times;
    Input a{};
    cin>>h>>a.hold>>q>>b>>plans>>times;
    a.g=h.size();
    assert(a.g<=9 && a.g>=3 && q.size()==6 && plans.size()==2*h.size());
    for(int i=0;i<a.g;i++)a.holes[i]=h[i]-'0';
    for(int i=0;i<6;i++)a.q[i]=pc.find(q[i]);
    for(char c:b)a.board=a.board*16+(c<='9'?c-'0':c-'a'+10);
    for(U s=a.board;s;s>>=10)++a.z;
    return {a,plans,times};
}
int pick(Record& r,int g){return stoi(r.plans.substr(2*g-2,2))-1;}
int main(){
    setup();
    string seed;int t,left;
    while(cin>>seed>>t>>left){
        auto u=parse(),v=parse();
        auto& a=u.x;auto& b=v.x;
        int g=a.g;
        assert(g<9 && b.g==9 && !memcmp(a.holes,b.holes,g));
        generation+=2;
        auto before=solve<2>(a,5,g);
        auto now=solve<2>(b,5,9);
        auto four=solve<0>(b,4,g);
        auto old=solve<0>(b,5,g);
        assert(before.first==pick(u,g) && before.second>=0);
        assert(now.first==pick(v,9) && old.first==pick(v,g));
        int depth=0;
        for(char h:v.times)depth+=h!='0';
        assert(now.read==depth+1);
        // Counterfactual suffix: retain g, fill unobserved positions
        // by alternating two valid columns instead of using true new holes.
        Input other=b;
        for(int j=g;j<9;j++)other.holes[j]=(other.holes[j-1]+1)%10;
        int dummy=now.first;
        if(now.read>g)dummy=solve<0>(other,5,9).first;
        cout<<seed<<' '<<t<<' '<<left<<' '<<g<<' '<<a.hold<<' '<<before.second<<' '
            <<four.first<<' '<<old.first<<' '<<now.first<<' '<<dummy<<' '
            <<now.read<<' '<<now.work<<' '<<now.hit<<' '<<now.prev<<' '
            <<(left?pick(v,left):-1)<<' '<<pick(v,g+1)<<'\n';
    }
}
