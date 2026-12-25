//! Average-reward self-play for the value of a board left behind by a short window.
//! Endless garbage, public information only: the search never samples a future.
use super::*;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

pub mod arena;
pub mod atlas;
mod dense;
pub mod limit;
pub mod mix;

const NONE: usize = 10;
#[derive(Clone, Copy, PartialEq, Eq)]
enum NoiseMode {
    Indep,
    CorrLocal,
    CorrFeat,
}
struct NoiseCfg {
    size: [f32; 2],
    mode: NoiseMode,
    seed: u64,
    seed_mix: u64,
    feat_w: [f32; 6],
    feat_b: f32,
}
/// Empirical mean and Cholesky inverse (L^-1) of noise_features() on 93,120 calibration boards (seed 77, locks 2000).
const FEAT_MEAN: [f64; 6] = [14.15454253, 0.36628007, 7.76292955, 0.36795533, 0.89259021, 3.26822380];
const FEAT_INV_L: [[f64; 6]; 6] = [
    [0.19895900, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000],
    [-0.00518216, 1.44236030, 0.00000000, 0.00000000, 0.00000000, 0.00000000],
    [-0.07561806, -0.07323994, 0.41644688, 0.00000000, 0.00000000, 0.00000000],
    [-0.07450354, -0.08804923, 0.09885919, 1.66975478, 0.00000000, 0.00000000],
    [-0.12478726, 0.02992622, 0.08503514, -0.18755229, 1.29309198, 0.00000000],
    [-0.15751112, 0.13663341, -0.20955068, 0.13856664, 0.18498855, 1.57178042],
];
#[inline(always)]
fn splitmix64(z: u64) -> u64 {
    let z = (z ^ z >> 30).wrapping_mul(0xbf58476d1ce4e5b9);
    let z = (z ^ z >> 27).wrapping_mul(0x94d049bb133111eb);
    z ^ z >> 31
}
#[inline(always)]
fn box_muller(x: u64) -> f32 {
    let u = |v: u64| (v as f64 + 0.5) / 4294967296.;
    ((-2. * u(x >> 32).ln()).sqrt() * (std::f64::consts::TAU * u(x & 0xffff_ffff)).cos()) as f32
}
#[inline(always)]
fn noise_features(a: u64, h: &[u64]) -> [f32; 6] {
    let col = |i: usize| match h.get(i) {
        Some(&x) if x != 0 => x.trailing_zeros() as usize,
        _ => NONE,
    };
    let cells = a.count_ones() as f32;
    let p = a | a >> 10;
    let p = p | p >> 20;
    let p = p | p >> 20;
    let gaps = (p ^ a).count_ones() as f32;
    let turns = ((a ^ a >> 1) & (COL * 511)).count_ones() as f32;
    let c0 = col(0);
    let c1 = col(1);
    let cover0 = if c0 < NONE { (a & (COL << c0)).count_ones() as f32 } else { 0. };
    let cover1 = if c1 < NONE { (a & (COL << c1)).count_ones() as f32 } else { 0. };
    let max_h = if a == 0 { 0. } else { ((63 - a.leading_zeros()) / 10 + 1) as f32 };
    [cells, gaps, turns, cover0, cover1, max_h]
}
#[inline]
fn noise_cfg() -> &'static NoiseCfg {
    static CFG: std::sync::OnceLock<NoiseCfg> = std::sync::OnceLock::new();
    CFG.get_or_init(|| {
        let size = ["NOISE", "NOISE_END"].map(|n| std::env::var(n).map_or(0., |x| x.parse().unwrap()));
        let mode = match std::env::var("NOISE_MODE").as_deref() {
            Ok("corr_local") => NoiseMode::CorrLocal,
            Ok("corr_feat") => NoiseMode::CorrFeat,
            Ok("indep") | Err(_) => NoiseMode::Indep,
            Ok(other) => panic!("unknown NOISE_MODE: {}", other),
        };
        let seed: u64 = std::env::var("NOISE_SEED").map_or(0, |x| x.parse().unwrap());
        let seed_mix = splitmix64(seed.wrapping_add(0x9e3779b97f4a7c15));
        // Random unit vector on S^5 for corr_feat, pre-multiplied by FEAT_INV_L.
        let mut g = [0f64; 6];
        for i in 0..6 {
            let x = splitmix64(seed_mix ^ ((i as u64 + 1).wrapping_mul(0x517cc1b727220a95)));
            g[i] = box_muller(x) as f64;
        }
        let norm = g.iter().map(|v| v * v).sum::<f64>().sqrt().max(1e-12);
        let u: [f64; 6] = std::array::from_fn(|i| g[i] / norm);
        let mut w = [0f64; 6];
        for i in 0..6 {
            for j in 0..6 {
                w[j] += u[i] * FEAT_INV_L[i][j];
            }
        }
        let b: f64 = -w.iter().zip(FEAT_MEAN.iter()).map(|(wi, mi)| wi * mi).sum::<f64>();
        NoiseCfg {
            size,
            mode,
            seed,
            seed_mix,
            feat_w: std::array::from_fn(|i| w[i] as f32),
            feat_b: b as f32,
        }
    })
}
#[inline]
fn noise_unit(cfg: &NoiseCfg, a: u64, hand: u8, h: &[u64]) -> f32 {
    match cfg.mode {
        NoiseMode::Indep => {
            let base = a.wrapping_add(0x9e3779b97f4a7c15) ^ (hand as u64) << 61;
            let init = if cfg.seed == 0 { splitmix64(base) } else { splitmix64(base ^ cfg.seed_mix) };
            let x = h.iter().take(4).fold(init, |s, y| splitmix64(s.wrapping_add(0x9e3779b97f4a7c15) ^ y));
            box_muller(x)
        }
        NoiseMode::CorrLocal => {
            let col = |i: usize| match h.get(i) {
                Some(&x) if x != 0 => x.trailing_zeros() as usize,
                _ => NONE,
            };
            let c0 = col(0);
            let c1 = col(1);
            let r0 = (a & ROW) as usize;
            let r1 = ((a >> 10) & ROW) as usize;
            let r2 = ((a >> 20) & ROW) as usize;
            let wall = |r: usize| r << 2 | 0x7003;
            let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
            let five = |c: usize| -> u64 {
                if c == NONE {
                    return 0;
                }
                ((w0 >> c & 31) | (w1 >> c & 31) << 5 | (w2 >> c & 31) << 10) as u64
            };
            let any = r0 | r1 | r2 | ((a >> 30) & ROW) as usize | ((a >> 40) & ROW) as usize | ((a >> 50) & ROW) as usize;
            let mut covered = 0u64;
            for i in 0..4 {
                let ci = col(i);
                if ci < NONE && any >> ci & 1 != 0 {
                    covered |= 1 << i;
                }
            }
            let k0 = (five(c0) << 4) | (c0 as u64);
            let k1 = (five(c1) << 4) | (c1 as u64);
            let k2 = ((hand as u64) << 8) | ((c0 as u64) << 4) | covered;
            let k3 = ((r0 as u64) << 4) | (c0 as u64);
            let g = |tag: u64, key: u64| -> f32 {
                box_muller(splitmix64(cfg.seed_mix ^ tag ^ splitmix64(key.wrapping_add(0x9e3779b97f4a7c15))))
            };
            0.5 * (g(0x1111_2222_3333_4444, k0)
                + g(0x5555_6666_7777_8888, k1)
                + g(0x9999_aaaa_bbbb_cccc, k2)
                + g(0xdddd_eeee_ffff_0001, k3))
        }
        NoiseMode::CorrFeat => {
            let f = noise_features(a, h);
            cfg.feat_b
                + cfg.feat_w[0] * f[0]
                + cfg.feat_w[1] * f[1]
                + cfg.feat_w[2] * f[2]
                + cfg.feat_w[3] * f[3]
                + cfg.feat_w[4] * f[4]
                + cfg.feat_w[5] * f[5]
        }
    }
}
/// An error of the size NOISE, in rows, that belongs to a board: the same board always gets the same one.
/// NOISE counts at every step of a search, NOISE_END only when the big net looks at the last boards.
/// NOISE_MODE selects the correlation structure: indep (default), corr_local, or corr_feat.
/// NOISE_SEED (u64, default 0) selects the realization / random direction.
#[inline]
fn noise(a: u64, hand: u8, h: &[u64], end: bool) -> f32 {
    let cfg = noise_cfg();
    let size = cfg.size[end as usize];
    if size == 0. {
        return 0.;
    }
    size * noise_unit(cfg, a, hand, h)
}
/// Final boards that a big net looks at again.
/// Last boards that the second part of a net scores, FINAL sets it. Twelve plays about as well as 48.
fn last_boards() -> usize {
    static N: std::sync::OnceLock<usize> = std::sync::OnceLock::new();
    *N.get_or_init(|| std::env::var("FINAL").map_or(48, |x| x.parse().unwrap()))
}
/// With SOFT: two ends that differ in fewer cells than this count once. 0 counts all.
fn apart() -> u32 {
    static N: std::sync::OnceLock<u32> = std::sync::OnceLock::new();
    *N.get_or_init(|| std::env::var("APART").map_or(0, |x| x.parse().unwrap()))
}
const WIN: usize = 1 << 15;
/// Table sizes, in the order `Net::index` emits them.
const TABLES: [usize; 24] = [
    1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, // rows by hole
    WIN * 11, WIN * 11, WIN * 11, // 5x3 patch above each of three holes
    7 << 16, // 4x4 windows, seven positions
    1024 * 11, 1024 * 11, // two rows, left and right half
    7 * 512 * 11, 7 * 512 * 11, // hand by 3x3 patch
    7 * 128 * 16, // hand, unseen bag, covered holes
    64 * 16, 1331 * 16, // cells and hole order by covered holes
    7 * 1024, 7 * 1024, // hand by row
    128 * 512, // unseen bag by 3x3 patch
    64 * 200, // cells by enclosed gaps and transitions
    1024 * 11, 1024 * 11, // rows by third and fourth hole
    64 * 128, // unseen bag by cells
];
pub const LOOKUPS: usize = 30;
/// Larger patterns of the big net, after the tables above.
const MORE: [usize; 14] = [
    11 << 20, 11 << 20, 11 << 20, // two rows by hole: 0,1 by first and second, 1,2 by first
    7 << 20, 7 << 20, // hand by 5x4 patch above the first two holes
    11 << 20, 11 << 20, // ten column heights, up to three, by the first two holes
    7 << 20, // hand by column heights
    7 * 121 * 1024, 1331 * 1024, // row by hole order, with and without hand
    128 * 11 * 1024, // unseen bag by row and hole
    7 * 11 << 16, // 4x4 windows by hole
    7 * 7 << 16, // 4x4 windows by hand
    7 * 128 << 15, // hand and unseen bag by 5x3 patch
];
const MORE_LOOKUPS: usize = 26;

