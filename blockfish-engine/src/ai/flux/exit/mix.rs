//! A small network on top of the pattern tables: every pattern carries a short vector instead of
//! one number, and two thin layers combine their sum. Trained by many threads without locks.
use std::cell::UnsafeCell;

/// Length of a pattern's vector, and width of the hidden layer.
pub const D: usize = 32;
const H: usize = 32;
const DENSE: usize = D * H + H + H + 1 + D;

pub struct Mix {
    w: UnsafeCell<Vec<f32>>,
    /// Sums of squared gradients, for step sizes that suit rare patterns.
    g: UnsafeCell<Vec<f32>>,
    pub rows: usize,
}
// Racy by design: concurrent updates may lose a little of each other, as in Hogwild.
unsafe impl Sync for Mix {}

struct Pass {
    sum: [f32; D],
    hid: [f32; H],
    out: f32,
}
impl Mix {
    pub fn new(rows: usize, train: bool) -> Self {
        let n = rows * D + DENSE;
        let mut x = 0x9e3779b97f4a7c15u64;
        let mut noise = move || {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            (x >> 40) as f32 / (1u64 << 23) as f32 - 1.
        };
        let mut w = vec![0f32; n];
        for (i, v) in w.iter_mut().enumerate() {
            // Vectors start near zero, the layers at the usual scale, the output at zero.
            *v = if i < rows * D { 0.02 * noise() } else if i < rows * D + D * H { 0.25 * noise() } else { 0. }
        }
        Self { w: UnsafeCell::new(w), g: UnsafeCell::new(if train { vec![1e-2; n] } else { vec![] }), rows }
    }
    /// Weights of a net with so many patterns.
    pub fn size(rows: usize) -> usize {
        rows * D + DENSE
    }
    pub fn len(&self) -> usize {
        Self::size(self.rows)
    }
    pub fn weights(&self) -> &[f32] {
        unsafe { &*self.w.get() }
    }
    pub fn set(&self, v: impl Iterator<Item = f32>) {
        for (a, b) in unsafe { &mut *self.w.get() }.iter_mut().zip(v) {
            *a = b
        }
    }
    #[inline(always)]
    fn pass(&self, ids: &[usize]) -> Pass {
        let w = self.weights();
        let mut p = Pass { sum: [0.; D], hid: [0.; H], out: 0. };
        for &i in ids {
            let row = &w[i * D..][..D];
            for (a, b) in p.sum.iter_mut().zip(row) {
                *a += b
            }
        }
        let dense = &w[self.rows * D..];
        let (l1, dense) = dense.split_at(D * H);
        let (b1, dense) = dense.split_at(H);
        let (l2, dense) = dense.split_at(H);
        p.hid.copy_from_slice(b1);
        for (x, col) in p.sum.iter().zip(l1.chunks_exact(H)) {
            let x = x.max(0.);
            for (h, c) in p.hid.iter_mut().zip(col) {
                *h += x * c
            }
        }
        p.out = dense[0];
        for (h, c) in p.hid.iter().zip(l2) {
            p.out += h.max(0.) * c
        }
        for (x, c) in p.sum.iter().zip(&dense[1..]) {
            p.out += x * c
        }
        p
    }
    pub fn value(&self, ids: &[usize]) -> f32 {
        self.pass(ids).out
    }
    /// Move the output by about `rate * delta` along the gradient.
    pub fn update(&self, ids: &[usize], delta: f32, rate: f32) {
        let p = self.pass(ids);
        let (w, g) = unsafe { (&mut *self.w.get(), &mut *self.g.get()) };
        let base = self.rows * D;
        let (l1, b1, l2, b2, skip) = (base, base + D * H, base + D * H + H, base + D * H + 2 * H, base + D * H + 2 * H + 1);
        let mut back_h = [0f32; H];
        for i in 0..H {
            if p.hid[i] > 0. {
                back_h[i] = w[l2 + i]
            }
        }
        let mut back = [0f32; D];
        for j in 0..D {
            back[j] = w[skip + j];
            if p.sum[j] > 0. {
                back[j] += (0..H).map(|i| back_h[i] * w[l1 + j * H + i]).sum::<f32>()
            }
        }
        let mut step = |i: usize, grad: f32| {
            let d = delta * grad;
            g[i] += d * d;
            w[i] += rate * d / g[i].sqrt()
        };
        for j in 0..D {
            let x = p.sum[j].max(0.);
            if x > 0. {
                for i in 0..H {
                    step(l1 + j * H + i, x * back_h[i])
                }
            }
            step(skip + j, p.sum[j]);
        }
        for i in 0..H {
            step(b1 + i, back_h[i]);
            step(l2 + i, p.hid[i].max(0.));
        }
        step(b2, 1.);
        for &i in ids {
            for j in 0..D {
                step(i * D + j, back[j])
            }
        }
    }
}
