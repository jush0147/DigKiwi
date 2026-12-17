//! Bounded exact-value checks. Only a complete relaxed negative can exclude
//! physical solutions; every positive plan is replayed by the caller.
use super::{idx_to_color, rating, sources, FastBoard, FastShapeTable, Node, Search};
use blockfish::ai::fast::{FastOrient, EMPTY_ROW, FULL_ROW};
use serde_json::{json, Value};
use std::collections::HashMap;

pub(super) const STATE_LIMIT: usize = 24_000;
type Key = (FastBoard, usize, Option<u8>, usize);

struct Query<'a> {
    q: &'a [u8],
    roof_bound: bool,
    goal: u8, // desired remaining rows
    cap: usize,
    used: bool,
    work: usize,
    limit: usize,
    cache: HashMap<Key, bool>,
}

// Stacker uses visible cells for motion, then sifts the visible matrix and
// deadline together on lock. Ignore spawn reachability for a safe superset.
fn grounded_lock(b: FastBoard, o: &FastOrient, y: usize, x: u16) -> Option<FastBoard> {
    if y >= 20 {
        return None;
    }
    let mut next = b;
    let mut supported = y == 0;
    let mut clear = false;
    for k in 0..usize::from(o.mat_rows) {
        let row = y + k;
        let mask = o.row_masks[k] << x;
        if row < 20 && b.row(row) & mask != 0 {
            return None;
        }
        if row > 0 && row <= 20 && b.row(row - 1) & mask != 0 {
            supported = true;
        }
        if row <= 20 {
            next.data[row] = b.row(row) | mask;
            clear |= next.data[row] == FULL_ROW;
        }
    }
    if !supported {
        return None;
    }
    next.rows = b.rows.max((y + usize::from(o.mat_rows)).min(21) as u8);
    if clear {
        let mut dst = 0;
        for src in 0..usize::from(next.rows) {
            if next.data[src] == FULL_ROW {
                if src < usize::from(b.garbage_rows) {
                    next.garbage_rows -= 1;
                }
            } else {
                next.data[dst] = next.data[src];
                dst += 1;
            }
        }
        next.data[dst..usize::from(next.rows)].fill(EMPTY_ROW);
        while dst > 0 && next.data[dst - 1] == EMPTY_ROW {
            dst -= 1;
        }
        next.rows = dst as u8;
    }
    Some(next)
}

// A one-cell garbage hole plus at most one cell above it cannot contain
// a connected tetromino. Contiguous occupied roofs in that column must
// disappear before a piece can reach the hole. Clearing other rows cannot
// separate the roofs. Use only visible rows below the deadline.
fn required_roof_cells(b: FastBoard) -> usize {
    let g = usize::from(b.garbage_rows);
    if g == 0 || g >= 19 {
        return 0;
    }
    let hole = !b.row(g - 1) & 1023;
    if hole.count_ones() != 1 || (g > 1 && b.row(g - 2) & hole == 0) {
        return 0;
    }
    let above = b.row(g);
    let start = if above & hole != 0 {
        g
    } else {
        let sides = ((hole << 1) | (hole >> 1)) & 1023;
        if above & sides != sides {
            return 0;
        }
        g + 1
    };
    (start..20)
        .take_while(|&y| b.row(y) & hole != 0)
        .map(|y| (!b.row(y) & 1023).count_ones() as usize)
        .sum()
}

