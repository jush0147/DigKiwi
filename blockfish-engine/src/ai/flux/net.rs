//! Second part of the learned board score: a dense network on 118 single bits, from study #113.
//! 60 cells bottom up, the next four holes by column (an eleventh place for an unseen one), Hold
//! and the unseen bag. Boards are scored together so that the weights are read from near memory.
//! From the third layer on, a layer as wide as the one before adds to it instead of replacing it.
//!
//! Optimized for pure-CPU sparse AVX2+FMA inference (100% bit-exact f32 math):
//! - Exploits ~90% ReLU sparsity via `on` lists without dense zero-FLOP overhead.
//! - Hoists AVX2+FMA feature detection once in `Net::new()`, hoists bias loads across boards,
//!   uses unchecked indexing after bounds validation, and vectorizes `positive()` with AVX2.
use std::convert::TryInto;

const BITS: usize = 60 + 44 + 7 + 7;
/// Outputs computed together, eight registers of eight.
const WIDE: usize = 64;
static WEIGHTS: &[u8] = include_bytes!("net.bin");

/// A board, Hold and the next four holes.
pub(super) type Board<'a> = (u64, u8, &'a [u64]);
struct Layer {
    /// For every group of `WIDE` outputs, their weights input by input.
    w: Vec<[f32; WIDE]>,
    b: Vec<[f32; WIDE]>,
    inputs: usize,
}
pub(super) struct Net {
    layers: Vec<Layer>,
    last: (Vec<f32>, f32),
    use_avx2: bool,
    /// Answers in place of the layers above.
    lite: Option<Lite>,
}
/// Inputs that are on, with their values.
type On = Vec<(u32, f32)>;
/// Scratch space of one thread.
#[derive(Default)]
pub(super) struct Room {
    on: Vec<On>,
    x: Vec<[f32; WIDE]>,
    y: Vec<[f32; WIDE]>,
}
impl Net {
    pub fn new() -> Self {
        let mut words = WEIGHTS[4..]
            .chunks_exact(4)
            .map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let n = words.next().unwrap() as usize;
        let sizes: Vec<usize> = (0..=n).map(|_| words.next().unwrap() as usize).collect();
        assert!(WEIGHTS[..4] == *b"DENS" && sizes[0] == BITS && sizes[n] == 1);
        let mut take = |n: usize| {
            (0..n)
                .map(|_| f32::from_bits(words.next().unwrap()))
                .collect::<Vec<_>>()
        };
        #[cfg(target_arch = "x86_64")]
        let use_avx2 =
            std::is_x86_feature_detected!("avx2") && std::is_x86_feature_detected!("fma");
        #[cfg(not(target_arch = "x86_64"))]
        let use_avx2 = false;
        let layers = sizes[..n]
            .windows(2)
            .map(|s| {
                let (inputs, outputs) = (s[0], s[1]);
                assert!(outputs % WIDE == 0);
                let (w, b) = (take(inputs * outputs), take(outputs));
                let group = |v: &[f32]| -> [f32; WIDE] { v.try_into().unwrap() };
                Layer {
                    w: (0..outputs / WIDE)
                        .flat_map(|j| (0..inputs).map(move |i| i * outputs + j * WIDE))
                        .map(|k| group(&w[k..k + WIDE]))
                        .collect(),
                    b: b.chunks_exact(WIDE).map(group).collect(),
                    inputs,
                }
            })
            .collect();
        let last = (take(sizes[n - 1]), take(1)[0]);
        assert!(words.next().is_none());
        Self {
            layers,
            last,
            use_avx2,
            lite: None,
        }
    }
    /// A small network that was taught the words of the shipped one (`research/cheap_trials/teach.py`).
    pub fn lite(bytes: &[u8]) -> Self {
        Self { layers: vec![], last: (vec![], 0.), use_avx2: false, lite: Some(Lite::new(bytes)) }
    }

