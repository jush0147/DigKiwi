// Offline stop/continue tests. The policy never receives a seed, an index, a
// gate result, a precomputed move, a clock, or access to the Stacker.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    io::{self, Read, Write},
    rc::Rc,
};

fn observe(st: &Stacker, remaining: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining,
        locked,
        rows,
    }
}

// A public opening feature: is there room for six straight downstack
// insertions? No kicks, tucks or nondigs in this geometric test. It returns
// only a score, and cannot arrange for any of these insertions to be played.
struct Test {
    shapes: Vec<Vec<(u64, u64)>>,
}
impl Test {
    fn new(rules: &Ruleset) -> Self {
        let mut shapes = vec![vec![]; 910];
        for p in rules.types() {
            for rot in 0..4 {
                let cells: Vec<_> = rules
                    .coords(p, rot)
                    .map(|(r, c)| (r as i32, c as i32))
                    .collect();
                let (bottom, col) = *cells.iter().min().unwrap();
                if cells.iter().filter(|(r, _)| *r == bottom).count() != 1 {
                    continue;
                }
                for h in 0..10 {
                    if cells
                        .iter()
                        .any(|&(_, x)| !(0..10).contains(&(x - col + h)))
                    {
                        continue;
                    }
                    let mut mask = 0u64;
                    for &(y, x) in &cells {
                        if y != bottom {
                            mask |= 1u64 << ((y - bottom - 1) * 10 + x - col + h);
                        }
                    }
                    let mut blocked = mask | (1u64 << h);
                    for shift in [10, 20, 40] {
                        blocked |= blocked << shift;
                    }
                    let v = &mut shapes[10 * p as usize + h as usize];
                    if !v.contains(&(blocked, mask)) {
                        v.push((blocked, mask));
                    }
                }
            }
        }
        Self { shapes }
    }
    fn inspect(&self, o: &Observation) -> u8 {
        assert_eq!((o.locked, o.garbage_rows, o.hold), (0, 9, None));
        let mut q = [o.current; 7];
        q[1..6].copy_from_slice(&o.next);
        // Unique missing member of this bag. No read from the simulator.
        q[6] = "IOTSZJL".chars().find(|p| !q[..6].contains(p)).unwrap();
        let holes: [usize; 9] =
            std::array::from_fn(|i| (1023 ^ o.rows[8 - i]).trailing_zeros() as usize);
        self.fit(0, &holes, q[0], &q[1..])
    }
    fn fit(&self, a: u64, h: &[usize], old: char, q: &[char]) -> u8 {
        if q.is_empty() {
            let mut penalty = 0;
            let mut above = 0;
            for i in (0..3).rev() {
                let row = (a >> (i * 10)) & 1023;
                penalty += ((above & !row).count_ones() * 14) + row.count_ones() * (i * 3);
                penalty += (((row << 1) ^ row) & 1022).count_ones() * 2;
                above |= row;
            }
            for (&x, w) in h.iter().zip([22, 10, 5]) {
                if above & (1 << x) != 0 {
                    penalty += w;
                }
            }
            return 255 - penalty.min(254) as u8;
        }
        let mut best = 0;
        for (p, carry) in [(old, q[0]), (q[0], old)] {
            for &(blocked, mask) in &self.shapes[10 * p as usize + h[0]] {
                if a & blocked != 0 {
                    continue;
                }
                let mut b = a | mask;
                if b & 1023 == 1023 {
                    b >>= 10;
                } else if (b >> 10) & 1023 == 1023 {
                    b = (b & 1023) | ((b >> 20) << 10);
                } else if (b >> 20) & 1023 == 1023 {
                    b &= (1 << 20) - 1;
                }
                best = best.max(self.fit(b, &h[1..], carry, &q[1..]));
            }
        }
        best
    }
}

