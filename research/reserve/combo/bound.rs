//! Negative-only extension of decision::Bound. No simulator or future inputs.
use blockfish::{
    ai::fast::{color_to_idx, FastShapeTable},
    decision::{Bound, Observation},
};

const O: u8 = 1;
const ALL: u8 = 127;
const ROW: u16 = 1023;
const K: usize = 11;
#[path = "fragments.rs"]
mod fragments;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;

pub fn index(c: char) -> u8 {
    "IOTSZJL".find(c).unwrap() as u8
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Source, // hole templates, no cap
    Known,  // cap through the last pair of known tokens
    Wild,   // keep O positions possible under the bag, relax other identities
    Bag,    // cap and exact possible draws until visible holes exhausted
    Fragments,
    FragWild,
    FragKnown,
    Combo, // try delayed covers first, then grounded projection
    ComboWild,
    ComboKnown,
}

impl Mode {
    fn delayed(self) -> bool {
        matches!(self, Self::Fragments | Self::FragWild | Self::FragKnown)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ResultKind {
    BaseStop,
    StrongStop,
    Open,
    Limit,
}

#[derive(Clone, Copy)]
pub struct Config {
    pub mode: Mode,
    pub max_slack: u16,
    pub nodes: usize,
    pub horizon: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Hash)]
pub struct Cap {
    rows: [u16; K],
    len: usize,
}

impl Cap {
    pub fn new(obs: &Observation) -> Self {
        let g = obs.garbage_rows as usize;
        let mut rows = [0; K];
        rows.copy_from_slice(&obs.rows[g..g + K]);
        Self { rows, len: K }
    }

    // Rows above len are arbitrary, never assumed empty. A cap clear reduces len.
    fn put(mut self, m: &[u16], y: usize) -> Option<Self> {
        let mut clear = false;
        for (r, &mask) in self.rows[y..self.len].iter_mut().zip(m) {
            if *r & mask != 0 {
                return None;
            }
            *r |= mask;
            clear |= *r == ROW;
        }
        if clear {
            let mut dst = y;
            for i in y..self.len {
                if self.rows[i] != ROW {
                    self.rows[dst] = self.rows[i];
                    dst += 1;
                }
            }
            self.rows[dst..self.len].fill(0);
            self.len = dst;
        }
        Some(self)
    }

    fn prep(self, mask: &[u16; 4], y: usize, hole: u16) -> Option<Self> {
        // Ignore support outside the projection. Any unknown contact might support.
        let below = if y == 0 { ROW ^ hole } else { self.rows[y - 1] };
        let supported = below & mask[0] != 0
            || (1..4)
                .any(|i| mask[i] != 0 && (y + i > self.len || self.rows[y + i - 1] & mask[i] != 0));
        if !supported {
            return None;
        }
        self.put(mask, y)
    }
}

#[derive(Default)]
pub struct Tables {
    digs: [[Vec<[u16; 3]>; 10]; 7],
    preps: [Vec<[u16; 4]>; 7],
    cuts: fragments::Cuts,
}

impl Tables {
    pub fn new() -> Self {
        let shapes = FastShapeTable::jstris_180();
        let mut t = Tables::default();
        for (p, shape) in shapes.shapes.iter().enumerate() {
            assert_eq!(color_to_idx(shape.color), p);
            assert_eq!(index(shape.color.as_char()) as usize, p);
            for o in &shape.orients {
                for x in 0..=10 - o.mat_cols {
                    let m = o.row_masks.map(|r| r << x);
                    if t.preps[p].contains(&m) {
                        continue;
                    }
                    t.preps[p].push(m);
                    if m[0].count_ones() == 1 {
                        let h = m[0].trailing_zeros() as usize;
                        t.digs[p][h].push([m[1], m[2], m[3]]);
                    }
                }
            }
        }
        assert_eq!(t.digs.each_ref().map(|d| d[4].len()), [1, 0, 3, 1, 1, 2, 2]);
        t.cuts = fragments::Cuts::new(&t.preps);
        t
    }