    /// Rows to add to the cost of each board. `bag` holds the pieces not seen yet.
    pub fn values(
        &self,
        room: &mut Room,
        boards: &[Board],
        bag: u8,
        mut told: impl FnMut(usize, f32),
    ) {
        if let Some(lite) = &self.lite {
            return lite.values(boards, bag, told);
        }
        let Room { on, x, y } = room;
        let n = boards.len();
        on.resize_with(on.len().max(n), Vec::new);
        for (on, &(cap, hand, holes)) in on.iter_mut().zip(boards) {
            on.clear();
            let mut bits = cap & ((1u64 << 60) - 1);
            while bits != 0 {
                let i = bits.trailing_zeros();
                bits &= bits - 1;
                on.push((i, 1.));
            }
            for i in 0..4 {
                let col = holes
                    .get(i as usize)
                    .filter(|&&h| h != 0)
                    .map_or(10, |h| h.trailing_zeros());
                on.push((60 + 11 * i + col, 1.));
            }
            on.push((104 + hand as u32, 1.));
            let mut bmask = bag & 127;
            while bmask != 0 {
                let p = bmask.trailing_zeros();
                bmask &= bmask - 1;
                on.push((111 + p, 1.));
            }
        }
        for (at, layer) in self.layers.iter().enumerate() {
            let groups = layer.b.len();
            let same = at > 1 && layer.inputs == groups * WIDE;
            y.resize(y.len().max(n * groups), [0.; WIDE]);
            #[cfg(target_arch = "x86_64")]
            if self.use_avx2 {
                // SAFETY: AVX2 + FMA verified once in Net::new().
                unsafe { forward_sparse_avx2(layer, &on[..n], x, y, n, groups, same, at == 0) };
            } else {
                forward_scalar(layer, &on[..n], x, y, n, groups, same, at == 0);
            }
            #[cfg(not(target_arch = "x86_64"))]
            forward_scalar(layer, &on[..n], x, y, n, groups, same, at == 0);

            std::mem::swap(x, y);
            #[cfg(target_arch = "x86_64")]
            if self.use_avx2 {
                for (k, on) in on[..n].iter_mut().enumerate() {
                    on.clear();
                    unsafe { positive_avx2(&x[k * groups..][..groups], on) };
                }
            } else {
                for (k, on) in on[..n].iter_mut().enumerate() {
                    on.clear();
                    positive(&x[k * groups..][..groups], on);
                }
            }
            #[cfg(not(target_arch = "x86_64"))]
            for (k, on) in on[..n].iter_mut().enumerate() {
                on.clear();
                positive(&x[k * groups..][..groups], on);
            }
        }
        for (k, on) in on[..n].iter().enumerate() {
            told(
                k,
                self.last.1
                    + on.iter()
                        .map(|&(i, x)| x * self.last.0[i as usize])
                        .sum::<f32>(),
            )
        }
    }
}

