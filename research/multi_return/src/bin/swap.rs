// Exploratory root 2277: try to rejoin at lock 18 with two true refills.
include!("../../../prep_timing/edges.rs");
type Table = BTreeMap<char, Shape>;
fn mass(b: &Cap) -> i32 {
    b.iter().map(|v| v.count_ones() as i32).sum()
}
fn admissible(b: &Cap, t: &Cap, left: i32) -> bool {
    // Existing occupied rows must be kept in order or be cleared. Unmatched empty rows
    // in the destination can be filled later. Longest order-preserving embedding.
    if left < 0 {
        return false;
    }
    let mut dp = [0; 10];
    for &r in b {
        if r == 0 {
            continue;
        }
        for j in (1..10).rev() {
            if r & !t[j - 1] == 0 {
                dp[j] = dp[j].max(dp[j - 1] + 1)
            }
        }
        for j in 1..10 {
            dp[j] = dp[j].max(dp[j - 1]);
        }
    }
    b.iter().filter(|&&r| r != 0).count() as i32 - dp[9] <= left
}
fn dfs(
    pieces: &Table,
    b: Cap,
    g: usize,
    hold: char,
    seq: &[char],
    holes: &[u8],
    t: &Cap,
    path: &mut Vec<(char, String)>,
    evt: &mut String,
    vis: &mut BTreeSet<(Cap, usize, char, usize, usize)>,
) -> bool {
    if seq.is_empty() {
        return b == *t && hold == 'T' && g == 9 && holes.len() == 1;
    }
    if !vis.insert((b, g, hold, seq.len(), holes.len())) {
        return false;
    }
    let p = seq[0];
    for (u, h) in [(p, hold), (hold, p)] {
        if seq.len() == 1 && (g == 9 || h != 'T') {
            continue;
        }
        if seq.len() == 4 && g == 9 {
            continue;
        }
        for dig in [true, false] {
            if dig && (holes.len() < 2 || seq.len() == 1) {
                continue;
            }
            if holes.len() - 1 > seq.len() - 2.min(seq.len()) && !dig {
                continue;
            }
            for (v, keys) in pieces[&u].moves(&b, holes[0], g, dig) {
                let e = if dig {
                    'D'
                } else if mass(&v) > mass(&b) {
                    'Z'
                } else {
                    'C'
                };
                if seq.len() == 1 && e != 'Z' {
                    continue;
                }
                if seq.len() == 4 && e != 'Z' {
                    continue;
                }
                if (seq.len() == 2 || seq.len() == 3) && !dig {
                    continue;
                }
                if seq.len() > 4 && (holes.len() - 1 - usize::from(dig)) < 2 {
                    continue;
                }
                let rem = &holes[usize::from(dig)..];
                let delta =
                    mass(&v) + 4 * (seq.len() - 1) as i32 - (rem.len() - 1) as i32 - mass(t);
                assert_eq!(delta % 10, 0);
                if !admissible(&v, t, delta / 10) {
                    continue;
                }
                let ng = if dig {
                    (g - 1).max(3)
                } else if e == 'Z' {
                    9
                } else {
                    g
                };
                path.push((u, if u == p { keys } else { format!("H{keys}") }));
                evt.push(e);
                if dfs(pieces, v, ng, h, &seq[1..], rem, t, path, evt, vis) {
                    return true;
                }
                path.pop();
                evt.pop();
            }
        }
        if hold == p {
            break;
        }
    }
    false
}
fn main() {
    let r = Ruleset::jstris_180();
    let pieces = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    let t = [1016, 252, 0, 0, 0, 0, 0, 0, 0];
    for (w, h, g, cur, bs) in [
        ("STOJLIOT", "9631", 9, 'J', vec![223, 153, 25]),
        ("LSTOJLIOT", "9631", 5, 'J', vec![220, 152, 24]),
        ("ZLSTOJLIOT", "69631", 6, 'J', vec![28, 24, 24]),
    ] {
        let mut b = [0; 9];
        b[..bs.len()].copy_from_slice(&bs);
        let mut vis = BTreeSet::new();
        let mut p = vec![];
        let mut s = String::new();
        let ok = dfs(
            &pieces,
            b,
            g,
            cur,
            &w.chars().collect::<Vec<_>>(),
            &h.bytes().map(|x| x - 48).collect::<Vec<_>>(),
            &t,
            &mut p,
            &mut s,
            &mut vis,
        );
        println!("{}", format!("{w} {ok} {} {p:?} {s}", vis.len()).trim_end());
        if ok {
            break;
        }
    }
}
