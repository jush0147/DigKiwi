mod ruleset;
mod stacker;

#[allow(unused)]
mod random;

/// One of `"ILJSZTO"`
pub type PieceType = char;
/// One of `"ILJSZTOGH "`
pub type CellColor = char;

pub use random::HoleKernel;
pub use ruleset::Ruleset;
pub use stacker::{CheeseRefillMode, Config, GarbageConfig, Stacker};
#[cfg(feature = "info-horizon-study")]
pub use stacker::offline_oracle_streams_jstris_100l;