pub struct Net {
    w: Vec<AtomicU32>,
    /// Signed and absolute error sums, for per-weight step sizes.
    err: Vec<[AtomicU32; 2]>,
    /// Searches look twice at their final boards: the net has a slower second part.
    big: bool,
    mix: Option<mix::Mix>,
    dense: Option<dense::Dense>,
    /// Solved values, for the boards that they cover, in place of what the second part says.
    solved: Option<atlas::Solved>,
    /// No tables: searches rank by Flux alone and look at the second part at the end.
    plain: bool,
    /// A formula of the arena instead of everything above.
    rule: Option<arena::Rule>,
}
/// What a net adds to the pattern tables of the small one.
#[derive(Clone, Copy, PartialEq)]
pub enum Kind {
    Small,
    Big,
    Mix,
    /// `Mix` that also sees single cells, by hole, by hand and by distance to the hole.
    Cells,
}
/// Rows of the single-cell inputs after the pattern tables.
const PLAIN: usize = 3 * 660 + 420 + 3 * 120 + 7 + 49 + 77 + 3 * 121;
fn get(a: &AtomicU32) -> f32 {
    f32::from_bits(a.load(Relaxed))
}
fn add(a: &AtomicU32, x: f32) {
    a.store((get(a) + x).to_bits(), Relaxed)
}
impl Net {
    pub fn new(train: bool) -> Self {
        Self::sized(train, Kind::Small)
    }
    pub fn sized(train: bool, kind: Kind) -> Self {
        let small = TABLES.iter().sum::<usize>();
        let n = small + if kind == Kind::Big { MORE.iter().sum() } else { 0 };
        let zero = || AtomicU32::new(0);
        Self {
            w: (0..n).map(|_| zero()).collect(),
            err: (0..if train { n } else { 0 }).map(|_| [zero(), zero()]).collect(),
            big: kind != Kind::Small,
            mix: match kind {
                Kind::Mix => Some(mix::Mix::new(small, train)),
                Kind::Cells => Some(mix::Mix::new(small + PLAIN, train)),
                _ => None,
            },
            dense: None,
            solved: None,
            plain: false,
            rule: None,
        }
    }
    pub fn save(&self, path: &str) {
        let mix = self.mix.iter().flat_map(|m| m.weights()).map(|x| x.to_bits());
        let v: Vec<u8> = self.w.iter().map(|x| x.load(Relaxed)).chain(mix).flat_map(|x| x.to_le_bytes()).collect();
        std::fs::write(path, v).unwrap()
    }
    /// A net of the kind that the size of the file shows, or TABLES+DENSE, a small net and a dense
    /// network on top of it. TABLES may be `none`. TABLES+DENSE@SOLVED, where DENSE gives the whole
    /// value, asks it only about boards that the solved atlas does not hold.
    pub fn ruled(rule: arena::Rule) -> Self {
        Self { rule: Some(rule), ..Self::new(false) }
    }
    pub fn open(path: &str) -> Self {
        if let Some((tables, dense)) = path.split_once('+') {
            let net = Self::sized(false, Kind::Small);
            let plain = tables == "none";
            if !plain {
                net.load(tables)
            }
            let (dense, solved) = dense.split_once('@').map_or((dense, None), |(d, s)| (d, Some(s)));
            let dense = dense::Dense::read(dense);
            let solved = solved.map(|s| atlas::Solved::read(s, &dense));
            return Self { big: true, plain, dense: Some(dense), solved, ..net };
        }
        let n = std::fs::metadata(path).unwrap().len() as usize / 4;
        let small = TABLES.iter().sum::<usize>();
        let kind = if n == small { Kind::Small } else if n == small + MORE.iter().sum::<usize>() { Kind::Big } else if n == small + mix::Mix::size(small) { Kind::Mix } else { Kind::Cells };
        let net = Self::sized(false, kind);
        net.load(path);
        net
    }
    /// A small file may start any net.
    pub fn load(&self, path: &str) {
        let v = std::fs::read(path).unwrap();
        let mut v = v.chunks_exact(4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let n = v.len();
        assert!(n == self.w.len() + self.mix.as_ref().map_or(0, |m| m.len()) || n == TABLES.iter().sum::<usize>());
        for (w, x) in self.w.iter().zip(&mut v) {
            w.store(x, Relaxed)
        }
        if let (Some(m), true) = (&self.mix, v.len() > 0) {
            m.set(v.map(f32::from_bits))
        }
    }
    #[inline(always)]
    fn index(a: u64, hand: u8, bag: u8, h: &[u64], mut emit: impl FnMut(usize)) {
        let col = |i: usize| match h.get(i) {
            Some(&x) if x != 0 => x.trailing_zeros() as usize,
            _ => NONE,
        };
        let c = [col(0), col(1), col(2), col(3)];
        let row = |i: u32| ((a >> (10 * i)) & ROW) as usize;
        let (r0, r1, r2) = (row(0), row(1), row(2));
        let (hand, bag) = (hand as usize, bag as usize);
        let cells = a.count_ones() as usize;
        let any = r0 | r1 | r2 | row(3) | row(4) | row(5);
        let mut covered = 0;
        for i in 0..4 {
            if c[i] < NONE && any >> c[i] & 1 != 0 {
                covered |= 1 << i
            }
        }
        // Walls count as filled. An unknown hole has an empty patch.
        let wall = |r: usize| r << 2 | 0x7003;
        let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
        let five = |i: usize| {
            if c[i] == NONE { return 0 }
            (w0 >> c[i] & 31) | (w1 >> c[i] & 31) << 5 | (w2 >> c[i] & 31) << 10
        };
        let three = |i: usize| {
            if c[i] == NONE { return 0 }
            let s = c[i] + 1;
            (w0 >> s & 7) | (w1 >> s & 7) << 3 | (w2 >> s & 7) << 6
        };
        let mut t = 0;
        let mut base = 0;
        let mut put = |i: usize, last: bool| {
            debug_assert!(i < TABLES[t]);
            emit(base + i);
            if last {
                base += TABLES[t];
                t += 1
            }
        };
        put(r0 * 11 + c[0], true);
        put(r0 * 11 + c[1], true);
        put(r1 * 11 + c[0], true);
        put(r1 * 11 + c[1], true);
        put(r0 * 11 + c[2], true);
        put(r2 * 11 + c[0], true);
        for i in 0..3 {
            put(five(i) * 11 + c[i], true);
        }
        for x in 0..7 {
            let f = |r: u32| (a >> (10 * r + x)) as usize & 15;
            put((x as usize) << 16 | f(0) | f(1) << 4 | f(2) << 8 | f(3) << 12, x == 6);
        }
        put((r0 & 31 | (r1 & 31) << 5) * 11 + c[0], true);
        put((r0 >> 5 | (r1 >> 5) << 5) * 11 + c[0], true);
        put((hand * 512 + three(0)) * 11 + c[0], true);
        put((hand * 512 + three(1)) * 11 + c[1], true);
        put((hand * 128 + bag) * 16 + covered, true);
        put(cells * 16 + covered, true);
        put(((c[0] * 11 + c[1]) * 11 + c[2]) * 16 + covered, true);
        put(hand * 1024 + r0, true);
        put(hand * 1024 + r1, true);
        put(bag * 512 + three(0), true);
        let p = a | a >> 10;
        let p = p | p >> 20;
        let p = p | p >> 20;
        let gaps = (p ^ a).count_ones().min(9) as usize;
        let turns = ((a ^ a >> 1) & (COL * 511)).count_ones().min(19) as usize;
        put(cells * 200 + gaps * 20 + turns, true);
        put(r1 * 11 + c[2], true);
        put(r0 * 11 + c[3], true);
        put(bag * 64 + cells, true);
        debug_assert_eq!(t, TABLES.len());
    }
    /// The larger patterns only.
    #[inline(always)]
    fn index_more(a: u64, hand: u8, bag: u8, h: &[u64], mut emit: impl FnMut(usize)) {
        let col = |i: usize| match h.get(i) {
            Some(&x) if x != 0 => x.trailing_zeros() as usize,
            _ => NONE,
        };
        let c = [col(0), col(1), col(2)];
        let row = |i: u32| ((a >> (10 * i)) & ROW) as usize;
        let (r0, r1, r2) = (row(0), row(1), row(2));
        let (hand, bag) = (hand as usize, bag as usize);
        let any = r0 | r1 | r2 | row(3) | row(4) | row(5);
        let wall = |r: usize| r << 2 | 0x7003;
        let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
        let five = |i: usize| {
            if c[i] == NONE { return 0 }
            (w0 >> c[i] & 31) | (w1 >> c[i] & 31) << 5 | (w2 >> c[i] & 31) << 10
        };
        let mut base = TABLES.iter().sum::<usize>();
        let mut t = 0;
        let mut put = |i: usize, last: bool| {
            debug_assert!(i < MORE[t]);
            emit(base + i);
            if last {
                base += MORE[t];
                t += 1
            }
        };
        put(c[0] << 20 | r1 << 10 | r0, true);
        put(c[1] << 20 | r1 << 10 | r0, true);
        put(c[0] << 20 | r2 << 10 | r1, true);
        let w3 = wall(row(3));
        for i in 0..2 {
            let top = if c[i] == NONE { 0 } else { w3 >> c[i] & 31 };
            put(hand << 20 | top << 15 | five(i), true);
        }
        // Heights 0 to 3 as two bit planes: a cell in row 2 or 3 and above, or parity of the rest.
        let up = |i: u32| row(i) | row(i + 1) | if i < 4 { row(i + 2) | row(i + 3) } else { 0 };
        let (h1, h2, h3) = (any, r1 | up(2), up(2));
        let tall = h2 << 10 | (h1 & !h2 | h3);
        put(c[0] << 20 | tall, true);
        put(c[1] << 20 | tall, true);
        put(hand << 20 | tall, true);
        put(((hand * 11 + c[0]) * 11 + c[1]) << 10 | r0, true);
        put(((c[0] * 11 + c[1]) * 11 + c[2]) << 10 | r0, true);
        put((bag * 11 + c[0]) << 10 | r0, true);
        for (k, n) in [(c[0], 11), (hand, 7)] {
            for x in 0..7 {
                let f = |r: u32| (a >> (10 * r + x)) as usize & 15;
                put((x as usize * n + k) << 16 | f(0) | f(1) << 4 | f(2) << 8 | f(3) << 12, x == 6);
            }
        }
        put((hand * 128 + bag) << 15 | five(0), true);
        debug_assert_eq!(t, MORE.len());
    }
    #[inline(always)]
    pub(super) fn residual(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let mut s = 0.;
        if !self.plain {
            Self::index(a, hand, bag, h, |i| s += get(&self.w[i]));
        }
        s
    }
    /// What the larger patterns add. Searches rank with the small net and add this at the end.
    #[inline(always)]
    pub(super) fn extra(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let mut s = 0.;
        if let Some((w, x)) = self.solved.as_ref().and_then(|s| Some((s.share, s.value(a, hand, h)?))) {
            // The atlas knows neither the bag nor later holes. What the network makes of those comes on top.
            let x = if self.solved.as_ref().unwrap().more {
                let d = self.dense.as_ref().unwrap();
                x + d.value(a, hand, bag, h) - d.value(a, hand, 127, &h[..2])
            } else {
                x
            };
            return if w == 1. { x } else { w * x + (1. - w) * self.dense.as_ref().unwrap().value(a, hand, bag, h) };
        }
        if let Some(d) = &self.dense {
            return d.value(a, hand, bag, h);
        }
        if let Some(m) = &self.mix {
            return m.value(self.ids(a, hand, bag, h, &mut [0; 480]));
        }
        if self.big {
            Self::index_more(a, hand, bag, h, |i| s += get(&self.w[i]));
        }
        s
    }
    fn ids<'a>(&self, a: u64, hand: u8, bag: u8, h: &[u64], ids: &'a mut [usize; 480]) -> &'a [usize] {
        let mut n = 0;
        let mut put = |i: usize| {
            ids[n] = i;
            n += 1
        };
        Self::index(a, hand, bag, h, &mut put);
        if self.mix.as_ref().unwrap().rows > TABLES.iter().sum() {
            let c: [usize; 4] = std::array::from_fn(|i| match h.get(i) {
                Some(&x) if x != 0 => x.trailing_zeros() as usize,
                _ => NONE,
            });
            let hand = hand as usize;
            let base = TABLES.iter().sum::<usize>();
            let mut left = a;
            while left != 0 {
                let cell = left.trailing_zeros() as usize;
                left &= left - 1;
                for i in 0..3 {
                    put(base + i * 660 + c[i] * 60 + cell);
                    if c[i] != NONE {
                        put(base + 2400 + i * 120 + (cell % 10 + 9 - c[i]) + 20 * (cell / 10))
                    }
                }
                put(base + 1980 + hand * 60 + cell);
            }
            let base = base + 2760;
            for p in (0..7).filter(|p| bag >> p & 1 != 0) {
                put(base + p);
                put(base + 7 + hand * 7 + p)
            }
            put(base + 56 + hand * 11 + c[0]);
            for i in 0..3 {
                put(base + 133 + i * 121 + c[i] * 11 + c[i + 1])
            }
        }
        &ids[..n]
    }
    /// The larger nets keep the small part they started from.
    fn update(&self, leaf: &Leaf, delta: f32, rate: f32) {
        if let Some(m) = &self.mix {
            let mut ids = [0; 480];
            return m.update(self.ids(leaf.cap, leaf.hand, leaf.bag, &leaf.holes[..leaf.seen], &mut ids), delta, rate);
        }
        let n = if self.big { MORE_LOOKUPS } else { LOOKUPS } as f32;
        let step = |i: usize| {
            let [e, a] = &self.err[i];
            let abs = get(a);
            let step = if abs > 0. { (get(e).abs() / abs).max(0.02) } else { 1. };
            add(&self.w[i], rate * step * delta / n);
            add(e, delta);
            add(a, delta.abs());
        };
        let h = &leaf.holes[..leaf.seen];
        if self.big {
            Self::index_more(leaf.cap, leaf.hand, leaf.bag, h, step)
        } else {
            Self::index(leaf.cap, leaf.hand, leaf.bag, h, step)
        }
    }
}

