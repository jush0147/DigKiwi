//! Fixed BC-4 panel only. Margin policy adapted from Neon c15894f.
//! A margin cut is a heuristic, never a proof of infeasibility.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Panel {
    Root,
    World,
    Margin,
}

#[derive(serde::Serialize)]
pub struct Row {
    pub root: u16,
    pub action: (char, i16, i16, u8, bool),
    pub stage1: i64,
    pub scores: Vec<i64>,
    pub dropped: bool,
    pub ranking: i64,
}

// Keep both signed integer divisions and worst-quarter rounding.
fn score(values: &[i64]) -> i64 {
    let mut tmp = [0; 16];
    let n = values.len();
    let k = (n + 3) / 4;
    tmp[..n].copy_from_slice(values);
    tmp[..n].sort_unstable_by(|a, b| b.cmp(a));
    let mean = values.iter().sum::<i64>() / n as i64;
    let worst = tmp[..k].iter().sum::<i64>() / k as i64;
    (75 * mean + 25 * worst) / 100
}

pub(super) fn run(mode: Panel, rows: &mut [Row], mut cell: impl FnMut(usize, usize) -> i64) {
    let mut gaps = vec![0; rows.len()];
    for w in 0..16 {
        for (i, row) in rows.iter_mut().enumerate().filter(|(_, r)| !r.dropped) {
            row.scores.push(cell(i, w));
        }
        if mode == Panel::Margin
            && matches!(w, 3 | 7)
            && rows.iter().filter(|r| !r.dropped).count() > 1
        {
            let best = rows
                .iter()
                .filter(|r| !r.dropped)
                .map(|r| score(&r.scores))
                .min()
                .unwrap();
            for (i, r) in rows.iter_mut().enumerate().filter(|(_, r)| !r.dropped) {
                gaps[i] = score(&r.scores) - best;
                r.dropped = gaps[i] > if w == 3 { 120 } else { 60 };
            }
            if rows.iter().filter(|r| !r.dropped).count() == 1 {
                break;
            }
        }
    }
    let mut worst = i64::MIN;
    for r in rows.iter_mut().filter(|r| !r.dropped) {
        r.ranking = score(&r.scores);
        worst = worst.max(r.ranking);
    }
    // Preserve Neon's fallback order even if the survivor cannot build inputs.
    for (i, r) in rows.iter_mut().enumerate().filter(|(_, r)| r.dropped) {
        r.ranking = worst
            .saturating_add(1_000_000)
            .saturating_add((16 - r.scores.len() as i64) * 100_000)
            .saturating_add(gaps[i].clamp(0, 99_999));
    }
}
