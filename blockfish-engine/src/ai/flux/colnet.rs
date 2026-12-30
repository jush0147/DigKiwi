//! 10-Column Spatial Equivariant Residual ConvNet (`COL4` / `COL8`) for pure-CPU AVX2 leaf valuation.
//!
//! Architecture:
//! - Stem (zero-FLOP LUT + additive embeddings):
//!   For each column x in 0..10:
//!     h[x] = ReLU(col_lut[pat_x] + pos_emb[x] + sum_{i: hole[i]==x} hole_emb[i] + global_bias)
//!   where global_bias = hand_emb[hand] + sum_{p in bag} bag_emb[p] + sum_{i: hole[i]>=10} hole_unseen[i]
//!   and pat_x is the 6-bit vertical cap pattern at column x (row 0 = bit 0 .. row 5 = bit 5).
//! - B Residual 1D-Conv blocks (L = 10, kernel_size = 5 depthwise + 1x1 pointwise):
//!   u[x] = ReLU(dw5(h)[x] + dw_b)
//!   v[x] = pw(u[x]) + pw_b
//!   h[x] = ReLU(h[x] + v[x])
//! - Hole-Aligned Spatial Readout (4 * C dims):
//!   pool = [mean_x(h), max_x(h), h[hole_0], h[hole_1]]
//!   out  = head2(ReLU(head1(pool)))

use super::net::Board;

pub(super) struct ColBlock {
    /// Depthwise k=5 weights laid out as `[5][c]` for contiguous AVX2 loads.
    dw_w: Vec<f32>,
    dw_b: Vec<f32>,
    /// Pointwise 1x1 weights laid out as `[in_ch][out_ch]` (`c * c`).
    pw_w: Vec<f32>,
    pw_b: Vec<f32>,
}

pub(super) struct ColNet {
    h_count: usize,
    c: usize,
    head_hidden: usize,
    col_lut: Vec<f32>,     // [64 * c]
    pos_emb: Vec<f32>,     // [10 * c]
    hole_emb: Vec<f32>,    // [h_count * c]
    hole_unseen: Vec<f32>, // [h_count * c]
    hand_emb: Vec<f32>,    // [7 * c]
    bag_emb: Vec<f32>,     // [7 * c]
    blocks: Vec<ColBlock>,
    head1_w: Vec<f32>, // [(4 * c) * head_hidden], layout [in][out]
    head1_b: Vec<f32>, // [head_hidden]
    head2_w: Vec<f32>, // [head_hidden]
    head2_b: f32,
    use_avx2: bool,
}

#[derive(Default)]
pub(super) struct ColRoom {
    h: Vec<f32>,     // [10 * c]
    u: Vec<f32>,     // [10 * c]
    glob: Vec<f32>,  // [c]
    pool: Vec<f32>,  // [4 * c]
    h1: Vec<f32>,    // [head_hidden]
}

impl ColNet {
    pub fn from_bytes(weights: &[u8]) -> Self {
        let magic = &weights[..4];
        let h_count = match magic {
            b"COL4" => 4usize,
            b"COL8" => 8usize,
            _ => panic!("invalid ColNet magic: {:?}", magic),
        };
        let mut words = weights[4..]
            .chunks_exact(4)
            .map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
        let c = words.next().expect("c") as usize;
        let n_blocks = words.next().expect("n_blocks") as usize;
        let head_hidden = words.next().expect("head_hidden") as usize;
        assert!(c > 0 && c % 8 == 0, "ColNet c must be multiple of 8");
        assert!(head_hidden > 0 && head_hidden % 8 == 0, "ColNet head_hidden must be multiple of 8");

        let mut take = |n: usize| -> Vec<f32> {
            (0..n)
                .map(|_| f32::from_bits(words.next().expect("weight f32")))
                .collect()
        };

        let col_lut = take(64 * c);
        let pos_emb = take(10 * c);
        let hole_emb = take(h_count * c);
        let hole_unseen = take(h_count * c);
        let hand_emb = take(7 * c);
        let bag_emb = take(7 * c);

        let mut blocks = Vec::with_capacity(n_blocks);
        for _ in 0..n_blocks {
            let dw_w = take(5 * c);
            let dw_b = take(c);
            let pw_w = take(c * c);
            let pw_b = take(c);
            blocks.push(ColBlock {
                dw_w,
                dw_b,
                pw_w,
                pw_b,
            });
        }
        let head1_w = take(4 * c * head_hidden);
        let head1_b = take(head_hidden);
        let head2_w = take(head_hidden);
        let head2_b = take(1)[0];
        assert!(words.next().is_none(), "trailing bytes in ColNet weights");

        #[cfg(target_arch = "x86_64")]
        let use_avx2 =
            std::is_x86_feature_detected!("avx2") && std::is_x86_feature_detected!("fma");
        #[cfg(not(target_arch = "x86_64"))]
        let use_avx2 = false;

        Self {
            h_count,
            c,
            head_hidden,
            col_lut,
            pos_emb,
            hole_emb,
            hole_unseen,
            hand_emb,
            bag_emb,
            blocks,
            head1_w,
            head1_b,
            head2_w,
            head2_b,
            use_avx2,
        }
    }

