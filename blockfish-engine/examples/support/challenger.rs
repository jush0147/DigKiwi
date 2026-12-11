use super::*;
use blockfish::ai::{BeamConfig, FastAI, GameContext, SpatialValueModel};
use std::sync::Arc;

pub(super) fn baseline() -> FastAI {
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(Arc::new(model));
    formal::configure(&mut cfg);
    FastAI::new(cfg)
}

pub(super) fn propose(ai: &mut FastAI, obs: &Snapshot, g: usize, mask: u8) -> Vec<Input> {
    let ctx = GameContext {
        garbage_rows: Some(g as u16),
        remaining_garbage: Some(g as u16),
        next_bag_mask: Some(mask),
    };
    let mut inputs = ai.search_with_ctx(obs, ctx).unwrap().inputs;
    assert_eq!(inputs.pop(), Some(Input::HD));
    inputs
}

pub(super) fn compare(
    s: &Search,
    obs: &Snapshot,
    g: usize,
    base: &[Input],
    candidate: &[Input],
    plan: &Value,
    used: bool,
    audit_done: &mut bool,
) -> (bool, bool, Value) {
    let q: Vec<_> = obs.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
    let h = obs.hold.map(|c| color_to_idx(c) as u8);
    let root = Node {
        board: FastBoard::from_basic_matrix(&obs.matrix, g as u16),
        hold: h,
        pos: 0,
        plan: vec![],
    };
    let project = |moves: &[Input]| {
        let mut st = public_stacker(&root, &q);
        st.run(moves.iter().copied());
        st.hard_drop();
        assert!(!st.is_top_out());
        let mut board =
            FastBoard::from_basic_matrix(&st.snapshot().unwrap().matrix, st.garbage_rows() as u16);
        for (x, &v) in st.deadline().iter().enumerate() {
            if v != ' ' {
                board.rows = 21;
                board.data[20] |= 1 << x;
            }
        }
        board
    };
    let b = project(base);
    let swap = base.first() == Some(&Input::Hold);
    let same = swap == (candidate.first() == Some(&Input::Hold)) && b == project(candidate);
    let digs = plan["digs"].as_u64().unwrap() as usize;
    let locks = plan["locks"].as_u64().unwrap() as usize;
    let mut tests = Vec::new();
    let mut take = false;
    if !same && digs > 0 {
        let (_, _, pos, held) = sources(0, h, &q, used)
            .into_iter()
            .find(|t| t.1 == swap)
            .unwrap();
        let horizon = q.len() + usize::from(h.is_some());
        let mut excluded = true;
        for (d, cap) in [(digs, locks), (digs + 1, horizon)] {
            if d > g {
                continue;
            }
            let query = |budget| {
                window_proof::conditional(&s.shapes, &q, (g - d) as u8, cap, b, pos, held, budget)
            };
            let (result, work) = query(s.proof_limit);
            let audit = if result == "UNKNOWN" && !*audit_done {
                *audit_done = true;
                Some(query(8_000_000))
            } else {
                None
            };
            tests.push(json!({"digs":d,"cap":cap,"result":result,"work":work,"audit8m":audit}));
            if result != "EXCLUDED" {
                excluded = false;
                break;
            }
        }
        take = excluded;
    }
    (
        take,
        same,
        json!({"base":format!("{:?}",base),"candidate":format!("{:?}",candidate),
        "take":take,"same":same,"tests":tests,"after_empty_hold":used}),
    )
}
