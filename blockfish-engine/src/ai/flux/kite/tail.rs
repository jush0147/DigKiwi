//! Leaf continuation study, compiled only for offline research.
use super::*;
#[cfg(feature = "tail-train")]
mod teacher;
#[cfg(feature = "tail-train")]
pub use teacher::Teacher;

// After the simulated prefix, one source piece remains. The next draw is
// distributed over the residual bag. No real suffix is supplied here.
fn describe(geom: &Search, a: u64, hand: u8, bag: u8, h: &[u64]) -> [i32; 128] {
    let mut x = [0i32; 128];
    let old = predict(a, hand, h, &geom.weights)
        + 50 * (a >> 30).count_ones() as i32
        + 5 * a.count_ones() as i32;
    let mut shadow = a;
    for _ in 0..5 {
        shadow |= shadow >> 10;
    }
    let gaps = shadow ^ a;
    x[0] = old;
    x[1] = gaps.count_ones() as i32;
    x[2] = a.count_ones() as i32;
    x[3] = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as i32;
    x[4] = bag.count_ones() as i32;
    x[5] = ((shadow & ROW) ^ ROW).count_ones() as i32;
    x[6] = ((a & ROW) & !(a >> 10)).count_ones() as i32;
    x[7] = (a & ROW).count_ones() as i32;
    for k in 0..4 {
        let r = (a >> (k * 10)) & ROW;
        x[8 + k] = r.count_ones() as i32;
        x[12 + k] = ((r ^ (r >> 1)) & 511).count_ones() as i32;
        x[16 + k] = ((gaps >> (k * 10)) & ROW).count_ones() as i32;
        x[20 + k] = ((r & 1) + (r >> 9)) as i32;
    }
    for k in 0..6 {
        let col = h[k].trailing_zeros() as i32;
        let bits = h[k] * COL;
        let p = 24 + 7 * k;
        x[p] = col.min(9 - col);
        x[p + 1] = ((a & bits).count_ones()) as i32;
        x[p + 2] = ((gaps & bits).count_ones()) as i32;
        x[p + 3] = ((a & bits).trailing_zeros() / 10) as i32;
        x[p + 4] = ((((a & ROW) << 1 | 2049) >> col) & 7).count_ones() as i32;
        x[p + 5] = if k > 0 {
            (col - h[k - 1].trailing_zeros() as i32).abs()
        } else {
            0
        };
        x[p + 6] = if k >= 2 {
            i32::from(h[k] == h[k - 2])
        } else {
            0
        };
    }
    // For each possible piece, measure the cost and multiplicity of
    // immediate digs that the compact geometry can find.
    let mut best = [9000i32; 7];
    let mut ways = [0i32; 7];
    for (i, p) in geom.shapes.iter().enumerate() {
        let landings = p.landings(a, h[0]);
        for (shape, landing) in p.forms.iter().zip(landings.iter()) {
            let mut spots = landing & ROW;
            while spots != 0 {
                let j = spots.trailing_zeros();
                spots &= spots - 1;
                let b = sift(a | ((shape.mask >> 10) << j));
                let cost = predict(b, hand, &h[1..], &geom.weights);
                ways[i] += 1;
                best[i] = best[i].min(cost);
            }
        }
        x[66 + i] = i32::from(i == hand as usize);
        x[73 + i] = i32::from(bag & (1 << i) != 0);
        x[80 + i] = best[i];
        x[87 + i] = ways[i];
    }
    x[94] = best[hand as usize];
    x[95] = ways[hand as usize];
    x[96] = *best.iter().min().unwrap();
    x[97] = ways.iter().sum();
    x[98] = best
        .iter()
        .enumerate()
        .filter(|(i, _)| bag & (1 << i) != 0)
        .map(|(_, c)| *c)
        .min()
        .unwrap();
    x[99] = ways
        .iter()
        .enumerate()
        .filter(|(i, _)| bag & (1 << i) != 0)
        .map(|(_, c)| *c)
        .sum();
    for k in 0..2 {
        let col = h[k].trailing_zeros();
        for j in 0..3 {
            let r = (a >> (j * 10)) & ROW;
            x[100 + 3 * k + j] = (((r << 1 | 2049) >> col) & 7) as i32;
        }
    }
    for c in 0..10 {
        x[106 + c] = ((a >> c) & COL).count_ones() as i32;
        x[116 + c] = ((gaps >> c) & COL).count_ones() as i32;
    }
    x[126] = ((a & (h[0] * COL)).count_ones() as i32) * (10 - x[7]);
    x[127] = x[96] - old;
    x
}