impl Query<'_> {
    fn possible(
        &mut self,
        shapes: &FastShapeTable,
        b: FastBoard,
        pos: usize,
        h: Option<u8>,
        depth: usize,
    ) -> Result<bool, ()> {
        if b.garbage_rows <= self.goal {
            return Ok(true);
        }
        let need = usize::from(b.garbage_rows - self.goal);
        let left = self.cap - depth;
        if need > left {
            return Ok(false);
        }
        if self.roof_bound && required_roof_cells(b) > 4 * (left - need) {
            return Ok(false);
        }
        let non_o = self
            .q
            .get(pos..)
            .unwrap_or(&[])
            .iter()
            .copied()
            .chain(h)
            .filter(|&p| idx_to_color(p as usize).as_char() != 'O')
            .count();
        if need > non_o {
            return Ok(false);
        }
        let key = (b, pos, h, depth);
        if let Some(&v) = self.cache.get(&key) {
            return Ok(v);
        }
        self.work += 1;
        if self.work > self.limit {
            return Err(());
        }
        let mut ok = false;
        'source: for (p, _, j, held) in sources(pos, h, self.q, self.used && depth == 0) {
            let mut seen = Vec::new();
            for o in &shapes.shapes[p as usize].orients {
                if seen.contains(&o.row_masks) {
                    continue;
                }
                seen.push(o.row_masks);
                let bottom = usize::from(b.garbage_rows - 1);
                let top = if left == need {
                    bottom
                } else {
                    usize::from(b.rows)
                };
                for y in bottom..=top {
                    for x in 0..=10 - o.mat_cols {
                        let Some(next) = grounded_lock(b, o, y, x) else {
                            continue;
                        };
                        if self.possible(shapes, next, j, held, depth + 1)? {
                            ok = true;
                            break 'source;
                        }
                    }
                }
            }
        }
        self.cache.insert(key, ok);
        Ok(ok)
    }

    fn witness(&mut self, engine: &mut Search, n: Node) -> Result<Option<Node>, ()> {
        if n.board.garbage_rows <= self.goal {
            return Ok(Some(n));
        }
        let depth = n.plan.len();
        if !self.possible(&engine.shapes, n.board, n.pos, n.hold, depth)? {
            return Ok(None);
        }
        self.work += 1;
        if self.work > self.limit {
            return Err(());
        }
        let mut cs = engine.children(&n, self.q, self.used && depth == 0);
        cs.sort_by_cached_key(|c| (c.board.garbage_rows, rating(&c.board)));
        for c in cs {
            if let Some(sol) = self.witness(engine, c)? {
                return Ok(Some(sol));
            }
        }
        Ok(None)
    }
}

pub(super) fn improve(
    engine: &mut Search,
    root: &Node,
    q: &[u8],
    used: bool,
    mut best: Node,
    limit: usize,
) -> (Node, bool, Value) {
    let g = usize::from(root.board.garbage_rows);
    let horizon = q.len() + usize::from(root.hold.is_some());
    let upper = g.min(
        q.iter()
            .copied()
            .chain(root.hold)
            .filter(|&p| idx_to_color(p as usize).as_char() != 'O')
            .count(),
    );
    let mut logs = vec![];
    let mut excluded = vec![0; upper + 1];
    for digs in (1..=upper).rev() {
        if digs < g - usize::from(best.board.garbage_rows) {
            break;
        }
        for cap in digs..=horizon {
            if digs == g - usize::from(best.board.garbage_rows) && cap >= best.plan.len() {
                break;
            }
            let mut test = Query {
                q,
                roof_bound: engine.clearance_probe,
                goal: (g - digs) as u8,
                cap,
                used,
                work: 0,
                limit,
                cache: HashMap::new(),
            };
            let mut reason = None;
            let result = match test.possible(&engine.shapes, root.board, 0, root.hold, 0) {
                Ok(false) => {
                    excluded[digs] = cap;
                    "PROVED-UNSAT"
                }
                Ok(true) => match test.witness(engine, root.clone()) {
                    Ok(Some(n)) => {
                        best = n;
                        "FOUND"
                    }
                    Ok(None) => {
                        reason = Some("witness_missing");
                        "UNKNOWN"
                    }
                    Err(()) => {
                        reason = Some("witness_limit");
                        "UNKNOWN"
                    }
                },
                Err(()) => {
                    reason = Some("geometry_limit");
                    "UNKNOWN"
                }
            };
            logs.push(json!([digs, cap, result, test.work, reason]));
            if result == "FOUND" {
                break;
            }
        }
    }
    let digs = g - usize::from(best.board.garbage_rows);
    let optimal = digs > 0
        && (digs == upper || excluded[digs + 1] == horizon)
        && (best.plan.len() == digs || excluded[digs] >= best.plan.len() - 1);
    (best, optimal, json!(logs))
}

#[cfg(test)]
mod tests {
    use super::*;
    use block_stacker::{Ruleset, Stacker};
    use std::rc::Rc;

    #[test]
    fn two_cell_pocket_requires_both_roofs_to_clear() {
        let mut b = FastBoard::empty();
        let rows = [1019, 1021, 767, 1007, 991, 1007, 767, 704, 832, 384];
        b.rows = rows.len() as u8;
        b.garbage_rows = 7;
        for (i, bits) in rows.iter().enumerate() {
            b.data[i] |= *bits;
        }
        assert_eq!(required_roof_cells(b), 15);
        b.data[7] &= !(1 << 9); // Side entrance opens.
        assert_eq!(required_roof_cells(b), 0);
    }

