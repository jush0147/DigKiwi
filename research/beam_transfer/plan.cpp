#include "beam.hpp"
#include "target/control.hpp"
#include <ctime>
extern "C" int64_t tick(){
    timespec t;
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);
    return int64_t(t.tv_sec)*1000000000+t.tv_nsec;
}
extern "C" void fresh(){reset_beam();}
extern "C" void decide(const uint16_t* rows,int z,int hold,const uint8_t* q,
                        const uint8_t* holes,int g,int mode,int* out){
    Input a{};
    a.hold=hold;a.g=g;a.z=z;
    assert(z<=8 && g<=9 && g>0);
    for(int i=0;i<z;i++)a.board|=U(rows[i])<<(10*i);
    memcpy(a.q,q,6);memcpy(a.holes,holes,g);
    width=mode=='U'?68:56;
    if(mode=='C'||mode=='L'){
        auto r=mode=='C'?solve<2>(a,5,g):reference<2,true>(a,5,g);
        out[0]=r.first;out[1]=r.second;out[2]=r.work;out[3]=r.read;
        out[4]=r.work-r.hit;out[5]=r.prev;out[6]=r.hit-r.prev;
        return;
    }
    assert(mode=='T'||mode=='U'||mode=='J'||mode=='R'||mode=='P');
    Trace r=mode=='P'?transfer<false>(a,160):
        transfer<true>(a,mode=='R'?INF:160,mode=='J'?1:4);
    out[0]=r.cmd;out[1]=r.backup;out[2]=r.work;out[3]=r.read;
    out[4]=r.from[0];out[5]=r.from[1];out[6]=r.from[2];out[7]=r.from[3];
    out[8]=r.reeval;out[9]=r.layers;out[10]=r.partial;out[11]=r.repair;
    out[12]=r.emitted;out[13]=r.parents;out[14]=r.empty;
    for(int i=1;i<=3;i++)out[14+i]=r.redo[i];
    assert(!r.from[4] && r.partial==r.repair+r.proven);
}
