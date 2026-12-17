//! Certify a pair of first moves for a public, finite, nonempty-hold state.
use super::*;
use blockfish::ai::{
    spatial_val::{extract_spatial_features, DENSE_DIM, SPARSE_DIM},
    SpatialValueModel,
};

pub(super) fn generate(rows: Vec<Value>) {
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let mut solver = Search {
        gen: FastPlaceGen::new(),
        shapes: FastShapeTable::jstris_180(),
        nodes: 0,
        width: 80,
        clearance_probe: true,
        certify: false,
        audit_limit: None,
        retain_setup: true,
        proof_limit: 24000,
    };
    let mut judge = route::Judge::new();
    for r in rows {
        let start = cpu_us();
        let label = label(&mut solver, &model, &mut judge, &r);
        println!(
            "{}",
            json!({"source":r["source"],"turn":r["turn"],"label":label,"cpu_us":cpu_us()-start})
        );
    }
}

fn label(
    s: &mut Search,
    m: &SpatialValueModel,
    judge: &mut route::Judge,
    r: &Value,
) -> Option<Value> {
    let idx = |v: &Value| {
        (0..7)
            .find(|&i| Some(idx_to_color(i).as_char()) == v.as_str().unwrap().chars().next())
            .unwrap() as u8
    };
    let q: Vec<_> = std::iter::once(&r["cur"])
        .chain(r["q"].as_array()?)
        .map(idx)
        .collect();
    assert_eq!(q.len(), 6);
    assert!(r["deadline"].as_array()?.iter().all(|v| v == " "));
    let mut b = FastBoard::empty();
    for (i, row) in r["rows"].as_array()?.iter().enumerate() {
        let bits = row.as_u64()? as u16;
        if bits != 0 {
            b.rows = i as u8 + 1;
            b.data[i] |= bits;
        }
    }
    b.garbage_rows = r["g"].as_u64()? as u8;
    let mask = r["mask"].as_u64()? as u8;
    let root = Node {
        board: b,
        pos: 0,
        hold: Some(idx(&r["hold"])),
        plan: vec![],
    };
    let best = s.extend(root.clone(), &q, false, b.garbage_rows)?;
    let k = best.plan.len();
    if best.board.garbage_rows != 0 || !(2..=6).contains(&k) {
        return None;
    }
    let keys = verify_plan(&root, &best, &q, false, &[], &s.shapes);
    if keys.len() != k {
        return None;
    }
    let mut children = s.children(&root, &q, false);
    let good = children
        .iter()
        .find(|n| same(&n.plan[0], &best.plan[0]))?
        .clone();
    let value =
        |n: &Node| m.evaluate_board_with_bag(&n.board, n.board.garbage_rows.into(), n.hold, mask);
    children.sort_by_cached_key(|n| value(n));
    let features = |n: &Node| {
        let mut bits = [0; SPARSE_DIM];
        let mut dense = [0.; DENSE_DIM];
        extract_spatial_features(
            &n.board,
            n.board.garbage_rows.into(),
            n.hold,
            mask,
            &mut bits,
            &mut dense,
        );
        json!({"dense":dense.to_vec(),"score":value(n)})
    };
    let mut tried = HashSet::new();
    for bad in children {
        if (bad.board == good.board && bad.hold == good.hold)
            || !tried.insert((bad.board, bad.hold))
        {
            continue;
        }
        let (status, work) =
            window_proof::conditional(&s.shapes, &q, 0, k, bad.board, bad.pos, bad.hold, 24000);
        if status != "EXCLUDED" {
            continue;
        }
        let alternative = verify_plan(&root, &bad, &q, false, &[], &s.shapes);
        if alternative.len() != 1 {
            continue;
        }
        let mut costs = vec![];
        let mut rng = 0x428ce57u64 + r["source"].as_u64()? * 100 + r["turn"].as_u64()?;
        for _ in 0..4 {
            let mut stream = q.clone();
            let mut bag = mask;
            while stream.len() < 60 {
                rng = rng.wrapping_add(0x9e3779b97f4a7c15);
                let mut z = rng;
                z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
                z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
                let rank =
                    ((u128::from(z ^ (z >> 31)) * u128::from(bag.count_ones())) >> 64) as usize;
                let p = (0..7).filter(|p| bag & (1 << p) != 0).nth(rank).unwrap();
                stream.push(p);
                bag = route::consume(bag, p);
            }
            let st = public_stacker(&root, &stream);
            costs.push([
                judge.rollout(st.clone(), mask, &[parse(&keys[0])]),
                judge.rollout(st, mask, &[parse(&alternative[0])]),
            ]);
        }
        return Some(
            json!({"public":r,"good":features(&good),"bad":features(&bad),"keys":keys,
            "alternative":alternative[0],"budget":k,"excluded_work":work,"paired":costs}),
        );
    }
    None
}

// Independent stream reconstruction is performed by the Python auditor.
pub(super) fn audit_streams(records: Vec<Value>) {
    let mut judge = route::Judge::new();
    for record in records {
        let r = &record["public"];
        let mut board = FastBoard::empty();
        for (i, row) in r["rows"].as_array().unwrap().iter().enumerate() {
            let bits = row.as_u64().unwrap() as u16;
            if bits != 0 {
                board.rows = i as u8 + 1;
                board.data[i] |= bits;
            }
        }
        board.garbage_rows = r["g"].as_u64().unwrap() as u8;
        let root = Node {
            board, pos: 0, plan: vec![],
            hold: Some("IOTSZJL".find(r["hold"].as_str().unwrap()).unwrap() as u8),
        };
        let stream: Vec<u8> = record["stream"].as_array().unwrap().iter()
            .map(|p| p.as_u64().unwrap() as u8).collect();
        let st = public_stacker(&root, &stream);
        let mask = r["mask"].as_u64().unwrap() as u8;
        let mut costs = Vec::new();
        for action in record["actions"].as_array().unwrap() {
            let game = st.clone();
            let queue = game.snapshot().unwrap().queue;
            assert!(queue.iter().map(|&c| color_to_idx(c) as u8).eq(stream.iter().copied()));
            costs.push(judge.rollout(game, mask, &[parse(action.as_str().unwrap())]));
        }
        println!("{}", json!(costs));
    }
}