    fn board(s: &Stacker) -> FastBoard {
        let mut b = FastBoard::empty();
        for ((y, x), _) in s.matrix() {
            b.data[y as usize] |= 1 << x;
            b.rows = b.rows.max(y as u8 + 1);
        }
        for (x, &c) in s.deadline().iter().enumerate() {
            if c != ' ' {
                b.data[20] |= 1 << x;
                b.rows = 21;
            }
        }
        b.garbage_rows = s.garbage_rows() as u8;
        b
    }

    #[test]
    fn partial_o_locks_match_stacker_with_deadline_overlap_and_clears() {
        let shapes = FastShapeTable::jstris_180();
        let piece = 1;
        assert_eq!(idx_to_color(piece).as_char(), 'O');
        for full_visible in [false, true] {
            for fill in [vec![], vec![0], vec![0, 1, 6, 7, 8, 9]] {
                let mut cells = vec![];
                for y in 0..19 {
                    cells.push(((y, 0), 'T'));
                }
                if full_visible {
                    for x in 2..10 {
                        cells.push(((19, x), 'T'));
                    }
                }
                let deadline: Vec<_> = fill.into_iter().map(|x| (x, 'Z')).collect();
                let mut st = Stacker::from_jstris_state(
                    Rc::new(Ruleset::jstris_180()),
                    &cells,
                    &deadline,
                    'O',
                    None,
                    &['I', 'T', 'L', 'J', 'S'],
                );
                assert!(!st.is_top_out());
                for _ in 0..4 {
                    st.move_horizontal(-1);
                }
                let (p, y, x, r) = st.current_piece_ghost().unwrap();
                let coords: Vec<_> = st
                    .ruleset()
                    .coords(p, r)
                    .map(|(dy, dx)| (y + dy as i16, x + dx as i16))
                    .collect();
                let low = coords.iter().map(|v| v.0).min().unwrap();
                let left = coords.iter().map(|v| v.1).min().unwrap();
                assert_eq!((low, left), (19, 0));
                let next =
                    grounded_lock(board(&st), &shapes.shapes[piece].orients[0], 19, 0).unwrap();
                st.hard_drop();
                assert!(next == board(&st));
            }
        }
    }

    #[test]
    fn compare_ghost_locks_for_all_seven_shapes() {
        let shapes = FastShapeTable::jstris_180();
        let mut partial = 0;
        let mut clipped = 0;
        for piece in 0..7 {
            let typ = idx_to_color(piece).as_char();
            for height in [2, 16, 18, 19, 20] {
                let mut cells: Vec<_> = (1..10).map(|x| ((0, x), 'G')).collect();
                for y in 1..height {
                    for x in 0..3 {
                        cells.push(((y, x), 'T'));
                    }
                }
                // Trigger the one-row I spawn shift on the right while leaving
                // a passage to the tower on the left for a vertical lock.
                if height >= 18 {
                    cells.push(((19, 6), 'T'));
                }
                for rot in 0..4 {
                    let mut st = Stacker::from_jstris_state(
                        Rc::new(Ruleset::jstris_180()),
                        &cells,
                        &[(1, 'Z')],
                        typ,
                        None,
                        &['I', 'T', 'O', 'J', 'L'],
                    );
                    for _ in 0..rot {
                        st.rotate(1);
                    }
                    for _ in 0..6 {
                        st.move_horizontal(-1);
                    }
                    let (_, y, x, r) = st.current_piece_ghost().unwrap();
                    let coords: Vec<_> = st
                        .ruleset()
                        .coords(typ, r)
                        .map(|(i, j)| (i as i16 + y, j as i16 + x))
                        .collect();
                    let low = coords.iter().map(|v| v.0).min().unwrap();
                    let left = coords.iter().map(|v| v.1).min().unwrap();
                    let high = coords.iter().map(|v| v.0).max().unwrap();
                    let mut masks = [0u16; 4];
                    for (i, j) in coords {
                        masks[(i - low) as usize] |= 1 << (j - left);
                    }
                    let orient = shapes.shapes[piece]
                        .orients
                        .iter()
                        .find(|o| o.row_masks == masks)
                        .unwrap();
                    let predicted = grounded_lock(board(&st), orient, low as usize, left as u16);
                    st.hard_drop();
                    if low >= 20 {
                        assert!(predicted.is_none() && st.is_top_out());
                    } else {
                        assert!(predicted.unwrap() == board(&st));
                        partial += usize::from(high >= 20);
                        clipped += usize::from(high > 20);
                    }
                }
            }
        }
        assert!(partial > 0 && clipped > 0);
    }