    pub fn values(
        &self,
        room: &mut ColRoom,
        boards: &[Board],
        bag: u8,
        mut told: impl FnMut(usize, f32),
    ) {
        let c = self.c;
        if room.h.len() < 10 * c {
            room.h.resize(10 * c, 0.0);
            room.u.resize(10 * c, 0.0);
            room.glob.resize(c, 0.0);
            room.pool.resize(4 * c, 0.0);
        }
        if room.h1.len() < self.head_hidden {
            room.h1.resize(self.head_hidden, 0.0);
        }

        // Precompute bag embedding sum once for the whole batch (same bag across all leaves in a world).
        let mut bag_sum = vec![0.0f32; c];
        let mut bmask = bag & 127;
        while bmask != 0 {
            let p = bmask.trailing_zeros() as usize;
            bmask &= bmask - 1;
            let src = &self.bag_emb[p * c..(p + 1) * c];
            for j in 0..c {
                bag_sum[j] += src[j];
            }
        }

        for (idx, &(cap, hand, holes)) in boards.iter().enumerate() {
            let v = {
                #[cfg(target_arch = "x86_64")]
                if self.use_avx2 {
                    unsafe { self.eval_one_avx2(room, cap, hand, holes, &bag_sum) }
                } else {
                    self.eval_one_scalar(room, cap, hand, holes, &bag_sum)
                }
                #[cfg(not(target_arch = "x86_64"))]
                {
                    self.eval_one_scalar(room, cap, hand, holes, &bag_sum)
                }
            };
            told(idx, v);
        }
    }

    #[inline(always)]
    fn extract_col_pats(cap: u64) -> [usize; 10] {
        let r0 = cap;
        let r1 = cap >> 10;
        let r2 = cap >> 20;
        let r3 = cap >> 30;
        let r4 = cap >> 40;
        let r5 = cap >> 50;
        let mut pats = [0usize; 10];
        for x in 0..10 {
            pats[x] = (((r0 >> x) & 1)
                | (((r1 >> x) & 1) << 1)
                | (((r2 >> x) & 1) << 2)
                | (((r3 >> x) & 1) << 3)
                | (((r4 >> x) & 1) << 4)
                | (((r5 >> x) & 1) << 5)) as usize;
        }
        pats
    }

