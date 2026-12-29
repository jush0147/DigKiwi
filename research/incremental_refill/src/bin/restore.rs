//! Recover suffix buttons with per-hole BFS, given an exact lock for T, and Q by 9.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type InputCase = (Vec<u16>, usize, char, String, u8, u8, usize);

fn find(
    lib: &Lib,
    b: Cap,
    g: usize,
    h: char,
    pieces: &[char],
    holes: &[u8],
    until: usize,
) -> Option<Vec<String>> {
    if holes.is_empty() {
        return Some(vec![]);
    }
    if holes.len() > pieces.len() {
        return None;
    }
    let x = holes[0];
    let dig_now = until == 1 || pieces.len() == 1;
    for (p, t) in choices(h, pieces[0]) {
        let s = &lib[&p];
        if dig_now && s.moves(&b, x, g, true).is_empty() {
            continue;
        }
        let (_, edges) = s.scalar(&b, g, x, false);
        for ((d, v), k) in edges.into_iter().rev() {
            if (dig_now && !d) || (until > 1 && d) {
                continue;
            }
            let ng = if d {
                (g - 1).max(3)
            } else {
                advance(&b, &v, g, 54)
            };
            let key = if p == pieces[0] { k } else { format!("H{k}") };
            if key.len() > 40 {
                continue;
            }
            if let Some(mut z) = find(
                lib,
                v,
                ng,
                t,
                &pieces[1..],
                &holes[usize::from(d)..],
                until.saturating_sub(1),
            ) {
                z.insert(0, key);
                return Some(z);
            }
        }
    }
    None
}
fn main() {
    let lib = library();
    for line in io::stdin().lock().lines() {
        let (b, g, h, tape, t, q, until): InputCase = serde_json::from_str(&line.unwrap()).unwrap();
        let pieces = tape.chars().collect::<Vec<_>>();
        assert!(until > 0 && until < pieces.len());
        let keys = find(&lib, cap(&b), g, h, &pieces, &[t, q], until).unwrap();
        println!("{}", serde_json::to_string(&keys).unwrap());
    }
}