    #[test]
    fn deadline_and_visible_row_sift_together() {
        let shapes = FastShapeTable::jstris_180();
        let mut b = FastBoard::empty();
        b.rows = 21;
        b.data[18] |= 1;
        b.data[19] = FULL_ROW ^ 3;
        b.data[20] = FULL_ROW ^ 2;
        let next = grounded_lock(b, &shapes.shapes[1].orients[0], 19, 0).unwrap();
        assert_eq!(next.rows, 19);
        assert_eq!(next.row(18) & 1023, 1);
        assert_eq!(next.row(17), EMPTY_ROW);
        assert_eq!(next.row(19), EMPTY_ROW);
    }

    #[test]
    fn vertical_i_is_clipped_before_sifting_and_deadline_does_not_support() {
        let shapes = FastShapeTable::jstris_180();
        let vertical = shapes.shapes[0]
            .orients
            .iter()
            .find(|o| o.mat_rows == 4)
            .unwrap();
        let mut b = FastBoard::empty();
        b.rows = 21;
        b.data[17] |= 1;
        b.data[18] = FULL_ROW ^ 1;
        b.data[20] |= 1;
        let next = grounded_lock(b, vertical, 18, 0).unwrap();
        assert_eq!(next.rows, 20);
        assert_eq!(next.row(18) & 1023, 1);
        assert_eq!(next.row(19) & 1023, 1);
        assert_eq!(next.row(20), EMPTY_ROW);
        assert!(grounded_lock(b, vertical, 20, 0).is_none());
    }
}

/// Can any continuation of this fixed first lock reach the target? A relaxed
/// positive admits the possibility; only a complete negative rules it out.
pub(super) fn conditional(
    shapes: &FastShapeTable,
    q: &[u8],
    goal: u8,
    cap: usize,
    board: FastBoard,
    pos: usize,
    hold: Option<u8>,
    limit: usize,
) -> (&'static str, usize) {
    let mut test = Query {
        q,
        goal,
        cap,
        used: false,
        work: 0,
        limit,
        cache: HashMap::new(),
        roof_bound: true,
    };
    let result = match test.possible(shapes, board, pos, hold, 1) {
        Ok(false) => "EXCLUDED",
        Ok(true) => "POSSIBLE",
        Err(()) => "UNKNOWN",
    };
    (result, test.work)
}

/// Budget sensitivity on a recorded public pre-hold observation. This only
/// reruns the geometry query; a relaxed positive still needs a physical path.
pub(super) fn audit_geometry(r: Value, digs: usize, cap: usize) -> Value {
    let index = |v: &Value| {
        let c = v.as_str().unwrap().chars().next().unwrap();
        (0..7).find(|&i| idx_to_color(i).as_char() == c).unwrap() as u8
    };
    assert!(r["deadline"].as_array().unwrap().iter().all(|v| v == " "));
    let mut b = FastBoard::empty();
    for (y, row) in r["rows"].as_array().unwrap().iter().enumerate() {
        let bits = row.as_u64().unwrap() as u16;
        if bits != 0 {
            b.rows = (y + 1) as u8;
            b.data[y] |= bits;
        }
    }
    b.garbage_rows = r["g"].as_u64().unwrap() as u8;
    let q: Vec<_> = std::iter::once(&r["cur"])
        .chain(r["q"].as_array().unwrap())
        .map(index)
        .collect();
    let hold = r["hold"].as_str().map(|_| index(&r["hold"]));
    let shapes = FastShapeTable::jstris_180();
    let run = |limit| {
        let start = super::cpu_us();
        let mut query = Query {
            q: &q,
            roof_bound: true,
            goal: b.garbage_rows - digs as u8,
            cap,
            used: false,
            work: 0,
            limit,
            cache: HashMap::new(),
        };
        let result = match query.possible(&shapes, b, 0, hold, 0) {
            Ok(false) => "EXCLUDED",
            Ok(true) => "POSSIBLE",
            Err(()) => "UNKNOWN",
        };
        json!({"limit":limit,"result":result,"work":query.work,"cpu_us":super::cpu_us()-start})
    };
    json!({"turn":r["turn"],"digs":digs,"cap":cap,"runs":[run(2_000_000),run(8_000_000)]})
}