use std::sync::OnceLock;
struct TreeNode {
    feature: i32,
    threshold: i32,
    left: usize,
    right: usize,
}
struct Model {
    base: i32,
    trees: Vec<Vec<TreeNode>>,
}
impl Model {
    fn parse(source: &str) -> Self {
        let mut w = source.split_whitespace().map(|v| v.parse::<i32>().unwrap());
        let base = w.next().unwrap();
        let mut trees = Vec::new();
        while let Some(n) = w.next() {
            let mut tree = Vec::new();
            for _ in 0..n {
                tree.push(TreeNode {
                    feature: w.next().unwrap(),
                    threshold: w.next().unwrap(),
                    left: w.next().unwrap() as usize,
                    right: w.next().unwrap() as usize,
                });
            }
            trees.push(tree);
        }
        assert_eq!(trees.len(), 150);
        Self { base, trees }
    }
    fn evaluate(&self, x: &[i32; 128]) -> i32 {
        let mut value = self.base;
        for tree in &self.trees {
            let mut n = &tree[0];
            while n.feature >= 0 {
                n = &tree[if x[n.feature as usize] <= n.threshold {
                    n.left
                } else {
                    n.right
                }];
            }
            value += n.threshold;
        }
        value / 1000
    }
}
fn model(average: bool) -> &'static Model {
    static MEAN: OnceLock<Model> = OnceLock::new();
    static TAIL: OnceLock<Model> = OnceLock::new();
    if average {
        MEAN.get_or_init(|| {
            Model::parse(include_str!("../../../../../research/tail_value/mean.txt"))
        })
    } else {
        TAIL.get_or_init(|| {
            Model::parse(include_str!("../../../../../research/tail_value/tail.txt"))
        })
    }
}

// Re-rank only the last layer. Never compare a corrected score to an
// uncorrected score or override a detected terminal. At this depth all
// six local holes exist in the *sampled* world, not in the host's API.
pub(super) fn rerank(geom: &Search, layer: &mut Vec<Item>, holes: &[u64], m: u8, avg: bool) {
    let value = model(avg);
    let mask = if m == 0 { 127 } else { m };
    layer.truncate(48);
    for x in layer.iter_mut() {
        let features = describe(geom, x.cap, x.hand, mask, &holes[x.d as usize..]);
        x.cost -= value.evaluate(&features);
    }
    layer.sort_by_key(|p| p.cost);
}

// Learn a bounded residual from unscreened V2 Wide routes. Only sampled
// worlds supply future rows and bag state. The public prefix is unchanged.
#[cfg(feature = "carry-study")]
pub(super) fn carry(geom: &Search, layer: &mut Vec<Item>, holes: &[u64], mask: u8, margin: i32) {
    static MODEL: OnceLock<Model> = OnceLock::new();
    let model = MODEL.get_or_init(|| {
        Model::parse(include_str!(
            "../../../../../research/sub160/development/carry.txt"
        ))
    });
    let bag = if mask == 0 { 127 } else { mask };
    // Corrections are at most 350 per leaf. The current leader can
    // get worse by 350 while another leaf improves by 350. Outside
    // this interval a leaf cannot receive any positive vote.
    let cutoff = layer[0].cost + margin + 700;
    let viable = layer.partition_point(|x| x.cost < cutoff);
    layer.truncate(viable);
    for x in layer.iter_mut() {
        let f = describe(geom, x.cap, x.hand, bag, &holes[x.d as usize..]);
        x.cost -= model.evaluate(&f).clamp(-700, 700) / 2;
    }
    layer.sort_by_key(|x| x.cost);
}
