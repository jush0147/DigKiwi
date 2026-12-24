//! Where does the beam lose the plan that a wider beam finds?
use super::*;
use std::collections::HashSet;

/// One layer as the search kept it, best first. World zero is the prefix all worlds share.
pub(super) struct Step {
    pub world: usize,
    pub depth: usize,
    pub c: u8,
    pub holes: [u64; 20],
    pub items: Vec<Item>,
}
/// One sampled world.
pub struct World {
    /// Rows, in thousandths, by which the wider beam's best plan beats the stock one. Never below zero in a perfect search.
    pub gain: i32,
    /// First depth at which the stock beam holds no board on any way to the wider beam's best plan. Zero when it never loses it.
    pub fall: usize,
    /// It was still in the shared prefix, but outside the part handed to the worlds.
    pub handed: bool,
    /// Best rank, in the wider layers, of a board on the way to that plan, for every depth from one.
    pub ranks: Vec<usize>,
}
pub struct Trace {
    pub shared: usize,
    pub worlds: Vec<World>,
    /// First locks, best first, of the stock and the wider search.
    pub picks: [Vec<Move>; 2],
}
type Key = (u64, u8, u8);
fn key(x: &Item) -> Key {
    (x.cap, x.hand, x.d)
}
impl Pilot {
    /// Whether one lock of the held piece or of `c` leads from `x` into `aim`.
    fn leads(&self, x: &Item, c: u8, h: &[u64; 20], aim: &HashSet<Key>) -> bool {
        for (piece, hand) in [(x.hand, c), (c, x.hand)] {
            let p = &self.flux.shapes[piece as usize];
            for (shape, bits) in p.forms.iter().zip(p.landings(x.cap, h[x.d as usize])) {
                let mut spots = bits;
                while spots != 0 {
                    let i = spots.trailing_zeros();
                    spots &= spots - 1;
                    let (a, d) = if i < 10 { (x.cap | (shape.mask >> 10) << i, x.d + 1) } else { (x.cap | shape.mask << (i - 10), x.d) };
                    if aim.contains(&(sift(a), hand, d)) {
                        return true;
                    }
                }
            }
        }
        false
    }
    pub(crate) fn trace(&mut self, ai: &mut FastAI, s: &Snapshot, ctx: GameContext, locks: usize, times: usize) -> Option<Trace> {
        let stock = self.knobs;
        let mut logs = vec![];
        let mut picks = vec![];
        for beams in [1, times] {
            self.knobs.beams = stock.beams * beams;
            self.log = Some(vec![]);
            let done = self.plan(ai, s, ctx.clone(), locks);
            logs.push(self.log.take().unwrap());
            picks.push(self.ranked.clone());
            self.knobs = stock;
            done?;
        }
        let wide = logs.pop()?;
        let slim = logs.pop()?;
        let shared = slim.iter().filter(|x| x.world == 0).count();
        // The part of the prefix handed to the worlds.
        let width = 256 * stock.beams;
        let mut worlds = vec![];
        for w in 1..=slim.last()?.world {
            let chain = |log: &'_ [Step]| -> Vec<usize> { (0..log.len()).filter(|&i| log[i].world == 0 || log[i].world == w).collect() };
            let (a, b) = (chain(&slim), chain(&wide));
            let last = b.len();
            if a.len() != last {
                return None;
            }
            let best = |log: &[Step], c: &[usize]| log[c[last - 1]].items[0];
            let win = best(&wide, &b);
            let gain = best(&slim, &a).cost - win.cost;
            let mut aim: HashSet<Key> = [key(&win)].into();
            let mut ranks = vec![0; last];
            let (mut fall, mut handed) = (0, false);
            for k in (0..last).rev() {
                let step = &wide[b[k]];
                if k + 1 < last {
                    let next = &wide[b[k + 1]];
                    // Only what the next wide layer grew from.
                    let cut = if k + 1 == shared { width * times } else { usize::MAX };
                    aim = step.items.iter().take(cut).filter(|x| self.leads(x, next.c, &next.holes, &aim)).map(key).collect();
                }
                ranks[k] = 1 + step.items.iter().position(|x| aim.contains(&key(x)))?;
                let slim = &slim[a[k]].items;
                if !slim.iter().any(|x| aim.contains(&key(x))) {
                    (fall, handed) = (k + 1, false)
                } else if k + 1 == shared && last > shared && !slim.iter().take(width).any(|x| aim.contains(&key(x))) {
                    (fall, handed) = (k + 1, true)
                }
            }
            worlds.push(World { gain, fall, handed, ranks });
        }
        let wider = picks.pop()?;
        Some(Trace { shared, worlds, picks: [picks.pop()?, wider] })
    }
}