#[derive(Clone, Copy, Default)]
pub struct Leaf {
    cap: u64,
    holes: [u64; 4],
    seen: usize,
    hand: u8,
    bag: u8,
}
impl Leaf {
    fn new(cap: u64, hand: u8, bag: u8, holes: &[u64]) -> Self {
        let mut leaf = Leaf { cap, hand, bag, seen: holes.len().min(4), ..Default::default() };
        leaf.holes[..leaf.seen].copy_from_slice(&holes[..leaf.seen]);
        leaf
    }
}
#[derive(Clone, Copy, Default)]
struct Pos {
    cap: u64,
    cost: f32,
    hand: u8,
    digs: u8,
    /// First locks that reach this board.
    roots: u128,
}
#[derive(Clone, Copy, Default)]
struct Root {
    cap: u64,
    hand: u8,
    dig: bool,
    lines: bool,
    mv: Move,
}

pub struct Planner {
    pub geom: Search,
    layer: Vec<Pos>,
    next: Vec<Pos>,
    roots: Vec<Root>,
    table: Vec<u64>,
    pub width: usize,
    /// Leaves whose next, unseen piece is averaged over the bag. Zero trusts the leaf.
    pub chance: usize,
    /// After every lock but the last, the second part of a net ranks this many times `width` boards
    /// again. Zero leaves the ranking to the tables. NEAR sets it.
    pub near: usize,
    /// The tables and the hand-made score see no more of a board than the second part of the net.
    /// BLIND=1 sets it.
    pub blind: bool,
    /// Leaves the correction in MEND out.
    plain: bool,
    /// Differences between boards count this many times what the net says. LEAN sets it.
    lean: f32,
    ends: Vec<(Pos, u8)>,
    /// Above 0, a first lock counts all of its last boards and not only the best: -SOFT ln(sum of exp(-cost / SOFT)).
    /// A player that averages over the next piece does so for each piece.
    soft: f32,
    /// First locks of the last averaged search, cheapest first. Diagnostics only.
    ranked: Vec<(f32, Move)>,
    /// After an averaged search, the cost of its choice for every piece that may come next.
    told: [f32; 7],
}
/// Rows a usual board costs. Shrinking the scores around it leaves boards of finished games comparable.
const USUAL: f32 = 4.4;
type Plan = (f32, Root, Vec<Leaf>);
impl Planner {
    pub fn new(width: usize, chance: usize) -> Self {
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let near = std::env::var("NEAR").map_or(0, |x| x.parse().unwrap());
        Self { geom, layer: vec![], next: vec![], roots: vec![], table: vec![0; 4096], width, chance, near, soft: std::env::var("SOFT").map_or(0., |x| x.parse().unwrap()), plain: false, blind: std::env::var("BLIND").map_or(false, |x| x == "1"), lean: std::env::var("LEAN").map_or(1., |x| x.parse().unwrap()), ends: vec![], ranked: vec![], told: [0.; 7] }
    }
    /// In rows: a board's cost under Flux plus the learned correction.
    fn value(&self, net: &Net, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        if let Some(rule) = net.rule {
            return rule(&arena::View::new(&self.geom, a, hand, bag, h));
        }
        let mut pad = [0u64; 4];
        for (x, y) in pad.iter_mut().zip(h) {
            *x = *y
        }
        let a = match &net.dense {
            Some(d) if self.blind => d.face(a),
            _ => a,
        };
        let base = predict(a, hand, &pad, &self.geom.weights)
            + 50 * (a >> 30).count_ones() as i32
            + 5 * a.count_ones() as i32;
        self.lean * (base as f32 / 1000. + net.residual(a, hand, bag, h)) + (1. - self.lean) * USUAL + noise(a, hand, h, false)
    }
    /// What the second part of a net changes about the value of a board.
    fn finish(&self, net: &Net, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        if net.rule.is_some() {
            return 0.;
        }
        let x = self.lean * net.extra(a, hand, bag, h);
        let x = if net.dense.as_ref().map_or(false, |d| d.whole) { x + (1. - self.lean) * USUAL - self.value(net, a, hand, bag, h) } else { x };
        let x = x + noise(a, hand, h, true);
        match arena::mended().filter(|_| !self.plain) {
            Some(m) => {
                let mut pad = [0u64; 4];
                pad.iter_mut().zip(h).for_each(|(x, y)| *x = *y);
                x + m[0] * (self.value(net, a, hand, bag, h) + x) + arena::mend(m, a, hand, pad)
            }
            None => x,
        }
    }
    /// `q` is Hold, Current, then every known piece. Returns cost-to-go in rows,
    /// the chosen first lock and the leaf it leads to. `pace` is rows per lock.
    fn plan(&mut self, net: &Net, cap: u64, q: &[u8], bag: u8, holes: &[u64], pace: f32) -> Option<Plan> {
        let most = last_boards();
        self.ends.clear();
        self.roots.clear();
        self.layer.clear();
        self.layer.push(Pos { cap, hand: q[0], ..Default::default() });
        let mut best: Option<(f32, Pos, usize)> = None;
        let last = q.len() - 1;
        let near = if net.big { self.near } else { 0 };
        let room = self.width * near.max(1);
        for depth in 1..=last {
            self.next.clear();
            let mut bound = f32::MAX;
            // Pieces still in the queue are not part of the unseen bag. The bag
            // table therefore only means something at the last depth.
            let layer = std::mem::take(&mut self.layer);
            for p in &layer {
                let d = p.digs as usize;
                let (h, c) = (p.hand, q[depth]);
                for (piece, hand, swap) in [(h, c, true), (c, h, false)] {
                    if !swap && c == h {
                        continue;
                    }
                    let shape = &self.geom.shapes[piece as usize];
                    let land = shape.landings(p.cap, holes[d]);
                    for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                        let mut spots = bits;
                        while spots != 0 {
                            let i = spots.trailing_zeros();
                            spots &= spots - 1;
                            let dig = i < 10;
                            let placed = if dig { p.cap | (form.mask >> 10) << i } else { p.cap | form.mask << (i - 10) };
                            let a = sift(placed);
                            let dd = d + dig as usize;
                            let v = self.value(net, a, hand, bag, &holes[dd..]);
                            let cost = v - dd as f32 + pace * depth as f32;
                            if cost >= bound {
                                continue;
                            }
                            let mut node = Pos { cap: a, cost, hand, digs: dd as u8, roots: p.roots };
                            if depth == 1 {
                                if self.roots.len() == 128 {
                                    continue;
                                }
                                node.roots = 1 << self.roots.len();
                                let mv = Move { pos: i as i8 - 10, rot: form.rot, piece, swap };
                                self.roots.push(Root { cap: a, hand, dig, lines: dig || a != placed, mv });
                            }
                            // The visible garbage ran out before the queue did.
                            if depth == last || dd == holes.len() {
                                if !net.big && best.map_or(true, |b| cost < b.0) {
                                    best = Some((cost, node, dd))
                                }
                                if net.big && self.chance == 0 {
                                    self.ends.push((node, depth as u8));
                                    if self.ends.len() >= 4 * most {
                                        self.ends.select_nth_unstable_by(most, |x, y| x.0.cost.total_cmp(&y.0.cost));
                                        if depth == last {
                                            bound = self.ends[most].0.cost;
                                        }
                                        self.ends.truncate(most);
                                    }
                                }
                                if self.chance > 0 {
                                    self.ends.push((node, depth as u8));
                                    if self.ends.len() >= 8 * self.chance + 64 {
                                        let w = 4 * self.chance;
                                        self.ends.select_nth_unstable_by(w, |x, y| x.0.cost.partial_cmp(&y.0.cost).unwrap());
                                        if depth == last {
                                            bound = self.ends[w].0.cost;
                                        }
                                        self.ends.truncate(w);
                                    }
                                }
                                continue;
                            }
                            self.next.push(node);
                            if depth > 1 && self.next.len() >= 3 * room {
                                let w = room;
                                self.next.select_nth_unstable_by(w, |x, y| x.cost.partial_cmp(&y.cost).unwrap());
                                bound = self.next[w].cost;
                                self.next.truncate(w);
                            }
                        }
                    }
                }
            }
            self.layer = layer;
            self.layer.clear();
            self.next.sort_unstable_by(|x, y| x.cost.partial_cmp(&y.cost).unwrap());
            merge(&self.next, &mut self.layer, &mut self.table, room);
            if near > 0 && depth < last {
                // The unseen bag as it would be had the later queue not been shown.
                let then = q[depth + 1..].iter().rev().fold(bag, |b, p| if b == 127 { 1 << p } else { b | 1 << p });
                let mut layer = std::mem::take(&mut self.layer);
                for x in &mut layer {
                    let h = &holes[x.digs as usize..];
                    x.cost = self.value(net, x.cap, x.hand, then, h) + self.finish(net, x.cap, x.hand, then, h) - x.digs as f32
                }
                layer.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
                layer.truncate(self.width);
                self.layer = layer
            }
        }
        let mut costs = vec![];
        if net.big {
            if self.ends.len() > most && self.chance == 0 {
                self.ends.select_nth_unstable_by(most, |x, y| x.0.cost.total_cmp(&y.0.cost));
                self.ends.truncate(most);
            }
            for (x, _) in &self.ends {
                let dd = x.digs as usize;
                let cost = x.cost + self.finish(net, x.cap, x.hand, bag, &holes[dd..]);
                if self.soft > 0. && self.chance == 0 {
                    costs.push((cost, *x, dd))
                }
                if best.map_or(true, |b| cost < b.0) {
                    best = Some((cost, *x, dd))
                }
            }
        }
        if !costs.is_empty() {
            let low = best.unwrap().0;
            let mut sum = [0f32; 128];
            let apart = apart();
            if apart > 0 {
                costs.sort_by(|x, y| x.0.total_cmp(&y.0))
            }
            for (i, (cost, x, _)) in costs.iter().enumerate() {
                let w = (-(cost - low) / self.soft).exp();
                let mut roots = x.roots;
                if apart > 0 {
                    // An end counts only for first locks that have no better end much like it.
                    for (_, y, _) in &costs[..i] {
                        if (x.cap ^ y.cap).count_ones() < apart {
                            roots &= !y.roots
                        }
                    }
                }
                while roots != 0 {
                    sum[roots.trailing_zeros() as usize] += w;
                    roots &= roots - 1
                }
            }
            let root = (0..128).fold(0, |a, b| if sum[b] > sum[a] { b } else { a });
            let own = costs.iter().filter(|x| x.1.roots >> root & 1 != 0).min_by(|x, y| x.0.total_cmp(&y.0)).unwrap();
            best = Some((own.0, Pos { roots: 1 << root, ..own.1 }, own.2))
        }
        let (cost, node, dd) = best?;
        if self.chance == 0 {
            let leaf = Leaf::new(node.cap, node.hand, bag, &holes[dd..]);
            return Some((cost, self.roots[node.roots.trailing_zeros() as usize], vec![leaf]));
        }
        // The next piece is public right after the first lock, and the later locks
        // may depend on it. So average over it per first lock, not per leaf.
        let mut ends = std::mem::take(&mut self.ends);
        let mut layer = std::mem::take(&mut self.layer);
        let mut plans: Vec<[(f32, Leaf); 7]> = vec![[(20., Leaf::default()); 7]; self.roots.len()];
        // The same with SOFT: per first lock and next piece, the sum over all boards that can still be reached.
        let mut sums = vec![[0f64; 7]; if self.soft > 0. { self.roots.len() } else { 0 }];
        let mut seen = 0u128;
        for known in [false, true] {
            // Leaves that spent the queue, then those that ran out of visible rows.
            let mut some: Vec<Pos> = ends.iter().filter(|x| ((x.1 as usize) < last) == known).map(|x| Pos { hand: x.0.hand | x.1 << 3, ..x.0 }).collect();
            some.sort_unstable_by(|x, y| x.cost.partial_cmp(&y.cost).unwrap());
            layer.clear();
            merge(&some, &mut layer, &mut self.table, self.chance);
            for x in &layer {
                let depth = (x.hand >> 3) as usize;
                let x = Pos { hand: x.hand & 7, ..*x };
                seen |= x.roots;
                let mut old = None;
                for piece in (0..7u8).filter(|p| bag >> p & 1 != 0) {
                    let hit = if known {
                        *old.get_or_insert_with(|| self.reply(net, &x, q[depth + 1], bag, holes))
                    } else {
                        let rest = if bag == 1 << piece { 127 } else { bag ^ 1 << piece };
                        self.reply(net, &x, piece, rest, holes)
                    };
                    if let Some((v, leaf)) = hit {
                        let v = v + pace * (depth + 1) as f32;
                        let mut roots = x.roots;
                        while roots != 0 {
                            let r = roots.trailing_zeros() as usize;
                            let slot = &mut plans[r][piece as usize];
                            roots &= roots - 1;
                            if self.soft > 0. {
                                sums[r][piece as usize] += (-(v / self.soft) as f64).exp()
                            }
                            if v < slot.0 {
                                *slot = (v, leaf)
                            }
                        }
                    }
                }
            }
        }
        ends.clear();
        self.ends = ends;
        self.layer = layer;
        let n = bag.count_ones() as f32;
        let set = |p: &usize| bag >> p & 1 != 0;
        let mut top: Option<(f32, usize)> = None;
        self.ranked.clear();
        for i in (0..plans.len()).filter(|i| seen >> i & 1 != 0) {
            let v = (0..7).filter(set).map(|p| plans[i][p].0).sum::<f32>() / n;
            self.ranked.push((v, self.roots[i].mv));
            if top.map_or(true, |t| v < t.0) {
                top = Some((v, i))
            }
        }
        self.ranked.sort_by(|x, y| x.0.total_cmp(&y.0));
        let (mut v, mut i) = top?;
        if self.soft > 0. {
            let mut low = f64::MAX;
            for r in (0..plans.len()).filter(|r| seen >> r & 1 != 0) {
                let f = (0..7).filter(set).map(|p| if sums[r][p] > 0. { -(self.soft as f64) * sums[r][p].ln() } else { 20. }).sum::<f64>();
                if f < low {
                    (low, i) = (f, r)
                }
            }
            v = (0..7).filter(set).map(|p| plans[i][p].0).sum::<f32>() / n
        }
        self.told = std::array::from_fn(|p| plans[i][p].0);
        let leaves = (0..7).filter(set).map(|p| plans[i][p]).filter(|x| x.0 < 20.).map(|x| x.1).collect();
        Some((v, self.roots[i], leaves))
    }
    /// Best answer to one more piece.
    fn reply(&self, net: &Net, x: &Pos, c: u8, bag: u8, holes: &[u64]) -> Option<(f32, Leaf)> {
        let d = x.digs as usize;
        let rest = &holes[d..];
        // Best first. Only a net with a second part looks past the first.
        let mut top = [(f32::MAX, 0u64, 0u8, 0usize); 6];
        let keep = if net.big { 6 } else { 1 };
        for (piece, hand) in [(x.hand, c), (c, x.hand)] {
            let shape = &self.geom.shapes[piece as usize];
            let land = shape.landings(x.cap, rest.first().copied().unwrap_or(0));
            for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                let mut spots = bits;
                while spots != 0 {
                    let i = spots.trailing_zeros();
                    spots &= spots - 1;
                    let dig = (i < 10) as usize;
                    let a = sift(if dig == 1 { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) });
                    let v = self.value(net, a, hand, bag, &rest[dig..]) - (d + dig) as f32;
                    let mut i = keep;
                    while i > 0 && v < top[i - 1].0 {
                        if i < keep {
                            top[i] = top[i - 1]
                        }
                        i -= 1
                    }
                    if i < keep {
                        top[i] = (v, a, hand, dig)
                    }
                }
            }
            if piece == hand {
                break;
            }
        }
        top[..keep].iter().filter(|x| x.0 < f32::MAX)
            .map(|&(v, a, hand, dig)| (v + self.finish(net, a, hand, bag, &rest[dig..]), Leaf::new(a, hand, bag, &rest[dig..])))
            .reduce(|x, y| if y.0 < x.0 { y } else { x })
    }
    /// First lock and scaled cost for a real position.
    pub(super) fn root(&mut self, net: &Net, cap: u64, q: &[u8], bag: u8, holes: &[u64], held: bool) -> Option<(Move, i32)> {
        let (cost, r, _) = self.plan(net, cap, q, bag, holes, 0.535)?;
        Some((Move { swap: r.mv.swap == held, ..r.mv }, (1000. * cost) as i32))
    }
}

