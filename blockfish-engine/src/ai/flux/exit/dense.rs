//! A dense network on single bits: 60 cells bottom up, the next four holes by column (an eleventh
//! place for an unseen one), Hold and the unseen bag. Trained by `research/legal_limit/nn/train.py`.
//! A network may see less, to learn what matters: a file that starts with `SHA` and a digit reads
//! column heights only and that many holes, `CEL` and a digit the cells and that many holes.
//! `COV` is `SHA` that also learns which columns cover an empty cell: their lowest cell reads as empty.
//! In small letters, `sha2` and so on, the network gives the whole value of a board instead of what to
//! add, so nothing it may not see can slip in through the hand-made score.
//! Past the first layer, a layer as wide as the one before adds to it instead of replacing it.
const BITS: usize = 60 + 44 + 7 + 7;

pub struct Dense {
    /// Weights input by input, then biases, then the number of outputs.
    layers: Vec<(Vec<f32>, Vec<f32>, usize)>,
    /// Every cell under the top of its column reads as filled.
    heights: bool,
    /// Except the lowest cell of a column that covers an empty one.
    covers: bool,
    /// Holes it may read.
    seen: usize,
    /// Gives the whole value of a board, not what to add to it.
    pub(super) whole: bool,
}
/// Room for the widest layer.
const MOST: usize = 4096;

