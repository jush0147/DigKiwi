//! Offline, deterministic teacher/student experiment. Not linked to the
//! hunt. Run with retrain.py to attach this test in a temporary checkout.
use super::*;

fn initial(a: u64, hand: u8, h: &[u64]) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as i32;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as i32;
    let mut cover = 0;
    for i in 0..3 {
        let row = (a >> (10 * i)) & ROW;
        cover += (10 - row.count_ones() as i32)
            * (9 * i32::from(h[0] & row != 0)
                + 4 * i32::from(h[1] & row != 0)
                + 2 * i32::from(h[2] & row != 0)
                + i32::from(h[3] & row != 0));
    }
    let hand = [-42, 22, -30, 12, 12, -12, -12][hand as usize];
    let height = (a >> 10).count_ones() as i32 * 6
        + (a >> 20).count_ones() as i32 * 7
        + (a >> 30).count_ones() as i32 * 15;
    gaps * 50
        + cover
        + height
        + hand * 12 / 10
        + 6 * t
        + 18 * i32::from(p & h[0] != 0)
        + 8 * i32::from(p & h[1] != 0)
}

// Widen the feature set for the intermediate value function only.
fn wide(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + a.count_ones().min(39) as usize);
    emit(70 + hand as usize);
    emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    emit(130 + ((a >> 30).count_ones() as usize).min(19));
    let mut blocked = 0;
    for i in 0..4 {
        let r = (a >> (10 * i)) & ROW;
        let n = r.count_ones() as usize;
        let b = (r & h[0] != 0) as usize
            + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize
            + 8 * (r & h[3] != 0) as usize;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + n);
        emit(800 + 10 * i + n);
        emit(840 + 10 * (b & 1) + n);
        emit(860 + 10 * ((b >> 1) & 1) + n);
        if i < 2 {
            emit(1024 + 1024 * i + r as usize)
        }
    }
    emit(880 + blocked);
    let p = (a & ROW) << 1 | 2049;
    let q = ((a >> 10) & ROW) << 1 | 2049;
    let r = ((a >> 20) & ROW) << 1 | 2049;
    for i in 0..4 {
        let x = h[i].trailing_zeros() & 15;
        let pat = (((p >> x) & 7) | (((q >> x) & 7) << 3) | (((r >> x) & 7) << 6)) as usize;
        emit(3072 + i * 512 + pat);
        emit(5120 + i * 64 + (pat & 63));
        if i == 0 {
            emit(5376 + hand as usize * 512 + pat);
            emit(8960 + hand as usize * 64 + (pat & 63));
        }
        emit(9408 + i * 10 + x as usize);
        if i > 0 {
            emit(9450 + i * 20 + 10 + x as usize - (h[i - 1].trailing_zeros() & 15) as usize)
        }
    }
    for i in 0..9 {
        let pat = (((p >> i) & 15) | (((q >> i) & 15) << 4)) as usize;
        emit(9600 + pat);
    }
    (gaps * 140 + t * 18) as i32
        + 60 * (a >> 10).count_ones() as i32
        + 30 * (a >> 20).count_ones() as i32
        + 130 * (a >> 30).count_ones() as i32
}

