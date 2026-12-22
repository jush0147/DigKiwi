"""Instrument the immutable #83 probe, retaining its expansion and recursion."""
from pathlib import Path
src = Path('../bound_frontier/probe/src/bin/blind_inc_srs.rs').read_text().split('\nfn main() {')[0]
def edit(a,b):
    global src
    assert src.count(a)==1, a
    src=src.replace(a,b)
edit('failed: FxHashSet<GlobalFailKey>,','''failed: FxHashMap<GlobalFailKey, Proof>,
    mode: Mode,
    verify: bool,
    c: Counts,''')
edit('failed: FxHashSet::default(),','''failed: FxHashMap::default(),
            mode: Mode::Stock, verify: false, c: Counts::default(),''')
edit('if self.cache.failed.contains(&fk) { return Ok(None); }',
     '''let token = self.token(s, fk);
        if self.probe(s, fk, token) { return Ok(None); }''')
edit('if res.is_none() { self.cache.failed.insert(fk); }',
     'if res.is_none() { self.save(s, fk, token); }')
edit('if cache.target != target { cache.clear(target); }',
     '''if cache.mode == Mode::Joint { cache.target = target; }
    if cache.target != target { cache.clear(target); }
    if cache.mode == Mode::Physics { cache.failed.clear(); }
    cache.c = Counts::default();''')
edit('let entry = expand_bitboard_into_arena','self.cache.c.expand += 1;\n                let entry = expand_bitboard_into_arena')
edit('if let Some(&entry) = self.cache.exp_cache.get(&key) {','if let Some(&entry) = self.cache.exp_cache.get(&key) {\n                self.cache.c.reuse += 1;')
Path('target').mkdir(exist_ok=True)
Path('target/aug.rs').write_text(src)
# Low-overhead paired timing variant. With alignment disabled it is the
# original code. With it enabled we zero out the two redundant fields
# and reuse the same physical struct and hash implementation for fairness.
base=Path('../bound_frontier/probe/src/bin/blind_inc_srs.rs').read_text().split('\nfn main() {')[0]
src=base
edit('struct GameCache {','struct GameCache {\n    align: bool,')
edit('failed: FxHashSet::default(),','align: false, failed: FxHashSet::default(),')
edit('    horizon: usize,','    horizon: usize,\n    masks: [u8;6],')
edit('    let mut q = IncSrsQuery {','''    let mut masks=[0;6];
    if cache.align {
        for d in 0..n-1 {
            let r=7-(obs.locked as usize+d+1)%7;
            let end=(d+1+r).min(n);
            let mut m=if d+1+r<=n {0} else {mask};
            for &p in &known[d+1..end] {m|=1<<p;}
            masks[d]=m;
        }
    }
    let mut q = IncSrsQuery {masks,''')
edit('            mask: s.mask,','''            mask: if self.cache.align && (s.depth as usize)+1<self.known.len() {
                self.masks[s.depth as usize]
            } else {s.mask},''')
edit('            spare: s.spare,','            spare: if self.cache.align {0} else {s.spare},')
edit('abs_draw_next: self.base_abs_draw + u16::from(s.depth) + 1,','abs_draw_next: if self.cache.align {0} else {self.base_abs_draw + u16::from(s.depth) + 1},')
Path('target/time_engine.rs').write_text(src)
# Post hoc second panel. Only the expansion lookup is changed.
edit('    align: bool,','    align: bool, shortcut: u8,')
edit('align: false, failed:', 'align: false, shortcut: 0, failed:')
i=src.index('            let key = (s.cap, h as u8, p, allow_prep_p);')
j=src.index('            if hit_ceil',i)
src=src[:i]+'''            let (ds,de,ps,pe,hit_ceil)=dig_or_expand(self.cache,self.bt,s.cap,h,p,allow_prep_p);
'''+src[j:]
Path('target/time_direct.rs').write_text(src)
src=Path('timed.rs').read_text().replace('include!("target/time_engine.rs");','include!("time_direct.rs");\ninclude!("../direct.rs");')
src=src[:src.index('    // stateless')]+'''    let arms=[("Stock",4096),("Aligned",4096),("Cached",4096),("Bypass",4096),
              ("Stock",8192),("Aligned",8192),("Cached",8192),("Bypass",8192)];
'''+src[src.index('    println!("seed,target'):]
edit('cache.align=mode=="Aligned";','''cache.align=mode!="Stock";
                cache.shortcut=match mode {"Cached"=>1,"Bypass"=>2,_=>0};''')
Path('target/direct_time.rs').write_text(src)
