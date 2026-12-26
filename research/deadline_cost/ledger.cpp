// After the recorded placement, but BEFORE seeing the next preview.
// Report all possible next reveals without choosing any realized word.
#include "ten-impl.h"
int main(){
    ios::sync_with_stdio(false);
    readRules();
    static Ten v;
    v.full=true;
    v.goal=7;
    int t,d,pool,g,n;
    string holes,src,seen;
    char held;
    while(cin>>t>>d>>holes>>src>>pool>>seen>>g>>held>>n){
        if(seen=="-")seen.clear();
        assert(t>=1&&t<=10&&d>=0&&d<=7&&d<=t&&int(seen.size())==min(4,t-1));
        v.setup(pool);
        for(int j=0;j<7;j++){
            v.kernel[j].reverse=false;
            v.spare[j]=3;
            v.h[j]=v.kernel[j].hole[6]=holes[j]-'0';
        }
        for(int j=0;j<6;j++)v.q[j]=types.find(src[j]);
        Pos s{{},6,6,int(types.find(held))};
        s.c.n=n;
        for(int j=0;j<n;j++)cin>>s.c.b[j];
        assert(cin&&n+g<=20);
        Mask need;
        for(int j=0;j<int(v.words.size());j++)if(v.words[j].starts_with(seen))need.set(j);
        assert(need.any());
        for(v.level=1;v.level<=2;v.level++){
            Mask won;
            if(d==7)won=need;
            else if(t-d<=3)won=v.visit(s,g,t,d,need).legal;
            v.write(won);
        }
        cout<<"\n";
    }
}
