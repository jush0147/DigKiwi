// The selected first moves form an unordered menu, followed by a y-specific choice.
// Every computation here is on integer counts. There is no hidden evaluation oracle.
use super::{Bound, Node, Scan, Score, Word};
use serde::Serialize;
use std::collections::BTreeMap;
type Table = Vec<Vec<Bound>>;
const W: [i32; 10] = [1, 2, 2, 2, 2, 2, 2, 2, 2, 1];

#[derive(Clone)]
struct Pair {
    a: usize,
    b: usize,
    floor: Score,
    low: i32,
    high: i32,
}

fn joins(rows: &Table, j: usize) -> Vec<Pair> {
    let pos = (0..rows.len())
        .filter(|&b| !rows[b][j].empty())
        .collect::<Vec<_>>();
    let mut result = vec![];
    for (offset, &a) in pos.iter().enumerate() {
        // Add a singleton only if this is the sole row with nonzero upper bound.
        for &b in &pos[if pos.len() == 1 { 0 } else { offset + 1 }..] {
            let p = rows[a][j];
            let q = rows[b][j];
            let floor = std::array::from_fn(|y| p.lo[y].max(q.lo[y]));
            let value = |f: &Score| (0..10).map(|y| W[y] * f[y] as i32).sum();
            let low = value(&floor);
            let high = value(&std::array::from_fn(|y| p.hi[y].max(q.hi[y])));
            result.push(Pair {
                a,
                b,
                floor,
                low,
                high,
            });
        }
    }
    result
}
fn possible_win(a: &Pair, b: &Pair, j: usize, rows: &Table) -> bool {
    if b.high <= a.low {
        return false;
    }
    let shared = |c| c == a.a || c == a.b;
    let u = rows[b.a][j].hi;
    let v = rows[b.b][j].hi;
    let left = shared(b.a);
    let right = shared(b.b);
    let mut d = 0;
    for y in 0..10 {
        let diff = |z, inside| {
            let val = z as i32 - a.floor[y] as i32;
            if inside {
                val.min(0)
            } else {
                val
            }
        };
        d += W[y] * diff(u[y], left).max(diff(v[y], right))
    }
    d > 0
}
#[derive(Default, Serialize)]
struct Counts {
    positive_upper: usize,
    value_equal: usize,
    menus: usize,
    mapped: usize,
    live: usize,
    kept: usize,
    uncertain: usize,
    requests: usize,
    rescans: usize,
    baseline: usize,
}
fn robust_action(a: &Pair, j: usize, r: &Table) -> bool {
    let p = r[a.a][j];
    let q = r[a.b][j];
    a.a == a.b || (0..10).all(|y| p.lo[y] >= q.hi[y] || q.lo[y] >= p.hi[y])
}
fn plan(
    rows: &Table,
    j: usize,
    masks: &mut [Vec<u16>],
    cnt: &mut Counts,
    pinned: &mut Option<(usize, usize)>,
    actions: bool,
) {
    let mut pairs = joins(rows, j);
    if pairs.is_empty() {
        return;
    }
    cnt.positive_upper += 1;
    cnt.live += pairs.len();
    let max_l = pairs.iter().map(|p| p.low).max().unwrap();
    let max_u = pairs.iter().map(|p| p.high).max().unwrap();
    cnt.value_equal += usize::from(max_l == max_u);
    // A universally optimal pair must maximize the all-lower table.
    pairs.retain(|p| p.high >= max_l);
    let mut best = None;
    let mut unresolved = usize::MAX;
    let mut fixed = false;
    for a in pairs.iter().filter(|a| a.low == max_l) {
        let n = pairs.iter().filter(|b| possible_win(a, b, j, rows)).count();
        if n < unresolved || (n == 0 && robust_action(a, j, rows)) {
            best = Some(a);
            unresolved = n;
        }
        if n == 0 && robust_action(a, j, rows) {
            fixed = true;
            break;
        }
    }
    let a = best.unwrap();
    cnt.menus += usize::from(unresolved == 0);
    cnt.mapped += usize::from(fixed);
    if actions && unresolved == 0 {
        *pinned = Some((a.a, a.b));
    }
    for b in &pairs {
        if (a.a, a.b) != (b.a, b.b) && !possible_win(a, b, j, rows) {
            continue;
        }
        cnt.kept += 1;
        for k in [b.a, b.b] {
            let z = rows[k][j];
            for y in 0..10 {
                if pinned.is_some() {
                    let l = rows[a.a][j];
                    let r = rows[a.b][j];
                    if a.a == a.b || l.lo[y] >= r.hi[y] || r.lo[y] >= l.hi[y] {
                        continue;
                    }
                }
                if z.hi[y] > b.floor[y] {
                    masks[k][j] |= 1 << y
                }
            }
        }
    }
    for (z, mask) in rows.iter().zip(masks.iter()) {
        cnt.uncertain += (0..10).filter(|&y| z[j].lo[y] != z[j].hi[y]).count();
        cnt.requests += mask[j].count_ones() as usize;
    }
}
pub(super) fn solve(
    s: &mut Scan,
    first: &BTreeMap<Word, Node>,
    screen: bool,
    actions: bool,
) -> serde_json::Value {
    let mut counts = Counts::default();
    let num = s.needed.len();
    let mut rows = vec![];
    for &node in first.values() {
        let v = if screen {
            s.score::<false>(node)
        } else {
            s.score::<true>(node)
        };
        rows.push(v)
    }
    counts.baseline = rows.len();
    let stage = s.stats.clone();
    let mut pinned = vec![None; num];
    if screen {
        let mut masks = vec![vec![0u16; num]; rows.len()];
        for j in 0..num {
            plan(&rows, j, &mut masks, &mut counts, &mut pinned[j], actions)
        }
        for (i, mask) in masks.into_iter().enumerate() {
            if mask.iter().all(|&v| v == 0) {
                continue;
            }
            counts.rescans += 1;
            s.needed = mask;
            let new = s.score::<true>(*first.values().nth(i).unwrap());
            for (j, &m) in s.needed.iter().enumerate() {
                for y in super::bits(m) {
                    let t = new[j].lo[y];
                    assert!(rows[i][j].lo[y] <= t && t <= rows[i][j].hi[y]);
                    rows[i][j].lo[y] = t;
                }
            }
        }
    }
    let keys = first.keys().collect::<Vec<_>>();
    let mut policy = vec![];
    for j in 0..num {
        if let Some((a, b)) = pinned[j] {
            let l = rows[a][j];
            let r = rows[b][j];
            let mask = (0..10)
                .filter(|&y| r.lo[y] > l.lo[y] || (r.lo[y] == l.lo[y] && r.hi[y] > l.hi[y]))
                .fold(0u16, |m, y| m | (1 << y));
            policy.push((
                j,
                -1,
                format!("{:x}", keys[a]),
                format!("{:x}", keys[b]),
                mask,
            ));
            continue;
        }
        if let Some(pair) = joins(&rows, j).into_iter().max_by_key(|p| p.low) {
            if pair.low == 0 {
                continue;
            }
            let mask = (0..10)
                .filter(|&y| rows[pair.b][j].lo[y] > rows[pair.a][j].lo[y])
                .fold(0u16, |m, y| m | (1 << y));
            policy.push((
                j,
                pair.low,
                format!("{:x}", keys[pair.a]),
                format!("{:x}", keys[pair.b]),
                mask,
            ));
        }
    }
    serde_json::json!([counts, stage, policy])
}
