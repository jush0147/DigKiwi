"""Post-freeze diagnostic only. Derive an alternative matcher and add invariants."""
from pathlib import Path
import subprocess
assert __debug__
s=Path('beam.hpp').read_text()
def edit(original,replacement):
    global s
    assert s.count(original)==1,original
    s=s.replace(original,replacement)
edit('return board==o.board && hold==o.hold && cur==o.cur &&\n               extra==o.extra && h==o.h && next==o.next;',
     'return board==o.board && hold==o.hold;')
edit('41*k.hold+11*k.h','41*k.hold')
edit('            Cert scratch;', '''            check_mass(s,t);
            Cert scratch;''')
edit('            const Cert& r=prior?*prior:scratch;', '''            if(prior){
                matches++;
                const Key& old=prior->key;
                assert(old.cur==key.cur && old.extra==key.extra && old.h==key.h);
                if(old.next!=key.next){
                    assert(old.next==-1 && key.next>=0);
                    reopened++;
                    memcpy(&scratch,prior,offsetof(Cert,edge)+prior->n*sizeof(Edge));
                    scratch.key=key;
                    int digs=0;
                    for(int j=0;j<scratch.n;j++){
                        Edge& e=scratch.edge[j];
                        if(!e.dig)continue;
                        e.cost+=blocked(Position{e.board,e.z,e.held,1,0,0},key.next)-86;
                        scratch.read=2;
                        digs++;
                    }
                    changed+=digs;
                    withdig+=digs>0;
                    if(digs && !printed){
                        printed=true;
                        cout<<"reopened game "<<game<<" lock "<<lock_id<<" layer "<<t
                            <<" old_top "<<old.h<<" next "<<key.next<<" dig_edges "<<digs<<endl;
                    }
                    prior=&scratch;
                }
            }
            const Cert& r=prior?*prior:scratch;''')
edit('template<bool reuse> Trace transfer', '''
struct Count {int progress=0,n=0;};
static Count mass[5][81];
static long long pairs,parents,matches,reopened,withdig,changed;
static int game,lock_id,actual_d;
static bool printed;
int pop(U x){return __builtin_popcountll(x)+__builtin_popcountll(x>>64);}
void check_mass(const Position& s,int t){
    int m=pop(s.board);
    int d=actual_d+s.digs;
    assert(m<=80 && (4*(lock_id-1+t)-m-d)%10==0);
    ++parents;
    if(t<4){
        auto& y=mass[t+1][m];
        if(y.n){assert(y.progress==d);pairs+=y.n;}
    }
    auto& y=mass[t][m];
    if(y.n)assert(y.progress==d);
    y.progress=d;++y.n;
}
void clear_mass(int t){fill_n(mass[t],81,Count{});}
template<bool reuse> Trace transfer''')
edit('        write.clear();','        write.clear();clear_mass(t);')
edit('for(int t=stats.layers;t<5;t++)store[t].clear();',
     'for(int t=stats.layers;t<5;t++){store[t].clear();clear_mass(t);}')
Path('target').mkdir(exist_ok=True)
Path('target/sync.hpp').write_text(s)
subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
subprocess.run(['g++','-O3','-std=c++17','-march=x86-64-v3','-Wall','-Wextra','-I.',
    'sync.cpp','-o','target/sync'],check=True)
with subprocess.Popen(['xz','-dc','trial.xz'],stdout=subprocess.PIPE) as p:
    subprocess.run(['target/sync'],stdin=p.stdout,check=True)
    assert p.wait()==0
