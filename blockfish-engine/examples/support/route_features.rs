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
    let joins = std::env::args().nth(1).as_deref() == Some("--nine-joins");
    let scratch = std::env::args().nth(1).as_deref()==Some("--nine-features");
    let spatial = (!scratch && !joins).then(|| SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap());
    use blockfish::ai::nine::Preview;
    let mode = std::env::args().nth(2);
    let check: Option<blockfish::ai::nine::Nine> = if scratch && !matches!(mode.as_deref(), Some("--ordered" | "--sorted")) {
        std::env::args().nth(2).map(|p| serde_json::from_slice(&std::fs::read(p).unwrap()).unwrap())
    } else { None };
    let preview = match mode.as_deref() {
        Some("--ordered") => Preview::Ordered,
        Some("--sorted") => Preview::Sorted,
        _ => check.as_ref().map_or(Preview::Legacy, |net| net.preview),
    };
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
        let mut alternatives = Vec::new();
        let entry = Node { board: root, pos: 0, hold: held, plan: Vec::new() };
        let goal = step.get("goal").map(|v| {
            for state in [obs, v] {
                assert!(state["deadline"].as_array().unwrap().iter().all(|c| c == " "));
            }
            let pos = v["draws"].as_u64().unwrap() - obs["draws"].as_u64().unwrap();
            assert!((2..=3).contains(&pos));
            (board(&v["rows"], &v["g"]), pos as usize, v["hold"].as_str().map(|_| piece(&v["hold"])))
        });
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
                if joins {
                    let id = candidates.len();
                    candidates.push(Value::Null);
                    if Some(id) == chosen {
                        continue;
                    }
                    // Only source and board information available at the entry is
                    // used for both locks. Compare the resulting source cursor too.
                    let (end, pos, final_hold) = goal.unwrap();
                    let mut first = fp;
                    first.did_hold = swap;
                    'second: for (kind, exchange, next, held2) in sources(cursor, hold, &q, false) {
                        if next != pos || held2 != final_hold {
                            continue;
                        }
                        let mut moves2 = Vec::new();
                        generator.generate_for_state(&shapes, &child, Some(kind), None, &mut moves2);
                        for mut second in moves2 {
                            let mut b = child;
                            let o = &shapes.shapes[kind as usize].orients[second.tf.2 as usize];
                            b.place_and_sift(o, second.norm_i, second.norm_j);
                            if b != end {
                                continue;
                            }
                            second.did_hold = exchange;
                            let n = Node { board: b, pos, hold: held2, plan: vec![first,second] };
                            let keys = verify_plan(&entry, &n, &q, false, &[], &shapes);
                            if keys.len() == 2 {
                                let rows: Vec<_> = (0..20).map(|y| child.row(y) & 1023).collect();
                                alternatives.push(json!({"id":id,"keys":keys,"rows":rows,
                                                         "g":child.garbage_rows,"swap":swap}));
                                break 'second;
                            }
                        }
                    }
                    continue;
                }
                if scratch {
                    let mut ids = Vec::new();
                    blockfish::ai::nine::encode(&child,hand,avail,|id| ids.push(id));
                    preview.encode(hold.is_some(), &q[cursor..], |id| ids.push(id));
                    let score = check.as_ref().map(|m| m.predict_queue(&child, hand, avail, hold.is_some(), &q[cursor..]));
                    candidates.push(json!([child.garbage_rows,ids,score]));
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
        if joins {
            println!("{}", json!([chosen, candidates.len(), alternatives]));
        } else {
            println!("{}", json!([chosen,candidates]));
        }
    }
}
