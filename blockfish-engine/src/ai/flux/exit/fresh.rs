//! Study fresh: players that learn from nothing, some of them under a rule of their own.
use super::*;

/// A rule about the boards a player leaves. Every lock onto a board outside costs TOLL rows, 30 if nothing is said, as if it were a rule of
/// the game: it is paid in the search, in the pace and in what the player learns, so its values are the true ones of a game with that tax.
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Rule {
    Free,
    /// No empty cell below a filled one.
    Clean,
    /// At most two rows above the garbage.
    Low,
    /// Nothing above the next hole.
    Open,
    /// Nothing above the next two holes.
    Open2,
    /// Columns 5 to 9 at most one high.
    Left,
    /// Columns 3 to 6 at most one high.
    Valley,
    /// Columns 0 to 2 and 7 to 9 at most one high.
    Hill,
    /// Hold is never S, Z or O.
    Keep,
    /// At least four of the six pieces that can dig fit the next hole from straight above.
    Ready,
    /// At least fourteen ordinary cells.
    Deep,
}
#[derive(Clone, Copy)]
pub struct Zone {
    pub scratch: bool,
    pub rule: Rule,
    toll: f32,
    /// LEVEL: what a usual board costs under the net in use. Only the last ten rows of a game need it.
    pub level: f32,
    /// FADE: so many rows from the end the part about later rows starts to fade.
    pub fade: f32,
    /// Piece, place of its cell in the hole and the cells above, for every way to dig.
    digs: [(u8, u8, u64); 16],
}
/// All that a player starts with, in thousandths of a row: three round numbers for enclosed gaps, broken rows and height. Starting
/// from zero does not work: every board never seen looks good, and the player chases those and stops digging.
pub fn prior(a: u64) -> i32 {
    let p = a | a >> 10;
    let p = p | p >> 20;
    let p = p | p >> 20;
    let gaps = (p ^ a).count_ones();
    let turns = ((a ^ (a >> 1)) & (COL * 511)).count_ones();
    (300 * gaps + 100 * turns + 50 * (a >> 10).count_ones() + 100 * (a >> 20).count_ones() + 200 * (a >> 30).count_ones()) as i32
}
impl Zone {
    /// SCRATCH=1 takes the hand-made score away. ZONE names the rule.
    pub fn read(geom: &Search) -> Self {
        use Rule::*;
        let name = std::env::var("ZONE").unwrap_or("free".into());
        let rule = *[Free, Clean, Low, Open, Open2, Left, Valley, Hill, Keep, Ready, Deep].iter().find(|r| format!("{r:?}").to_lowercase() == name).expect("no such ZONE");
        let mut digs = [(7, 0, 0); 16];
        let mut n = 0;
        for (p, piece) in geom.shapes.iter().enumerate() {
            for f in piece.forms.iter().filter(|f| f.dig != 0) {
                digs[n] = (p as u8, f.dig.trailing_zeros() as u8, f.mask >> 10);
                n += 1
            }
        }
        Self { scratch: std::env::var("SCRATCH").is_ok(), rule, toll: std::env::var("TOLL").map_or(30., |x| x.parse().unwrap()), level: std::env::var("LEVEL").map_or(0., |x| x.parse().unwrap()), fade: std::env::var("FADE").map_or(10., |x| x.parse().unwrap()), digs }
    }
    /// How many of the seven pieces can be dropped straight into a hole in column `col`.
    pub fn fits(&self, a: u64, col: u32) -> u32 {
        let mut some = 0u8;
        for &(p, at, cells) in self.digs.iter().take_while(|x| x.0 < 7) {
            let Some(x) = col.checked_sub(at as u32) else { continue };
            // Off the right edge?
            if (0..10).any(|c| cells & COL << c != 0 && c + x > 9) {
                continue;
            }
            let m = cells << x;
            let up = m | m << 10;
            let up = up | up << 20;
            if a & (up | up << 20) == 0 {
                some |= 1 << p
            }
        }
        some.count_ones()
    }
    #[inline]
    pub fn toll(&self, a: u64, hand: u8, h: &[u64]) -> f32 {
        let over = |cols: u64, row: u32| (a >> (10 * row)) & (COL * cols) != 0;
        let hole = |i: usize| h.get(i).map_or(false, |&x| x != 0 && over(x, 0));
        let out = match self.rule {
            Rule::Free => false,
            Rule::Clean => {
                let p = a | a >> 10;
                let p = p | p >> 20;
                (p | p >> 20) != a
            }
            Rule::Low => a >> 20 != 0,
            Rule::Open => hole(0),
            Rule::Open2 => hole(0) || hole(1),
            Rule::Left => over(0x3e0, 1),
            Rule::Valley => over(0x78, 1),
            Rule::Hill => over(0x387, 1),
            Rule::Keep => matches!(hand, 1 | 3 | 4),
            Rule::Deep => a.count_ones() < 14,
            Rule::Ready => h.get(0).map_or(false, |&x| x != 0 && self.fits(a, x.trailing_zeros()) < 4),
        };
        if out { self.toll } else { 0. }
    }
}
/// Mean price of the boards a player steers toward, for LEVEL.
pub fn level(net: &Net, seed: u64, locks: u64, width: usize) -> f32 {
    let (mut race, mut p, mut sum) = (Race::new(seed), Planner::new(width, 0), 0.);
    for _ in 0..locks {
        match race.plan(&mut p, net, 0.) {
            Some((_, r, leaves)) => {
                let x = &leaves[0];
                sum += p.value(net, x.cap, x.hand, x.bag, &x.holes[..x.seen]);
                race.lock(&r)
            }
            None => race.reset(),
        }
    }
    sum / locks as f32
}