/// Keep the best distinct boards, with every first lock that reaches them.
fn merge(src: &[Pos], dst: &mut Vec<Pos>, table: &mut [u64], width: usize) {
    let slot = |x: &Pos| (Node { cap: x.cap, hand: x.hand, digs: x.digs, ..Default::default() }.key() >> 52) as usize;
    for x in src {
        let i = slot(x);
        if let Some(y) = (table[i] as usize).checked_sub(1).map(|k| &mut dst[k]) {
            if (y.cap, y.hand, y.digs) == (x.cap, x.hand, x.digs) {
                y.roots |= x.roots;
                continue;
            }
        }
        if dst.len() < width {
            dst.push(*x);
            table[i] = dst.len() as u64;
        }
    }
    for x in dst.iter() {
        table[slot(x)] = 0
    }
}

/// An endless race under the audited refill and draw rules.
#[derive(Clone)]
pub struct Race {
    rng: u64,
    /// A separate stream for holes keeps paired futures aligned.
    hole_rng: Option<u64>,
    locks: u64,
    cap: u64,
    q: Vec<u8>,
    bag: u8,
    holes: Vec<u64>,
}
impl Race {
    pub fn new(seed: u64) -> Self {
        let mut r = Self { rng: seed, hole_rng: None, locks: 0, cap: 0, q: vec![], bag: 127, holes: vec![] };
        r.reset();
        r
    }
    fn reset(&mut self) {
        self.cap = 0;
        self.holes.clear();
        self.garbage(9);
        self.pieces();
    }
    fn roll(&mut self, n: u32) -> u32 {
        self.rng = self.rng.wrapping_add(0x9e3779b97f4a7c15);
        let mut x = self.rng;
        x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
        (((x ^ (x >> 31)) >> 32) * n as u64 >> 32) as u32
    }
    fn pieces(&mut self) {
        while self.q.len() < 7 {
            let mut p = self.bag;
            for _ in 0..self.roll(self.bag.count_ones()) {
                p &= p - 1
            }
            self.q.push(p.trailing_zeros() as u8);
            self.bag ^= p & p.wrapping_neg();
            if self.bag == 0 {
                self.bag = 127
            }
        }
    }
    fn garbage(&mut self, rows: usize) {
        let main = self.rng;
        if let Some(x) = self.hole_rng {
            self.rng = x
        }
        while self.holes.len() < rows {
            let x = 1 << ((self.roll(18) + 1) / 2);
            if self.holes.last() != Some(&x) {
                self.holes.push(x)
            }
        }
        if self.hole_rng.is_some() {
            self.hole_rng = Some(self.rng);
            self.rng = main
        }
    }
    fn plan(&self, p: &mut Planner, net: &Net, pace: f32) -> Option<Plan> {
        if self.bag.count_ones() == 1 {
            // One unseen piece in the bag is not a guess.
            let mut q = self.q.clone();
            q.push(self.bag.trailing_zeros() as u8);
            return p.plan(net, self.cap, &q, 127, &self.holes, pace);
        }
        p.plan(net, self.cap, &self.q, self.bag, &self.holes, pace)
    }
    fn lock(&mut self, r: &Root) {
        self.locks += 1;
        self.cap = r.cap;
        self.q[0] = r.hand;
        self.q.remove(1);
        if r.dig {
            self.holes.remove(0);
            if self.holes.len() < 3 {
                self.garbage(self.holes.len() + 1)
            }
        } else if !r.lines {
            self.garbage(9)
        }
        self.pieces();
    }
}

