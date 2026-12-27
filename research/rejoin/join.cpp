// Reach a fixed state on the same streams while meeting an earlier deadline.
#include "base.h"
int area(const Cap& c) {
    int a=0;
    for(int j=0;j<c.n;j++)a+=popcount(c.b[j]);
    return a;
}

struct Join {
    Engine e;
    int r,n,T,D,G,H;
    string holes,letters;
    Cap end;
    int units;
    int supply[24][7];
    int refill[24][24][11][24];
    int suffix[24][10];
    long long visited,budget;
    bool exhausted=false;
    int level;
    bool matchG=true,weak=false;
    Move path[24];

    // Count the possible refill states before considering placement geometry.
    bool can(int t,int d,int g,int c){
        if(d>D||c<0||D-d>T-t||(t>=r&&d<n)||n-d>r-min(t,r))return false;
        if(!matchG)return true;
        if(t==T)return g==G;
        int& b=refill[t][d][g][c];
        if(b<0){
            b=can(t+1,d,9,c);
            for(int i=1;!b&&i<=min(4,c);i++)b=can(t+1,d,g,c-i);
            for(int i=0;!b&&d<D&&i<=min(3,c);i++)b=can(t+1,d+1,max(3,g-1),c-i);
        }
        return b;
    }
    bool embed(const Cap& a,int c,int remain) {
        if(a.n>c+end.n)return false;
        // Scan the old rows bottom up. A bit is a possible number deleted.
        unsigned states=1;
        for(int i=0;i<a.n;i++){
            unsigned next=0;
            for(unsigned bits=states;bits;bits&=bits-1){
                int k=countr_zero(bits);
                if(k<c && slices[a.b[i]]<=remain)next|=1u<<(k+1);
                int j=i-k;
                if(j<end.n && !(a.b[i]&~end.b[j]) &&
                   slices[row^(end.b[j]^a.b[i])]<=remain)next|=1u<<k;
            }
            if(!next)return false;
            states=next;
        }
        return true;
    }
    bool visit(const Cap& a,int held,int t,int d,int g) {
        if(++visited>budget){exhausted=true;return false;}
        if(t==T)return d==D&&held==H&&a==end&&(!matchG||g==G);
        if(d>D||D-d>T-t||(t>=r&&d<n)||n-d>r-min(t,r))return false;
        if(held!=H&&!supply[t][H])return false;
        int left=T-t;
        int fill=area(a)+4*left-(D-d)-units;
        if(fill<0)return false;
        assert(fill%10==0);
        int c=fill/10;
        if(!weak){
            if(!can(t,d,g,c)||!embed(a,c,left))return false;
            int used[10]{};
            for(int i=0;i<a.n;i++)for(unsigned b=a.b[i];b;b&=b-1) {
                int x=countr_zero(b);
                if(++used[x]>suffix[d][x]+c)return false;
            }
        }
        int h=holes[d]-'0',cur=types.find(letters[t]);
        int spare=d==D?3:left-(D-d);
        if(d<n)spare=min(spare,r-t-(n-d));
        e.hole[6]=h;
        Pos s{a,9-min(3,spare),6,held};
        if(d<D&&spare<=3&&e.dead(s))return false;
        return e.each(s,cur,g,[&](Move m,const Pos& p,int ng){
            path[t]=m;
            if(!visit(p.c,p.h,t+1,d+p.d-6,ng))return exhausted;
            Motion v{a,g,h};
            if(!v.spawns(cur)||!v.spawns(m.p))return level==1;
            e.hole[6]=h;
            return e.reachable(s,g,cur,m)>=level;
        }) && !exhausted;
    }
    void run(){
        int g;
        char held,target;
        while(cin>>r>>n>>T>>D>>holes>>letters>>held>>g){
            Cap a;
            cin>>a.n;
            for(int i=0;i<a.n;i++)cin>>a.b[i];
            end={};
            cin>>target>>G>>end.n;
            for(int i=0;i<end.n;i++) cin>>end.b[i];
            assert(cin&&T<22&&int(holes.size())>D&&int(letters.size())>=T&&D<=T&&r<=T);
            H=types.find(target);
            units=area(end);
            for(int j=0;j<T;j++)for(int k=0;k<=D;k++)for(auto& z:refill[j][k])fill_n(z,24,-1);
            fill_n(suffix[D],10,0);
            for(int i=0;i<end.n;i++)for(unsigned b=end.b[i];b;b&=b-1)++suffix[D][countr_zero(b)];
            for(int j=D-1;j>=0;--j){
                copy_n(suffix[j+1],10,suffix[j]);
                ++suffix[j][holes[j]-'0'];
            }
            fill_n(supply[T],7,0);
            for(int j=T-1;j>=0;--j){
                copy_n(supply[j+1],7,supply[j]);
                supply[j][types.find(letters[j])]++;
            }
            int c=(area(a)+4*T-D-units)/10;
            assert(c>=0&&c<24&&10*c==area(a)+4*T-D-units);
            if(D<n){cout<<"progress 0\n";continue;}
            if(!weak&&!can(0,0,g,c)){cout<<"refill 0\n";continue;}
            for(level=2;level>=1;--level){
                visited=0;
                exhausted=false;
                bool ok=visit(a,types.find(held),0,0,g);
                if(exhausted){cout<<"limit "<<visited<<"\n";break;}
                if(ok){
                    cout<<(level==2?"route":"upper")<<" "<<visited;
                    for(int j=0;j<T;j++)cout<<" "<<token(path[j]);
                    cout<<"\n";
                    break;
                }
                if(level==1)cout<<"no "<<visited<<"\n";
            }
        }
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);
    static Join j;
    j.budget=stoll(argv[1]);
    for(int i=2;i<argc;i++){
        string arg=argv[i];
        if(arg=="loose")j.matchG=false;
        else if(arg=="weak")j.weak=true;
        else {assert(arg=="full");j.e.reverse=false;}
    }
    readRules();
    j.run();
}