/// Fixed first lock, followed by a finite source list. The caller manages
/// when each source is revealed and joins branch witnesses nonanticipatively.
pub(super) fn finish_branch(r: &Value) -> Value {
    use super::{cpu_us, parse, public_stacker, verify_plan, FastPlaceGen, StackerExt};
    let start = cpu_us();
    let piece = |v: &Value| {
        let c = v.as_str().unwrap().chars().next().unwrap();
        (0..7).find(|&i| idx_to_color(i).as_char() == c).unwrap() as u8
    };
    let mut board = FastBoard::empty();
    for (y, row) in r["rows"].as_array().unwrap().iter().enumerate() {
        let bits = row.as_u64().unwrap();
        if bits != 0 {
            board.data[y] |= bits as u16;
            board.rows = (y + 1) as u8;
        }
    }
    board.garbage_rows = r["g"].as_u64().unwrap() as u8;
    let obs = Node {
        board,
        hold: Some(piece(&r["hold"])),
        pos: 0,
        plan: vec![],
    };
    let mut q: Vec<_> = std::iter::once(&r["cur"])
        .chain(r["q"].as_array().unwrap())
        .map(piece)
        .collect();
    assert_eq!(q.len(), 6);
    if let Some(keys) = r["replay"].as_array() {
        // Only the verifier gets the draws in advance. The client checks that
        // the selected inputs agree for histories indistinguishable at a lock.
        q.extend(r["draws"].as_array().unwrap().iter().map(piece));
        let mut st = public_stacker(&obs, &q);
        let mut garbage = Vec::new();
        for path in std::iter::once(&r["action"]).chain(keys) {
            assert!(st.garbage_rows() > 0);
            st.run(parse(path.as_str().unwrap()));
            st.hard_drop();
            assert!(!st.is_top_out());
            garbage.push(st.garbage_rows());
        }
        assert!(garbage.len() <= r["budget"].as_u64().unwrap() as usize);
        assert_eq!(garbage.last(), Some(&0));
        return json!({"remaining":garbage});
    }
    let mut st = public_stacker(&obs, &q);
    st.run(parse(r["action"].as_str().unwrap()));
    st.hard_drop();
    assert!(!st.is_top_out() && st.deadline().iter().all(|&c| c == ' '));
    q.remove(0);
    q.extend(r["draws"].as_array().unwrap().iter().map(piece));
    let mut cap = r["budget"].as_u64().unwrap() as usize - 1;
    if let Some(action) = r["second"].as_str() {
        st.run(parse(action));
        st.hard_drop();
        assert!(!st.is_top_out() && st.deadline().iter().all(|&c| c == ' '));
        q.remove(0);
        cap -= 1;
    }
    let root = Node {
        board: FastBoard::from_basic_matrix(
            &st.snapshot().unwrap().matrix,
            st.garbage_rows() as u16,
        ),
        pos: 0,
        hold: Some(piece(&json!(st.held().unwrap()))),
        plan: vec![],
    };
    if r["verify_exclusion"] == true {
        assert!(cap <= q.len());
        let mut query = Query {
            q: &q,
            roof_bound: true,
            goal: 0,
            cap,
            used: false,
            work: 0,
            limit: 24_000,
            cache: HashMap::new(),
        };
        let answer = query.possible(&FastShapeTable::jstris_180(), root.board, 0, root.hold, 0);
        return json!({"excluded":matches!(answer, Ok(false)),"work":query.work});
    }
    assert_eq!(cap, q.len());
    let limit = r["limit"].as_u64().unwrap_or(2_000_000) as usize;
    let mut s = Search {
        gen: FastPlaceGen::new(),
        shapes: FastShapeTable::jstris_180(),
        nodes: 0,
        width: 1024,
        clearance_probe: true,
        certify: false,
        audit_limit: None,
        retain_setup: true,
        proof_limit: limit,
    };
    let mut test = Query {
        q: &q,
        goal: 0,
        cap,
        used: false,
        work: 0,
        limit,
        cache: HashMap::new(),
        roof_bound: true,
    };
    let check = |n: &Node| {
        if n.board.garbage_rows != 0 || n.plan.len() > cap {
            return None;
        }
        let keys = verify_plan(&root, n, &q, false, &[], &FastShapeTable::jstris_180());
        (keys.len() == n.plan.len()).then_some(keys)
    };
    let mut keys = if root.board.garbage_rows == 0 {
        Some(vec![])
    } else {
        s.extend(root.clone(), &q, false, root.board.garbage_rows)
            .as_ref()
            .and_then(check)
    };
    let status = if keys.is_some() {
        "FOUND"
    } else {
        match test.possible(&s.shapes, root.board, 0, root.hold, 0) {
            Ok(false) => "PROVED-UNSAT",
            Ok(true) => {
                if let Ok(Some(n)) = test.witness(&mut s, root.clone()) {
                    keys = check(&n);
                }
                if keys.is_some() {
                    "FOUND"
                } else {
                    "UNKNOWN"
                }
            }
            Err(()) => "UNKNOWN",
        }
    };
    json!({"status":status,"keys":keys,"work":test.work,"cpu_us":cpu_us()-start})
}