const BLOCK: usize = 32;
thread_local! {
    static ROOM: std::cell::RefCell<(Vec<f32>, Vec<f32>)> = std::cell::RefCell::new((vec![0.; MOST], vec![0.; MOST]));
}
impl Dense {
    pub fn read(path: &str) -> Self {
        let v = std::fs::read(path).unwrap();
        let whole = v[..3].iter().all(|x| x.is_ascii_lowercase());
        let (heights, seen) = match (&v[..3].to_ascii_uppercase()[..], v[3]) {
            (b"DEN", b'S') => (false, 4),
            (b"SHA", n @ b'0'..=b'4') => (true, (n - b'0') as usize),
            (b"COV", n @ b'0'..=b'4') => (true, (n - b'0') as usize),
            (b"CEL", n @ b'0'..=b'4') => (false, (n - b'0') as usize),
            _ => panic!("not a dense network: {}", path),
        };
        let mut words = v[4..].chunks_exact(4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let n = words.next().unwrap() as usize;
        let sizes: Vec<usize> = (0..=n).map(|_| words.next().unwrap() as usize).collect();
        assert!(sizes[0] == BITS && sizes[n] == 1 && sizes[1..n].iter().all(|&s| s <= MOST && s % BLOCK == 0));
        let layers = sizes.windows(2).map(|s| {
            let mut take = |n: usize| (0..n).map(|_| f32::from_bits(words.next().unwrap())).collect::<Vec<_>>();
            (take(s[0] * s[1]), take(s[1]), s[1])
        }).collect();
        assert!(words.next().is_none());
        Self { layers, heights, covers: v[..3].eq_ignore_ascii_case(b"COV"), seen, whole }
    }
    /// Rows to add to the value of a board.
    pub fn value(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        ROOM.with(|room| {
            let (x, y) = &mut *room.borrow_mut();
            #[cfg(target_arch = "x86_64")]
            if std::is_x86_feature_detected!("avx2") && std::is_x86_feature_detected!("fma") {
                return unsafe { self.fast(x, y, a, hand, bag, h) };
            }
            self.pass(x, y, a, hand, bag, h)
        })
    }
    /// The board as the net sees it. Boards that look alike to it give the same one.
    #[inline(always)]
    pub(super) fn face(&self, a: u64) -> u64 {
        let mut left = a;
        if self.heights {
            for k in [10, 20, 40] {
                left |= left >> k
            }
            if self.covers {
                let mut under = left & !a;
                for k in [10, 20, 40] {
                    under |= under >> k
                }
                left &= !(under & 1023)
            }
        }
        left
    }
    /// The inputs that are on.
    #[inline(always)]
    fn read_bits(&self, a: u64, hand: u8, bag: u8, h: &[u64], on: &mut [usize; 80]) -> usize {
        let mut n = 0;
        let mut put = |i: usize| {
            on[n] = i;
            n += 1
        };
        let mut left = self.face(a);
        while left != 0 {
            put(left.trailing_zeros() as usize);
            left &= left - 1
        }
        for i in 0..4 {
            put(60 + 11 * i + h.get(i).filter(|&&x| x != 0 && i < self.seen).map_or(10, |x| x.trailing_zeros() as usize))
        }
        put(104 + hand as usize);
        for p in (0..7).filter(|p| bag >> p & 1 != 0) {
            put(111 + p)
        }
        n
    }
    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn fast(&self, x: &mut Vec<f32>, y: &mut Vec<f32>, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        use std::arch::x86_64::*;
        let mut on = [0usize; 80];
        let n = self.read_bits(a, hand, bag, h, &mut on);
        let (w, b, width) = &self.layers[0];
        let (zero, one) = (_mm256_setzero_ps(), _mm256_set1_ps(1.));
        // A block of outputs stays in registers while all inputs are added.
        assert!(*width <= x.len() && b.len() == *width && w.len() == width * BITS && width % BLOCK == 0);
        for j in (0..*width).step_by(BLOCK) {
            let mut s = [zero; 4];
            for k in 0..4 {
                s[k] = _mm256_loadu_ps(b.as_ptr().add(j + 8 * k))
            }
            for &i in &on[..n] {
                let row = w.as_ptr().add(i * width + j);
                for k in 0..4 {
                    s[k] = _mm256_add_ps(s[k], _mm256_loadu_ps(row.add(8 * k)))
                }
            }
            for k in 0..4 {
                _mm256_storeu_ps(x.as_mut_ptr().add(j + 8 * k), _mm256_min_ps(_mm256_max_ps(s[k], zero), one))
            }
        }
        let mut have = *width;
        let mut some = [0u32; MOST];
        for (at, (w, b, m)) in self.layers.iter().enumerate().skip(1) {
            assert!(w.len() == have * m && b.len() == *m && have <= x.len() && *m <= y.len());
            if *m == 1 {
                return b[0] + x[..have].iter().zip(w).map(|(x, w)| x.max(0.) * w).sum::<f32>();
            }
            assert!(m % BLOCK == 0);
            // Only positive inputs count, and most are not.
            let skip = at > 1 && have == *m;
            let mut n = 0;
            for i in (0..have).step_by(8) {
                let mut on = _mm256_movemask_ps(_mm256_cmp_ps::<_CMP_GT_OQ>(_mm256_loadu_ps(x.as_ptr().add(i)), zero));
                while on != 0 {
                    *some.get_unchecked_mut(n) = i as u32 + on.trailing_zeros();
                    n += 1;
                    on &= on - 1
                }
            }
            for j in (0..*m).step_by(BLOCK) {
                let mut s = [zero; 4];
                for k in 0..4 {
                    s[k] = _mm256_loadu_ps(b.as_ptr().add(j + 8 * k));
                    if skip {
                        s[k] = _mm256_add_ps(s[k], _mm256_loadu_ps(x.as_ptr().add(j + 8 * k)))
                    }
                }
                for &i in &some[..n] {
                    let v = _mm256_set1_ps(*x.as_ptr().add(i as usize));
                    let col = w.as_ptr().add(i as usize * m + j);
                    for k in 0..4 {
                        s[k] = _mm256_fmadd_ps(v, _mm256_loadu_ps(col.add(8 * k)), s[k])
                    }
                }
                for k in 0..4 {
                    _mm256_storeu_ps(y.as_mut_ptr().add(j + 8 * k), s[k])
                }
            }
            std::mem::swap(x, y);
            have = *m
        }
        unreachable!()
    }
    fn pass(&self, x: &mut Vec<f32>, y: &mut Vec<f32>, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let mut on = [0usize; 80];
        let n = self.read_bits(a, hand, bag, h, &mut on);
        let (w, b, width) = &self.layers[0];
        for j in 0..*width {
            x[j] = (b[j] + on[..n].iter().map(|i| w[i * width + j]).sum::<f32>()).max(0.).min(1.)
        }
        let mut have = *width;
        for (at, (w, b, m)) in self.layers.iter().enumerate().skip(1) {
            for j in 0..*m {
                y[j] = b[j] + (0..have).map(|i| x[i].max(0.) * w[i * m + j]).sum::<f32>();
                if at > 1 && have == *m {
                    y[j] += x[j]
                }
            }
            std::mem::swap(x, y);
            have = *m
        }
        x[0]
    }
}
#[cfg(test)]
mod tests {
    /// Slow and plain, to check the fast version.
    #[test]
    fn matches_the_definition() {
        let path = std::env::temp_dir().join(format!("dense-{}.bin", std::process::id()));
        let sizes = [super::BITS, 64, 32, 32, 32, 1];
        let mut r = 1u32;
        let mut noise = || {
            r = r.wrapping_mul(1664525).wrapping_add(1013904223);
            (r >> 8) as f32 / (1 << 24) as f32 - 0.45
        };
        let layers: Vec<(Vec<f32>, Vec<f32>)> = sizes.windows(2).map(|s| ((0..s[0] * s[1]).map(|_| noise()).collect(), (0..s[1]).map(|_| noise()).collect())).collect();
        let mut file = b"DENS".to_vec();
        for x in [5].iter().chain(&sizes) {
            file.extend((*x as u32).to_le_bytes())
        }
        file.extend(layers.iter().flat_map(|(w, b)| w.iter().chain(b)).flat_map(|x| x.to_le_bytes()));
        std::fs::write(&path, file).unwrap();
        let net = super::Dense::read(path.to_str().unwrap());
        std::fs::remove_file(path).unwrap();
        let (cap, hand, bag, holes) = (0x3f0_1234_5678u64, 3u8, 0b1010011u8, [1u64 << 4, 1 << 9, 1]);
        let mut x = vec![0f32; super::BITS];
        (0..60).filter(|i| cap >> i & 1 != 0).for_each(|i| x[i] = 1.);
        for i in [60 + 4, 71 + 9, 82, 93 + 10, 104 + 3, 111, 112, 115, 117] {
            x[i] = 1.
        }
        let mut raw = vec![];
        for (k, (w, b)) in layers.iter().enumerate() {
            let m = b.len();
            let y: Vec<f32> = (0..m).map(|j| b[j] + x.iter().enumerate().map(|(i, x)| x * w[i * m + j]).sum::<f32>()).collect();
            let old = std::mem::replace(&mut raw, y);
            if k > 1 && old.len() == m {
                raw.iter_mut().zip(old).for_each(|(y, x)| *y += x)
            }
            x = raw.iter().map(|&v| if k == 0 { v.max(0.).min(1.) } else if k < 4 { v.max(0.) } else { v }).collect()
        }
        let got = net.value(cap, hand, bag, &holes);
        assert!((got - x[0]).abs() < 1e-3 * x[0].abs().max(1.), "{got} {}", x[0]);
        let slow = net.pass(&mut vec![0.; 64], &mut vec![0.; 64], cap, hand, bag, &holes);
        assert!((slow - x[0]).abs() < 1e-3 * x[0].abs().max(1.), "{slow} {}", x[0]);
    }
}
