#[path = "support/formal.rs"]
mod formal;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::*, panel::Panel, BagTracker, BeamConfig, FastAI, GameContext, LandingCache,
        SpatialValueModel,
    },
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{
    io::{self, BufRead},
    sync::Arc,
};
fn game(seed: u64, reject: bool) -> Stacker {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = reject;
    Stacker::new(Ruleset::jstris_180().into(), cfg)
}
fn path(s: &str) -> Vec<Input> {
    s.trim_start_matches('[')
        .trim_end_matches(']')
        .split(", ")
        .filter(|p| !p.is_empty())
        .map(|p| match p {
            "Left" => Input::Left,
            "Right" => Input::Right,
            "CW" => Input::CW,
            "CCW" => Input::CCW,
            "Rot180" => Input::Rot180,
            "SD" => Input::SD,
            "Hold" => Input::Hold,
            _ => panic!("invalid input {}", p),
        })
        .collect()
}
fn rows(st: &Stacker) -> Vec<u16> {
    let mut v = vec![0; 20];
    for ((i, j), _) in st.matrix() {
        v[i as usize] |= 1 << j;
    }
    v
}
fn main() {
    let args: Vec<usize> = std::env::args()
        .skip(1)
        .map(|x| x.parse().unwrap())
        .collect();
    let mut it = io::stdin()
        .lock()
        .lines()
        .map(|l| serde_json::from_str::<Value>(&l.unwrap()).unwrap());
    let mut st = game(
        it.next().unwrap()["seed"]
            .as_str()
            .unwrap()
            .parse()
            .unwrap(),
        false,
    );
    let mut tracker = BagTracker::new();
    let mut rem = 100usize;
    let (entry, mask) = loop {
        let t = it.next().unwrap();
        let snap = st.snapshot().unwrap();
        let bm = tracker.observe(snap.hold, &snap.queue);
        assert_eq!(t["rows"], json!(rows(&st)));
        assert_eq!(t["q"], json!(st.next()));
        assert_eq!(t["cur"], json!(st.current_piece_type()));
        assert_eq!(t["hold"], json!(st.held()));
        assert_eq!(t["mask"], bm);
        assert_eq!(t["remaining"], rem);
        assert_eq!(t["spawned"], st.garbage_spawned());
        if t["turn"] == args[1] {
            break (t, bm);
        }
        st.run(path(t["path"].as_str().unwrap()));
        rem -= st.hard_drop().1;
    };
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    cfg.spatial_model = Some(Arc::new(model));
    let snap = st.snapshot().unwrap();
    let board = FastBoard::from_basic_matrix(&snap.matrix, st.garbage_rows() as u16);
    let fst = FastShapeTable::jstris_180();
    let mut places = Vec::new();
    FastPlaceGen::new().generate_for_state(
        &fst,
        &board,
        Some(color_to_idx(snap.queue[0]) as u8),
        Some(color_to_idx(snap.hold.unwrap()) as u8),
        &mut places,
    );
    let mut roots = entry["panel"][0].as_array().unwrap().clone();
    roots.sort_by_key(|v| (v["ranking"].as_i64(), v["root"].as_u64()));
    for w in args[2]..args[3] {
        let seed = 820030000u64 + (args[0] * 100 + w) as u64;
        let base = st.conditional_cheese(seed, mask);
        for root in roots.iter().take(2) {
            let mut ai = FastAI::new(cfg.clone());
            ai.set_landing_cache(LandingCache::On);
            ai.set_panel(Some(Panel::Margin));
            let fp = places[root["root"].as_u64().unwrap() as usize];
            assert_eq!(
                root["action"],
                json!([
                    idx_to_color(fp.color_idx as usize).as_char(),
                    fp.norm_i,
                    fp.norm_j,
                    fp.tf.2 as u8,
                    fp.did_hold
                ])
            );
            let mut tr = tracker.clone();
            let mut g = base.clone();
            let mut r = rem;
            let mut trace = vec![];
            for step in 0..10 {
                let s = g.snapshot().unwrap();
                let bm = if step == 0 {
                    mask
                } else {
                    tr.observe(s.hold, &s.queue)
                };
                let (mut keys, nodes) = if step == 0 {
                    (ai.inputs_for_place(&s.matrix, fp).unwrap(), 0)
                } else {
                    let mv = ai
                        .search_with_ctx(
                            &s,
                            GameContext {
                                garbage_rows: Some(g.garbage_rows() as u16),
                                remaining_garbage: Some(r as u16),
                                next_bag_mask: Some(bm),
                            },
                        )
                        .unwrap();
                    (mv.inputs, mv.nodes_evaluated)
                };
                assert_eq!(keys.pop(), Some(Input::HD));
                let mut t = json!({"rows":rows(&g),"g":g.garbage_rows(),"spawned":g.garbage_spawned(),"rem":r,"hold":g.held(),"cur":g.current_piece_type(),"next":g.next(),"mask":bm,"keys":format!("{:?}",keys),"nodes":nodes});
                g.run(keys);
                t["ghost"] = json!(g.current_piece_ghost());
                r -= g.hard_drop().1;
                assert!(!g.is_top_out());
                t["dug"] = json!(rem - r);
                trace.push(t);
            }
            // Offline generator audit only, after all decisions.
            println!(
                "{}",
                json!({"case":args[0],"world":w,"seed":seed,"root":root["root"],"trace":trace,"final":rows(&g),"g":g.garbage_rows(),"spawned":g.garbage_spawned(),"pieces":base.peek_future_pieces(21),"holes":base.peek_future_holes(30)})
            );
        }
    }
}
