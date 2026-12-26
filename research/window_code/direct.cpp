// Straight drops are only a discovery heuristic. Every retained statement is rechecked.
#define MULTI_HOLE
#include "../sharp_bound/screen.cpp"
using Mask=__uint128_t;
int seq[7];
Mask run(int i,int d,Word v,int h,int x,int y){
    if(d==5)return Mask(1)<<(10*x+y);
    Mask got=0;
    if(d==3 && x==10){
        for(int a=0;a<10;a++)if(a!=holes[2])got|=run(i,d,v,h,a,10);
    }else if(d==4 && y==10){
        for(int a=0;a<10;a++)if(a!=x)got|=run(i,d,v,h,x,a);
    }else{
        for(int k=0;k<=int(seq[i]!=h);k++){
            if(d==3)holes[d]=x;
            if(d==4)holes[d]=y;
            moves(d,i,v,k?h:seq[i],[&](int e,Word z){
                got|=run(i+1,e,z,k?seq[i]:h,x,y);
            });
        }
    }
    return got;
}
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    setup();g=3;
    int j;
    string w,h;
    while(cin>>j>>w>>h){
        for(int i=0;i<3;i++)holes[i]=h[i]-'0';
        for(int i=0;i<7;i++)seq[i]=types.find(w[i+1]);
        Word b=0;
        for(int i=0,k;i<9;i++){cin>>k;b|=Word(k)<<(10*i);}
        int hold=types.find(w[0]);
        Mask any=0;
        vector<Mask> successes;
        for(int u=0;u<=int(seq[0]!=hold);u++){
            moves(0,0,b,u?hold:seq[0],[&](int d,Word v){
                Mask m=run(1,d,v,u?seq[0]:hold,10,10);
                if(m){any|=m;successes.push_back(m);}
            });
        }
        if(!any)continue;
        cout<<dec<<j<<hex;
        for(Mask m:successes)cout<<" "<<uint64_t(m>>60)<<":"<<uint64_t(m&((Mask(1)<<60)-1));
        cout<<'\n';
    }
}