// The training beam is deliberately small. Unlike the deployment beam,
// it always has enough synthetic rows and always searches six locks.
// Retain root alternatives as well as the final frontier to occasionally
// start a sample from an off-policy cap.
fn successors(
    search: &mut Search,
    cap: u64,
    holes: &[u64; 16],
    q: &[u8; 7],
    width: usize,
    teacher: Option<&[i16]>,
) -> Vec<Node> {
    let mut roots = vec![];
    search.beam.clear();
    search.beam.push(Node {
        cap,
        hand: q[0],
        ..Default::default()
    });
    for &c in &q[1..] {
        let mut bound = i32::MAX;
        search.next.clear();
        let first = roots.is_empty();
        for parent in &search.beam {
            let h = parent.hand;
            let a = parent.cap;
            let d = parent.digs as usize;
            for (piece, hand, swap) in [(h, c, true), (c, h, false)] {
                if !swap && c == h {
                    continue;
                }
                let geom = &search.shapes[piece as usize];
                let land = geom.landings(a, holes[d]);
                for (shape, &bits) in geom.forms.iter().zip(land.iter()) {
                    let mut spots = bits;
                    while spots != 0 {
                        let i = spots.trailing_zeros();
                        spots &= spots - 1;
                        let (placed, dd) = if i < 10 {
                            (a | ((shape.mask >> 10) << i), d + 1)
                        } else {
                            (a | (shape.mask << (i - 10)), d)
                        };
                        let cap = sift(placed);
                        let h = &holes[dd..];
                        let cost = if let Some(model) = teacher {
                            let mut sum = 0;
                            let base = wide(cap, hand, h, |i| sum += model[i] as i32);
                            sum + base - 1000 * dd as i32
                        } else {
                            initial(cap, hand, h) - 120 * dd as i32
                        };
                        if cost >= bound {
                            continue;
                        }
                        let node = Node {
                            cap,
                            cost,
                            hand,
                            digs: dd as u8,
                            first: Move::default(),
                        };
                        if first {
                            roots.push(node);
                        }
                        search.next.push(node);
                        if search.next.len() >= width * 2 {
                            search.next.select_nth_unstable_by_key(width, |x| x.cost);
                            search.next.truncate(width);
                            bound = search.next.iter().map(|x| x.cost).max().unwrap();
                        }
                    }
                }
            }
        }
        search.next.sort_unstable_by_key(|x| x.cost);
        if search.next.is_empty() {
            break;
        }
        search.beam.clear();
        let hash = |node: &Node| {
            (node.cap | ((node.hand as u64 + 1) << 60)).wrapping_mul(0x9e3779b97f4a7c15)
        };
        for node in &search.next {
            let key = hash(node);
            let idx = (key >> 52) as usize;
            if search.table[idx] == key {
                continue;
            }
            search.table[idx] = key;
            search.beam.push(*node);
            if search.beam.len() >= width {
                break;
            }
        }
        for node in &search.beam {
            search.table[(hash(node) >> 52) as usize] = 0
        }
    }
    roots.sort_unstable_by_key(|x| x.cost);
    let mut out = search.beam.clone();
    out.extend(roots);
    out
}

#[derive(Clone, Copy)]
struct State {
    cap: u64,
    hand: u8,
    holes: [u64; 7],
}
impl State {
    fn new(cap: u64, hand: u8, h: &[u64]) -> Self {
        Self {
            cap,
            hand,
            holes: std::array::from_fn(|i| h[i]),
        }
    }
    fn encode(self, flip: bool, large: bool) -> Item {
        let State {
            mut cap,
            mut hand,
            mut holes,
        } = self;
        if flip {
            cap = 0;
            for i in 0..6 {
                cap |= (((self.cap >> (10 * i)) & ROW).reverse_bits() >> 54) << (10 * i)
            }
            for h in &mut holes {
                *h = h.reverse_bits() >> 54
            }
            hand = [0, 1, 2, 4, 3, 6, 5][hand as usize];
        }
        let mut item = Item {
            ids: [0; 60],
            len: 0,
            base: 0.,
        };
        let add = |idx: usize| {
            item.ids[item.len] = idx as u16;
            item.len += 1;
        };
        item.base = if large {
            wide(cap, hand, &holes, add)
        } else {
            features(cap, hand, &holes, add)
        } as f32;
        item
    }
}
struct Item {
    ids: [u16; 60],
    len: usize,
    base: f32,
}
impl Item {
    fn add(&self, w: &mut [f32], val: f32) {
        for &i in &self.ids[..self.len] {
            w[i as usize] += val
        }
    }
    fn eval(&self, w: &[f32]) -> f32 {
        let mut y = self.base;
        for &i in &self.ids[..self.len] {
            y += w[i as usize]
        }
        y
    }
}

