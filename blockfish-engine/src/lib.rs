mod common;
mod config;
pub mod finesse;
mod matrix;
mod place;
pub mod shape;

pub mod ai;
#[cfg(feature = "decision")]
pub mod decision;

pub use common::{Color, Input, Orientation};
pub use config::{Config, Parameters};
pub use matrix::BasicMatrix;

#[cfg(feature = "block-stacker")]
mod stacker_util;

#[cfg(feature = "block-stacker")]
pub use stacker_util::StackerExt;

#[cfg(feature = "gen-shtb")]
pub use shape::ShapeTable;

#[cfg(feature = "protos")]
mod protos_generated {
    include!(concat!(env!("OUT_DIR"), "/generated/mod.rs"));
}

#[cfg(feature = "protos")]
pub use protos_generated::blockfish as protos;

/// Returns Blockfish's build version string.
pub fn version() -> &'static str {
    let v = include_str!("../../support/version");
    v.trim()
}
