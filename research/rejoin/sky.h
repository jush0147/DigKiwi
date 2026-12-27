// Independent movement relaxation. Relative row zero is just above garbage.
// Grant every valid pose with bottom >= min(cap height,8), then arbitrary
// horizontal moves, unit gravity and first-valid kicks.
#include <tuple>
namespace sky {
struct O {int y[4],x[4],bottom;vector<pair<int,int>> kicks[3];};
O orient[128][4];
void init(){
    for(char p:string("IOTSZJL")){
        int y,x;cin>>y>>x;
        for(auto& o:orient[int(p)]){
            o.bottom=10;
            for(int j=0;j<4;j++){
                cin>>o.y[j]>>o.x[j];
                o.bottom=min(o.bottom,o.y[j]);
            }
            assert(y+orient[int(p)][0].bottom-9>=8);
            for(auto& ls:o.kicks){
                int n;cin>>n;
                for(int j=0;j<n;j++){
                    int dy,dx;cin>>dy>>dx;
                    assert(abs(dy)<=2);
                    ls.emplace_back(dy,dx);
                }
            }
        }
    }
    assert(cin);
}
bool possible(const Rows& a,int hole,char p,int bottom,unsigned long long code){
    int start=min(int(a.size()),8);
    if(bottom>=start)return true;
    auto os=orient[int(p)];
    auto valid=[&](int r,int y,int x){
        for(int j=0;j<4;j++){
            int u=y+os[r].y[j],v=x+os[r].x[j];
            if(v<0||v>=10||u< -1)return false;
            if(u<0?v!=hole:(u<int(a.size())&&(a[u]>>v&1)))return false;
        }
        return true;
    };
    bool used[4][24][20]{};
    vector<tuple<int,int,int>> todo;
    auto addNode=[&](int r,int y,int x){
        assert(x>=-4&&x<15&&y>=-5&&y<19);
        if(!used[r][y+5][x+4]){
            used[r][y+5][x+4]=true;
            todo.emplace_back(r,y,x);
        }
    };
    // A kick changes the bottom by at most 2+3 rows. Include all
    // possible predecessors of a transition from the sky to below it.
    for(int r=0;r<4;r++)for(int y=start-os[r].bottom;y<start-os[r].bottom+5;y++)
        for(int x=-3;x<10;x++)if(valid(r,y,x))addNode(r,y,x);
    for(size_t i=0;i<todo.size();i++){
        auto [r,y,x]=todo[i];
        if(y+os[r].bottom==bottom){
            unsigned long long shape=0;
            for(int j=0;j<4;j++)shape|=1ull<<((os[r].y[j]-os[r].bottom)*10+x+os[r].x[j]);
            if(shape==code)return true;
        }
        auto test=[&](int k,int h,int col){
            if(!valid(k,h,col))return false;
            if(h+os[k].bottom<start)addNode(k,h,col);
            return true;
        };
        test(r,y-1,x);test(r,y,x-1);test(r,y,x+1);
        for(int k=0;k<3;k++)for(auto [dy,dx]:os[r].kicks[k]){
            if(test((r+(k==0?1:k==1?3:2))%4,y+dy,x+dx))break;
        }
    }
    return false;
}
}
