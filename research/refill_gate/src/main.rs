// Two more digs within three locks. The filter receives no old T or Q answers.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));

type Letters = [usize; 4];
fn words(h: char) -> Vec<Letters> {
    let i = |c| TYPES.find(c).unwrap();
    let mut out = vec![];
    for u in "JOSZ".chars() {
        for v in "JOSZ".chars().filter(|&c| c != u) {
            for w in "JOSZ".chars().filter(|&c| c != u && c != v) {
                out.push([i(h), i(u), i(v), i(w)]);
            }
        }
    }
    out
}
fn schedules([h, u, v, w]: Letters) -> impl Iterator<Item = [usize; 3]> {
    [(h, u), (u, h)].into_iter().flat_map(move |(a, x)| {
        [(x, v), (v, x)]
            .into_iter()
            .flat_map(move |(b, y)| [y, w].into_iter().map(move |c| [a, b, c]))
    })
}
#[derive(Clone, Copy)]
struct Move {
    b: Cap,
    legal: Mask, // compatible top holes, ignoring reachability
    direct: Mask,
    clear: u16, // indices of completed rows before compaction
    touched: u16,
}
fn ceiling(b: &Cap) -> [Mask; 17] {
    let mut z = [0; 17];
    for k in (1..=15).rev() {
        z[k] = z[k + 1] | b[k - 1]
    }
    z[0] = z[1];
    z
}
#[derive(Default)]
struct Model {
    dig: Vec<[Mask; 4]>,
    prep: Vec<[Mask; 4]>,
}
impl Model {
    fn new(s: &Shape) -> Self {
        let mut m = Self::default();
        for c in &s.cells {
            let y = c.iter().map(|p| p.0).min().unwrap();
            for dx in -3..10 {
                if c.iter().any(|&(_, x)| !(0..10).contains(&(x + dx))) {
                    continue;
                }
                let mut f = [0u16; 4];
                for &(i, x) in c {
                    f[(i - y) as usize] |= 1 << (x + dx);
                }
                if m.prep.contains(&f) {
                    continue;
                }
                m.prep.push(f);
                if f[0].count_ones() == 1 {
                    m.dig.push(f)
                }
            }
        }
        m
    }
    // y=0 is the garbage row. For preparations, going one step lower
    // must collide. This includes support by cells above the lowest row.
    fn locks(&self, b: &Cap, dug: bool, sky: bool, only_clear: bool, mut put: impl FnMut(Move)) {
        let z = ceiling(b);
        let n = highest(b);
        let (lo, hi, list) = if dug {
            (0, 0, &self.dig)
        } else {
            (1, n + 1, &self.prep)
        };
        for f in list {
            for y in lo..=hi {
                let mut ok = if dug { f[0] } else { FULL };
                let mut down = if y == 1 {
                    if f[0].count_ones() == 1 {
                        f[0]
                    } else {
                        0
                    }
                } else {
                    FULL
                };
                let mut line = sky;
                let mut touched = 0;
                let mut clear = 0;
                for (a, &bits) in f.iter().enumerate() {
                    if bits == 0 {
                        break;
                    }
                    let i = y + a;
                    if bits & z[i] != 0 {
                        line = false
                    }
                    if i == 0 {
                        continue;
                    }
                    if b[i - 1] & bits != 0 {
                        ok = 0;
                        break;
                    }
                    if i > 1 && b[i - 2] & bits != 0 {
                        down = 0
                    }
                    touched |= 1 << (i - 1);
                    if b[i - 1] | bits == FULL {
                        clear |= 1 << (i - 1)
                    }
                }
                if !dug {
                    ok &= !down;
                }
                if ok == 0 || (only_clear && clear == 0) {
                    continue;
                }
                let mut v = *b;
                for (a, &bits) in f.iter().enumerate() {
                    if bits != 0 && y + a != 0 {
                        v[y + a - 1] |= bits;
                    }
                }
                if clear != 0 {
                    let mut k = 0;
                    for r in v {
                        if r != FULL {
                            v[k] = r;
                            k += 1;
                        }
                    }
                    v[k..].fill(0);
                }
                put(Move {
                    b: v,
                    legal: ok,
                    direct: if line { ok } else { 0 },
                    clear,
                    touched,
                });
            }
        }
    }
    fn last(&self, b: &Cap, sky: bool) -> [Mask; 2] {
        let z = ceiling(b);
        let mut result = [0; 2];
        for &[a, c, d, e] in &self.dig {
            if (b[0] & c) | (b[1] & d) | (b[2] & e) == 0 {
                result[1] |= a;
                if sky && (z[0] & a) | (z[1] & c) | (z[2] & d) | (z[3] & e) == 0 {
                    result[0] |= a;
                }
            }
        }
        result
    }
}
type Models = [Model; 7];
type Both = [Pair; 2];
fn join(a: &mut Both, b: Both) {
    a[0] |= b[0];
    a[1] |= b[1];
}
fn add(out: &mut Both, t: [Mask; 2], q: [Mask; 2]) {
    for i in 0..2 {
        out[i] |= lift(t[i]) & by_y(q[i]);
    }
}
fn sky(b: &Cap, g: usize, i: usize) -> bool {
    highest(b) + g < if i == 0 { 18 } else { 19 }
}
// Sufficient parking guarantee for all shapes, even hypothetical footprint pairs.
// At most one I. If it digs and height=6, avoid the sixth row as well.
fn parking(b: &Cap, h: char) -> bool {
    if highest(b) > 6 {
        return false;
    }
    if h != 'I' || b[5] == 0 {
        return true;
    }
    if b[5].count_ones() > 3 {
        return false;
    }
    for col in 0..10 {
        for other in 0..8 {
            let free = FULL ^ (b[5] | (1 << col) | (7 << other));
            if free & (free >> 1) == 0 {
                return false;
            }
        }
    }
    true
}
#[derive(Default, Clone, Copy)]
struct Scores {
    bare: Both,
    before: Both,
    middle: Both,
}
fn evaluate(
    m: &Models,
    b: Cap,
    g: usize,
    h: char,
    s: Mask,
    full: bool,
    ws: &[Letters],
) -> Vec<Scores> {
    assert!(parking(&b, h));

    let mut pair = [[false; 7]; 7];
    let mut use_p = [false; 7];
    let mut want = [[0u16; 7]; 7];
    for &w in ws {
        for [p, q, r] in schedules(w) {
            use_p[p] = true;
            pair[p][q] = true;
            if !full {
                pair[q][r] = true;
                pair[p][r] = true;
            }
            want[p][q] |= 1 << r;
        }
    }
    let mut plain = [[[0; 2]; 7]; 7];
    let mut pre = [[[[0; 2]; 7]; 7]; 7];
    let mut mid = pre;
    for p in 0..7 {
        for q in 0..7 {
            if pair[p][q] {
                m[p].locks(&b, true, true, false, |d| {
                    add(
                        &mut plain[p][q],
                        [d.direct & !s, d.legal & !s],
                        m[q].last(&d.b, true),
                    );
                });
            }
        }
        if !use_p[p] {
            continue;
        }
        assert!(sky(&b, g, p));
        // As a preparation, p either clears now, or must participate in
        // an ordinary row completed by the T dig.
        m[p].locks(&b, false, true, false, |a| {
            let allowed = a.legal & !s;
            if allowed == 0 {
                return;
            }
            if !full
                && a.clear == 0
                && !(0..3).any(|i| (a.touched >> i) & 1 != 0 && a.b[i].count_ones() >= 7)
            {
                return;
            }
            let next = if a.clear == 0 { 9 } else { g };
            for q in 0..7 {
                let end = want[p][q];
                if end == 0 {
                    continue;
                }
                m[q].locks(&a.b, true, sky(&a.b, next, q), false, |d| {
                    if !full && a.clear == 0 && a.touched & d.clear == 0 {
                        return;
                    }
                    if d.legal & allowed == 0 {
                        return;
                    }
                    let mut bits = end;
                    while bits != 0 {
                        let r = bits.trailing_zeros() as usize;
                        bits &= bits - 1;
                        add(
                            &mut pre[p][q][r],
                            [a.direct & d.direct & !s, allowed & d.legal],
                            m[r].last(&d.b, sky(&d.b, (next - 1).max(3), r)),
                        );
                    }
                });
            }
        });
        m[p].locks(&b, true, true, false, |d| {
            let t = d.legal & !s;
            if t == 0 {
                return;
            }
            let next = (g - 1).max(3);
            for q in 0..7 {
                let end = want[p][q];
                if end == 0 {
                    continue;
                }
                m[q].locks(&d.b, false, sky(&d.b, next, q), !full, |a| {
                    let ng = if a.clear == 0 { 9 } else { next };
                    let mut bits = end;
                    while bits != 0 {
                        let r = bits.trailing_zeros() as usize;
                        bits &= bits - 1;
                        let y = m[r].last(&a.b, sky(&a.b, ng, r));
                        add(
                            &mut mid[p][q][r],
                            [d.direct & !s, t],
                            [y[0] & a.direct, y[1] & a.legal],
                        );
                    }
                });
            }
        });
    }
    ws.iter()
        .copied()
        .map(|w| {
            let mut z = Scores::default();
            for [p, q, r] in schedules(w) {
                join(&mut z.bare, plain[p][q]);
                if !full {
                    join(&mut z.bare, plain[q][r]);
                    join(&mut z.bare, plain[p][r]);
                }
                join(&mut z.before, pre[p][q][r]);
                join(&mut z.middle, mid[p][q][r]);
            }
            z
        })
        .collect()
}
mod inverse;
mod resolve;
type Row = (usize, Mask, Hist, serde_json::Value);
fn main() {
    let lib = library();
    let models: Models = std::array::from_fn(|i| Model::new(&lib[&(TYPES.as_bytes()[i] as char)]));
    let full = std::env::args().any(|x| x == "full");
    let exact = std::env::args().any(|x| x == "exact");
    let raw = std::env::args().any(|x| x == "raw");
    let mut audit = resolve::Audit::default();
    audit.reverse = !std::env::args().any(|x| x == "forward");
    audit.audit = std::env::args().any(|x| x == "audit");
    let single = std::env::args().any(|x| x == "single");
    for (j, line) in io::stdin().lock().lines().enumerate() {
        if single {
            let (rows, g, h, uvw, s, t, q): (Vec<u16>, usize, char, String, usize, usize, usize) =
                serde_json::from_str(&line.unwrap()).unwrap();
            let b = cap(&rows);
            assert!(s < 10 && t < 10 && q < 10 && s != t && t != q && (3..=9).contains(&g));
            let w = words(h)
                .into_iter()
                .find(|w| {
                    w[1..]
                        .iter()
                        .map(|&i| TYPES.as_bytes()[i] as char)
                        .eq(uvw.chars())
                })
                .unwrap();
            let score = evaluate(&models, b, g, h, 1 << s, full, &[w]);
            let a = score[0];
            let bit = 1u128 << (t * 10 + q);
            let l = (a.bare[0] | a.before[0] | a.middle[0]) & bit != 0;
            let u = (a.bare[1] | a.before[1] | a.middle[1]) & bit != 0;
            let answer = if l == u {
                l
            } else {
                let mut probe = resolve::Probe::new(&lib, &models, &mut audit);
                probe.exact(b, g, &[w], bit, &score, false)[0] != 0
            };
            println!("{} {} {}", l as u8, u as u8, answer as u8);
            continue;
        }
        let (_, s, p, _): Row = serde_json::from_str(&line.unwrap()).unwrap();
        if p.len() != 6 {
            continue;
        }
        let (_, _, rows, g, h) = p.last().unwrap();
        let b = cap(rows);
        let v = if raw {
            vec![Scores::default(); 24]
        } else {
            evaluate(&models, b, *g, *h, s, full, &words(*h))
        };
        if exact || raw {
            let mut out = j.to_string();
            let mut probe = resolve::Probe::new(&lib, &models, &mut audit);
            for a in probe.exact(b, *g, &words(*h), lift(FULL ^ s), &v, raw) {
                out.push_str(&format!(" {:x}", a));
            }
            println!("{out}");
            continue;
        }
        let mut out = j.to_string();
        for a in v {
            for y in [a.bare, a.before, a.middle] {
                out.push_str(&format!(" {:x} {:x}", y[0], y[1]));
            }
        }
        println!("{out}");
    }
    if exact || raw || single {
        eprintln!("reverse {:?}", audit.inv);
        eprintln!(
            "BFS {:?} cached {} demand {} positive {}",
            audit.calls, audit.hits, audit.demand, audit.found
        );
    }
}
