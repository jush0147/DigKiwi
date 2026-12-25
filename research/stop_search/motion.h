// SRS reachability. Coordinates are absolute from the bottom. Rows under
// the exposed garbage are impassable by connectivity and distinct holes.
struct XY {int y,x;};
struct Kicks {int n;XY v[8];};
struct Orientation {
    XY pt[4];
    Kicks turn[3];
    int bottom,left;
    U shape;
};
Orientation model[7][4];
XY start[7];
void readRules(){
    init();
    for(int p=0;p<7;p++){
        cin>>start[p].y>>start[p].x;
        for(auto& r:model[p]){
            r.bottom=r.left=10;
            for(auto& k:r.pt){
                cin>>k.y>>k.x;
                r.bottom=min(r.bottom,k.y);r.left=min(r.left,k.x);
            }
            r.shape=0;
            for(auto [y,x]:r.pt)r.shape|=U(1)<<(10*(y-r.bottom)+x-r.left);
            for(auto& k:r.turn){
                cin>>k.n;assert(k.n>0 && k.n<=8);
                for(int i=0;i<k.n;i++)cin>>k.v[i].y>>k.v[i].x;
            }
        }
        for(auto f:shapes[p])assert(f.m==(model[p][f.rot].shape<<f.x));
    }
    assert(cin);
}
struct Motion {
    const Cap& c;
    int g,h;
    bool valid(int p,int r,int y,int x) const {
        for(auto [dy,dx]:model[p][r].pt){
            int a=y+dy-g,b=x+dx;
            if(b<0||b>=10||a< -1)return false;
            if(a<0 ? b!=h : a<c.n && (c.b[a]>>b&1))return false;
        }
        return true;
    }
    bool spawns(int p)const{return valid(p,0,start[p].y,start[p].x);}
    bool straight(Move m)const {
        if(g+c.n>16)return false;
        for(auto [dy,dx]:model[m.p][m.r].pt){
            int x=m.x+dx-model[m.p][m.r].left,y=m.y+dy-model[m.p][m.r].bottom;
            for(int j=max(0,y);j<c.n;j++)if(c.b[j]>>x&1)return false;
        }
        return true;
    }
    // Walk backwards from every rotation with the target occupancy. A
    // rotation predecessor must pass *its own* first-valid-kick test. If
    // this small component is closed, even arbitrary gravity cannot enter.
    // 2 is a constructive path, 0 is disconnected, -1 asks for forward BFS.
    int reverseCheck(Move m)const{
        if(g+c.n>16)return -1;
        struct Node {int r,y,x;bool taps;};
        Node todo[32];
        unsigned seen[32][4]{};
        int head=0,end=0,p=m.p;
        auto add=[&](int r,int y,int x,bool taps){
            assert(y>=0&&y<32&&x>=-4&&x<12);
            unsigned bit=1u<<(x+4);
            if(seen[y][r]&bit)return;
            seen[y][r]|=bit;
            if(end<32)todo[end++]={r,y,x,taps};
        };
        for(int r=0;r<4;r++){
            const auto& a=model[p][r];
            if(a.shape==model[p][m.r].shape)add(r,g+m.y-a.bottom,m.x-a.left,true);
        }
        while(head<end){
            if(end>=24)return -1;
            auto [r,y,x,taps]=todo[head++];
            const auto& a=model[p][r];
            bool sky=true;
            for(auto [dy,dx]:a.pt){
                for(int j=max(0,y+dy-g);j<c.n;j++)
                    if(c.b[j]>>(x+dx)&1){sky=false;break;}
                if(!sky)break;
            }
            if(sky){
                if(taps&&y<=start[p].y&&!valid(p,r,y-1,x))return 2;
                return -1;
            }
            if(valid(p,r,y+1,x))add(r,y+1,x,false);
            for(int d:{-1,1})if(valid(p,r,y,x+d))add(r,y,x+d,taps);
            for(int j=0;j<3;j++){
                int old=(r+(j==0?3:j==1?1:2))&3;
                const auto& turn=model[p][old].turn[j];
                for(int u=0;u<turn.n;u++){
                    int i=y-turn.v[u].y,l=x-turn.v[u].x;
                    if(!valid(p,old,i,l))continue;
                    bool first=true;
                    for(int z=0;z<u;z++){
                        if(valid(p,r,i+turn.v[z].y,l+turn.v[z].x)){first=false;break;}
                    }
                    if(first)add(old,i,l,taps);
                }
            }
        }
        return 0;
    }
    bool walk(Move m,bool free,int limit)const{
        struct Node {int r,y,x,k;};
        Node todo[2048];
        unsigned seen[32][4]{};
        int head=0,end=0;
        int p=m.p;
        auto add=[&](int r,int y,int x,int k){
            assert(y>=0 && y<32 && x>=-4 && x<12);
            auto &v=seen[y][r];
            unsigned bit=1u<<(x+4);
            if(!(v&bit)){v|=bit;todo[end++]={r,y,x,k};}
        };
        add(0,start[p].y,start[p].x,0);
        while(head<end){
            auto [r,y,x,k]=todo[head++];
            auto &a=model[p][r];
            int b=y;
            while(valid(p,r,b-1,x))--b;
            if(x+a.left==m.x && b+a.bottom==g+m.y && a.shape==model[p][m.r].shape)return true;
            if(k>=limit)continue;
            if(b<y)add(r,free?y-1:b,x,k+1);
            for(int d:{-1,1})if(valid(p,r,y,x+d))add(r,y,x+d,k+1);
            for(int j=0;j<3;j++){
                int q=(r+(j==0?1:j==1?3:2))&3;
                const auto& turn=a.turn[j];
                for(int u=0;u<turn.n;u++){
                    int i=y+turn.v[u].y,l=x+turn.v[u].x;
                    if(valid(p,q,i,l)){add(q,i,l,k+1);break;}
                }
            }
        }
        return false;
    }
};
