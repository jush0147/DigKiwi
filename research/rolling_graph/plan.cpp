#include "graph.hpp"
#include <ctime>
extern "C" int64_t tick(){
    timespec t;
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);
    return int64_t(t.tv_sec)*1000000000+t.tv_nsec;
}
extern "C" void initialize(){setup();graph::prepare();}
extern "C" void fresh(){reset_beam();graph::fresh();}
extern "C" void decide(const uint16_t* rows,int z,int hold,const uint8_t* q,
                        const uint8_t* holes,int g,int mode,int* out){
    Input a{};
    a.hold=hold;a.g=g;a.z=z;
    assert(z<=8 && g<=9 && g>0);
    for(int i=0;i<z;i++)a.board|=U(rows[i])<<(10*i);
    memcpy(a.q,q,6);memcpy(a.holes,holes,g);
    if(mode=='T'){
        auto r=transfer<true>(a,160);
        out[0]=r.cmd;out[1]=r.backup;out[2]=r.work;out[3]=r.read;
        out[4]=r.from[0]+r.reeval;out[5]=r.from[0];
        out[6]=r.parents;out[24]=r.reeval;
        out[18]=r.emitted;out[19]=r.repair;
        for(int j=1;j<5;j++)out[19+j]=r.from[j];
        return;
    }
    graph::Stats r;
    switch(mode){
        case 'C':r=graph::run<0>(a,150);break;
        case 'G':r=graph::run<2>(a,150);break;
        case 'D':r=graph::run<3>(a,150);break;
        case 'N':r=graph::run<5>(a,150);break;
        case 'H':r=graph::run<6>(a,150);break;
        case 'A':r=graph::run<4>(a,150);break;
        case 'W':r=graph::run<7>(a,150);break;
        default:assert(false);
    }
    out[0]=r.cmd;out[1]=r.backup;out[2]=r.work;out[3]=r.read;
    out[4]=r.actual;out[5]=r.fresh;out[6]=r.parents;out[7]=r.newnodes;
    out[8]=r.gap;out[9]=r.gap_nodes;out[10]=r.oldroot;
    out[11]=r.patches;out[12]=r.repriced;
    out[13]=r.deferred;out[14]=r.same;out[15]=r.later;out[16]=r.must;
    out[17]=r.cold;out[18]=r.emitted;out[19]=r.second;
    for(int j=1;j<5;j++)out[19+j]=r.age[j];
}
