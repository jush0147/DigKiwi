#include <ctime>
static int real_progress;
#include "front.hpp"
#include "archive.hpp"
int main(int argc,char**argv){
    setup();front::prepare();load_trials(atoi(argv[1]));
    assert(int(::data.size())==atoi(argv[1]));
    cerr<<sizeof(graph::Node)<<" bytes per node, "<<sizeof(graph::slab)<<" total"<<endl;
    for(int i=2;i<argc;++i){
        int arg=atoi(argv[i]);
        double t=clock();
        long long total=0,act=0,sent=0,sorted=0,kept=0,opened=0,wait=0,late=0,em=0,fin=0;
        for(auto& game : ::data){
            graph::fresh();reset_beam();
            for(auto& q:game){
                real_progress=q.d;
                front::Result result;
                int bits=arg/1000,predict=arg%1000-300;
                Profile *log=nullptr;
#ifdef VERIFY
                Profile ref,cur;
                log=&cur;
                auto b=transfer<true>(q.a,160,4,&ref);
                assert(b.cmd==q.cmd && b.backup==q.bak);
#endif
                switch(bits){
                case 0:result.r=graph::run<4>(q.a,150,log,80);break;
                case 1:result=front::run<1>(q.a,predict,log);break;
                case 2:result=front::run<2>(q.a,predict,log);break;
                case 3:result=front::run<3>(q.a,predict,log);break;
                case 4:result=front::run<4>(q.a,predict,log);break;
                case 5:result=front::run<5>(q.a,predict,log);break;
                case 6:result=front::run<1,true>(q.a,predict,log);break;
                case 7:result=front::run<2,true>(q.a,predict,log);break;
                case 8:result=front::run<3,true>(q.a,predict,log);break;
                case 9:result=front::run<4,true>(q.a,predict,log);break;
                case 10:result=front::run<1,true,true>(q.a,predict,log);break;
                case 11:result=front::run<2,true,true>(q.a,predict,log);break;
                case 12:result=front::run<3,true,true>(q.a,predict,log);break;
                case 13:result=front::run<4,true,true>(q.a,predict,log);break;
                default:assert(false);
                }
                auto r=result.r;
#ifdef VERIFY
                for(int j=0;j<5;j++){
                    assert(ref.n[j]==cur.n[j] && ref.used[j]==cur.used[j]);
                    for(int k=0;k<ref.n[j];k++){
                        auto& x=ref.kept[j][k];auto& y=cur.kept[j][k];
                        assert(!(x<y) && !(y<x) && x.height==y.height);
                    }
                }
#endif
                if(r.cmd!=q.cmd||r.backup!=q.bak||r.work!=q.work||r.read!=q.read){
                    cerr<<"diverged "<<total<<" "<<r.cmd<<" "<<q.cmd<<" "<<r.backup<<" "<<q.bak<<" "<<r.work<<" "<<q.work<<" "<<r.read<<" "<<q.read<<endl;return 1;
                }
                total++;act+=r.actual;sent+=result.sent;sorted+=result.sorted;kept+=result.kept;
                opened+=result.opened;wait+=result.wait;late+=result.late;em+=r.emitted;fin+=result.fin;
            }
        }
        cout<<"arg "<<arg
#ifndef VERIFY
            <<" us "<<(clock()-t)/CLOCKS_PER_SEC*1e6/total
#endif
            <<" locks "<<total<<" geometry "<<act<<" emitted "<<em<<" sent "<<sent<<" sorted "<<sorted<<" kept "<<kept<<" opened "<<opened<<"/"<<wait<<" late "<<late<<" fin "<<fin<<endl;
#ifdef VERIFY
        cout<<"bound checks "<<front::verified<<" legal "<<front::legal<<" equal "<<front::sharp<<endl;
        front::verified=front::legal=front::sharp=0;
#endif
        (void)t;
    }
}
