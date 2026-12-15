//! Fixed BC-4 panel only. Margin policy adapted from Neon c15894f.
//! A margin cut is a heuristic, never a proof of infeasibility.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Panel {
    Root,
    World,
    Margin,
    /// J2: reject only with a single paired witness in both first worlds.
    Pair,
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
        if mode == Panel::Pair && w == 1 && rows.len() > 1 {
            // Simultaneous test. Never compare to a synthetic per-world minimum.
            for (i, r) in rows.iter().enumerate() {
                for other in rows.iter() {
                    let d = (r.scores[0] - other.scores[0]).min(r.scores[1] - other.scores[1]);
                    gaps[i] = gaps[i].max(d);
                }
            }
            for (r, &gap) in rows.iter_mut().zip(&gaps) {
                r.dropped = gap > 240;
            }
            if rows.iter().filter(|r| !r.dropped).count() == 1 {
                break;
            }
        }
        if matches!(mode, Panel::Margin | Panel::Pair)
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

#[cfg(test)]
mod tests {
    use super::*;

    fn sample(mode: Panel, values: &[[i64; 16]]) -> Vec<Row> {
        let mut rows: Vec<_> = (0..values.len())
            .map(|i| Row {
                root: i as u16,
                action: ('I', 0, 0, 0, false),
                stage1: 0,
                scores: vec![],
                dropped: false,
                ranking: 0,
            })
            .collect();
        run(mode, &mut rows, |i, w| values[i][w]);
        rows
    }

    #[test]
    fn strict_cut_and_fallback_order() {
        let values = [[0; 16], [60; 16], [120; 16], [121; 16]];
        let rows = sample(Panel::Margin, &values);
        assert_eq!(
            rows.iter().map(|x| x.scores.len()).collect::<Vec<_>>(),
            vec![16, 16, 8, 4]
        );
        assert!(rows[3].ranking > rows[2].ranking && rows[2].ranking > rows[1].ranking);
        assert_eq!(score(&[-3, -3, -3, 0]), -1);
    }

    #[test]
    fn real_ranking_can_reverse_after_cut() {
        let mut values = [[0; 16], [200; 16]];
        values[0][15] = 10_000;
        let full = sample(Panel::World, &values);
        let margin = sample(Panel::Margin, &values);
        assert_eq!(full[0].ranking, 1093);
        assert!(full[0].ranking > full[1].ranking);
        assert!(margin[1].dropped && margin[0].scores.len() == 4);
    }

    #[test]
    fn pair_requires_same_witness_and_strict_margin() {
        let mut v = [[0; 16], [0; 16], [241; 16], [482; 16]];
        v[0][1] = 500;
        v[1][0] = 500;
        let rows = sample(Panel::Pair, &v);
        assert!(rows[2].scores.len() >= 4);
        assert_eq!(rows[3].scores.len(), 2);
        let rows = sample(Panel::Pair, &[[0; 16], [240; 16], [241; 16]]);
        assert_eq!(rows[0].scores.len(), 4);
        assert_eq!(rows[1].scores.len(), 4);
        assert_eq!(rows[2].scores.len(), 2);
        let rows = sample(Panel::Pair, &[[0; 16], [241; 16]]);
        assert_eq!(rows[0].scores.len(), 2);
        assert!(!rows[0].dropped && rows[1].dropped);
    }
}