/// Increasing lock budgets in the six-lock deterministic nonempty-hold window.
/// The relaxed solver only prunes certified negatives. Positive branches are
/// resolved in Stacker's movement graph from spawn, including kick rotations.
pub(super) fn bounded_finish(r: &Value) -> Value {
    search_finish(r, false)
}

/// Offline diagnostic with the complete realized stream, never a policy.
pub(super) fn offline_physical(r: &Value) -> Value {
    search_finish(r, true)
}

fn search_finish(r: &Value, offline: bool) -> Value {
    use super::{cpu_us, public_stacker};
    use block_stacker::Stacker;
    use blockfish::Input;
    use std::collections::{HashSet, VecDeque};

    fn board(st: &Stacker) -> FastBoard {
        let mut b = FastBoard::empty();
        for ((y, x), _) in st.matrix() {
            b.data[y as usize] |= 1 << x;
            b.rows = b.rows.max(y as u8 + 1);
        }
        for (x, c) in st.deadline().iter().enumerate() {
            if *c != ' ' {
                b.data[20] |= 1 << x;
                b.rows = 21;
            }
        }
        b.garbage_rows = st.garbage_rows() as u8;
        b
    }
    fn physical(
        t: &mut Query<'_>,
        shapes: &FastShapeTable,
        st: Stacker,
        depth: usize,
        visited: &mut HashSet<Key>,
        motion: &mut usize,
        empty_start: bool,
    ) -> Result<Option<Vec<String>>, ()> {
        if st.garbage_rows() == 0 {
            return Ok(Some(vec![]));
        }
        let b = board(&st);
        let held = st
            .held()
            .map(|v| (0..7).find(|&i| idx_to_color(i).as_char() == v).unwrap() as u8);
        // Empty Hold advances the queue by an extra piece exactly once.
        let pos = depth + usize::from(empty_start && held.is_some());
        let key = (b, pos, held, depth);
        if !visited.insert(key) || !t.possible(shapes, b, pos, held, depth)? {
            return Ok(None);
        }
        for swap in [false, true] {
            let mut start = st.clone();
            let mut inputs = vec![];
            if swap {
                if st.held() == st.current_piece_type() {
                    continue;
                }
                start.hold();
                inputs.push(Input::Hold);
                if start.is_top_out() {
                    continue;
                }
            }
            let mut queue = VecDeque::from([(start, inputs)]);
            let mut seen = HashSet::new();
            let mut landings = HashSet::new();
            while let Some((state, path)) = queue.pop_front() {
                let (_, y, x, rot, ghost) = state.current_piece().unwrap();
                if !seen.insert((y, x, rot.rem_euclid(4))) {
                    continue;
                }
                *motion += 1;
                if *motion > 2_000_000 {
                    return Err(());
                }
                if landings.insert((ghost, x, rot.rem_euclid(4))) {
                    let mut child = state.clone();
                    child.hard_drop();
                    // At the sixth lock the next spawn is not in the root
                    // preview. Never use synthetic padding to decide survival.
                    if depth + 1 == t.q.len()
                        && child.garbage_rows() == 0
                        && child.deadline().iter().any(|&c| c != ' ')
                    {
                        return Err(());
                    }
                    if !child.is_top_out() {
                        if let Some(mut tail) =
                            physical(t, shapes, child, depth + 1, visited, motion, empty_start)?
                        {
                            tail.insert(0, format!("{:?}", path));
                            return Ok(Some(tail));
                        }
                    }
                }
                for input in [
                    Input::Left,
                    Input::Right,
                    Input::CW,
                    Input::CCW,
                    Input::Rot180,
                    Input::SD,
                ] {
                    let mut next = state.clone();
                    let ok = match input {
                        Input::Left => next.move_horizontal(-1),
                        Input::Right => next.move_horizontal(1),
                        Input::CW => next.rotate(1),
                        Input::CCW => next.rotate(-1),
                        Input::Rot180 => next.rotate(2),
                        _ => next.sonic_drop(),
                    };
                    if ok {
                        let mut p = path.clone();
                        p.push(input);
                        queue.push_back((next, p));
                    }
                }
            }
        }
        Ok(None)
    }
    let started = cpu_us();
    let piece = |v: &Value| {
        (0..7)
            .find(|&i| Some(idx_to_color(i).as_char()) == v.as_str().unwrap().chars().next())
            .unwrap() as u8
    };
    let (q, last, first, hold) = if offline {
        let q: Vec<_> = r["stream"].as_array().unwrap().iter().map(piece).collect();
        let cap = r["cap"].as_u64().unwrap() as usize;
        assert!(q.len() >= cap + 2);
        (q, cap, cap, r["hold"].as_str().map(|_| piece(&r["hold"])))
    } else {
        let q: Vec<_> = std::iter::once(&r["cur"])
            .chain(r["q"].as_array().unwrap()).map(piece).collect();
        assert_eq!(q.len(), 6);
        assert!(r["deadline"].as_array().unwrap().iter().all(|c| c == " "));
        (q, 6, r["g"].as_u64().unwrap() as usize, Some(piece(&r["hold"])))
    };
    let mut b = FastBoard::empty();
    for (y, v) in r["rows"].as_array().unwrap().iter().enumerate() {
        let bits = v.as_u64().unwrap() as u16;
        if bits != 0 {
            b.data[y] |= bits;
            b.rows = y as u8 + 1;
        }
    }
    b.garbage_rows = r["g"].as_u64().unwrap() as u8;
    let obs = Node {
        board: b,
        pos: 0,
        hold,
        plan: vec![],
    };
    // This optional pass can only supply a witness. A miss does not prune
    // anything in the subsequent physical search.
    if offline && r["try_witness"] == true {
        use super::{verify_plan, FastPlaceGen};
        let mut s = Search {
            gen: FastPlaceGen::new(),
            shapes: FastShapeTable::jstris_180(),
            nodes: 0,
            width: 4096,
            clearance_probe: true,
            certify: false,
            audit_limit: None,
            retain_setup: true,
            proof_limit: 0,
        };
        if let Some(n) = s.extend(obs.clone(), &q[..last+1], false, b.garbage_rows) {
            if n.board.garbage_rows == 0 && n.plan.len() <= last {
                let keys = verify_plan(&obs, &n, &q, false, &[], &s.shapes);
                if keys.len() == n.plan.len() {
                    return json!({"tests":[[last,"FOUND",0,0]], "beam_nodes":s.nodes,
                                  "route":keys,"cpu_us":cpu_us()-started});
                }
            }
        }
    }
    let mut st = public_stacker(&obs, &q);
    let mut depth = 0;
    let mut last = last;
    if let Some(path) = r["force_first"].as_str() {
        use super::{parse, StackerExt};
        assert!(!offline && hold.is_some());
        last = r["budget"].as_u64().unwrap() as usize;
        assert!(last <= 6 && last >= first);
        st.run(parse(path));
        st.hard_drop();
        assert!(!st.is_top_out());
        depth = 1;
    }
    let shapes = FastShapeTable::jstris_180();
    let mut logs = vec![];
    let mut route = None;
    for cap in first..=last {
        let mut t = Query {
            q: &q,
            roof_bound: r["disable_roof"] != true,
            goal: 0,
            cap,
            used: false,
            work: 0,
            limit: if offline {
                r["limit"].as_u64().unwrap_or(2_000_000) as usize
            } else {
                2_000_000
            },
            cache: HashMap::new(),
        };
        let mut motion = 0;
        let result = physical(
            &mut t,
            &shapes,
            st.clone(),
            depth,
            &mut HashSet::new(),
            &mut motion,
            hold.is_none(),
        );
        let status = match result {
            Ok(Some(mut p)) => {
                if depth == 1 {
                    p.insert(0, r["force_first"].as_str().unwrap().to_owned());
                }
                route = Some(p);
                "FOUND"
            }
            Ok(None) => "PROVED-UNSAT",
            Err(()) => "UNKNOWN",
        };
        logs.push(json!([cap, status, t.work, motion]));
        if route.is_some() {
            break;
        }
    }
    json!({"tests":logs,"route":route,"cpu_us":cpu_us()-started})
}

