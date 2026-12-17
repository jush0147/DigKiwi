//! Deterministic prefix screen for a stream of random u64s. No suffix
//! inspection, alternate actions, or seed-dependent search configuration.
//! Only digkiwi-hunt can record a result. Screen survivors must start over.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        panel::Panel, BagTracker, BeamConfig, FastAI, GameContext, LandingCache, SpatialValueModel,
    },
    Input, StackerExt,
};
use std::{
    io::{self, Read},
    rc::Rc,
    sync::Arc,
};
#[path = "support/formal.rs"]
mod formal;

// Centred estimate of progress, in thousandths of a line. These are
// throughput heuristics, never mathematical exclusions or runner outcomes.
const GATES: &[(usize, i32)] = &[
    (0, 1450),
    (3, 3140),
    (9, 6610),
    (15, 9950),
    (22, 14000),
    (32, 20000),
    (42, 26000),
    (54, 32800),
    (65, 39500),
    (76, 46200),
    (88, 53200),
    (100, 60300),
    (112, 67300),
];

fn screen(ai: &mut FastAI, mut st: Stacker) -> (usize, usize) {
    let mut tracker = BagTracker::new();
    let mut d = 0;
    let mut gate = 0;
    for lock in 0..=GATES.last().unwrap().0 {
        let snap = st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6);
        let mask = tracker.observe(snap.hold, &snap.queue);
        let ctx = GameContext {
            garbage_rows: Some(st.garbage_rows() as u16),
            remaining_garbage: Some(100 - d),
            next_bag_mask: Some(mask),
        };
        let mv = ai.search_with_ctx(&snap, ctx).expect("no move in prefix");
        if lock == GATES[gate].0 {
            let extension = i32::from(mask.count_ones() == 1) - i32::from(snap.hold.is_none());
            let estimate = i32::from(d) * 1000 + 1000 - mv.rating as i32 - extension * 510;
            if estimate < GATES[gate].1 {
                return (gate, d as usize);
            }
            gate += 1;
            if gate == GATES.len() {
                break;
            }
        }
        let mut keys = mv.inputs;
        assert_eq!(keys.pop(), Some(Input::HD));
        st.run(keys);
        let dug = st.hard_drop().1;
        assert!(dug <= 1);
        d += dug as u16;
        assert!(!st.is_top_out());
    }
    (gate, d as usize)
}

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    let mut net = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    net.prepare_fast();
    cfg.spatial_model = Some(Arc::new(net));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(LandingCache::On);
    ai.set_panel(Some(Panel::Margin));
    let mut buf = Vec::new();
    io::stdin().read_to_end(&mut buf).unwrap();
    assert_eq!(buf.len() % 8, 0);
    let mut counts = vec![0; GATES.len() + 1];
    for raw in buf.chunks_exact(8) {
        let seed = u64::from_le_bytes(std::convert::TryInto::try_into(raw).unwrap());
        let mut cfg = Config::jstris_100l(Some(seed));
        cfg.jstris_first_bag = false;
        let (gate, dug) = screen(&mut ai, Stacker::new(rules.clone(), cfg));
        counts[gate] += 1;
        if gate + 2 >= GATES.len() {
            println!("{seed} {gate} {dug}")
        }
    }
    println!("{}", serde_json::to_string(&counts).unwrap());
}