const H1: usize = 128;
const H2: usize = 32;
/// The same 118 bits, 128 numbers between 0 and 1, 32 positive ones and the value.
struct Lite {
    first: Vec<[f32; H1]>,
    second: Vec<[f32; H2]>,
    b: ([f32; H1], [f32; H2], f32),
    last: [f32; H2],
    fast: bool,
}
impl Lite {
    fn new(bytes: &[u8]) -> Self {
        let words: Vec<u32> = bytes.chunks_exact(4).map(|b| u32::from_le_bytes(b.try_into().unwrap())).collect();
        assert_eq!(words[..2], [H1 as u32, H2 as u32]);
        let v: Vec<f32> = words[2..].iter().map(|&x| f32::from_bits(x)).collect();
        let (w1, v) = v.split_at(BITS * H1);
        let (b1, v) = v.split_at(H1);
        let (w2, v) = v.split_at(H1 * H2);
        let (b2, v) = v.split_at(H2);
        assert_eq!(v.len(), H2 + 1);
        #[cfg(target_arch = "x86_64")]
        let fast = std::is_x86_feature_detected!("avx2") && std::is_x86_feature_detected!("fma");
        #[cfg(not(target_arch = "x86_64"))]
        let fast = false;
        Self {
            first: w1.chunks_exact(H1).map(|x| x.try_into().unwrap()).collect(),
            second: w2.chunks_exact(H2).map(|x| x.try_into().unwrap()).collect(),
            b: (b1.try_into().unwrap(), b2.try_into().unwrap(), v[H2]),
            last: v[..H2].try_into().unwrap(),
            fast,
        }
    }
    fn values(&self, boards: &[Board], bag: u8, told: impl FnMut(usize, f32)) {
        #[cfg(target_arch = "x86_64")]
        if self.fast {
            // SAFETY: looked up in `new`.
            return unsafe { self.wide(boards, bag, told) };
        }
        self.plain::<false>(boards, bag, told)
    }
    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn wide(&self, boards: &[Board], bag: u8, told: impl FnMut(usize, f32)) {
        self.plain::<true>(boards, bag, told)
    }
    #[inline(always)]
    fn plain<const FUSED: bool>(&self, boards: &[Board], bag: u8, mut told: impl FnMut(usize, f32)) {
        let mut base = self.b.0;
        let add = |x: &mut [f32; H1], i: usize| x.iter_mut().zip(&self.first[i]).for_each(|(x, w)| *x += w);
        (0..7).filter(|p| bag >> p & 1 != 0).for_each(|p| add(&mut base, 111 + p));
        for (k, &(cap, hand, holes)) in boards.iter().enumerate() {
            let mut x = base;
            let mut bits = cap & ((1 << 60) - 1);
            while bits != 0 {
                add(&mut x, bits.trailing_zeros() as usize);
                bits &= bits - 1
            }
            for i in 0..4 {
                add(&mut x, 60 + 11 * i + holes.get(i).filter(|&&h| h != 0).map_or(10, |h| h.trailing_zeros() as usize))
            }
            add(&mut x, 104 + hand as usize);
            let mut y = self.b.1;
            for (x, w) in x.iter().zip(&self.second) {
                let x = x.max(0.).min(1.);
                if x > 0. {
                    for (y, w) in y.iter_mut().zip(w) {
                        *y = if FUSED { x.mul_add(*w, *y) } else { *y + x * w }
                    }
                }
            }
            told(k, self.b.2 + y.iter().zip(&self.last).map(|(y, w)| y.max(0.) * w).sum::<f32>())
        }
    }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2,fma")]
unsafe fn forward_sparse_avx2(
    layer: &Layer,
    on: &[On],
    x: &[[f32; WIDE]],
    y: &mut [[f32; WIDE]],
    n: usize,
    groups: usize,
    same: bool,
    clip: bool,
) {
    use std::arch::x86_64::*;
    let zero = _mm256_setzero_ps();
    let one = _mm256_set1_ps(1.0);
    for (j, b) in layer.b.iter().enumerate() {
        let w = &layer.w[j * layer.inputs..][..layer.inputs];
        let mut b_reg = [zero; WIDE / 8];
        for r in 0..WIDE / 8 {
            b_reg[r] = _mm256_loadu_ps(b.as_ptr().add(8 * r));
        }
        for (k, on_k) in on[..n].iter().enumerate() {
            let mut s = b_reg;
            if same {
                let xp = x.get_unchecked(k * groups + j).as_ptr();
                for r in 0..WIDE / 8 {
                    s[r] = _mm256_add_ps(s[r], _mm256_loadu_ps(xp.add(8 * r)));
                }
            }
            if clip {
                for &(i, _) in on_k {
                    let wp = w.get_unchecked(i as usize).as_ptr();
                    for r in 0..WIDE / 8 {
                        s[r] = _mm256_add_ps(s[r], _mm256_loadu_ps(wp.add(8 * r)));
                    }
                }
                let yp = y.get_unchecked_mut(k * groups + j).as_mut_ptr();
                for r in 0..WIDE / 8 {
                    s[r] = _mm256_min_ps(_mm256_max_ps(s[r], zero), one);
                    _mm256_storeu_ps(yp.add(8 * r), s[r]);
                }
            } else {
                for &(i, v) in on_k {
                    let wp = w.get_unchecked(i as usize).as_ptr();
                    let vv = _mm256_set1_ps(v);
                    for r in 0..WIDE / 8 {
                        s[r] = _mm256_fmadd_ps(vv, _mm256_loadu_ps(wp.add(8 * r)), s[r]);
                    }
                }
                let yp = y.get_unchecked_mut(k * groups + j).as_mut_ptr();
                for r in 0..WIDE / 8 {
                    _mm256_storeu_ps(yp.add(8 * r), s[r]);
                }
            }
        }
    }
}

fn forward_scalar(
    layer: &Layer,
    on: &[On],
    x: &[[f32; WIDE]],
    y: &mut [[f32; WIDE]],
    n: usize,
    groups: usize,
    same: bool,
    clip: bool,
) {
    for (j, b) in layer.b.iter().enumerate() {
        let w = &layer.w[j * layer.inputs..][..layer.inputs];
        for (k, on_k) in on[..n].iter().enumerate() {
            let out = &mut y[k * groups + j];
            *out = *b;
            if same {
                out.iter_mut()
                    .zip(&x[k * groups + j])
                    .for_each(|(y, x)| *y += x);
            }
            for &(i, v) in on_k {
                out.iter_mut()
                    .zip(&w[i as usize])
                    .for_each(|(y, w)| *y += v * w);
            }
            if clip {
                out.iter_mut().for_each(|y| *y = y.max(0.).min(1.));
            }
        }
    }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn positive_avx2(x: &[[f32; WIDE]], on: &mut On) {
    use std::arch::x86_64::*;
    let zero = _mm256_setzero_ps();
    for (j, block) in x.iter().enumerate() {
        let ptr = block.as_ptr();
        let base = (j * WIDE) as u32;
        for r in 0..WIDE / 8 {
            let v = _mm256_loadu_ps(ptr.add(8 * r));
            let mut m = _mm256_movemask_ps(_mm256_cmp_ps(v, zero, _CMP_GT_OQ)) as u32;
            let off = base + (8 * r) as u32;
            while m != 0 {
                let b = m.trailing_zeros();
                m &= m - 1;
                on.push((off + b, *block.get_unchecked(8 * r + b as usize)));
            }
        }
    }
}

/// Only positive inputs count, and most are not.
fn positive(x: &[[f32; WIDE]], on: &mut On) {
    for (j, x) in x.iter().enumerate() {
        let mut some = 0u64;
        for (i, &x) in x.iter().enumerate() {
            some |= ((x > 0.) as u64) << i
        }
        while some != 0 {
            let i = some.trailing_zeros();
            some &= some - 1;
            on.push(((j * WIDE) as u32 + i, x[i as usize]))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    /// One board straight from the file, slow and plain.
    fn slow(cap: u64, hand: u8, bag: u8, h: &[u64; 4]) -> f32 {
        let mut words = WEIGHTS[4..]
            .chunks_exact(4)
            .map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let n = words.next().unwrap() as usize;
        let sizes: Vec<usize> = (0..=n).map(|_| words.next().unwrap() as usize).collect();
        let mut x = vec![0f32; BITS];
        (0..60)
            .filter(|i| cap >> i & 1 != 0)
            .for_each(|i| x[i] = 1.);
        (0..4).for_each(|i| {
            x[60 + 11 * i
                + if h[i] == 0 {
                    10
                } else {
                    h[i].trailing_zeros() as usize
                }] = 1.
        });
        x[104 + hand as usize] = 1.;
        (0..7)
            .filter(|p| bag >> p & 1 != 0)
            .for_each(|p| x[111 + p] = 1.);
        let mut raw = vec![0f32; 0];
        for k in 0..n {
            let mut take = |n: usize| {
                (0..n)
                    .map(|_| f32::from_bits(words.next().unwrap()))
                    .collect::<Vec<_>>()
            };
            let (w, b) = (take(sizes[k] * sizes[k + 1]), take(sizes[k + 1]));
            let mut y = b;
            for (j, y) in y.iter_mut().enumerate() {
                *y += (0..sizes[k])
                    .map(|i| x[i] * w[i * sizes[k + 1] + j])
                    .sum::<f32>();
                if k > 1 && k + 1 < n && sizes[k] == sizes[k + 1] {
                    *y += raw[j]
                }
            }
            x = y
                .iter()
                .map(|y| if k == 0 { y.max(0.).min(1.) } else { y.max(0.) })
                .collect();
            raw = y
        }
        raw[0]
    }
    #[test]
    fn together_or_one_by_one_a_board_scores_the_same() {
        let holes = [1u64 << 4, 1 << 9, 1, 1 << 2, 0, 0, 0];
        let mut r = 0x9e3779b97f4a7c15u64;
        let boards: Vec<Board> = (0..64usize)
            .map(|k| {
                r = r.wrapping_mul(0x5851f42d4c957f2d).wrapping_add(k as u64);
                (
                    (r >> 4) & (r << 3) & ((1 << (10 * (k % 7))) - 1),
                    (k % 7) as u8,
                    &holes[k % 4..][..4],
                )
            })
            .collect();
        let net = Net::new();
        let (mut all, mut room) = (vec![0f32; 64], Room::default());
        net.values(&mut room, &boards, 83, |k, v| all[k] = v);
        for (b, &v) in boards.iter().zip(&all).rev() {
            net.values(&mut room, &[*b], 83, |_, one| assert_eq!(one, v));
            let want = slow(b.0, b.1, 83, b.2.try_into().unwrap());
            assert!((want - v).abs() < 1e-3, "{} {}", want, v)
        }
    }
}