/// Offline lower bound on a *fixed realized stream*. Never called by a policy.
pub(super) fn offline_lower(r: &Value) -> Value {
    let piece = |v: &Value| {
        (0..7)
            .find(|&i| Some(idx_to_color(i).as_char()) == v.as_str().unwrap().chars().next())
            .unwrap() as u8
    };
    let q: Vec<_> = r["stream"].as_array().unwrap().iter().map(piece).collect();
    let h = r["hold"].as_str().map(|_| piece(&r["hold"]));
    let upper = r["witness"].as_u64().unwrap() as usize;
    assert!(q.len() >= upper); // Testing <=upper-1 locks, including the empty hold draw.
    let mut b = FastBoard::empty();
    for (i, row) in r["rows"].as_array().unwrap().iter().enumerate() {
        let v = row.as_u64().unwrap() as u16;
        if v != 0 {
            b.data[i] |= v;
            b.rows = (i + 1) as u8;
        }
    }
    let g = r["g"].as_u64().unwrap_or(9) as usize;
    assert!((1..=9).contains(&g) && g <= upper);
    b.garbage_rows = g as u8;
    for i in 0..g {
        let hole = (!b.row(i)) & 1023;
        assert_eq!(hole.count_ones(), 1);
        if i > 0 {
            assert_ne!(b.row(i), b.row(i - 1));
        }
    }
    let shapes = FastShapeTable::jstris_180();
    let mut lower = g;
    let mut logs = vec![];
    let start = super::cpu_us();
    for cap in g..upper {
        let mut t = Query {
            q: &q,
            roof_bound: r["disable_roof"] != true,
            goal: 0,
            cap,
            used: false,
            work: 0,
            limit: r["limit"].as_u64().unwrap_or(2_000_000) as usize,
            cache: HashMap::new(),
        };
        let status = match t.possible(&shapes, b, 0, h, 0) {
            Ok(false) => "PROVED-UNSAT",
            Ok(true) => "RELAXED-POSSIBLE",
            Err(()) => "UNKNOWN",
        };
        logs.push(json!([cap, status, t.work]));
        if status != "PROVED-UNSAT" {
            break;
        }
        lower = cap + 1;
    }
    json!({"lower":lower,"witness":upper,"tests":logs,"cpu_us":super::cpu_us()-start})
}