pub struct Tally {
    pub locks: u64,
    pub digs: u64,
    pub resets: u64,
}
/// Rows dug by a fixed value.
pub fn measure(net: &Net, seed: u64, locks: u64, width: usize, chance: usize, pace: f32) -> Tally {
    let mut race = Race::new(seed);
    let mut p = Planner::new(width, chance);
    let mut t = Tally { locks, digs: 0, resets: 0 };
    for _ in 0..locks {
        match race.plan(&mut p, net, pace) {
            Some((_, r, _)) => {
                t.digs += r.dig as u64;
                race.lock(&r)
            }
            None => {
                t.resets += 1;
                race.reset()
            }
        }
    }
    t
}
/// TDLeaf(lambda) on the leaves the player actually steered toward.
pub fn train(net: &Net, pace: &AtomicU32, seed: u64, locks: u64, width: usize, chance: usize, rate: f32, lambda: f32) -> Tally {
    const SPAN: usize = 12;
    let mut race = Race::new(seed);
    let mut p = Planner::new(width, chance);
    let mut t = Tally { locks, digs: 0, resets: 0 };
    let mut trail: std::collections::VecDeque<(Vec<Leaf>, f32)> = Default::default();
    let mut before: Option<(f32, Vec<Leaf>, f32)> = None;
    for _ in 0..locks {
        let rho = get(pace);
        let now = race.plan(&mut p, net, rho);
        // Boxed in: worth far more than any ordinary board.
        let cost = now.as_ref().map_or(20., |x| x.0);
        let boxed = now.is_none();
        if let Some((old, leaf, dug)) = before.take() {
            let delta = (rho - dug + cost - old).max(-4.).min(4.);
            trail.push_back((leaf, 0.));
            let mut k = 1.;
            for x in trail.iter_mut().rev() {
                x.1 += k * delta;
                k *= lambda;
            }
            if trail.len() == SPAN || boxed {
                while let Some((leaves, d)) = trail.pop_front() {
                    // The searched value is a mean over leaves, so each gets its share.
                    for leaf in &leaves {
                        net.update(leaf, d, rate / leaves.len() as f32)
                    }
                    if !boxed {
                        break;
                    }
                }
            }
        }
        match now {
            Some((cost, r, leaf)) => {
                before = Some((cost, leaf, r.dig as u8 as f32));
                t.digs += r.dig as u64;
                add(pace, 2e-5 * (r.dig as u8 as f32 - rho));
                race.lock(&r)
            }
            None => {
                t.resets += 1;
                race.reset()
            }
        }
    }
    t
}

/// One board the player steered toward and how much the next search changed its mind.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Rec {
    cap: u64,
    /// Rows, as in `train`. NaN marks a broken chain: the target after it is unknown.
    delta: f32,
    hand: u8,
    bag: u8,
    holes: u16,
}
/// `clean` takes the luck of each reveal off the surprise, at about six times the cost.
pub fn log(net: &Net, seed: u64, locks: u64, width: usize, chance: usize, pace: f32, clean: bool) -> Vec<Rec> {
    let mut race = Race::new(seed);
    let mut p = Planner::new(width, chance);
    let mut out: Vec<Rec> = vec![];
    let mut before: Option<(f32, Leaf, f32)> = None;
    let mut dice = Race::new(!seed);
    let mut luck = 0.;
    for _ in 0..locks {
        let now = race.plan(&mut p, net, pace);
        if let Some((old, leaf, dug)) = before.take() {
            let delta = now.as_ref().map_or(f32::NAN, |x| pace - dug + x.0 + luck - old);
            out.push(Rec::new(&leaf, delta))
        }
        match now {
            Some((cost, r, leaf)) => {
                before = Some((cost, leaf[0], r.dig as u8 as f32));
                let known = race.holes.len() - r.dig as usize;
                race.lock(&r);
                if clean {
                    let (mean, cost) = race.last_piece(&mut p, net);
                    luck = (mean - cost) as f32;
                    if race.holes.len() > known {
                        let mut other = race.clone();
                        other.holes.truncate(known);
                        other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
                        other.garbage(race.holes.len());
                        luck += (other.last_piece(&mut p, net).0 - mean) as f32
                    }
                }
            }
            None => race.reset(),
        }
    }
    if let Some(x) = out.last_mut() {
        x.delta = f32::NAN
    }
    out
}
impl Rec {
    fn new(leaf: &Leaf, delta: f32) -> Self {
        let holes = (0..4).map(|i| if i < leaf.seen { leaf.holes[i].trailing_zeros() as u16 } else { 15 } << (4 * i)).sum();
        Rec { cap: leaf.cap, delta, hand: leaf.hand, bag: leaf.bag, holes }
    }
    fn leaf(&self) -> Leaf {
        let mut l = Leaf { cap: self.cap, hand: self.hand, bag: self.bag, ..Default::default() };
        for i in 0..4 {
            let c = self.holes >> (4 * i) & 15;
            if c < 10 {
                l.holes[i] = 1 << c;
                l.seen = i + 1
            }
        }
        l
    }
}
/// How far each board's value should move: the discounted sum of later surprises, less their mean,
/// which only says that the pace in the log was off.
pub fn targets(recs: &[Rec], lambda: f32) -> Vec<f32> {
    let mut out = vec![0f32; recs.len()];
    let known = || recs.iter().map(|r| r.delta as f64).filter(|x| !x.is_nan());
    let mean = (known().sum::<f64>() / known().count().max(1) as f64) as f32;
    let mut sum = f32::NAN;
    for (o, r) in out.iter_mut().zip(recs).rev() {
        sum = if r.delta.is_nan() { f32::NAN } else { r.delta - mean + if sum.is_nan() { 0. } else { lambda * sum } };
        *o = sum
    }
    out
}
impl Net {
    /// A stretch of one pass over the boards, by several threads. `want` is what the trained part
    /// should say: the second part, or the tables of a small net.
    pub fn fit(&self, recs: &[Rec], want: &[f32], rate: f32, threads: usize, span: std::ops::Range<usize>) {
        // Golden-ratio steps visit every board once, far from its neighbors in time.
        let gcd = |mut a: usize, mut b: usize| {
            while b != 0 {
                (a, b) = (b, a % b)
            }
            a
        };
        let mut step = (recs.len() as f64 * 0.6180339887) as usize | 1;
        while gcd(step, recs.len()) != 1 {
            step += 1
        }
        std::thread::scope(|s| {
            for k in 0..threads {
                let span = span.clone();
                s.spawn(move || {
                    for i in (span.start + k..span.end).step_by(threads) {
                        let at = (i as u128 * step as u128 % recs.len() as u128) as usize;
                        let (r, want) = (&recs[at], want[at]);
                        if want.is_nan() {
                            continue;
                        }
                        let l = r.leaf();
                        let h = &l.holes[..l.seen];
                        self.update(&l, want - self.trained(!self.big, &l, h), rate)
                    }
                });
            }
        })
    }
    fn trained(&self, tables: bool, l: &Leaf, h: &[u64]) -> f32 {
        if tables { self.residual(l.cap, l.hand, l.bag, h) } else { self.extra(l.cap, l.hand, l.bag, h) }
    }
    /// What the tables or the second part of this net say about logged boards.
    pub fn says(&self, recs: &[Rec], tables: bool) -> Vec<f32> {
        recs.iter().map(|r| {
            let l = r.leaf();
            self.trained(tables, &l, &l.holes[..l.seen])
        }).collect()
    }
    /// The value of logged boards before the second part of this net.
    pub fn first(&self, recs: &[Rec]) -> Vec<f32> {
        let p = Planner::new(1, 0);
        recs.iter().map(|r| {
            let l = r.leaf();
            p.value(self, l.cap, l.hand, l.bag, &l.holes[..l.seen])
        }).collect()
    }
    /// What the trained part of this net should say where `by`, which played, came to be off by `aim`,
    /// and what it should have said for no change.
    pub fn wants(&self, by: &Net, recs: &[Rec], aim: &[f32]) -> (Vec<f32>, Vec<f32>) {
        recs.iter().zip(aim).map(|(r, aim)| {
            let l = r.leaf();
            let h = &l.holes[..l.seen];
            let said = by.trained(true, &l, h) + by.trained(false, &l, h) - if self.big { self.trained(true, &l, h) } else { 0. };
            (said, said + aim)
        }).unzip()
    }
}