    // Differential audit of the projection on an observed transition.
    pub fn audit(&self, o: &Observation, next: &Observation, play: (char, i16, i16, u8)) {
        let (c, y, x, _) = play;
        let p = index(c) as usize;
        let h = hole(o, 0);
        let cap = Cap::new(o);
        let dy = y - o.garbage_rows as i16;
        let matches = |b: Cap| {
            let g = next.garbage_rows as usize;
            b.rows[..b.len] == next.rows[g..g + b.len]
        };
        let shape = |m: &[u16; 4]| m.iter().fold(0, |v, r| v | r).trailing_zeros() == x as u32;
        if o.remaining == next.remaining {
            assert!(dy >= 0);
            assert!(if dy >= K as i16 {
                matches(cap)
            } else {
                self.preps[p]
                    .iter()
                    .any(|m| shape(m) && cap.prep(m, dy as usize, 1 << h).is_some_and(matches))
            });
        } else {
            assert_eq!(next.remaining + 1, o.remaining);
            assert_eq!(dy, -1);
            assert!(self.digs[p][h]
                .iter()
                .any(|m| shape(&[1 << h, m[0], m[1], m[2]]) && cap.put(m, 0).is_some_and(matches)));
        }
    }

    // Call only after the original Bound returned upper >= remaining.
    pub fn extra(
        &self,
        obs: &Observation,
        target: u16,
        upper: u16,
        cfg: Config,
    ) -> (ResultKind, usize) {
        if upper - obs.remaining > cfg.max_slack {
            return (ResultKind::Open, 0);
        }
        if let Some((delayed, grounded)) = match cfg.mode {
            Mode::Combo => Some((Mode::Fragments, Mode::Bag)),
            Mode::ComboWild => Some((Mode::FragWild, Mode::Wild)),
            Mode::ComboKnown => Some((Mode::FragKnown, Mode::Known)),
            _ => None,
        } {
            let (a, n) = self.extra(
                obs,
                target,
                upper,
                Config {
                    mode: delayed,
                    ..cfg
                },
            );
            if a == ResultKind::StrongStop {
                return (a, n);
            }
            let (b, m) = self.extra(
                obs,
                target,
                upper,
                Config {
                    mode: grounded,
                    ..cfg
                },
            );
            return (b, n + m);
        }
        let b = (target - obs.locked) as usize;
        let mut known = [0u8; 7];
        let n = 6 + usize::from(obs.hold.is_some());
        for (slot, c) in known.iter_mut().zip(
            obs.hold
                .into_iter()
                .chain(Some(obs.current))
                .chain(obs.next.iter().copied()),
        ) {
            *slot = index(c);
        }
        let mask = obs.bag_mask().unwrap();
        let count = non_o(&known[..n], mask, b + 1);
        assert_eq!(count.min(b), upper as usize);
        let mut q = Query {
            tables: self,
            obs,
            cfg,
            known: &known[..n],
            budget: b,
            nodes: 0,
        };
        let state = State {
            cap: Cap::new(obs),
            carry: known[0],
            mask,
            depth: 0,
            dug: 0,
            spare: count - obs.remaining as usize,
            stock: Default::default(),
        };
        let result = match q.possible(state) {
            Ok(false) => ResultKind::StrongStop,
            Ok(true) => ResultKind::Open,
            Err(()) => ResultKind::Limit,
        };
        (result, q.nodes)
    }

    pub fn check(
        &self,
        obs: &Observation,
        target: u16,
        cfg: Config,
    ) -> Result<ResultKind, &'static str> {
        let upper = Bound { target }.upper(obs)?;
        if upper < obs.remaining {
            return Ok(ResultKind::BaseStop);
        }
        Ok(self.extra(obs, target, upper, cfg).0)
    }
}

// Uncapped supply: the token left in Hold at the end can itself be non-O.
fn non_o(known: &[u8], mask: u8, n: usize) -> usize {
    let known_o = known.iter().take(n).filter(|&&p| p == O).count();
    let unseen = n.saturating_sub(known.len());
    let size = mask.count_ones() as usize;
    n - known_o
        - usize::from(unseen >= size && mask & (1 << O) != 0)
        - unseen.saturating_sub(size) / 7
}

fn hole(obs: &Observation, dug: usize) -> usize {
    (ROW ^ obs.rows[obs.garbage_rows as usize - 1 - dug]).trailing_zeros() as usize
}