    fn eval_one_scalar(
        &self,
        room: &mut ColRoom,
        cap: u64,
        hand: u8,
        holes: &[u64],
        bag_sum: &[f32],
    ) -> f32 {
        let c = self.c;
        let glob = &mut room.glob[..c];
        let h_src = &self.hand_emb[(hand as usize).min(6) * c..];
        for j in 0..c {
            glob[j] = bag_sum[j] + h_src[j];
        }

        let mut hcols = [10usize; 8];
        for i in 0..self.h_count {
            let col = holes
                .get(i)
                .filter(|&&h| h != 0)
                .map_or(10, |h| h.trailing_zeros() as usize);
            hcols[i] = col;
            if col >= 10 {
                let u_src = &self.hole_unseen[i * c..];
                for j in 0..c {
                    glob[j] += u_src[j];
                }
            }
        }

        let pats = Self::extract_col_pats(cap);
        let h = &mut room.h[..10 * c];
        for x in 0..10 {
            let lut = &self.col_lut[pats[x] * c..];
            let pos = &self.pos_emb[x * c..];
            let dst = &mut h[x * c..(x + 1) * c];
            for j in 0..c {
                dst[j] = lut[j] + pos[j] + glob[j];
            }
        }
        for i in 0..self.h_count {
            let col = hcols[i];
            if col < 10 {
                let he = &self.hole_emb[i * c..];
                let dst = &mut h[col * c..(col + 1) * c];
                for j in 0..c {
                    dst[j] += he[j];
                }
            }
        }
        for v in h.iter_mut() {
            if *v < 0.0 {
                *v = 0.0;
            }
        }

        let u = &mut room.u[..10 * c];
        for blk in &self.blocks {
            // Depthwise k=5 (pad=2) + ReLU
            for x in 0..10usize {
                let dst = &mut u[x * c..(x + 1) * c];
                dst.copy_from_slice(&blk.dw_b);
                for tap in 0..5usize {
                    let sx = x as isize + tap as isize - 2;
                    if (0..10).contains(&sx) {
                        let src = &h[(sx as usize) * c..];
                        let w = &blk.dw_w[tap * c..];
                        for j in 0..c {
                            dst[j] += src[j] * w[j];
                        }
                    }
                }
                for v in dst.iter_mut() {
                    if *v < 0.0 {
                        *v = 0.0;
                    }
                }
            }
            // Pointwise 1x1 + residual + ReLU
            for x in 0..10usize {
                let src = &u[x * c..(x + 1) * c];
                let dst = &mut h[x * c..(x + 1) * c];
                for j in 0..c {
                    dst[j] += blk.pw_b[j];
                }
                for ic in 0..c {
                    let a = src[ic];
                    if a != 0.0 {
                        let w = &blk.pw_w[ic * c..];
                        for j in 0..c {
                            dst[j] += a * w[j];
                        }
                    }
                }
                for v in dst.iter_mut() {
                    if *v < 0.0 {
                        *v = 0.0;
                    }
                }
            }
        }

        // Hole-aligned readout: [mean_x(h), max_x(h), h[h0], h[h1]]
        let pool = &mut room.pool[..4 * c];
        for j in 0..c {
            let mut sum = 0.0f32;
            let mut mx = f32::NEG_INFINITY;
            for x in 0..10 {
                let v = h[x * c + j];
                sum += v;
                if v > mx {
                    mx = v;
                }
            }
            pool[j] = sum * 0.1;
            pool[c + j] = mx;
        }
        if hcols[0] < 10 {
            pool[2 * c..3 * c].copy_from_slice(&h[hcols[0] * c..(hcols[0] + 1) * c]);
        } else {
            pool[2 * c..3 * c].fill(0.0);
        }
        if hcols[1] < 10 {
            pool[3 * c..4 * c].copy_from_slice(&h[hcols[1] * c..(hcols[1] + 1) * c]);
        } else {
            pool[3 * c..4 * c].fill(0.0);
        }

        let hh = self.head_hidden;
        let h1 = &mut room.h1[..hh];
        h1.copy_from_slice(&self.head1_b);
        for ic in 0..(4 * c) {
            let a = pool[ic];
            if a != 0.0 {
                let w = &self.head1_w[ic * hh..];
                for j in 0..hh {
                    h1[j] += a * w[j];
                }
            }
        }
        let mut out = self.head2_b;
        for j in 0..hh {
            if h1[j] > 0.0 {
                out += h1[j] * self.head2_w[j];
            }
        }
        out
    }

    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn eval_one_avx2(
        &self,
        room: &mut ColRoom,
        cap: u64,
        hand: u8,
        holes: &[u64],
        bag_sum: &[f32],
    ) -> f32 {
        use std::arch::x86_64::*;
        let c = self.c;
        let zero = _mm256_setzero_ps();

        let glob = room.glob.as_mut_ptr();
        let h_src = self.hand_emb.as_ptr().add((hand as usize).min(6) * c);
        let b_src = bag_sum.as_ptr();
        let mut j = 0;
        while j < c {
            let v = _mm256_add_ps(_mm256_loadu_ps(b_src.add(j)), _mm256_loadu_ps(h_src.add(j)));
            _mm256_storeu_ps(glob.add(j), v);
            j += 8;
        }

        let mut hcols = [10usize; 8];
        for i in 0..self.h_count {
            let col = holes
                .get(i)
                .filter(|&&h| h != 0)
                .map_or(10, |h| h.trailing_zeros() as usize);
            hcols[i] = col;
            if col >= 10 {
                let u_src = self.hole_unseen.as_ptr().add(i * c);
                let mut j = 0;
                while j < c {
                    let v = _mm256_add_ps(_mm256_loadu_ps(glob.add(j)), _mm256_loadu_ps(u_src.add(j)));
                    _mm256_storeu_ps(glob.add(j), v);
                    j += 8;
                }
            }
        }

        let pats = Self::extract_col_pats(cap);
        let h_ptr = room.h.as_mut_ptr();
        for x in 0..10 {
            let lut = self.col_lut.as_ptr().add(pats[x] * c);
            let pos = self.pos_emb.as_ptr().add(x * c);
            let dst = h_ptr.add(x * c);
            let mut j = 0;
            while j < c {
                let v = _mm256_add_ps(
                    _mm256_add_ps(_mm256_loadu_ps(lut.add(j)), _mm256_loadu_ps(pos.add(j))),
                    _mm256_loadu_ps(glob.add(j)),
                );
                _mm256_storeu_ps(dst.add(j), v);
                j += 8;
            }
        }
        for i in 0..self.h_count {
            let col = hcols[i];
            if col < 10 {
                let he = self.hole_emb.as_ptr().add(i * c);
                let dst = h_ptr.add(col * c);
                let mut j = 0;
                while j < c {
                    let v = _mm256_add_ps(_mm256_loadu_ps(dst.add(j)), _mm256_loadu_ps(he.add(j)));
                    _mm256_storeu_ps(dst.add(j), v);
                    j += 8;
                }
            }
        }
        let mut idx = 0;
        let total = 10 * c;
        while idx < total {
            let v = _mm256_max_ps(_mm256_loadu_ps(h_ptr.add(idx)), zero);
            _mm256_storeu_ps(h_ptr.add(idx), v);
            idx += 8;
        }

        let u_ptr = room.u.as_mut_ptr();
        for blk in &self.blocks {
            // Depthwise k=5 + ReLU
            for x in 0..10usize {
                let dst = u_ptr.add(x * c);
                let dw_b = blk.dw_b.as_ptr();
                let mut j = 0;
                while j < c {
                    let mut acc = _mm256_loadu_ps(dw_b.add(j));
                    for tap in 0..5usize {
                        let sx = x as isize + tap as isize - 2;
                        if (0..10).contains(&sx) {
                            let src = h_ptr.add((sx as usize) * c + j);
                            let w = blk.dw_w.as_ptr().add(tap * c + j);
                            acc = _mm256_fmadd_ps(_mm256_loadu_ps(src), _mm256_loadu_ps(w), acc);
                        }
                    }
                    _mm256_storeu_ps(dst.add(j), _mm256_max_ps(acc, zero));
                    j += 8;
                }
            }
            // Pointwise 1x1 + residual + ReLU (tile 64 channels = 8 AVX2 registers at a time)
            for x in 0..10usize {
                let src = u_ptr.add(x * c);
                let dst = h_ptr.add(x * c);
                let mut j = 0;
                while j < c {
                    let rem = (c - j).min(64);
                    if rem == 64 {
                        let mut acc = [zero; 8];
                        for r in 0..8 {
                            acc[r] = _mm256_add_ps(
                                _mm256_loadu_ps(dst.add(j + 8 * r)),
                                _mm256_loadu_ps(blk.pw_b.as_ptr().add(j + 8 * r)),
                            );
                        }
                        for ic in 0..c {
                            let a = *src.add(ic);
                            if a != 0.0 {
                                let av = _mm256_set1_ps(a);
                                let wp = blk.pw_w.as_ptr().add(ic * c + j);
                                for r in 0..8 {
                                    acc[r] = _mm256_fmadd_ps(av, _mm256_loadu_ps(wp.add(8 * r)), acc[r]);
                                }
                            }
                        }
                        for r in 0..8 {
                            _mm256_storeu_ps(dst.add(j + 8 * r), _mm256_max_ps(acc[r], zero));
                        }
                        j += 64;
                    } else {
                        let mut acc = _mm256_add_ps(
                            _mm256_loadu_ps(dst.add(j)),
                            _mm256_loadu_ps(blk.pw_b.as_ptr().add(j)),
                        );
                        for ic in 0..c {
                            let a = *src.add(ic);
                            if a != 0.0 {
                                let av = _mm256_set1_ps(a);
                                let wp = blk.pw_w.as_ptr().add(ic * c + j);
                                acc = _mm256_fmadd_ps(av, _mm256_loadu_ps(wp), acc);
                            }
                        }
                        _mm256_storeu_ps(dst.add(j), _mm256_max_ps(acc, zero));
                        j += 8;
                    }
                }
            }
        }

        // Readout
        let pool_ptr = room.pool.as_mut_ptr();
        let inv10 = _mm256_set1_ps(0.1);
        let mut j = 0;
        while j < c {
            let mut sum = _mm256_loadu_ps(h_ptr.add(j));
            let mut mx = sum;
            for x in 1..10 {
                let v = _mm256_loadu_ps(h_ptr.add(x * c + j));
                sum = _mm256_add_ps(sum, v);
                mx = _mm256_max_ps(mx, v);
            }
            _mm256_storeu_ps(pool_ptr.add(j), _mm256_mul_ps(sum, inv10));
            _mm256_storeu_ps(pool_ptr.add(c + j), mx);
            j += 8;
        }
        if hcols[0] < 10 {
            std::ptr::copy_nonoverlapping(h_ptr.add(hcols[0] * c), pool_ptr.add(2 * c), c);
        } else {
            std::ptr::write_bytes(pool_ptr.add(2 * c), 0, c);
        }
        if hcols[1] < 10 {
            std::ptr::copy_nonoverlapping(h_ptr.add(hcols[1] * c), pool_ptr.add(3 * c), c);
        } else {
            std::ptr::write_bytes(pool_ptr.add(3 * c), 0, c);
        }

        // Head
        let hh = self.head_hidden;
        let h1_ptr = room.h1.as_mut_ptr();
        std::ptr::copy_nonoverlapping(self.head1_b.as_ptr(), h1_ptr, hh);
        for ic in 0..(4 * c) {
            let a = *pool_ptr.add(ic);
            if a != 0.0 {
                let av = _mm256_set1_ps(a);
                let wp = self.head1_w.as_ptr().add(ic * hh);
                let mut j = 0;
                while j < hh {
                    let v = _mm256_fmadd_ps(av, _mm256_loadu_ps(wp.add(j)), _mm256_loadu_ps(h1_ptr.add(j)));
                    _mm256_storeu_ps(h1_ptr.add(j), v);
                    j += 8;
                }
            }
        }
        let mut out_v = zero;
        let mut j = 0;
        while j < hh {
            let a = _mm256_max_ps(_mm256_loadu_ps(h1_ptr.add(j)), zero);
            out_v = _mm256_fmadd_ps(a, _mm256_loadu_ps(self.head2_w.as_ptr().add(j)), out_v);
            j += 8;
        }
        let mut tmp = [0.0f32; 8];
        _mm256_storeu_ps(tmp.as_mut_ptr(), out_v);
        self.head2_b + tmp.iter().sum::<f32>()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn colnet_avx2_matches_scalar() {
        let c = 64usize;
        let n_blocks = 4usize;
        let hh = 64usize;
        let h_count = 8usize;
        let mut bytes = Vec::new();
        bytes.extend_from_slice(b"COL8");
        bytes.extend_from_slice(&(c as u32).to_le_bytes());
        bytes.extend_from_slice(&(n_blocks as u32).to_le_bytes());
        bytes.extend_from_slice(&(hh as u32).to_le_bytes());

        let n_floats = 64 * c
            + 10 * c
            + h_count * c
            + h_count * c
            + 7 * c
            + 7 * c
            + n_blocks * (5 * c + c + c * c + c)
            + 4 * c * hh
            + hh
            + hh
            + 1;
        let mut rng = 0x1234_5678_9abc_def0u64;
        for _ in 0..n_floats {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            let f = ((rng & 0xffff) as f32 / 65535.0 - 0.5) * 0.2;
            bytes.extend_from_slice(&f.to_le_bytes());
        }

        let net_avx = ColNet::from_bytes(&bytes);
        let mut net_sca = ColNet::from_bytes(&bytes);
        net_sca.use_avx2 = false;

        let holes = [1u64 << 3, 1 << 7, 1 << 2, 1 << 9, 1 << 0, 1 << 5, 1 << 4, 1 << 8];
        let boards = [
            (0x0015_2a3f_1234_5678u64 & ((1u64 << 60) - 1), 2u8, &holes[..]),
            (0x0000_03ff_0102_0304u64, 5u8, &holes[..4]),
        ];
        let mut r1 = ColRoom::default();
        let mut r2 = ColRoom::default();
        let mut out1 = [0.0f32; 2];
        let mut out2 = [0.0f32; 2];
        net_avx.values(&mut r1, &boards, 0b1010110, |i, v| out1[i] = v);
        net_sca.values(&mut r2, &boards, 0b1010110, |i, v| out2[i] = v);
        for i in 0..2 {
            assert!(
                (out1[i] - out2[i]).abs() < 1e-4,
                "board {i}: avx={} vs scalar={}",
                out1[i],
                out2[i]
            );
        }
        // Keep compiler happy even on non-x86
        let _ = net_avx.use_avx2;
    }
}
