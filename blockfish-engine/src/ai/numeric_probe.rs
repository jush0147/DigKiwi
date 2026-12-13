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
    if BATCH.with(Cell::get).is_some() {
        RECORD.with(|v| {
            let mut out = v.borrow_mut();
            out["seed"] = json!(seed);
            out["queues"] = json!(queues.iter().map(|q| &q[..19]).collect::<Vec<_>>());
            out["holes"] = json!(holes.iter().map(|h| &h[..19]).collect::<Vec<_>>());
        });
    }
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

// Diagnostic only. Randomize after candidate selection, never the initial beam.
thread_local! {
    static BATCH: Cell<Option<u64>> = const { Cell::new(None) };
    static RECORD: RefCell<Value> = const { RefCell::new(Value::Null) };
}

pub fn start_batch(batch: u64) {
    BATCH.with(|b| b.set(Some(batch)));
    RECORD.with(|v| *v.borrow_mut() = json!({"scores": []}));
}

pub(crate) fn batch_seed(base: u64) -> u64 {
    super::beam::panel_seed(base, BATCH.with(Cell::get).unwrap_or(0))
}

pub(crate) fn log_scores(idx: u16, scores: &[i64]) {
    if BATCH.with(Cell::get).is_some() {
        RECORD.with(|v| {
            v.borrow_mut()["scores"]
                .as_array_mut()
                .unwrap()
                .push(json!([idx, scores]))
        });
    }
}

pub(crate) fn chosen(idx: u16) {
    if BATCH.with(Cell::get).is_some() {
        RECORD.with(|v| v.borrow_mut()["chosen"] = json!(idx));
    }
}

pub fn end_batch() -> Value {
    BATCH.with(|b| b.set(None));
    RECORD.with(|v| v.take())
}

thread_local! {
    static POSITION: Cell<(u16,usize)> = const { Cell::new((0,0)) };
}

pub(crate) fn mark_world(root: u16, world: usize) {
    POSITION.with(|p| p.set((root,world)));
}

pub(crate) fn fallback(partial: [Option<i64>; 6]) {
    if BATCH.with(Cell::get).is_some() {
        let (root,world) = POSITION.with(Cell::get);
        RECORD.with(|r| {
            let mut v = r.borrow_mut();
            if v["fallback"].is_null() {
                v["fallback"] = json!([]);
            }
            v["fallback"].as_array_mut().unwrap().push(json!([root,world,partial]));
        });
    }
}

// Research only. Store exact model outputs, never a subtree score or an action.
use super::fast::{FastBoard, FastPlace, FastShapeTable};
use super::nine::Nine;
use std::sync::Arc;

#[derive(Clone)]
struct Entry {
    key: (FastBoard, Option<u8>, u8),
    score: i64,
    epoch: usize,
}

type KeySet = std::collections::HashSet<(FastBoard, Option<u8>, u8), std::hash::BuildHasherDefault<super::beam::FxHasher>>;

#[derive(Default)]
pub(super) struct Memo {
    model: Option<Arc<Nine>>,
    slots: Vec<Option<Entry>>,
    epoch: usize,
    pub counts: [usize; 3],
    current: KeySet,
    previous: KeySet,
}

impl Memo {
    pub fn begin(&mut self, net: &Arc<Nine>, carry: bool) {
        if self.slots.is_empty() {
            self.slots.resize(16384, None);
        }
        if !carry || !self.model.as_ref().map_or(false, |m| Arc::ptr_eq(m,net)) {
            self.slots.fill(None);
            self.model = Some(net.clone());
        }
        self.epoch += 1;
        self.counts = [0; 3];
    }

    pub fn rotate(&mut self, reset: bool) {
        std::mem::swap(&mut self.previous, &mut self.current);
        self.current.clear();
        if reset { self.previous.clear(); }
        self.counts = [0; 3];
    }

    pub fn observe(&mut self, b: FastBoard, hand: Option<u8>, avail: u8) {
        self.counts[0] += 1;
        let key = (b,hand,avail);
        if self.current.insert(key) {
            self.counts[1] += 1;
            self.counts[2] += usize::from(self.previous.contains(&key));
        }
    }

