//! Optional, finite-input kernels for the prepared BC-4 model.
//! Keep all reductions in source order. No FMA, fast-math or quantization.
use super::{SpatialValueModel, DENSE_DIM};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Ordered {
    #[default]
    Off,
    Linear,
    Hidden,
    Both,
    CheckLinear,
    CheckHidden,
    CheckBoth,
}

impl Ordered {
    #[inline]
    pub(super) fn linear(self) -> bool {
        matches!(
            self,
            Self::Linear | Self::Both | Self::CheckLinear | Self::CheckBoth
        )
    }

    #[inline]
    pub(super) fn hidden(self) -> bool {
        matches!(
            self,
            Self::Hidden | Self::Both | Self::CheckHidden | Self::CheckBoth
        )
    }

    #[inline]
    pub(super) fn verify(self) -> bool {
        matches!(
            self,
            Self::CheckLinear | Self::CheckHidden | Self::CheckBoth
        )
    }
}

impl SpatialValueModel {
    #[inline]
    pub(super) fn ordered_linear(&self, bits: &[u16], dense: &[f32; DENSE_DIM]) -> f32 {
        let mut lin = self.fast_lin_bias;
        for &bit in bits {
            lin += self.lin_sparse[bit as usize];
        }
        // Compute independent products together. Adding -0.0 also preserves a
        // negative-zero accumulator in round-to-nearest, ties-to-even.
        let mut terms = [0.0; DENSE_DIM];
        for j in 0..DENSE_DIM {
            terms[j] = if dense[j] == 0.0 {
                -0.0
            } else {
                dense[j] * self.fast_lin_dense[j]
            };
        }
        for &x in &terms {
            lin += x;
        }
        lin
    }

    #[inline]
    pub(super) fn ordered_hidden(&self, bits: &[u16], dense: &[f32; DENSE_DIM], lin: f32) -> f32 {
        let mut h1 = [0.0; 64];
        h1.copy_from_slice(&self.fast_b1[..64]);
        for &bit in bits {
            let idx = bit as usize;
            if self.fast_sparse_active[idx] {
                let row = &self.w_sparse[idx];
                for h in 0..64 {
                    h1[h] += row[h];
                }
            }
        }
        for j in 0..DENSE_DIM {
            if self.fast_dense_active[j] {
                let x = dense[j].clamp(self.fast_min_d[j], self.fast_max_d[j]);
                if x != 0.0 {
                    let row = &self.fast_w_dense[j];
                    for h in 0..64 {
                        h1[h] += x * row[h];
                    }
                }
            }
        }
        let mut h2 = [0.0; 32];
        h2.copy_from_slice(&self.b2[..32]);
        for i in 0..64 {
            if h1[i] > 0.0 {
                let c = h1[i].min(6.0);
                let row = &self.w2[i];
                for k in 0..32 {
                    h2[k] += c * row[k];
                }
            }
        }
        let mut mlp = self.b3;
        for k in 0..32 {
            if h2[k] > 0.0 {
                mlp += h2[k].min(6.0) * self.w3[k];
            }
        }
        lin + mlp / (1.0 + mlp.abs() / 5.0)
    }
}
