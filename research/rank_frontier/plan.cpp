#include "front.hpp"
#include <ctime>
extern "C" int64_t tick(){
    timespec t;
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);
    return int64_t(t.tv_sec)*1000000000+t.tv_nsec;
}
extern "C" void initialize(){setup();front::prepare();}
extern "C" void fresh(){reset_beam();graph::fresh();}
extern "C" void decide(const uint16_t* rows,int z,int hold,const uint8_t* q,
                        const uint8_t* holes,int g,int mode,int* out){
    Input a{};
    a.hold=hold;a.g=g;a.z=z;
    assert(z<=8 && g<=9 && g>0);
    for(int i=0;i<z;i++)a.board|=U(rows[i])<<(10*i);
    memcpy(a.q,q,6);memcpy(a.holes,holes,g);
    front::Result v;
    switch(mode){
        case 'A':v.r=graph::run<4>(a,150);break;
        case 'B':v=front::run<3>(a,80);break;
        case 'Q':v=front::run<3>(a,-INF);break;
        case 'S':v=front::run<3,true>(a,16);break;
        case 'F':v=front::run<3,true,true>(a,16);break;
        case 'Z':v=front::run<3,true,true>(a,0);break;
        default:assert(false);
    }
    auto& r=v.r;
    out[0]=r.cmd;out[1]=r.backup;out[2]=r.work;out[3]=r.read;
    out[4]=r.actual;out[5]=r.fresh;out[6]=r.parents;out[7]=r.newnodes;
    out[8]=r.deferred;out[9]=r.same;out[10]=r.later;out[11]=r.must;
    out[12]=r.patches;out[13]=r.repriced;out[14]=r.emitted;out[15]=r.second;
    out[16]=v.fin;out[17]=v.buckets;out[18]=v.sent;out[19]=v.sorted;
    out[20]=v.kept;out[21]=v.wait;out[22]=v.opened;out[23]=v.late;
}
