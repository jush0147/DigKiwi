use crate::PieceType;
use rand::{Rng as _, RngCore, SeedableRng as _};

// Deterministic PRNG

pub type PRNG = rand_pcg::Pcg64Mcg;

pub fn prng(seed: Option<u64>) -> (u64, PRNG) {
    // obtain the seed from an entropy based RNG
    let seed = seed.unwrap_or_else(|| rand::thread_rng().next_u64());
    let prng = PRNG::seed_from_u64(seed);
    (seed, prng)
}

pub fn prng_from_seed(seed: u64) -> PRNG {
    PRNG::seed_from_u64(seed)
}

//////////////////////////////////////////////////////////////////////////////////////////
// Piece generator

#[derive(Clone)]
pub struct Pieces {
    prng: PRNG,
    bag: Vec<PieceType>,
    pos: usize,
    first_bag: Option<Vec<PieceType>>,
    first_pos: usize,
}

impl Pieces {
    pub fn with_random_bag(prng: PRNG, bag: impl IntoIterator<Item = PieceType>) -> Self {
        let mut bag = bag.into_iter().collect::<Vec<_>>();
        bag.sort();
        Self {
            prng,
            bag,
            pos: 0,
            first_bag: None,
            first_pos: 0,
        }
    }

    /// Official Jstris 100L Cheese first-bag rule (§2.3):
    /// Standard 7-bag without replacement, retrying the first bag up to 1000 times
    /// if the first two pieces are (S, Z) or (Z, S). Subsequent bags are unconditional.
    pub fn with_jstris_first_bag(mut prng: PRNG, bag: impl IntoIterator<Item = PieceType>) -> Self {
        let mut base = bag.into_iter().collect::<Vec<_>>();
        base.sort();
        let mut first = base.clone();
        for _ in 0..1000 {
            first.clone_from(&base);
            for pos in 0..first.len() {
                let idx = prng.gen_range(pos, first.len());
                first.swap(pos, idx);
            }
            let bad = first.len() >= 2
                && ((first[0] == 'S' && first[1] == 'Z') || (first[0] == 'Z' && first[1] == 'S'));
            if !bad {
                break;
            }
        }
        Self {
            prng,
            bag: base,
            pos: 0,
            first_bag: Some(first),
            first_pos: 0,
        }
    }

    pub fn next(&mut self) -> PieceType {
        if let Some(ref first) = self.first_bag {
            let typ = first[self.first_pos];
            self.first_pos += 1;
            if self.first_pos >= first.len() {
                self.first_bag = None;
            }
            return typ;
        }
        let idx = self.prng.gen_range(self.pos, self.bag.len());
        let typ = self.bag[idx];
        self.bag.swap(self.pos, idx);
        self.pos = (self.pos + 1) % self.bag.len();
        typ
    }
}

//////////////////////////////////////////////////////////////////////////////////////////
// Cheese column generator

#[derive(Copy, Clone, Debug, Eq, PartialEq)]
pub enum HoleKernel {
    /// Legacy DigKiwi: uniform 1/9 over all columns != prev.
    Uniform,
    /// Official Jstris (§2.2): Math.round(U * 9) with rejection of prev
    /// (q_0 = q_9 = 1/18, q_1..8 = 1/9; stationary mu_0=mu_9=17/290, mu_1..8=32/290).
    JstrisRounded,
}

impl Default for HoleKernel {
    fn default() -> Self {
        HoleKernel::Uniform
    }
}

#[derive(Clone)]
pub struct CheeseCols {
    prng: PRNG,
    cols: u16,
    prev: Option<u16>,
    kernel: HoleKernel,
    /// Holes known beforehand, the last one first. They come before any drawn one.
    dealt: Vec<u16>,
}

impl CheeseCols {
    pub fn new(prng: PRNG, cols: u16) -> Self {
        Self::with_kernel(prng, cols, HoleKernel::Uniform)
    }

    pub fn with_kernel(prng: PRNG, cols: u16, kernel: HoleKernel) -> Self {
        Self {
            prng,
            cols,
            prev: None,
            kernel,
            dealt: vec![],
        }
    }

    pub fn cols(&self) -> u16 {
        self.cols
    }

    fn sample_jstris_candidate(&mut self) -> u16 {
        if self.cols == 10 {
            // Exact integer realization of Math.round(U * 9) for U ~ Uniform[0, 1):
            // 0 -> [0, 0.5/9) = 1/18; 1..8 -> 2/18 = 1/9 each; 9 -> [8.5/9, 1) = 1/18.
            let u: u16 = self.prng.gen_range(0, 18);
            if u == 0 {
                0
            } else if u == 17 {
                9
            } else {
                (u + 1) / 2
            }
        } else {
            self.prng.gen_range(0, self.cols)
        }
    }

    pub fn next_col(&mut self) -> u16 {
        if let Some(c) = self.dealt.pop() {
            self.prev = Some(c);
            return c;
        }
        let col = match self.kernel {
            HoleKernel::Uniform => match self.prev {
                None => self.prng.gen_range(0, self.cols),
                Some(prev) => {
                    let off = self.prng.gen_range(0, self.cols - 1);
                    (prev + 1 + off) % self.cols
                }
            },
            HoleKernel::JstrisRounded => loop {
                let c = self.sample_jstris_candidate();
                if Some(c) != self.prev {
                    break c;
                }
            },
        };
        self.prev = Some(col);
        col
    }
}

// Offline particle experiment only. Discard both old generators entirely.
// A suffix of a partially drawn uniform bag is a uniform permutation of
// the remaining kinds. The order in which the prefix arrived is irrelevant.
#[cfg(feature = "conditional-evaluation")]
impl Pieces {
    pub(crate) fn residual(seed: u64, mut remaining: Vec<PieceType>) -> Self {
        remaining.sort_unstable();
        remaining.dedup();
        let mut bag: Vec<_> = "IJLOSTZ"
            .chars()
            .filter(|p| !remaining.contains(p))
            .collect();
        let pos = bag.len();
        bag.extend(remaining);
        assert!(pos < 7 && bag.len() == 7);
        Self {
            prng: prng_from_seed(seed),
            bag,
            pos,
            first_bag: None,
            first_pos: 0,
        }
    }
}

// A recorded game dealt again. The player still sees five previews and the visible rows only.
#[cfg(feature = "conditional-evaluation")]
impl Pieces {
    pub(crate) fn dealt(pieces: Vec<PieceType>) -> Self {
        assert!(!pieces.is_empty() && pieces.len() % 7 == 0);
        Self { first_bag: Some(pieces), ..Self::with_random_bag(prng_from_seed(0), "IJLOSTZ".chars()) }
    }
}

#[cfg(feature = "conditional-evaluation")]
impl CheeseCols {
    pub(crate) fn dealt(mut holes: Vec<u16>) -> Self {
        holes.reverse();
        Self { dealt: holes, ..Self::with_kernel(prng_from_seed(0), 10, HoleKernel::JstrisRounded) }
    }
    pub(crate) fn after(seed: u64, last: u16) -> Self {
        assert!(last < 10);
        let mut source = Self::with_kernel(prng_from_seed(seed), 10, HoleKernel::JstrisRounded);
        source.prev = Some(last);
        source
    }
}