// Static score only. Exact frozen feature indices from ai/flux.rs,
// no placement generation, model writes or action interface.
const ROW: u64 = 1023;
const COL: u64 = 0x4010040100401; // 0,10,20,30,40,50
const SIZE: usize = 4096;
#[inline(always)]
fn features(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + a.count_ones().min(39) as usize);
    emit(70 + hand as usize);
    emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    let mut blocked = 0;
    for i in 0..3 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h[0] != 0) as usize
            + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize
            + 8 * (r & h[3] != 0) as usize;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + r.count_ones() as usize);
    }
    emit(640 + blocked);
    let p = (a & ROW) << 1 | 2049;
    let q = ((a >> 10) & ROW) << 1 | 2049;
    let r = ((a >> 20) & ROW) << 1 | 2049;
    for i in 0..2 {
        // An absent future hole has no cover bits. Its local pattern
        // uses column zero as a fixed proxy.
        let x = h[i].trailing_zeros() & 15;
        let pat = (((p >> x) & 7) | (((q >> x) & 7) << 3) | (((r >> x) & 7) << 6)) as usize;
        emit(672 + i * 512 + pat);
        if i == 0 {
            emit(1696 + hand as usize * 64 + (pat & 63));
        }
    }
    emit(2144 + (a & ROW) as usize);
    (gaps * 260 + t * 85) as i32
        + 70 * (a >> 10).count_ones() as i32
        + 50 * (a >> 20).count_ones() as i32
        + 160 * (a >> 30).count_ones() as i32
}
#[inline(always)]
fn predict(a: u64, hand: u8, h: &[u64], weights: &[i16; SIZE]) -> i32 {
    let mut cost = 0;
    let base = features(a, hand, h, |i| cost += weights[i] as i32);
    cost + base
}
fn score(o: &Observation, w: &[i16; SIZE]) -> i32 {
    let g = o.garbage_rows as usize;
    let digs = (100 - o.remaining as i32) * 1000;
    if o.rows[g + 6..].iter().any(|x| *x != 0) {
        return digs - 6000;
    }
    let cap = o.rows[g..g + 6]
        .iter()
        .rev()
        .fold(0u64, |a, &b| a << 10 | b as u64);
    let h: [u64; 4] = std::array::from_fn(|i| {
        if i < g {
            1023 ^ o.rows[g - 1 - i] as u64
        } else {
            0
        }
    });
    let hand = "IOTSZJL".find(o.hold.unwrap_or(o.current)).unwrap() as u8;
    digs - predict(cap, hand, &h, w)
}
const FIRST: u8 = 234;
const GATES: &[(u16, i32)] = &[
    (9, 2900),
    (16, 6650),
    (26, 12300),
    (40, 20900),
    (56, 30300),
    (76, 41700),
    (96, 53500),
    (112, 63200),
];

fn main() {
    let mode = std::env::args().nth(1).unwrap();
    assert!(matches!(
        mode.as_str(),
        "hist" | "pilot" | "screen" | "force" | "rate"
    ));
    let w: [i16; SIZE] = include_str!("../../models/flux.txt")
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect::<Vec<_>>()
        .try_into()
        .unwrap();
    let rules = Rc::new(Ruleset::jstris_180());
    let test = Test::new(&rules);
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    let mut raw = vec![];
    io::stdin().read_to_end(&mut raw).unwrap();
    if mode == "rate" {
        for o in serde_json::Deserializer::from_slice(&raw).into_iter::<Observation>() {
            let o = o.unwrap();
            println!(
                "{}",
                if o.locked == 0 {
                    test.inspect(&o) as i32
                } else {
                    score(&o, &w)
                }
            );
        }
        return;
    }
    assert_eq!(raw.len() % 8, 0);
    let mut stages = Vec::with_capacity(raw.len() / 8);
    let mut records = Vec::new();
    for (i, word) in raw.chunks_exact(8).enumerate() {
        let seed = u64::from_le_bytes(word.try_into().unwrap());
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut o = observe(&st, 100, 0);
        let a = test.inspect(&o);
        if mode == "hist" {
            stages.push(a);
            continue;
        }
        let mut fail = if a < FIRST { Some(0) } else { None };
        if fail.is_some() && mode != "force" {
            stages.push(0);
            continue;
        }
        let mut k = 0;
        let mut points = vec![];
        let mut moves = vec![];
        let mut path = String::new();
        let mut remaining = 100;
        let mut t = 0;
        while remaining != 0 {
            if k < GATES.len() && t == GATES[k].0 {
                let s = score(&o, &w);
                points.push((t, 100 - remaining, s));
                if s < GATES[k].1 && fail.is_none() {
                    fail = Some(k + 1);
                }
                k += 1;
                if mode == "screen" && (fail.is_some() || k == GATES.len()) {
                    break;
                }
                if mode == "pilot" && k == 2 {
                    break;
                }
            }
            let decision = engine.decide(&o, None).unwrap();
            if mode == "force" {
                moves.push(json!({"observation":o,"decision":decision}));
            }
            if let Decision::Play { mut inputs, .. } = decision {
                assert_eq!(inputs.pop(), Some(Input::HD));
                for key in &inputs {
                    path.push(match key {
                        Input::Left => 'L',
                        Input::Right => 'R',
                        Input::CW => 'C',
                        Input::CCW => 'W',
                        Input::Rot180 => '2',
                        Input::SD => 'S',
                        Input::Hold => 'O',
                        Input::HD => unreachable!(),
                    });
                }
                path.push('H');
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                t += 1;
                assert!(!st.is_top_out());
                if remaining > 0 {
                    o = observe(&st, remaining, t);
                }
            } else {
                panic!("no move");
            }
        }
        let stage = fail.unwrap_or(GATES.len() + 1);
        stages.push(stage as u8);
        records.push(json!({"i":i,"a":a,"marks":points,"stage":stage,"path":path,
            "locks":t,"moves":moves,"digs":100-remaining}));
    }
    let mut out = io::stdout().lock();
    out.write_all(&stages).unwrap();
    if mode != "hist" {
        serde_json::to_writer(out, &records).unwrap();
    }
}