fn collect(
    mut rng: u64,
    num: usize,
    width: usize,
    teacher: Option<&[i16]>,
    records: &mut Vec<(Item, Item, f32)>,
) {
    let mut search = Search::new(&FastShapeTable::jstris_180());
    let large = teacher.is_none();
    let mut rand = |n: usize| {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        (rng >> 32) as usize % n
    };
    let mut cap = 0;
    let mut hand = 0;
    let mut holes = [0; 16];
    for t in 0..num {
        if t % 12 == 0 || cap >> 38 != 0 {
            cap = 0;
            hand = rand(7) as u8;
            holes.fill(0);
        }
        let mut prev = 0;
        for h in &mut holes {
            if *h == 0 {
                loop {
                    *h = 1 << rand(10);
                    if *h != prev {
                        break;
                    }
                }
            }
            prev = *h;
        }
        // Discard one draw to reproduce the original development stream.
        let mut q = [hand; 7];
        let mut m = 127u8;
        rand(7);
        for c in &mut q[1..] {
            let mut p = rand(7);
            while m & (1 << p) == 0 {
                p = rand(7)
            }
            *c = p as u8;
            m ^= 1 << p;
        }
        let nodes = successors(&mut search, cap, &holes, &q, width, teacher);
        if nodes.is_empty() {
            cap = 0;
            continue;
        }
        let best = nodes[0];
        if best.cap >> 44 == 0 {
            let a = State::new(cap, hand, &holes);
            let b = State::new(best.cap, best.hand, &holes[best.digs as usize..]);
            let reward = if large { 3000. } else { 3060. };
            for flip in [false, true] {
                records.push((
                    a.encode(flip, large),
                    b.encode(flip, large),
                    reward - 1000. * best.digs as f32,
                ));
            }
        }
        let pick = match rand(5) {
            0 | 1 => 0,
            2 => rand(4.min(nodes.len())),
            _ => rand(nodes.len()),
        };
        let node = nodes[pick];
        cap = node.cap;
        hand = node.hand;
        let d = node.digs as usize;
        holes.copy_within(d.., 0);
        holes[16 - d..].fill(0);
    }
    eprintln!("{} records with reflections", records.len());
}

fn fit(teacher: Option<&[i16]>) -> Vec<i16> {
    let mut records = vec![];
    let (size, epochs, rate, gamma) = if teacher.is_none() {
        for seed in 113771..=113774 {
            collect(seed, 150000, 16, None, &mut records)
        }
        (12288, 20, 0.0008, 0.97)
    } else {
        collect(9312871, 160000, 16, teacher, &mut records);
        for seed in 85532..=85534 {
            collect(seed, 150000, 12, teacher, &mut records)
        }
        (SIZE, 15, 0.0016, 0.92)
    };
    let mut w = vec![0f32; size];
    let mut last = w.clone();
    for e in 0..epochs {
        let lr = rate / (1. + 0.28 * e as f32);
        for (idx, (x, y, c)) in records.iter().enumerate() {
            let err = c + gamma * y.eval(&last) - x.eval(&w);
            x.add(&mut w, lr * err.clamp(-2400., 2400.));
            if idx % 10000 == 0 {
                for v in &mut w {
                    *v *= 1. - lr * 2.
                }
            }
        }
        last.clone_from(&w);
    }
    w.iter().map(|x| x.round() as i16).collect()
}

#[test]
#[ignore]
fn rebuild_flux() {
    let large = fit(None);
    let small = fit(Some(&large));
    let mut text = String::new();
    for chunk in small.chunks(16) {
        text.push_str(
            &chunk
                .iter()
                .map(i16::to_string)
                .collect::<Vec<_>>()
                .join(" "),
        );
        text.push('\n');
    }
    std::fs::write(std::env::var("FLUX_OUTPUT").unwrap(), text).unwrap();
}