    #[inline]
    pub fn score(&mut self, board: FastBoard, rem: u16, hand: Option<u8>, avail: u8) -> i64 {
        let key = (board, hand, avail);
        let mut h = super::beam::FxHasher::default();
        key.hash(&mut h);
        let index = (h.finish() >> 50) as usize;
        self.counts[0] += 1;
        let slot = &mut self.slots[index];
        if let Some(e) = slot {
            if e.key == key {
                self.counts[if e.epoch == self.epoch { 1 } else { 2 }] += 1;
                e.epoch = self.epoch;
                return Nine::reserve_cost(&board,rem,e.score);
            }
        }
        let score = self.model.as_ref().unwrap().evaluate(&board,board.garbage_rows.into(),hand,avail);
        *slot = Some(Entry { key, score, epoch:self.epoch });
        Nine::reserve_cost(&board,rem,score)
    }
}

// Unique within the same piece set / next observation. Use normalized shape
// identity so equivalent rotations refer to the same occupied cells.
pub(super) fn action(fst: &FastShapeTable, fp: FastPlace) -> u32 {
    let mat = fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize].local_mat_idx;
    assert!(fp.norm_i>=0 && fp.norm_i<36 && fp.norm_j>=0 && fp.norm_j<10 && mat<4);
    ((((fp.color_idx as u32 * 2 + fp.did_hold as u32)*4 + mat as u32)*36
        + fp.norm_i as u32)*10 + fp.norm_j as u32)+1
}

pub(super) fn roots(fst: &FastShapeTable, places: &[FastPlace]) {
    if BATCH.with(Cell::get).is_some() {
        RECORD.with(|v| v.borrow_mut()["roots"] =
            json!(places.iter().map(|&p| action(fst,p)).collect::<Vec<_>>()));
    }
}

pub(super) fn continuation(second: u32) {
    if BATCH.with(Cell::get).is_some() {
        let (root,world) = POSITION.with(Cell::get);
        RECORD.with(|r| {
            let mut v = r.borrow_mut();
            if v["next"].is_null() {
                v["next"] = json!([]);
            }
            v["next"].as_array_mut().unwrap().push(json!([root,world,second]));
        });
    }
}

pub(super) fn memo_stats(counts: [usize;3]) {
    RECORD.with(|r| r.borrow_mut()["cache"] = json!(counts));
}

pub(super) fn before_count(n: usize) {
    if BATCH.with(Cell::get).is_some() {
        RECORD.with(|r| r.borrow_mut()["before"] = json!(n));
    }
}

#[cfg(test)]
mod reuse_tests {
    use super::*;
    use crate::ai::nine::{Preview, SIZE, SUPPLY};

    fn model(bias: f32) -> Arc<Nine> {
        let mut net = Nine {
            embeddings: vec![[0.; 16]; SIZE],
            head: [0.; 16],
            preview: Preview::Legacy,
            salt: 0,
            extra_worlds: 0,
        };
        net.embeddings[0][0] = bias;
        Arc::new(net)
    }

    #[test]
    fn cached_score_reprices_reserve_and_invalidates_model() {
        let mut b = FastBoard::empty();
        b.garbage_rows = 1;
        b.rows = 1;
        b.data[0] = !1;
        let a = model(1.);
        let mut m = Memo::default();
        m.begin(&a, false);
        assert_eq!(m.score(b, SUPPLY, None, 1), 200 + 31 * 185);
        assert_eq!(m.score(b, SUPPLY - 1, None, 1), 200 + 30 * 185);
        assert_eq!(m.counts, [2, 1, 0]);
        m.begin(&a, true);
        assert_eq!(m.score(b, SUPPLY, None, 1), 200 + 31 * 185);
        m.score(b, SUPPLY, Some(0), 1);
        m.score(b, SUPPLY, None, 2);
        b.data[0] = !2;
        m.score(b, SUPPLY, None, 1);
        assert_eq!(m.counts, [4, 0, 1]);
        m.begin(&model(2.), true);
        assert_eq!(m.score(b, SUPPLY, None, 1), 300 + 31 * 185);
        assert_eq!(m.counts, [1, 0, 0]);
        b.rows = 20;
        assert_eq!(m.score(b, SUPPLY, None, 1), 5_000_000);
        assert_eq!(m.score(b, SUPPLY - 1, None, 1), 5_000_000);
    }
}

#[cfg(feature = "route-probe")]
pub(super) fn prefix(path: [u16; 5], locks: u16) {
    if BATCH.with(Cell::get).is_some() {
        let (root, world) = POSITION.with(Cell::get);
        RECORD.with(|r| {
            let mut v = r.borrow_mut();
            if v["prefix"].is_null() {
                v["prefix"] = json!([]);
            }
            v["prefix"].as_array_mut().unwrap().push(json!([root, world, path, locks]));
        });
    }
}
