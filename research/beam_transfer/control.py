"""Extract the exact baseline and instrument kept layers. L also stops at last min."""
from pathlib import Path
src=Path('../refill_windows/reuse.hpp').read_text()
s=src[src.index('template<int mode> Result solve'):]
def edit(a,b):
    global s
    assert s.count(a)==1
    s=s.replace(a,b)
edit('template<int mode> Result solve(const Input& a,int depth,int g){',
     'template<int mode, bool fast> Result reference(const Input& a,int depth,int g,Profile* log=nullptr){')
edit('if(terminal){best=win.first;', 'if(terminal){if(log)log->record(t,1,&win);best=win.first;')
edit('if(!k)break;', '''if(!k)break;
        if(fast && t==depth-1){
            auto ans=*min_element(tmp,tmp+k);
            if(log)log->record(t,1,&ans);
            best=ans.first;
            break;
        }''')
edit('best=beam[0].first;', '''if(log)log->record(t,t==depth-1?1:n,beam);
        best=beam[0].first;''')
Path("target").mkdir(exist_ok=True)
Path('target/control.hpp').write_text(s)

# Diagnostic only.  Treat all already-truncated imported groups as complete.
# Fresh groups still have a lower bound. This variant never plays a game.
src=Path('beam.hpp').read_text()
s=src[src.index('template<bool reuse> Trace transfer'):]
edit('Trace transfer(', 'Trace blind(')
edit('            const Cert& r=prior?*prior:scratch;', '''            if(prior){memcpy(&scratch,prior,offsetof(Cert,edge)+prior->n*sizeof(Edge));scratch.lower=INF;}
            const Cert& r=scratch;''')
Path('target/blind.hpp').write_text(s)
