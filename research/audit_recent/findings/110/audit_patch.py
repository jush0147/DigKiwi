"""Rebuild the pruning audit. Usage: audit_patch.py <kite.rs of a copy of 312dfeb>.
In both prune branches, evaluate narrow anyway and count skipped nodes that would have passed `bound`.
Driver (bin/v3_dev): plays p1000 at times=4, 1 thread; asks bag_grp for the same board every lock,
f32/q14/q14+p1000/bag every 4th lock; sets AUDIT for one extra p1000 decision every 3rd lock."""
import sys
p=sys.argv[1]; s=open(p).read()
old='''&& base_adj > bound.saturating_add(geom.v3_prune_margin)
                                {
'''
assert s.count(old)==2
s=s.replace(old,old+'''if AUDIT.load(Ordering::Relaxed) {
    let v = narrow.eval_milli(cap, hand, self.bag, &h[dd..dd + 4], rem - dd, geom.v3_fade_rows, geom.v3_narrow_scale);
    PRUNED.fetch_add(1, Ordering::Relaxed);
    LOWEST.fetch_min(v as i64, Ordering::Relaxed);
    if v < -1000 { BELOW.fetch_add(1, Ordering::Relaxed); }
    if base_adj + v <= bound { WRONG.fetch_add(1, Ordering::Relaxed); }
}
''')
a='std::sync::atomic::'
s=s.replace('#[derive(Clone, Copy, Default)]\nstruct Item {',f'''pub static AUDIT: {a}AtomicBool = {a}AtomicBool::new(false);
pub static PRUNED: {a}AtomicU64 = {a}AtomicU64::new(0);
pub static WRONG: {a}AtomicU64 = {a}AtomicU64::new(0);
pub static BELOW: {a}AtomicU64 = {a}AtomicU64::new(0);
pub static LOWEST: {a}AtomicI64 = {a}AtomicI64::new(0);
#[derive(Clone, Copy, Default)]
struct Item {{''',1)
open(p,'w').write(s)
