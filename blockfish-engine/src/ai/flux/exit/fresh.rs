//! Study fresh: players that learn from nothing, some of them under a rule of their own.
use super::*;

/// A rule about the boards a player may leave. A lock onto a board outside costs TOLL rows in the search only: a player goes there
/// when nothing else is left, and what it learns is the true cost of living by the rule.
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
    /// At least twelve ordinary cells.
    Deep,
}
#[derive(Clone, Copy)]
pub struct Zone {
    pub scratch: bool,
    pub rule: Rule,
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
const TOLL: f32 = 30.;
impl Zone {
    /// SCRATCH=1 takes the hand-made score away. ZONE names the rule.
    pub fn read() -> Self {
        use Rule::*;
        let name = std::env::var("ZONE").unwrap_or("free".into());
        let rule = *[Free, Clean, Low, Open, Open2, Left, Valley, Hill, Keep, Deep].iter().find(|r| format!("{r:?}").to_lowercase() == name).expect("no such ZONE");
        Self { scratch: std::env::var("SCRATCH").is_ok(), rule }
    }
    pub fn free() -> Self {
        Self { scratch: std::env::var("SCRATCH").is_ok(), rule: Rule::Free }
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
            Rule::Deep => a.count_ones() < 12,
        };
        if out { TOLL } else { 0. }
    }
}
