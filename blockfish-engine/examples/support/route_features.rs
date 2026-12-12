//! Export candidate afterstates from a public observation for route imitation.
use super::*;
use blockfish::ai::{
    spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
    SpatialValueModel,
};

fn piece(value: &Value) -> u8 {
    "IOTSZJL".find(value.as_str().unwrap()).unwrap() as u8
}

fn board(rows: &Value, garbage: &Value) -> FastBoard {
    let mut b = FastBoard::empty();
    b.garbage_rows = garbage.as_u64().unwrap() as u8;
    for (y, row) in rows.as_array().unwrap().iter().enumerate() {
        let bits = row.as_u64().unwrap() as u16;
        if bits != 0 {
            b.rows = (y + 1) as u8;
            b.data[y] |= bits;
        }
    }
    b
}

pub(super) fn export(records: Vec<Value>) {
    let scratch = std::env::args().nth(1).as_deref()==Some("--nine-features");
    let spatial = (!scratch).then(|| SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap());
    let check: Option<blockfish::ai::nine::Nine> = if scratch {
        std::env::args().nth(2).map(|p| serde_json::from_slice(&std::fs::read(p).unwrap()).unwrap())
    } else { None };
    let shapes = FastShapeTable::jstris_180();
    let mut generator = FastPlaceGen::new();
    for step in records {
        let obs = &step["obs"];
        let q: Vec<_> = std::iter::once(&obs["cur"])
            .chain(obs["q"].as_array().unwrap()).map(piece).collect();
        assert_eq!(q.len(), 6);
        let held = obs["hold"].as_str().map(|_| piece(&obs["hold"]));
        let root = board(&obs["rows"], &obs["g"]);
        let target = board(&step["after_rows"], &step["after_g"]);
        let mut seen = HashSet::new();
        let mut candidates = Vec::new();
        let mut chosen = None;
        for (p, swap, cursor, hold) in sources(0, held, &q, false) {
            // Match the first expansion of BeamSearcher::solve_endgame_ds.
            let hand = hold.or_else(|| q.get(cursor).copied());
            let start = cursor + usize::from(hold.is_none());
            let avail = q[start..start + 3].iter().fold(0u8, |m,&x| m | (1 << x));
            let mut moves = Vec::new();
            generator.generate_for_state(&shapes, &root, Some(p), None, &mut moves);
            for fp in moves {
                let mut child = root;
                let orient = &shapes.shapes[p as usize].orients[fp.tf.2 as usize];
                child.place_and_sift(orient, fp.norm_i, fp.norm_j);
                if child.rows >= 20 || child.garbage_rows == 0 || !seen.insert((child,swap)) {
                    continue;
                }
                if child == target && step["swap"] == swap {
                    chosen = Some(candidates.len());
                }
                if scratch {
                    let mut ids = Vec::new();
                    blockfish::ai::nine::encode(&child,hand,avail,|id| ids.push(id));
                    candidates.push(json!([child.garbage_rows,ids,check.as_ref().map(|m|m.predict(&child,hand,avail))]));
                    continue;
                }
                let model = spatial.as_ref().unwrap();
                let mut bits = [0; SPARSE_DIM];
                let mut dense = [0.; DENSE_DIM];
                let n = extract_spatial_features_ex(&child, child.garbage_rows.into(), hand,
                    avail, model.needs_pe, &mut bits, &mut dense);
                let score = model.predict_extracted(&bits[..n], &dense);
                candidates.push(json!([&bits[..n],dense.to_vec(),score]));
            }
        }
        assert!(chosen.is_some(), "demonstrated lock missing from feature set");
        println!("{}", json!([chosen,candidates]));
    }
}
