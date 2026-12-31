// Only needed by the extra G>=5 stress test. Start before the tall P.
// Native ceiling, deadline, hold, and reset semantics. At most D moves remain.
use super::{small, Action, Cap, Tree};
use block_stacker::{Ruleset, Stacker};
use std::collections::{BTreeSet, VecDeque};
use std::rc::Rc;
fn label(s: &Stacker) -> Vec<u16> {
    let mut b = vec![0; 21];
    for ((i, j), c) in s.matrix() {
        if c != 'G' {
            b[i as usize - s.garbage_rows()] |= 1 << j
        }
    }
    assert_eq!(*s.deadline(), [' '; 10]);
    while b.last() == Some(&0) {
        b.pop();
    }
    b
}
fn key(s: &mut Stacker, k: char) -> bool {
    match k {
        'l' => s.move_horizontal(-1),
        'r' => s.move_horizontal(1),
        '>' => s.rotate(1),
        '<' => s.rotate(-1),
        '2' => s.rotate(2),
        'v' => s.sonic_drop(),
        _ => unreachable!(),
    }
}
fn finish(s: &Stacker, t: usize, path: &mut Vec<Action>, out: &mut BTreeSet<Vec<Action>>) {
    for swap in [false, true] {
        let mut x = s.clone();
        if swap && !x.hold() || x.is_top_out() {
            continue;
        }
        let p = x.current_piece_type().unwrap();
        let mut q = VecDeque::from([x]);
        let mut seen = BTreeSet::new();
        let mut locked = BTreeSet::new();
        while let Some(u) = q.pop_front() {
            let (_, y, l, r, drop) = u.current_piece().unwrap();
            if !seen.insert((y, l, r.rem_euclid(4))) {
                continue;
            }
            if locked.insert((drop, l, r.rem_euclid(4))) {
                let mut z = u.clone();
                if z.hard_drop().1 == 1 && !z.is_top_out() {
                    z.reset_piece();
                    if !z.is_top_out() {
                        if t == 5 {
                            out.insert(path.clone());
                            return;
                        }
                        path.push((p, label(&z)));
                        finish(&z, t + 1, path, out);
                        path.pop();
                    }
                }
            }
            for c in "lr><2v".chars() {
                let mut v = u.clone();
                if key(&mut v, c) {
                    q.push_back(v)
                }
            }
        }
    }
}
impl Tree<'_> {
    pub(super) fn tall(
        &mut self,
        b: &Cap,
        g: usize,
        d: usize,
        p: char,
        next: char,
        v: Cap,
        ng: usize,
    ) {
        assert!(self.hs.len() >= 5);
        let h = self.hs[d];
        let keyseq = self.lib[&p].scalar(b, g, h, false).1[&(false, v)].clone();
        let rules = Rc::new(Ruleset::jstris_180());
        let mut cells = vec![];
        for j in 0..g {
            let x = self.hs.get(d + j).copied().unwrap_or_else(|| {
                ((self.hs[self.hs.len() - 1] as usize + d + j + 1 - self.hs.len()) % 10) as u8
            });
            for col in 0..10u8 {
                if col != x {
                    cells.push((((g - j - 1) as u16, col as u16), 'G'))
                }
            }
        }
        for (i, &row) in small(b).iter().enumerate() {
            for col in 0..10 {
                if row >> col & 1 != 0 {
                    cells.push((((i + g) as u16, col), 'X'))
                }
            }
        }
        let mut table = std::collections::BTreeMap::new();
        for (i, &u) in self.us.iter().enumerate() {
            let mut queue = self.queue[d + 3..].to_vec();
            queue.push(u);
            queue.extend("IJLOSTZIJLOSTZ".chars());
            let mut s =
                Stacker::from_jstris_state(rules.clone(), &cells, &[], p, Some(next), &queue);
            for c in keyseq.strip_suffix('!').unwrap().chars() {
                assert!(key(&mut s, c))
            }
            let (l, dug) = s.hard_drop();
            assert_eq!(dug, 0);
            if s.is_top_out() {
                continue;
            }
            assert!(ng == g || l == 0);
            let mut hole = (0..10).find(|&x| !cells.contains(&((0, x), 'G'))).unwrap();
            for _ in g..ng {
                hole = (hole + 1) % 10;
                s.push_garbage_line(hole)
            }
            s.reset_piece();
            if s.is_top_out() {
                continue;
            }
            let mut found = BTreeSet::new();
            finish(&s, d + 1, &mut self.moves, &mut found);
            for trace in found {
                *table.entry(trace).or_insert(0u8) |= 1 << i;
            }
        }
        let xy = self.hs[3] * 10 + self.hs[4];
        for (trace, m) in table {
            self.cost.cells += 1;
            self.routes.push((trace, d, vec![(xy, m)]))
        }
    }
}