#[derive(Clone, Copy)]
struct State {
    cap: Cap,
    carry: u8,
    mask: u8,
    depth: usize,
    dug: usize,
    spare: usize,
    stock: fragments::Stock,
}

struct Query<'a> {
    tables: &'a Tables,
    obs: &'a Observation,
    cfg: Config,
    known: &'a [u8],
    budget: usize,
    nodes: usize,
}

impl Query<'_> {
    // Existential relaxation. A single surviving path OR exhaustion forbids stopping.
    fn possible(&mut self, s: State) -> Result<bool, ()> {
        if s.dug == self.obs.garbage_rows as usize || s.depth >= self.cfg.horizon || s.cap.len < 3 {
            return Ok(true);
        }
        if self.nodes >= self.cfg.nodes {
            return Err(());
        }
        self.nodes += 1;
        if let Some(&draw) = self.known.get(s.depth + 1) {
            return self.pair(s, draw);
        }
        if matches!(self.cfg.mode, Mode::Known | Mode::FragKnown) {
            return Ok(true);
        }
        // At most one partial bag is cut short at the right budget boundary.
        // Revealing O in that part loses one optimistic non-O.
        let partial = self.budget - s.depth < s.mask.count_ones() as usize;
        let wild = matches!(self.cfg.mode, Mode::Wild | Mode::FragWild);
        let mut choices = s.mask;
        if wild && choices & !2 != 0 {
            choices |= ALL & !2;
        }
        while choices != 0 {
            let draw = choices.trailing_zeros() as u8;
            choices &= choices - 1;
            let extra_o = usize::from(partial && draw == O);
            if extra_o > s.spare {
                continue;
            }
            let token = if wild && draw != O {
                (s.mask & !2).trailing_zeros() as u8
            } else {
                draw
            };
            let rem = s.mask & !(1 << token);
            let next = State {
                mask: if rem == 0 { ALL } else { rem },
                spare: s.spare - extra_o,
                ..s
            };
            if self.pair(next, draw)? {
                return Ok(true);
            }
        }
        Ok(false)
    }

    fn pair(&mut self, s: State, draw: u8) -> Result<bool, ()> {
        let h = hole(self.obs, s.dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];
        for &(p, carry) in choices {
            let pieces = &self.tables.digs[p as usize][h];
            for m in pieces {
                if self.cfg.mode.delayed() {
                    if self.fit(
                        State {
                            depth: s.depth + 1,
                            dug: s.dug + 1,
                            carry,
                            ..s
                        },
                        m,
                        0,
                    )? {
                        return Ok(true);
                    }
                    continue;
                }
                let cap = if self.cfg.mode == Mode::Source {
                    Some(s.cap)
                } else {
                    s.cap.put(m, 0)
                };
                if let Some(cap) = cap {
                    if self.possible(State {
                        depth: s.depth + 1,
                        dug: s.dug + 1,
                        cap,
                        carry,
                        ..s
                    })? {
                        return Ok(true);
                    }
                }
                if self.cfg.mode == Mode::Source {
                    break;
                }
            }
        }

        // A preparation consumes one lock and, only for non-O, one spare token.
        if self.budget - s.depth == self.obs.remaining as usize - s.dug {
            return Ok(false);
        }
        for &(p, carry) in choices {
            let cost = usize::from(p != O);
            if cost > s.spare {
                continue;
            }
            let base = State {
                depth: s.depth + 1,
                carry,
                spare: s.spare - cost,
                ..s
            };
            if self.cfg.mode.delayed() {
                let Some(stock) = s.stock.push(p) else {
                    return Ok(true);
                };
                if self.possible(State { stock, ..base })? {
                    return Ok(true);
                }
                continue;
            }
            // Covers placement entirely above the known rows. It can neither
            // fill nor sift any row within our projection.
            if self.possible(base)? {
                return Ok(true);
            }
            if self.cfg.mode == Mode::Source {
                continue;
            }
            for y in 0..s.cap.len {
                for m in &self.tables.preps[p as usize] {
                    if let Some(cap) = s.cap.prep(m, y, 1 << h) {
                        if self.possible(State { cap, ..base })? {
                            return Ok(true);
                        }
                    }
                }
            }
        }
        Ok(false)
    }
}