impl Race {
    /// The same public view the full engine gets, far from either end.
    fn observe(&self) -> crate::decision::Observation {
        let name = |p: u8| crate::ai::fast::idx_to_color(p as usize).as_char();
        let g = self.holes.len();
        let mut rows = [0u16; 20];
        for (d, h) in self.holes.iter().enumerate() {
            rows[g - 1 - d] = (ROW & !h) as u16
        }
        for y in 0..6 {
            rows[g + y] = (self.cap >> (10 * y) & ROW) as u16
        }
        crate::decision::Observation {
            current: name(self.q[1]),
            next: std::array::from_fn(|i| name(self.q[i + 2])),
            hold: Some(name(self.q[0])),
            garbage_rows: g as u16,
            remaining: 60,
            locked: 42 + (self.locks % 7) as u16,
            rows,
        }
    }
    fn result(&self, geom: &Search, mv: Move) -> Root {
        let (piece, hand) = if mv.swap { (self.q[0], self.q[1]) } else { (self.q[1], self.q[0]) };
        assert_eq!(piece, mv.piece);
        let shape = &geom.shapes[piece as usize];
        let i = (mv.pos + 10) as u32;
        let (form, bits) = shape.forms.iter().zip(shape.landings(self.cap, self.holes[0])).find(|x| x.0.rot == mv.rot).unwrap();
        assert!(bits >> i & 1 != 0);
        let dig = i < 10;
        let placed = if dig { self.cap | (form.mask >> 10) << i } else { self.cap | form.mask << (i - 10) };
        let cap = sift(placed);
        Root { cap, hand, dig, lines: dig || cap != placed, mv }
    }
}
/// How much better another first lock would have been, on boards V2 Wide reaches.
/// One row per board and candidate: means of both halves of the paired futures.
pub struct Trial {
    pub board: u64,
    pub rank: usize,
    pub halves: [f64; 2],
    /// Mean and variance of the paired difference to the lock V2 Wide prefers.
    pub gain: f64,
    pub var: f64,
}
pub struct Plan2 {
    pub boards: u64,
    pub futures: usize,
    pub locks: usize,
    pub candidates: usize,
    pub width: usize,
    /// Audit the learned shallow player instead, as a control.
    pub shallow: bool,
}
impl Race {
    /// Rows gained by each first lock over the same sampled futures, then the value left.
    fn rollouts(&self, roots: &[Root], p: &mut Planner, net: &Net, x: &Plan2, dice: impl Fn(usize) -> u64) -> Vec<Vec<f64>> {
        let each: Vec<Vec<f64>> = (0..x.futures).map(|f| self.future(roots, p, net, x.locks, dice(f))).collect();
        (0..roots.len()).map(|i| each.iter().map(|v| v[i]).collect()).collect()
    }
    /// The same numbers from several threads, one planner each.
    fn rollouts_on(&self, roots: &[Root], crew: &mut [Planner], net: &Net, x: &Plan2, dice: impl Fn(usize) -> u64 + Sync) -> Vec<Vec<f64>> {
        let next = std::sync::atomic::AtomicUsize::new(0);
        let each = std::sync::Mutex::new(vec![vec![]; x.futures]);
        std::thread::scope(|s| {
            let (next, each, dice) = (&next, &each, &dice);
            for p in crew {
                s.spawn(move || loop {
                    let f = next.fetch_add(1, Relaxed);
                    if f >= x.futures {
                        break;
                    }
                    let v = self.future(roots, p, net, x.locks, dice(f));
                    each.lock().unwrap()[f] = v;
                });
            }
        });
        let each = each.into_inner().unwrap();
        (0..roots.len()).map(|i| each.iter().map(|v| v[i]).collect()).collect()
    }
    /// One sampled future, played out after every first lock.
    fn future(&self, roots: &[Root], p: &mut Planner, net: &Net, locks: usize, s: u64) -> Vec<f64> {
        roots.iter().map(|r| {
            let mut sim = Race { rng: s, hole_rng: Some(!s), ..self.clone() };
            let mut v = r.dig as u8 as f64;
            sim.lock(r);
            let mut left = locks;
            loop {
                match sim.plan(p, net, 0.525) {
                    None => break v - 20.,
                    Some((cost, ..)) if left == 0 => break v - cost as f64,
                    Some((_, r, _)) => {
                        v += r.dig as u8 as f64;
                        sim.lock(&r);
                        left -= 1
                    }
                }
            }
        }).collect()
    }
    /// The public view of a real game as an endless race. None when it does not fit six rows.
    fn read(o: &crate::decision::Observation) -> Option<Self> {
        let g = o.garbage_rows as usize;
        let ordinary = &o.rows[g..];
        if g == 0 || o.hold.is_none() || ordinary[6..].iter().any(|&r| r != 0) {
            return None;
        }
        let id = |c: char| (0..7u8).find(|&p| crate::ai::fast::idx_to_color(p as usize).as_char() == c).unwrap();
        Some(Race {
            rng: 0,
            hole_rng: None,
            locks: 0,
            cap: (0..6).map(|y| (ordinary[y] as u64) << (10 * y)).sum(),
            q: [o.hold.unwrap(), o.current].iter().chain(&o.next).map(|&c| id(c)).collect(),
            bag: o.bag_mask().unwrap(),
            holes: (0..g).map(|d| ROW & !(o.rows[g - 1 - d] as u64)).collect(),
        })
    }
}
pub fn regret(net: &Net, seed: u64, x: &Plan2) -> (Vec<Trial>, Tally) {
    let mut engine = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    let mut p = Planner::new(x.width, x.width);
    let mut race = Race::new(seed);
    let mut out = vec![];
    let mut t = Tally { locks: 0, digs: 0, resets: 0 };
    let mut wait = 60;
    let mut board = 0;
    while board < x.boards {
        let order: Vec<Move> = if x.shallow {
            race.plan(&mut p, net, 0.525).unwrap();
            p.ranked.iter().map(|x| x.1).collect()
        } else {
            engine.decide(&race.observe(), None).unwrap();
            engine.ranked().to_vec()
        };
        let ranked: Vec<Root> = order.iter().take(x.candidates).map(|&m| race.result(&p.geom, m)).collect();
        if wait == 0 && ranked.len() > 1 {
            let runs = race.rollouts(&ranked, &mut p, net, x, |f| seed.wrapping_mul(0xd1342543de82ef95) ^ (board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25));
            let half = x.futures / 2;
            for (rank, run) in runs.iter().enumerate() {
                let d: Vec<f64> = run.iter().zip(&runs[0]).map(|(a, b)| a - b).collect();
                let gain = d.iter().sum::<f64>() / d.len() as f64;
                let mean = |v: &[f64]| v.iter().sum::<f64>() / v.len() as f64;
                out.push(Trial {
                    board: seed << 32 | board,
                    rank,
                    halves: [mean(&run[..half]), mean(&run[half..])],
                    gain,
                    var: d.iter().map(|x| (x - gain).powi(2)).sum::<f64>() / (d.len() - 1) as f64,
                })
            }
            board += 1;
            wait = 5 + race.roll(5) as u64;
        }
        wait = u64::saturating_sub(wait, 1);
        t.locks += 1;
        match ranked.first() {
            Some(r) => {
                t.digs += r.dig as u64;
                race.lock(r)
            }
            None => {
                t.resets += 1;
                race.reset()
            }
        }
    }
    (out, t)
}

/// How one judge reads the luck of a stretch of play, in rows.
#[derive(Clone, Copy, Default)]
pub struct Reading {
    /// Expected rows still owed at the start minus the same at the end.
    pub drift: f64,
    pub pieces: f64,
    pub garbage: f64,
}
impl Race {
    /// Cost to go averaged over every piece that could have come last, and with the one that did.
    fn last_piece(&self, p: &mut Planner, net: &Net) -> (f64, f64) {
        let real = *self.q.last().unwrap();
        let could = if self.bag == 127 { 0 } else { self.bag } | 1 << real;
        let (mut sum, mut cost) = (0., 0.);
        for x in (0..7u8).filter(|x| could >> x & 1 != 0) {
            let mut r = self.clone();
            *r.q.last_mut().unwrap() = x;
            r.bag = could ^ 1 << x;
            if r.bag == 0 {
                r.bag = 127
            }
            let v = r.plan(p, net, 0.525).map_or(20., |x| x.0 as f64);
            sum += v;
            if x == real {
                cost = v
            }
        }
        (sum / could.count_ones() as f64, cost)
    }
}
/// One player, several judges on the same path. Rows dug and each judge's reading per stretch.
/// Only hidden draws are varied, so every surprise averages zero whatever the player does.
pub fn luck(player: (&Net, usize), judges: &[(&Net, usize, usize)], seed: u64, stretches: usize, span: usize, tries: usize) -> Vec<(u64, Vec<Reading>)> {
    let mut race = Race::new(seed);
    let mut p = Planner::new(player.1, player.1);
    let mut j: Vec<Planner> = judges.iter().map(|x| Planner::new(x.1, x.2)).collect();
    let mut dice = Race::new(!seed);
    let mut out = vec![];
    let mut owed = vec![0f64; judges.len()];
    for k in 0..=stretches {
        let (mut dug, mut read) = (0, vec![Reading::default(); judges.len()]);
        let start = owed.clone();
        for _ in 0..if k == 0 { 60 } else { span } {
            let Some((_, r, _)) = race.plan(&mut p, player.0, 0.525) else {
                race.reset();
                continue;
            };
            dug += r.dig as u64;
            let known = race.holes.len() - r.dig as usize;
            race.lock(&r);
            for ((read, owed), (p, net)) in read.iter_mut().zip(&mut owed).zip(j.iter_mut().zip(judges.iter().map(|x| x.0))) {
                let (mean, cost) = race.last_piece(p, net);
                read.pieces += mean - cost;
                *owed = cost;
                for _ in 0..if race.holes.len() > known { tries } else { 0 } {
                    let mut other = race.clone();
                    other.holes.truncate(known);
                    other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
                    other.garbage(race.holes.len());
                    read.garbage += (other.last_piece(p, net).0 - mean) / tries as f64;
                }
            }
        }
        for ((r, a), b) in read.iter_mut().zip(&start).zip(&owed) {
            r.drift = a - b
        }
        if k > 0 {
            out.push((dug, read))
        }
    }
    out
}

