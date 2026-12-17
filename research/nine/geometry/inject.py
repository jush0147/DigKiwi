"""Patch only a disposable checkout of the frozen player."""
import sys
from pathlib import Path
root=Path(sys.argv[1])/'blockfish-engine'
mode=sys.argv[2]
here=Path(__file__).resolve().parent
p=root/'examples/zero_local.rs'
src=p.read_text()
def edit(k,t):
    global src
    assert src.count(k)==1,k
    src=src.replace(k,t)
edit('    for turn in 0..260 {','''    let mut seen_hold=false;
    let mut prev_spawn=9;
    for turn in 0..16 {''')
edit('        let mut inputs = Vec::new();','''        let active=snap.hold.is_some() && remaining+turn<=161 && continuing;
        let stop=active && seen_hold && st.garbage_spawned()>prev_spawn;
        let focus=active && (!seen_hold || stop);
        seen_hold|=active;
        prev_spawn=st.garbage_spawned();
        let sampled=!probe || focus;
        record["focus"]=json!(focus);
        let mut inputs = Vec::new();''')
edit('            prof::begin();\n            let mv', '''            let start_cpu=prof::cpu_us();
            let start_wall=std::time::Instant::now();
            SETUP_HOOK
            prof::begin();
            let mv''')
edit('            let profile = prof::finish(mv.nodes_evaluated);','''            let profile = prof::finish(mv.nodes_evaluated);
            FINISH_HOOK
            record["wall_us"]=json!(start_wall.elapsed().as_micros() as u64);
            record["cpu_us"]=json!(prof::cpu_us()-start_cpu);''')
edit('        if st.is_top_out() {','''        if stop {status="captured";break;}
        if st.is_top_out() {''')
edit('SETUP_HOOK','' if mode=='base' else 'blockfish::ai::fast::geo_begin();')
edit('FINISH_HOOK','' if mode=='base' else 'record["geo"]=blockfish::ai::fast::geo_finish();')
p.write_text(src)
if mode!='base':
    p=root/'src/ai/fast.rs'
    src=p.read_text()
    edit('    pub fn generate_for_state(', '    fn original_generate(')
    p.write_text(src+'\n'+(here/(mode+'.rs')).read_text())
