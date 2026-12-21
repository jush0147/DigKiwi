// Pose coordinates are the guideline rotation box origin relative to the
// lowest ordinary row. Board masks do not contain garbage.
struct Kicks {int n,dy[5],dx[5];};
struct Rot {int low,left,right; Mask m; Kicks kicks[3];};
struct Piece {int y,x; Rot rot[4];};
Piece pieces[7];
void read_poses(const string& file){
    ifstream in(file+".poses");
    for(auto& p:pieces){
        in>>p.y>>p.x;
        for(auto& r:p.rot){
            in>>r.low>>r.left>>r.right>>r.m;
            for(auto& k:r.kicks){
                in>>k.n;assert(k.n>=1&&k.n<=5);
                for(int i=0;i<k.n;i++)in>>k.dy[i]>>k.dx[i];
            }
        }
    }
    assert(in);
}
struct Step{
    U s;
    int p,h,g;
    Tile t;
    int low;
    bool direct;
};
Step path[7];
long long searches=0;
string move_keys(const Step& step){
    const auto& [s,p,h,g,t,low,direct]=step;
    const auto& pc0=pieces[p];
    if(direct){
        int dx=t.x-pc0.rot[t.r].left-pc0.x;
        string k;
        if(t.r)k+=".>2<"[t.r];
        return k+string(abs(dx),dx<0?'l':'r')+"!";
    }
    searches++;
    // Overapproximate exceptionally tall positions. A successful line
    // using a wildcard is flagged for separate verification.
    if(g>=7 && (s>>(10*(19-g))))return "?";
    auto clear=[&](int y,int x,int r){
        const auto& rot=pc0.rot[r];
        if(x+rot.left<0||x+rot.right>=10)return false;
        int b=y+rot.low;
        if(b< -1)return false;
        Mask m=rot.m<<(x+rot.left);
        if(b==-1)return (m&ROW)==(1u<<h) && !(s&(m>>10));
        return b>=12||!((s>>(10*b))&m);
    };
    // Each state is inserted once. A kick whose target exceeds our
    // high bound conservatively admits the requested destination.
    struct Node{int y,x,r,prev;char key;};
    Node q[24*16*4];
    bool seen[24][16][4]={};
    int end=0;
    auto add=[&](int y,int x,int r,int prev,char key){
        assert(y>=-4&&y<=19&&x>=-3&&x<10);
        auto& v=seen[y+4][x+3][r];
        if(!v){v=true;q[end++]={y,x,r,prev,key};}
    };
    add(pc0.y-g,pc0.x,0,-1,' ');
    bool widened=false;
    for(int i=0;i<end;i++){
        auto [y,x,r,prev,key]=q[i];
        auto& rot=pc0.rot[r];
        int b=y+rot.low;
        int v=y;
        while(clear(v-1,x,r))--v;
        if(v==y&&b==low&&x+rot.left==t.x&&rot.m==pc0.rot[t.r].m){
            string k;
            for(int z=i;z;z=q[z].prev)k+=q[z].key;
            reverse(k.begin(),k.end());return k+"!";
        }
        if(v<y)add(v,x,r,i,'d');
        for(int dx:{-1,1})if(clear(y,x+dx,r))add(y,x+dx,r,i,dx<0?'l':'r');
        for(int j=0;j<3;j++){
            int r1=(r+(j==0?1:j==1?3:2))%4;
            auto& k=rot.kicks[j];
            for(int a=0;a<k.n;a++){
                int y1=y+k.dy[a],x1=x+k.dx[a];
                if(clear(y1,x1,r1)){
                    if(y1>19){
                        if(optimistic && !widened){
                            widened=true;
                            for(int a=0;a<4;a++)for(int u=-3;u<10;u++)
                                for(int h:{18,19})if(clear(h,u,a))add(h,u,a,i,'?');
                        }
                        break;
                    }
                    add(y1,x1,r1,i,"><2"[j]);break;
                }
            }
        }
    }
    return "";
}
