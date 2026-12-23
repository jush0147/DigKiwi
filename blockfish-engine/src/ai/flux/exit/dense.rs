//! A dense network on single bits: 60 cells bottom up, the next four holes by column (an eleventh
//! place for an unseen one), Hold and the unseen bag. Trained by `research/legal_limit/nn/train.py`.
const BITS: usize = 60 + 44 + 7 + 7;

pub struct Dense {
    /// Weights input by input, then biases, then the number of outputs.
    layers: Vec<(Vec<f32>, Vec<f32>, usize)>,
}
/// Room for the widest layer.
const MOST: usize = 4096;

#[inline(always)]
fn axpy(y: &mut [f32], x: &[f32], k: f32) {
    for (y, x) in y.iter_mut().zip(x) {
        *y += k * x
    }
}
impl Dense {
    pub fn read(path: &str) -> Self {
        let v = std::fs::read(path).unwrap();
        assert_eq!(&v[..4], b"DENS");
        let mut words = v[4..].chunks_exact(4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let n = words.next().unwrap() as usize;
        let sizes: Vec<usize> = (0..=n).map(|_| words.next().unwrap() as usize).collect();
        assert!(sizes[0] == BITS && sizes[n] == 1 && sizes.iter().all(|&s| s <= MOST));
        let layers = sizes.windows(2).map(|s| {
            let mut take = |n: usize| (0..n).map(|_| f32::from_bits(words.next().unwrap())).collect::<Vec<_>>();
            (take(s[0] * s[1]), take(s[1]), s[1])
        }).collect();
        assert!(words.next().is_none());
        Self { layers }
    }
    /// Rows to add to the value of a board.
    pub fn value(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        #[cfg(target_arch = "x86_64")]
        if std::is_x86_feature_detected!("avx2") && std::is_x86_feature_detected!("fma") {
            return unsafe { self.fast(a, hand, bag, h) };
        }
        self.pass(a, hand, bag, h)
    }
    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn fast(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        self.pass(a, hand, bag, h)
    }
    #[inline(always)]
    fn pass(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let (w, b, n) = &self.layers[0];
        let mut x = [0f32; MOST];
        x[..*n].copy_from_slice(b);
        let mut on = |i: usize| {
            for (x, w) in x[..*n].iter_mut().zip(&w[i * n..][..*n]) {
                *x += w
            }
        };
        let mut left = a;
        while left != 0 {
            on(left.trailing_zeros() as usize);
            left &= left - 1
        }
        for i in 0..4 {
            let c = h.get(i).filter(|&&x| x != 0).map_or(10, |x| x.trailing_zeros() as usize);
            on(60 + 11 * i + c)
        }
        on(104 + hand as usize);
        for p in (0..7).filter(|p| bag >> p & 1 != 0) {
            on(111 + p)
        }
        for x in &mut x[..*n] {
            *x = x.max(0.).min(1.)
        }
        for (k, (w, b, m)) in self.layers[1..].iter().enumerate() {
            let mut y = [0f32; MOST];
            y[..*m].copy_from_slice(b);
            for (x, w) in x[..self.layers[k].2].iter().zip(w.chunks_exact(*m)) {
                if *x > 0. {
                    axpy(&mut y[..*m], w, *x)
                }
            }
            x = y
        }
        x[0]
    }
}