/// Reads the luck of reveals in real 100L games, for any player.
pub struct Judge {
    net: Net,
    p: Planner,
    dice: Race,
    tries: usize,
}
impl Judge {
    pub fn new(net: Net, width: usize, chance: usize, tries: usize, seed: u64) -> Self {
        Self { net, p: Planner::new(width, chance), dice: Race::new(seed), tries }
    }
    /// Expected minus actual cost, in rows, for the piece and the `new` garbage rows that this
    /// observation shows for the first time. Positive is lucky. None when the board cannot be read,
    /// which never depends on what was revealed.
    pub fn surprise(&mut self, o: &crate::decision::Observation, new: usize) -> Option<[f64; 2]> {
        let g = o.garbage_rows as usize;
        let race = Race::read(o)?;
        let (mean, cost) = race.last_piece(&mut self.p, &self.net);
        let mut garbage = 0.;
        for _ in 0..if new > 0 && new < g { self.tries } else { 0 } {
            let mut other = race.clone();
            other.holes.truncate(g - new);
            other.rng = (self.dice.roll(1 << 31) as u64) << 32 | self.dice.roll(1 << 31) as u64;
            other.garbage(g);
            garbage += (other.last_piece(&mut self.p, &self.net).0 - mean) / self.tries as f64;
        }
        Some([mean - cost, garbage])
    }
}

/// V2 Wide proposes, rollouts decide. Futures come from its own dice, never from the game.
pub struct Probe {
    engine: crate::decision::Engine,
    net: std::sync::Arc<Net>,
    crew: Vec<Planner>,
    dice: Race,
    plan: Plan2,
    /// V2 Wide plays alone once less garbage than this is left.
    until: u16,
    /// Locks tried, locks changed and rows expected from the changes.
    pub tried: u32,
    pub changed: u32,
    pub hoped: f64,
}
impl Probe {
    pub fn new(net: std::sync::Arc<Net>, plan: Plan2, until: u16, seed: u64, threads: usize) -> Self {
        let engine = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
        let crew = (0..threads).map(|_| Planner::new(plan.width, plan.width)).collect();
        Self { engine, net, crew, dice: Race::new(seed), plan, until, tried: 0, changed: 0, hoped: 0. }
    }
    pub fn decide(&mut self, o: &crate::decision::Observation) -> crate::decision::Decision {
        let first = self.engine.decide(o, None).unwrap();
        if o.remaining < self.until || self.plan.futures == 0 {
            return first;
        }
        let Some(race) = Race::read(o) else { return first };
        let order: Vec<Move> = self.engine.ranked().iter().take(self.plan.candidates).copied().collect();
        if order.len() < 2 {
            return first;
        }
        let roots: Vec<Root> = order.iter().map(|&m| race.result(&self.crew[0].geom, m)).collect();
        let base = (self.dice.roll(1 << 31) as u64) << 32 | self.dice.roll(1 << 31) as u64;
        let runs = race.rollouts_on(&roots, &mut self.crew, &self.net, &self.plan, |f| base ^ (f as u64 + 1).wrapping_mul(0x9fb21c651e98df25));
        self.tried += 1;
        // The rule fixed on the solved game: change only beyond one standard error.
        let n = self.plan.futures as f64;
        let mut best = (0., 0);
        for (i, run) in runs.iter().enumerate().skip(1) {
            let d: Vec<f64> = run.iter().zip(&runs[0]).map(|(a, b)| a - b).collect();
            let gain = d.iter().sum::<f64>() / n;
            let var = d.iter().map(|x| (x - gain).powi(2)).sum::<f64>() / (n - 1.);
            if gain > (var / n).sqrt() && gain > best.0 {
                best = (gain, i)
            }
        }
        if best.1 > 0 {
            if let Some(d) = self.engine.realize(o, order[best.1]) {
                self.changed += 1;
                self.hoped += best.0;
                return d;
            }
        }
        first
    }
}

