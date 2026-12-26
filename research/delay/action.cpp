// All first-action choices for five digs in seven locks. The last source
// becomes visible just after the first lock. No hidden draw enters the job.
#include "base.h"
struct Five {
    Engine engine[5];
    int q[6],hole[5],level;
    unsigned fresh;
    int early,deadline,finalGoal,slack=2;
    void schedule(int want,int limit,int target){
        early=want;deadline=limit;finalGoal=target;
    }
    int budget(int t,int d)const{
        return d<early?deadline-early-t+d:slack-t+d;
    }
    Move path[7],proof[7][7];
    int lengths[7];

    // Identity of the lowest remaining ordinary row can only increase.
    // A repeated hole needs a new row. Charge cells to earlier locks.
    bool blocked(const Cap& c,int t,int d)const{
        int floor[10]{},y=0,k=0,gaps=0;
        for(int j=d;j<finalGoal;j++){
            int h=hole[j];
            y=max(y,floor[h]);
            while(c.b[y]>>h&1)++y;
            floor[h]=y+1;
            while(k<y)gaps+=10-popcount(c.b[k++]);
            if(gaps>4*((j<early?deadline-early:slack)-t+d)+3*(j-d))return true;
        }
        return false;
    }
    int grade(const Pos& s,int g,int cur,int d,Move m){
        Engine& w=engine[d];
        Motion v{s.c,g,hole[d]};
        if(!v.spawns(cur)||!v.spawns(m.p))return 1;
        return w.reachable(s,g,cur,m);
    }
    unsigned visit(const Pos& a,int g,int t,int d,unsigned need){
        if(d==finalGoal){
            if(level==2)for(unsigned b=need;b;b&=b-1){
                int j=countr_zero(b);
                lengths[j]=t;
                copy(path,path+t,proof[j]);
            }
            return need;
        }
        int spare=budget(t,d);
        if(spare<0)return 0;
        assert(spare<=2 && t<7);
        Engine& w=engine[d];
        Pos s{a.c,9-spare,6,a.h};
        if(w.dead(s) || (w.reverse && blocked(s.c,t,d)))return 0;
        unsigned hit=0;
        auto step=[&](int p,unsigned group){
            w.each(s,p,g,[&](Move m,const Pos& n,int ng){
                path[t]=m;
                unsigned bits=visit(n,ng,t+1,d+n.d-6,group&~hit);
                if(bits && grade(s,g,p,d,m)>=level)hit|=bits;
                return !(group&~hit);
            });
        };
        if(t<6)step(q[t],need);
        else for(unsigned b=need;b;b&=b-1)step(countr_zero(b),b&-b);
        return hit;
    }
    pair<unsigned,unsigned> test(const Pos& n,int ng,int status,unsigned mask){
        unsigned lo=0;
        level=2;
        if(status==2)lo=visit(n,ng,1,n.d-6,mask);
        level=1;
        unsigned hi=lo;
        if(lo!=mask)hi|=visit(n,ng,1,n.d-6,mask&~lo);
        return {lo,hi};
    }
    bool guard=false;
    int goal=5;
    void run(const Pos& s,int g,Move base,bool witnesses,int want,int limit){
        bool found=false;
        engine[0].each(s,q[0],g,[&](Move m,const Pos& n,int ng){
            bool orig=m.p==base.p && m.x==base.x && m.y==base.y &&
                       model[m.p][m.r].shape==model[m.p][base.r].shape;
            if(orig){assert(!found);found=true;}
            int status=grade(s,g,q[0],0,m);
            if(!status){assert(!orig);return false;}
            path[0]=m;
            unsigned lo=0,hi=0,old=0,can=0;
            if(guard){
                schedule(want,limit,goal);
                tie(lo,hi)=test(n,ng,status,1);
            }else if(g>=5){
                schedule(5,7,5);
                tie(lo,hi)=test(n,ng,status,fresh);
            }
            cout<<orig<<" "<<token(m)<<" "<<status<<" "<<lo<<" "<<hi<<" "<<ng;
            if(want && !guard){
                schedule(want,limit,want);
                tie(old,can)=test(n,ng,status,1);
                unsigned both=0,maybe=0;
                if(can && hi){
                    schedule(want,limit,5);
                    tie(both,maybe)=test(n,ng,status,hi);
                }
                cout<<" "<<old<<" "<<can<<" "<<both<<" "<<maybe;
                lo=both;
            }
            for(int j=0;j<n.c.n;j++)cout<<" "<<n.c.b[j];
            cout<<"\n";
            if(witnesses)for(unsigned b=lo;b;b&=b-1){
                int j=countr_zero(b);
                cout<<"W "<<types[j];
                for(int k=0;k<lengths[j];k++)cout<<" "<<token(proof[j][k]);
                cout<<"\n";
            }
            return false;
        });
        assert(found);
        cout<<"@\n";
    }
};
int main(int argc,char** argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    Five v{};
    bool full=false,witnesses=false;
    for(int i=1;i<argc;i++){
        if(string(argv[i])=="guard")v.guard=true;
        else if(string(argv[i])=="full")full=true;
        else {assert(string(argv[i])=="proof");witnesses=true;}
    }
    int g,n,want,limit;
    char hold;
    string src,h;
    Move base;
    while(cin>>want>>limit>>h>>src>>hold>>v.fresh>>g>>n){
        assert(h.size()==size_t(min(5,g))&&src.size()==6&&types.find(hold)<7&&v.fresh>0&&v.fresh<128);
        assert(3<=g && g<=9 && n>=0 && n+g<=20);
        assert(0<=want&&want<=min(5,g)&&want<=limit&&limit<=6&&limit-want<=2);
        Pos s{{},7,6,int(types.find(hold))};
        s.c.n=n;
        for(int j=0;j<n;j++)cin>>s.c.b[j];
        cin>>base.p>>base.r>>base.x>>base.y;
        assert(cin&&base.p>=0&&base.p<7&&base.r>=0&&base.r<4);
        if(v.guard){
            cin>>v.goal>>v.slack;
            assert(want<=v.goal&&v.goal>0&&v.goal<=int(h.size()));
            assert(limit-want<=v.slack&&v.slack<=2&&v.slack+v.goal<=6);
        }else assert(want||g>=5);
        for(int k=0;k<6;k++){
            v.q[k]=types.find(src[k]);assert(0<=v.q[k]&&v.q[k]<7);
            if(k>=int(h.size()))continue;
            assert(isdigit(h[k])&&(!k||h[k]!=h[k-1]));
            v.hole[k]=v.engine[k].hole[6]=h[k]-'0';
            v.engine[k].reverse=!full;
        }
        v.run(s,g,base,witnesses,want,limit);
    }
}
