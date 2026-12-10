//! Bounded exact-value checks. Only a complete relaxed negative can exclude
//! physical solutions; every positive plan is replayed by the caller.
use super::{idx_to_color, rating, sources, FastBoard, FastShapeTable, Node, Search};
use serde_json::{json, Value};
use std::collections::HashMap;

const STATE_LIMIT: usize = 24_000;
type Key = (FastBoard, usize, Option<u8>, usize);

struct Query<'a> {
    q: &'a [u8],
    goal: u8, // desired remaining rows
    cap: usize,
    used: bool,
    work: usize,
    cache: HashMap<Key, bool>,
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
        if self.work > STATE_LIMIT {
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
                    if y + usize::from(o.mat_rows) > 32 {
                        continue;
                    }
                    for x in 0..=10 - o.mat_cols {
                        let mut supported = y == 0;
                        let mut fits = true;
                        for k in 0..usize::from(o.mat_rows) {
                            let mask = o.row_masks[k] << x;
                            if b.row(y + k) & mask != 0 {
                                fits = false;
                                break;
                            }
                            if y + k > 0 && b.row(y + k - 1) & mask != 0 {
                                supported = true;
                            }
                        }
                        if !fits || !supported {
                            continue;
                        }
                        let mut next = b;
                        next.place_and_sift(o, y as i16, x as i16);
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
        if self.work > STATE_LIMIT {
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
                goal: (g - digs) as u8,
                cap,
                used,
                work: 0,
                cache: HashMap::new(),
            };
            let safe_height = g + (usize::from(root.board.rows) - g).max(3) + 4 * (cap - digs) < 19;
            let mut reason = None;
            let result = match test.possible(&engine.shapes, root.board, 0, root.hold, 0) {
                Ok(false) if safe_height => {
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
                Ok(false) => {
                    reason = Some("ceiling_bound");
                    "UNKNOWN"
                }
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