/// One lock the rollouts would change, priced by both continuations at several distances.
pub struct Price {
    pub board: u64,
    pub rank: usize,
    /// Rows the selecting futures promised.
    pub hoped: f64,
    /// Mean paired gain in rows on fresh futures, with the value left added at every mark.
    pub narrow: [f64; 3],
    pub wide: [f64; 3],
}
pub const MARKS: [usize; 3] = [10, 20, 40];
impl Race {
    /// Rows dug plus minus the cost to go at every mark, when `next` plays on.
    fn marks(&self, r: &Root, s: u64, judge: &mut Planner, net: &Net, next: &mut impl FnMut(&Race) -> Option<Root>) -> [f64; 3] {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..self.clone() };
        let mut v = r.dig as u8 as f64;
        sim.lock(r);
        let mut out = [0.; 3];
        for left in 0..=MARKS[2] {
            if let Some(k) = MARKS.iter().position(|&m| m == left) {
                out[k] = v - sim.plan(judge, net, 0.525).map_or(20., |x| x.0 as f64);
            }
            if left == MARKS[2] {
                break;
            }
            let Some(r) = next(&sim) else {
                for (k, &m) in MARKS.iter().enumerate() {
                    if m > left {
                        out[k] = v - 20.
                    }
                }
                break;
            };
            v += r.dig as u8 as f64;
            sim.lock(&r);
        }
        out
    }
}
/// Walks an endless race with V2 Wide or with the rollout player and prices every changed lock.
/// Returns the prices, the boards tried and the player's own locks and rows.
pub fn price(net: &Net, seed: u64, x: &Plan2, own: bool, checks: [usize; 2]) -> (Vec<Price>, Tally) {
    let mut engine = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    let mut p = Planner::new(x.width, x.width);
    let mut q = Planner::new(x.width, x.width);
    let mut race = Race::new(seed);
    let mut out = vec![];
    let mut t = Tally { locks: 0, digs: 0, resets: 0 };
    let (mut wait, mut board) = (60, 0);
    let mut top = |race: &Race, geom: &Search, n: usize| -> Vec<Root> {
        if engine.decide(&race.observe(), None).is_err() {
            return vec![];
        }
        engine.ranked().iter().take(n).map(|&m| race.result(geom, m)).collect()
    };
    while board < x.boards {
        let mut roots = top(&race, &p.geom, x.candidates);
        let mut play = 0;
        if wait == 0 && roots.len() > 1 {
            // Separate dice for choosing and for either price.
            let dice = |k: u64, f: usize| seed.wrapping_mul(0xd1342543de82ef95) ^ (k << 56 | board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
            let runs = race.rollouts(&roots, &mut p, net, x, |f| dice(1, f));
            let n = x.futures as f64;
            let mut best = (0., 0);
            for (i, run) in runs.iter().enumerate().skip(1) {
                let d: Vec<f64> = run.iter().zip(&runs[0]).map(|(a, b)| a - b).collect();
                let gain = d.iter().sum::<f64>() / n;
                let var = d.iter().map(|x| (x - gain).powi(2)).sum::<f64>() / (n - 1.);
                if gain > (var / n).sqrt() && gain > best.0 {
                    best = (gain, i)
                }
            }
            if best.1 > 0 {
                let mut row = Price { board: seed << 32 | board, rank: best.1, hoped: best.0, narrow: [0.; 3], wide: [0.; 3] };
                for f in 0..checks[0] {
                    let mut next = |s: &Race| s.plan(&mut p, net, 0.525).map(|x| x.1);
                    let [a, b] = [0, best.1].map(|i| race.marks(&roots[i], dice(2, f), &mut q, net, &mut next));
                    for k in 0..3 {
                        row.narrow[k] += (b[k] - a[k]) / checks[0] as f64
                    }
                }
                for f in 0..checks[1] {
                    let mut next = |s: &Race| top(s, &p.geom, 1).pop();
                    let [a, b] = [0, best.1].map(|i| race.marks(&roots[i], dice(3, f), &mut q, net, &mut next));
                    for k in 0..3 {
                        row.wide[k] += (b[k] - a[k]) / checks[1] as f64
                    }
                }
                out.push(row);
                if own {
                    play = best.1
                }
            }
            board += 1;
            wait = if own { 1 } else { 6 };
        }
        wait = u64::saturating_sub(wait, 1);
        t.locks += 1;
        if roots.is_empty() {
            t.resets += 1;
            race.reset();
            wait = 60
        } else {
            let r = roots.swap_remove(play);
            t.digs += r.dig as u64;
            race.lock(&r)
        }
    }
    (out, t)
}

/// A board where rollouts see a large mistake of V2 Wide.
pub struct Autopsy {
    pub board: u64,
    /// Rows the selecting futures promised for the lock of the rollouts.
    pub hoped: f64,
    /// Ordinary rows, hand and queue, bag mask and hidden depth of every garbage hole.
    pub cap: u64,
    pub q: Vec<u8>,
    pub bag: u8,
    pub holes: Vec<u8>,
    /// Which distinct first lock every player picks. First V2 Wide, then the rollouts, then the variants.
    pub picks: Vec<usize>,
    /// For every distinct lock, the mean gain over V2 Wide's lock when V2 Wide plays on for half of
    /// the locks and for all of them, then the variance of the latter over futures.
    pub gain: Vec<[f64; 3]>,
}
/// Walks an endless race with V2 Wide, finds boards where rollouts promise at least `least` rows,
/// and asks every variant for its lock there. All locks are priced on the same fresh futures.
pub fn autopsy(net: &Net, seed: u64, x: &Plan2, least: f64, variants: &mut [crate::decision::Engine], checks: [usize; 2], threads: usize) -> (Vec<Autopsy>, Tally) {
    use crate::decision::{Engine, Strategy};
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    let mut crew: Vec<Planner> = (0..threads).map(|_| Planner::new(x.width, x.width)).collect();
    let mut hands: Vec<(Engine, Planner)> = (0..threads).map(|_| (Engine::new(Strategy::WideV2).unwrap(), Planner::new(x.width, x.width))).collect();
    fn top(e: &mut Engine, race: &Race, geom: &Search, n: usize) -> Vec<Root> {
        if e.decide(&race.observe(), None).is_err() {
            return vec![];
        }
        e.ranked().iter().take(n).map(|&m| race.result(geom, m)).collect()
    }
    let mut race = Race::new(seed);
    let mut out = vec![];
    let mut t = Tally { locks: 0, digs: 0, resets: 0 };
    let (mut wait, mut board) = (60, 0);
    while board < x.boards {
        let mut roots = top(&mut engine, &race, &crew[0].geom, x.candidates);
        if wait == 0 && roots.len() > 1 {
            let dice = |k: u64, f: usize| seed.wrapping_mul(0xd1342543de82ef95) ^ (k << 56 | board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
            let runs = race.rollouts_on(&roots, &mut crew, net, x, |f| dice(1, f));
            let n = x.futures as f64;
            let mut best = (0., 0);
            for (i, run) in runs.iter().enumerate().skip(1) {
                let d: Vec<f64> = run.iter().zip(&runs[0]).map(|(a, b)| a - b).collect();
                let gain = d.iter().sum::<f64>() / n;
                let var = d.iter().map(|x| (x - gain).powi(2)).sum::<f64>() / (n - 1.);
                if gain > (var / n).sqrt() && gain > best.0 {
                    best = (gain, i)
                }
            }
            if best.1 > 0 && best.0 >= least {
                let geom = &crew[0].geom;
                let mut all: Vec<Option<Root>> = vec![];
                let mut jobs: Vec<_> = variants.iter_mut().map(|e| (e, None)).collect();
                for some in jobs.chunks_mut(threads) {
                    std::thread::scope(|s| {
                        for (e, r) in some {
                            let race = &race;
                            s.spawn(move || *r = top(e, race, geom, 1).pop());
                        }
                    });
                }
                all.push(roots.first().map(|r| race.result(geom, r.mv)));
                all.push(Some(race.result(geom, roots[best.1].mv)));
                all.extend(jobs.into_iter().map(|j| j.1));
                let mut each: Vec<Root> = vec![];
                let picks = all.into_iter().map(|r| {
                    // A variant without an answer counts as the lock of V2 Wide.
                    let Some(r) = r else { return 0 };
                    each.iter().position(|e| (e.cap, e.hand, e.dig) == (r.cap, r.hand, r.dig)).unwrap_or_else(|| {
                        each.push(r);
                        each.len() - 1
                    })
                }).collect();
                let next = std::sync::atomic::AtomicUsize::new(0);
                let seen = std::sync::Mutex::new(vec![vec![]; checks[0]]);
                std::thread::scope(|s| {
                    let (next, seen, dice, race, each) = (&next, &seen, &dice, &race, &each);
                    for (e, p) in &mut hands {
                        s.spawn(move || loop {
                            let f = next.fetch_add(1, Relaxed);
                            if f >= checks[0] {
                                break;
                            }
                            let v: Vec<[f64; 2]> = each.iter().map(|r| race.played(r, dice(4, f), p, net, checks[1], &mut |s| top(e, s, geom, 1).pop())).collect();
                            seen.lock().unwrap()[f] = v;
                        });
                    }
                });
                let seen = seen.into_inner().unwrap();
                let m = checks[0] as f64;
                let gain = (0..each.len()).map(|i| {
                    let mean = |k: usize| seen.iter().map(|v| v[i][k] - v[0][k]).sum::<f64>() / m;
                    let all = mean(1);
                    [mean(0), all, seen.iter().map(|v| (v[i][1] - v[0][1] - all).powi(2)).sum::<f64>() / (m - 1.)]
                }).collect();
                out.push(Autopsy {
                    board,
                    hoped: best.0,
                    cap: race.cap,
                    q: race.q.clone(),
                    bag: race.bag,
                    holes: race.holes.iter().map(|h| h.trailing_zeros() as u8).collect(),
                    picks,
                    gain,
                });
            }
            board += 1;
            wait = 6;
        }
        wait = u64::saturating_sub(wait, 1);
        t.locks += 1;
        if roots.is_empty() {
            t.resets += 1;
            race.reset();
            wait = 60
        } else {
            let r = roots.swap_remove(0);
            t.digs += r.dig as u64;
            race.lock(&r)
        }
    }
    (out, t)
}
impl Race {
    /// Rows dug plus minus the cost to go, after half of the locks and after all of them.
    fn played(&self, r: &Root, s: u64, judge: &mut Planner, net: &Net, locks: usize, next: &mut impl FnMut(&Race) -> Option<Root>) -> [f64; 2] {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..self.clone() };
        let mut v = r.dig as u8 as f64;
        sim.lock(r);
        let mut out = [0.; 2];
        for left in 0..=locks {
            for (k, &at) in [locks / 2, locks].iter().enumerate() {
                if at == left {
                    out[k] = v - sim.plan(judge, net, 0.525).map_or(20., |x| x.0 as f64)
                }
            }
            if left == locks {
                break;
            }
            let Some(r) = next(&sim) else {
                if left < locks / 2 {
                    out[0] = v - 20.
                }
                out[1] = v - 20.;
                break;
            };
            v += r.dig as u8 as f64;
            sim.lock(&r);
        }
        out
    }
}

/// Calibrates mean and Cholesky inverse (L^-1) of noise_features() on real search final boards.
pub fn noise_calibrate(net: &Net, seed: u64, locks: usize) {
    let mut p = Planner::new(16, 0);
    let mut race = Race::new(seed);
    let mut rows: Vec<[f64; 6]> = vec![];
    for t in 0..locks {
        let Some((_, root, _)) = race.plan(&mut p, net, 0.525) else {
            race.reset();
            continue;
        };
        if t >= 60 {
            for (pos, _) in &p.ends {
                let mut h = [0u64; 4];
                h.iter_mut().zip(&race.holes[pos.digs as usize..]).for_each(|(dst, src)| *dst = *src);
                let n = h.iter().filter(|&&x| x != 0).count();
                let f = noise_features(pos.cap, &h[..n]);
                rows.push(std::array::from_fn(|i| f[i] as f64));
            }
        }
        race.lock(&root);
    }
    let n = rows.len() as f64;
    let mut mean = [0f64; 6];
    for r in &rows {
        for i in 0..6 {
            mean[i] += r[i];
        }
    }
    for m in &mut mean {
        *m /= n;
    }
    let mut cov = [[0f64; 6]; 6];
    for r in &rows {
        for i in 0..6 {
            let di = r[i] - mean[i];
            for j in 0..=i {
                cov[i][j] += di * (r[j] - mean[j]);
            }
        }
    }
    for i in 0..6 {
        for j in 0..=i {
            cov[i][j] /= n;
            cov[j][i] = cov[i][j];
        }
    }
    // Lower-triangular Cholesky decomposition: cov = L * L^T
    let mut l = [[0f64; 6]; 6];
    for i in 0..6 {
        for j in 0..=i {
            let mut s = cov[i][j];
            for k in 0..j {
                s -= l[i][k] * l[j][k];
            }
            l[i][j] = if i == j { s.max(1e-12).sqrt() } else { s / l[j][j] };
        }
    }
    // Invert lower-triangular L -> inv_l
    let mut inv_l = [[0f64; 6]; 6];
    for i in 0..6 {
        inv_l[i][i] = 1. / l[i][i];
        for j in 0..i {
            let mut s = 0.;
            for k in j..i {
                s += l[i][k] * inv_l[k][j];
            }
            inv_l[i][j] = -s / l[i][i];
        }
    }
    println!("calibrated on {} boards (seed {}, locks {})", rows.len(), seed, locks);
    print!("const FEAT_MEAN: [f64; 6] = [");
    for i in 0..6 {
        print!("{:.8}{}", mean[i], if i < 5 { ", " } else { "" });
    }
    println!("];");
    println!("const FEAT_INV_L: [[f64; 6]; 6] = [");
    for i in 0..6 {
        print!("    [");
        for j in 0..6 {
            print!("{:.8}{}", inv_l[i][j], if j < 5 { ", " } else { "" });
        }
        println!("],");
    }
    println!("];");
}

/// Audits empirical marginal mean, marginal SD, and within-decision sibling correlation of the active NOISE_MODE.
/// Uses NOISE=1.0 (or whatever NOISE is set to) on boards generated by a clean search (noise temporarily bypassed for trajectory?
/// Note: reads `noise(a, hand, h, false)` directly; set NOISE=1.0 to audit).
pub fn noise_audit(net: &Net, seed: u64, locks: usize) {
    let mut p = Planner::new(16, 0);
    let mut race = Race::new(seed);
    let mut all_e: Vec<f64> = vec![];
    let mut pair_sq_all = 0f64;
    let mut pair_n_all = 0u64;
    let mut pair_sq_dig = 0f64;
    let mut pair_n_dig = 0u64;
    for t in 0..locks {
        let Some((_, root, _)) = race.plan(&mut p, net, 0.525) else {
            race.reset();
            continue;
        };
        if t >= 60 {
            let cfg = noise_cfg();
            let mut group: Vec<(u8, f64)> = Vec::with_capacity(p.ends.len());
            for (pos, _) in &p.ends {
                let mut h = [0u64; 4];
                h.iter_mut().zip(&race.holes[pos.digs as usize..]).for_each(|(dst, src)| *dst = *src);
                let n = h.iter().filter(|&&x| x != 0).count();
                let e = noise_unit(cfg, pos.cap, pos.hand, &h[..n]) as f64;
                all_e.push(e);
                group.push((pos.digs, e));
            }
            for i in 0..group.len() {
                for j in (i + 1)..group.len() {
                    let d2 = (group[i].1 - group[j].1).powi(2);
                    pair_sq_all += d2;
                    pair_n_all += 1;
                    if group[i].0 == group[j].0 {
                        pair_sq_dig += d2;
                        pair_n_dig += 1;
                    }
                }
            }
        }
        race.lock(&root);
    }
    let n = all_e.len() as f64;
    let mean = all_e.iter().sum::<f64>() / n;
    let var = all_e.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / n;
    let sd = var.sqrt();
    let var_within_all = 0.5 * pair_sq_all / pair_n_all.max(1) as f64;
    let rho_all = 1. - var_within_all / var.max(1e-12);
    let var_within_dig = 0.5 * pair_sq_dig / pair_n_dig.max(1) as f64;
    let rho_dig = 1. - var_within_dig / var.max(1e-12);
    println!(
        "boards={} mean={:+.4} sd={:.4} within_sd_all={:.4} rho_all={:+.4} within_sd_same_dig={:.4} rho_same_dig={:+.4}",
        all_e.len(),
        mean,
        sd,
        var_within_all.sqrt(),
        rho_all,
        var_within_dig.sqrt(),
        rho_dig
    );
}

#[cfg(test)]
mod price_tests {
    use super::*;
    #[test]
    fn first_mark_is_the_rollout() {
        let net = &Net::new(false);
        let (mut p, mut q) = (Planner::new(32, 32), Planner::new(32, 32));
        let mut race = Race::new(7);
        let mut seen = 0;
        for k in 0..60 {
            let Some((_, r, _)) = race.plan(&mut p, net, 0.525) else {
                race.reset();
                continue;
            };
            if k % 6 == 5 {
                let roots: Vec<Root> = p.ranked.iter().take(3).map(|x| race.result(&q.geom, x.1)).collect();
                for s in 0..4 {
                    let a = race.future(&roots, &mut p, net, MARKS[0], s);
                    for (r, a) in roots.iter().zip(a) {
                        let mut next = |x: &Race| x.plan(&mut p, net, 0.525).map(|x| x.1);
                        assert_eq!(race.marks(r, s, &mut q, net, &mut next)[0], a);
                        seen += 1
                    }
                }
            }
            race.lock(&r)
        }
        assert!(seen > 50)
    }
}
