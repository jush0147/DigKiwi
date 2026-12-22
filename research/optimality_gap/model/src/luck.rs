//! How well imperfect values read the luck of each reveal, against the exact value.
use crate::{game::*, play::*, search::*, solve::*};

/// Best line through the known pieces, or its mean over every next piece.
fn appraise(g: &Game, p: &mut Search, st: &State, ahead: bool) -> f32 {
    p.appraise(st, ahead, &g.holes[st.holes])
}
fn exact(g: &Game, s: &Solution, st: &State) -> f32 {
    st.acts(g).iter().map(|&a| st.worth(g, s, a)).fold(f32::MIN, f32::max).max(-RESET + s.kept[g.u0(0, st.holes, st.hand, g.drop[st.full] as usize)])
}
/// Every (garbage, piece) the reveal could have shown after this lock.
fn could(g: &Game, st: &State, a: Act) -> Vec<State> {
    let (cap, dug, hand) = st.after(g, a);
    let holes = if dug { g.fill[g.tail[st.holes] as usize].clone() } else { vec![st.holes as u32] };
    holes.iter().flat_map(|&h| g.draw[g.drop[st.full] as usize].iter().map(move |d| State { cap, holes: h as usize, hand, full: d.1 as usize })).collect()
}
#[derive(Clone, Default)]
struct Tape {
    rows: f64,
    drift: Vec<f64>,
    luck: Vec<f64>,
}
/// Judges are (name, leaf, average the next piece). The last column is the exact value.
pub fn compare(g: &Game, s: &Solution, player: (&Leaf, usize), judges: &[(String, &Leaf, bool)], span: usize, spans: usize) {
    let n = judges.len() + 1;
    // Per thread: tapes, and sums for the correlation of single surprises with the truth.
    let mut parts = vec![(Vec::<Tape>::new(), vec![[0f64; 3]; n], 0f64, 0f64); 16];
    parallel(&mut parts, 1, |part, out| {
        let mut wide = Search::new(g, player.0, player.1, 12);
        let mut eyes: Vec<Search> = judges.iter().map(|j| Search::new(g, j.1, 0, 1)).collect();
        let (mut rng, mut think) = (Rng(9000 + part as u64), Rng(7 + part as u64));
        let mut st = State { cap: 0, holes: rng.below(g.holes.len()), hand: 0, full: rng.below(g.full.len()) };
        let (tapes, sums, loss, locks) = &mut out[0];
        let mut last = vec![0f64; n];
        for k in 0..=spans / 16 {
            let mut t = Tape { rows: 0., drift: last.clone(), luck: vec![0.; n] };
            for _ in 0..if k == 0 { 50 } else { span } {
                let acts = st.acts(g);
                if acts.is_empty() {
                    t.rows += st.step(g, None, &mut rng);
                    continue;
                }
                let a = wide.choose(&st, &acts, &mut think);
                *loss += (exact(g, s, &st) - st.worth(g, s, a)) as f64;
                *locks += 1.;
                t.rows += st.after(g, a).1 as u8 as f64;
                let all = could(g, &st, a);
                st = all[rng.below(all.len())];
                let mut z = vec![0f64; n];
                for j in 0..n {
                    let mut look = |x: &State| if j + 1 == n { exact(g, s, x) } else { appraise(g, &mut eyes[j], x, judges[j].2) } as f64;
                    let mean = all.iter().map(|x| look(x)).sum::<f64>() / all.len() as f64;
                    last[j] = look(&st);
                    z[j] = last[j] - mean;
                    t.luck[j] += z[j];
                }
                for j in 0..n {
                    sums[j][0] += z[j] * z[j];
                    sums[j][1] += z[j] * z[n - 1];
                }
            }
            for (d, x) in t.drift.iter_mut().zip(&last) {
                *d = x - *d
            }
            if k > 0 {
                tapes.push(t)
            }
        }
    });
    let tapes: Vec<&Tape> = parts.iter().flat_map(|p| &p.0).collect();
    let loss = parts.iter().map(|p| p.2).sum::<f64>() / parts.iter().map(|p| p.3).sum::<f64>() / s.rate;
    let stat = |f: &dyn Fn(&Tape) -> f64| {
        let m = tapes.iter().map(|t| f(t)).sum::<f64>() / tapes.len() as f64;
        (m, tapes.iter().map(|t| (f(t) - m).powi(2)).sum::<f64>() / tapes.len() as f64)
    };
    println!("# player loses {:.2}% of the best rate, {} stretches of {span} locks", 100. * loss, tapes.len());
    println!("judge,single_reveal_correlation,slope,variance_left_percent");
    for j in 0..n {
        let sum = |i: usize| parts.iter().map(|p| p.1[j][i]).sum::<f64>();
        let truth = parts.iter().map(|p| p.1[n - 1][0]).sum::<f64>();
        // With a perfect judge: rows + change in value - luck is constant but for the player's own losses.
        let y = |t: &Tape| t.rows + t.drift[j];
        let ((my, vy), (mx, vx)) = (stat(&y), stat(&|t| t.luck[j]));
        let c = tapes.iter().map(|t| (y(t) - my) * (t.luck[j] - mx)).sum::<f64>() / tapes.len() as f64;
        let name = judges.get(j).map_or("exact value", |x| &x.0);
        println!("{name},{:.3},{:.2},{:.1}", sum(1) / (sum(0) * truth).sqrt(), c / vx, 100. * (1. - c * c / vx / vy));
    }
}
