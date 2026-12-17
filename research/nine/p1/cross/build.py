"""Instrument a disposable source copy. Targets indexed by public root and sampled queue."""
import sys,subprocess,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(sys.argv[1])
subprocess.run([sys.executable,here.parent/'instrument.py',root],check=True)
shutil.copy(here/'entry.rs',root/'blockfish-engine/examples/astra_9l.rs')
p=root/'blockfish-engine/src/ai/beam.rs'
t=p.read_text()
start=t.index('        let mut force = 0usize;',t.index('fn endgame_world_ds('))
end=t.index('        let matches =',start)
t=t[:start]+'''        let force = 0usize;
        if let Some(w)=probe {
            let input: serde_json::Value = serde_json::from_str(&std::env::var("P1_TARGETS").unwrap()).unwrap();
            let q:String=world_q.iter().map(|i|idx_to_color(*i as usize).as_char()).collect();
            for a in input.as_array().unwrap(){
                if a["id"]==root_id && q.starts_with(a["queue"].as_str().unwrap()){
                    for x in a["steps"].as_array().unwrap(){
                        targets.push((serde_json::from_value::<[u16;20]>(x["rows"].clone()).unwrap(),
                                      x["g"].as_u64().unwrap() as u16,x["held"].as_u64().unwrap() as u8));
                    }
                    eprintln!("MATCH {}",serde_json::json!({"w":w,"id":root_id,"q":q}));
                    break;
                }
            }
        }
'''+t[end:]
for k,v in [
 ('probe: Option<usize>,','probe: Option<usize>, root_id:u16,'),
 ('(ri==40).then_some(w),','Some(w),ri,'),
 ('"w":probe,"stage"','"w":probe,"root":root_id,"stage"'),
 ('            root_ds0[idx] = ds;', '''            root_ds0[idx] = ds;
            let masks:Vec<_>=(0..b.rows as usize).map(|y|b.row(y)&1023).collect();
            eprintln!("ROOT {}",serde_json::json!({"id":idx,"rows":masks,"hold":fp.did_hold}));''')]:
    assert k in t,k
    t=t.replace(k,v)
p.write_text(t)
if '--rank' in sys.argv:
    k='        // Freeze the identical shortlist before changing how a move is selected.'
    assert t.count(k)==1
    p.write_text(t.replace(k,'''        eprintln!("ORDER {}",serde_json::json!({"order":root_order,"shortlist":cand_roots}));
        if let Ok(extra)=std::env::var("P1_EXTRA"){
            let id=extra.parse::<u16>().unwrap();
            assert!(!cand_roots.contains(&id) && (id as usize)<n_roots);
            cand_roots.push(id);
        }
'''+k))