#[cfg(test)]
mod bounded_finish_tests {
    use super::*;
    #[test]
    fn vertical_i_is_a_one_lock_finish() {
        let root = json!({"cur":"I","hold":"O","q":["J","S","Z","L","T"],"g":1,
                           "rows":[1022],"deadline":vec![" ";10]});
        let found = bounded_finish(&root);
        assert_eq!(found["tests"][0][1], "FOUND");
        assert_eq!(found["route"].as_array().unwrap().len(), 1);
    }

    #[test]
    fn fixed_lock_consumes_one_turn_and_updates_hold() {
        let mut root = json!({"cur":"I","hold":"O","q":["J","S","Z","L","T"],"g":1,
                              "rows":[1022],"deadline":vec![" ";10],
                              "force_first":"[Hold]","budget":2});
        let answer = bounded_finish(&root);
        assert_eq!(answer["tests"][0][1], "PROVED-UNSAT");
        assert_eq!(answer["tests"][1][1], "FOUND");
        assert_eq!(answer["route"][0], "[Hold]");
        root["force_first"] = answer["route"][0].clone();
        root["budget"] = json!(1);
        assert!(bounded_finish(&root)["route"].is_null());
    }

    #[test]
    fn fixed_stream_respects_nonempty_hold() {
        let root = json!({"stream":["O","J","L"],"hold":"I","g":1,"rows":[1022],"cap":1});
        let answer = offline_physical(&root);
        assert_eq!(answer["tests"][0][1], "FOUND");
        assert!(answer["route"][0].as_str().unwrap().starts_with("[Hold"));
    }

    #[test]
    fn neither_available_o_can_dig_in_one_lock() {
        let root = json!({"cur":"O","hold":"O","q":["I","T","Z","L","J"],"g":1,
                        "rows":[1022],"deadline":vec![" ";10]});
        let found = bounded_finish(&root);
        assert_eq!(found["tests"][0][1], "PROVED-UNSAT");
    }
}
