// Reverse search for a single desired lock, given its hole and optional board.
// Vertical predecessors exist only at rest. A clear path to the spawn layer
// settles a rest pose, not an arbitrary mid-air pose.
use super::*;

#[derive(Default, Debug)]
pub struct Stats {
    pub queries: usize,
    pub accepted: usize,
    pub expanded: usize,
    pub fallback: usize,
    pub max: usize,
}
fn insert(q: &mut Vec<Pos>, seen: &mut [bool], u: Pos) {
    if !seen[index(u)] {
        seen[index(u)] = true;
        q.push(u);
    }
}
// The caller uses the old forward search if the start layer is obstructed.
pub fn check(s: &Shape, b: &Cap, g: usize, h: u8, target: Option<&Cap>, stats: &mut Stats) -> bool {
    let top = s.start(g).0;
    assert!(highest(b) < top as usize);
    let mut seen = [false; 45 * 64];
    let mut queue = Vec::with_capacity(32);
    for (r, cells) in s.cells.iter().enumerate() {
        let &(y, x) = cells.iter().min().unwrap();
        let u = Pos(-y, h as i16 - x, r as i32);
        if s.ok(b, h, u) && target.is_none_or(|v| s.result(b, u).1 == *v) {
            insert(&mut queue, &mut seen, u)
        }
    }
    let mut i = 0;
    stats.queries += 1;
    while i < queue.len() {
        let u = queue[i];
        i += 1;
        stats.expanded += 1;
        stats.max = stats.max.max(i);
        let Pos(y, x, r) = u;
        if y == top {
            stats.accepted += 1;
            return true;
        }
        if !s.ok(b, h, Pos(y - 1, x, r)) {
            for yy in y + 1..=top {
                let v = Pos(yy, x, r);
                if !s.ok(b, h, v) {
                    break;
                }
                if yy == top {
                    stats.accepted += 1;
                    return true;
                }
                insert(&mut queue, &mut seen, v);
            }
        }
        for xx in [x - 1, x + 1] {
            let v = Pos(y, xx, r);
            if s.ok(b, h, v) {
                insert(&mut queue, &mut seen, v)
            }
        }
        for (k, dr) in [1, 3, 2].iter().enumerate() {
            let rr = (r + 4 - dr) % 4;
            for &(dy, dx) in &s.kicks[rr as usize][k] {
                let v = Pos(y - dy, x - dx, rr);
                if s.ok(b, h, v) && !seen[index(v)] && s.apply(b, h, v, k + 2) == Some(u) {
                    // From above the spawn layer only a vertical drop can cross it.
                    // This assertion checks the actual first valid kick even at walls.
                    assert!(v.0 <= top);
                    insert(&mut queue, &mut seen, v);
                }
            }
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clear_layer() {
        // Wall kicks from a higher layer cannot cross the spawn layer.
        // At the spawn origin height every wall-valid pose is reachable.
        let mut b = [0; 15];
        b[..6].fill(FULL);
        for s in library().values() {
            let spawn = Pos(7, s.spawn.1, 0);
            let mut poses = BTreeSet::from([spawn]);
            let mut todo = vec![spawn];
            while let Some(u) = todo.pop() {
                for k in 0..5 {
                    if let Some(v) = s.apply(&b, 0, u, k) {
                        assert_eq!(v.0, 7);
                        if poses.insert(v) {
                            todo.push(v)
                        }
                    }
                }
            }
            for x in -4..=10 {
                for r in 0..4 {
                    let u = Pos(7, x, r);
                    assert_eq!(s.ok(&b, 0, u), poses.contains(&u));
                    // If there is a valid rotation in empty air, the ordered
                    // kicks take one with zero vertical displacement.
                    let v = Pos(12, x, r);
                    if s.ok(&b, 0, v) {
                        for k in 2..5 {
                            assert!(s.apply(&b, 0, v, k).is_none_or(|w| w.0 == 12));
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn projection_on_sources() {
        let ids = [0, 1, 2, 3];
        let mut all = BTreeSet::new();
        for [p, q, r] in schedules(ids) {
            all.extend([(p, q), (p, r), (q, r)]);
        }
        let mut expected = BTreeSet::new();
        for x in 0..3 {
            for y in 0..4 {
                if x != y {
                    expected.insert((x, y));
                }
            }
        }
        assert_eq!(all, expected);
    }
}
