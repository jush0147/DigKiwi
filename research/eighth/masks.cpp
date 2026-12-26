// Evaluate the two-letter fresh bag prefix as 42 equally weighted possibilities.
// The entire prefix is public AFTER the sixth lock. All endpoints are later.
#define LIB_REACH
#include "reach.cpp"
int main(int argc,char**){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    readRules();
    int h,g,quality,n;
    char held;
    string rest;
    while(cin>>quality>>h>>held>>rest>>g>>n){
        if(rest=="-")rest="";
        int t=8-int(rest.size());
        assert(t>=6&&t<=8);
        Pos s{{},t,6,int(types.find(held))};
        s.c.n=n;
        for(int i=0;i<n;i++)cin>>s.c.b[i];
        U lo=0,hi=0,bit=1;
        for(char a:types)for(char b:types)if(a!=b){
            for(int level=quality;level>=1;level--){
                Reach test;
                test.level=level;
                test.reverse=argc==1;
                test.supply=rest+a+b;
                test.hole[6]=h;
                if(test.visit(s,g)){
                    if(level==2)lo|=bit;
                    hi|=bit;
                    break;
                }
            }
            bit<<=1;
        }
        cout<<lo<<" "<<hi<<"\n";
    }
}
