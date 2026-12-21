// Sharp static bounds conditioned on the ten heights. No Hold change.
// The skyline must be realizable by an ordinary board without full rows.
namespace interval {
static int count(int x){return __builtin_popcount(unsigned(x));}
static int sides(int x){return count((x^(x>>1))&511);}
static bool range(const int* height,const Tile& tile,int h,int& lo,int& hi,int& fast){
    int outline[10];fill_n(outline,10,4);
    int z=*max_element(height,height+10),nz=0,y=0;
    for(Mask m=tile.m;m;m>>=10,++nz)
        for(int x=0;x<10;x++)if(m>>x&1)outline[x]=min(outline[x],nz);
    for(int x=0;x<10;x++)if(outline[x]<4)y=max(y,height[x]-outline[x]);
    if(y+nz>8)return false;
    bool dig=y==0 && (tile.m&ROW)==(1u<<h);
    int free=0;
    for(int x=0;x<10;x++)if(outline[x]<4){
        if(height[x]<y+outline[x])++free;
        else if(outline[x]>0)dig=false;
    }
    if(dig)return false;
    int base=7*max(0,y+nz-z)+50*free;
    lo=hi=base+12;
    fast=base-4-10*graph::gain(tile.m);
    for(Mask m=tile.m;m;m>>=10,++y){
        int t=m&ROW,possible=0,must=0;
        for(int x=0;x<10;x++){
            if(height[x]>y)possible|=1<<x;
            if(height[x]==y+1)must|=1<<x;
        }
        assert(!(possible&t));
        if((must|t)==ROW)return false;
        fast+=24*((t>>h)&1)+5*((t&1)+((t>>9)&1));
        auto cost=[&](int row){return 5*sides(row)+((row>>h&1)?56-4*count(row):0);};
        auto delta=[&](int r){return cost(r|t)-cost(r);};
        hi+=delta(must);
        if((possible|t)!=ROW)lo+=delta(possible);
        else{
            int penalty=INF;
            for(int v=possible^must;v;v&=v-1){
                int x=__builtin_ctz(unsigned(v)),bit=1<<x;
                int weight=10*count(t&((bit<<1)|(bit>>1)));
                weight+=(t>>h&1)?4:(x==h?4*count(t):0);
                penalty=min(penalty,weight);
            }
            assert(penalty!=INF);
            lo+=delta(possible)+penalty;
        }
    }
    assert(fast<=lo && lo<=hi);
    return true;
}
}
