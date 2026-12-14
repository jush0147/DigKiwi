"""Reuse A1 timer hooks without selection or early cutoff."""
from pathlib import Path
import sys
d=Path(__file__).resolve().parent.parent
src=(d/'inject.py').read_text()
mode=sys.argv[2]
if mode=='step':sys.argv[2]='cache'
if mode=="pilot":
    sys.argv[2]="cache"
else:
    src=src[:src.index("edit('    for turn")]+src[src.index("edit('            prof::begin"):]
    src=src[:src.index("edit('        if st.is_top_out")]+src[src.index("edit('SETUP_HOOK"):]
exec(compile(src,'inject.py','exec'),{'__file__':str(d/'inject.py')})
if mode in ('pilot','step'):
    root=Path(sys.argv[1])/'blockfish-engine/src/ai'
    p=root/'fast.rs'
    src=p.read_text()
    def patch(old,new):
        global src
        assert src.count(old)==1,old
        src=src.replace(old,new)
    patch('pub struct FastPlace {','pub struct FastPlace {\n    step:u8,')
    patch('out.push(FastPlace {','out.push(FastPlace {step:ORIGINAL,')
    patch('struct Table {','struct Table { template:bool,')
    patch('let verify = std::env::var("GEO_MODE").unwrap() == "cache_verify";','''let mode=std::env::var("GEO_MODE").unwrap();
    let verify=mode.ends_with("_verify");
    COUNTS.with(|c| c.set([0;5]));''')
    patch('Some(Table {','Some(Table {template:mode.starts_with("template"),')
    patch('"checked":a.checked','"checked":a.checked,"steps":COUNTS.with(|c|c.get())')
    patch('if out.len() - start > 64 {','''if b.data[..b.rows as usize].iter().all(|&r|r!=FULL_ROW && r!=EMPTY_ROW) {
                        for m in &mut out[start..] {m.annotate(b,fst,a.template,a.verify);}
                    }
                    if out.len() - start > 64 {''')
    p.write_text(src+'\n'+(d/'full/step.rs').read_text())
    p=root/'beam.rs'
    lines=p.read_text().splitlines(True)
    for num in (773,2713,3025,3510,3973,4330,4818,5047):
        old='place_and_sift(orient, fp.norm_i, fp.norm_j)'
        assert old in lines[num-1] and 'node.board' in ''.join(lines[num-9:num]),num
        lines[num-1]=lines[num-1].replace(old,'step_place(orient, fp)')
    p.write_text(''.join(lines))
