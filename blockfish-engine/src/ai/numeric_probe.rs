//! Matched-state research probe. Anchor zero selects the original root value.
use super::spatial_val::{SpatialValueModel, DENSE_DIM};
use serde_json::{json, Value};
use std::{
    cell::{Cell, RefCell},
    collections::hash_map::DefaultHasher,
    hash::{Hash, Hasher},
};

thread_local! {
    static OFFSET: Cell<f32> = Cell::new(0.0);
    static ROOT: Cell<u16> = Cell::new(0);
    static SAMPLES: RefCell<Vec<[f32; 4]>> = RefCell::new(Vec::new());
    static WORLD: Cell<Option<u64>> = Cell::new(None);
}

pub fn begin(root: u16, anchor: u16) {
    ROOT.with(|v| v.set(root));
    OFFSET.with(|v| {
        v.set(if anchor == 0 {
            0.0
        } else {
            anchor as f32 - root as f32
        })
    });
    WORLD.with(|v| v.set(None));
    SAMPLES.with(|v| v.borrow_mut().clear());
}

pub(crate) fn offset() -> f32 {
    OFFSET.with(Cell::get)
}

pub(crate) fn worlds(
    seed: u64,
    queues: &[[u8; 64]],
    bags: &[[u8; 64]],
    ends: &[u8],
    holes: &[[u16; 48]],
) {
    let mut hash = DefaultHasher::new();
    (seed, queues, bags, ends, holes).hash(&mut hash);
    WORLD.with(|v| v.set(Some(hash.finish())));
}

pub(crate) fn leaf(model: &SpatialValueModel, bits: &[u16], dense: &[f32; DENSE_DIM]) {
    let root = ROOT.with(Cell::get);
    if root == 0 || offset() != 0.0 {
        return;
    }
    SAMPLES.with(|samples| {
        let mut samples = samples.borrow_mut();
        if samples.len() == 64 {
            return;
        }
        let mut row = [dense[0], 0.0, 0.0, 0.0];
        for (i, anchor) in [root, 53, 73].iter().enumerate() {
            let mut features = *dense;
            features[0] += *anchor as f32 - root as f32;
            row[i + 1] = model.predict_extracted(bits, &features);
        }
        samples.push(row);
    });
}

pub fn finish() -> Value {
    json!({"offset":offset(), "world":WORLD.with(Cell::get), "leaves":SAMPLES.with(|v| v.take())})
}
