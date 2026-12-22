//! Verify a single nonanticipating policy at the post-PC state, including the
//! short-script claims from every threshold. All commands go through Stacker.
#![allow(dead_code, unused_imports)]
include!("../../native.rs");
use std::fs::read_to_string;
const IF_Z: &str = "H<rrrrr!llll!Hr!Hl!>ll!2rrr!>r!H<rrrrr!";
type Policy = BTreeMap<String, Vec<String>>;
fn parse(path: &str) -> Vec<String> {
    assert!(path.ends_with('!'));
    path.split_inclusive('!').map(String::from).collect()
}
fn act(code: &str, seq: &[String], t: usize, current: char) -> String {
    if code != "989" || t < 6 {
        return seq[t].clone();
    }
    match current {
        'O' => "llll!",
        'Z' => "lll!",
        'I' | 'S' => ">rrrr!",
        'T' | 'L' => "<rrrrr!",
        _ => panic!("impossible next piece"),
    }
    .to_string()
}
fn replay(r: &Rc<Ruleset>, code: &str, seq: &[String], ext: &str, preview4: bool) -> usize {
    let mut holes = code.bytes().map(|v| v - b'0').collect::<Vec<_>>();
    while holes.len() < 30 {
        holes.push((holes.last().unwrap() + 1) % 10);
    }
    let mut tail = Vec::from(['O', 'S', 'T', 'Z', 'J']);
    tail.extend(ext.chars());
    let mut s = make(r, [0; 9], &holes[..4], Some('T'), 'I', &tail);
    let mut digs = 0;
    let mut use_z = false;
    for t in 0..9 {
        // First two locks agree. Only preview #4 is inspected.
        if preview4 && code == "989" && t == 2 {
            assert_eq!(s.current_piece_type(), Some('S'));
            use_z = s.next()[3] == 'Z';
        }
        let word = if use_z {
            parse(IF_Z)[t].clone()
        } else {
            act(code, seq, t, s.current_piece_type().unwrap())
        };
        for (j, k) in word.trim_end_matches('!').chars().enumerate() {
            assert!(j == 0 || k != 'H');
            assert!(step(&mut s, k), "{code} {ext} {word} {k} {t}");
        }
        let (all, d) = s.hard_drop();
        assert!(d <= 1 && !s.is_top_out() && s.deadline() == [' '; 10]);
        digs += d;
        let g = if all == 0 { 9 } else { s.garbage_rows().max(3) };
        while s.garbage_rows() < g {
            s.push_garbage_line(holes[digs + s.garbage_rows()] as u16);
        }
        assert!(s.matrix().all(|((i, _), _)| i < 18));
        s.reset_piece();
        assert!(!s.is_top_out());
        if digs == 3 {
            if code != "989" {
                assert_eq!(t + 1, seq.len());
            }
            return t + 1;
        }
    }
    panic!("failure at {code} {ext}");
}
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    let mut plans = Policy::new();
    let mut total = 0;
    for n in 3..=8 {
        let mut seen = BTreeSet::new();
        let mut pass = 0;
        for row in read_to_string(format!("target/triples/{n}.txt"))
            .unwrap()
            .lines()
        {
            let part: Vec<_> = row.split_whitespace().collect();
            let id = part[0];
            assert!(seen.insert(id.to_string()));
            match part[1] {
                "witnessed" | "replay" => {
                    let seq = parse(part[2]);
                    assert!(seq.len() <= n && id != "989");
                    if n == 7 {
                        assert!(seq.len() == 7 && seq[6].starts_with('H'));
                    }
                    assert_eq!(replay(&r, id, &seq, "OZI", false), seq.len());
                    plans.entry(id.to_string()).or_insert(seq);
                    pass += 1;
                    total += 1;
                }
                "impossible" | "excluded" => assert!(!plans.contains_key(id)),
                _ => panic!("{row}"),
            }
        }
        assert_eq!(
            seen.len(),
            if n <= 6 {
                729
            } else if n == 7 {
                11
            } else {
                1
            }
        );
        eprintln!("n={n} passed {pass} excluded {}", seen.len() - pass);
    }
    assert_eq!(plans.len(), 728);
    plans.insert("989".to_string(), parse("H<rrrrr!llll!Hl!l!rr!H>rrr!"));
    let alt = read_to_string("target/triples/zo.txt").unwrap();
    assert_eq!(alt.trim(), format!("989 witnessed {IF_Z}"));
    assert_eq!(parse(IF_Z)[..2], plans["989"][..2]);
    let mut dist = [0; 10];
    let mut low = [0; 10];
    let mut maxes = [0; 10];
    println!("holes,worst,commands");
    for (id, words) in &plans {
        let h = id.as_bytes();
        assert!(h[0] != b'8' && h[0] != h[1] && h[1] != h[2]);
        let mut worst = 0;
        for a in "ILOSTZ".chars() {
            for b in "ILOSTZ".chars() {
                if b == a {
                    continue;
                }
                for c in "ILOSTZ".chars() {
                    if c == a || c == b {
                        continue;
                    }
                    let k = replay(&r, id, words, &format!("{a}{b}{c}"), true);
                    if id == "989" {
                        assert_eq!(
                            k,
                            match (a, b) {
                                ('O', 'Z') => 9,
                                ('O' | 'Z', _) => 8,
                                _ => 7,
                            }
                        );
                    }
                    let delayed = if id == "989" {
                        replay(&r, id, words, &format!("{a}{b}{c}"), false)
                    } else {
                        k
                    };
                    assert_eq!(
                        delayed,
                        k + usize::from(id == "989" && a == 'Z' && b == 'O')
                    );
                    low[delayed] += 1;
                    dist[k] += 1;
                    worst = worst.max(k);
                }
            }
        }
        maxes[worst] += 1;
        println!(
            "{id},{worst},{}{}",
            words.join(""),
            if id == "989" {
                format!("CURRENT|IF_Z={IF_Z}")
            } else {
                String::new()
            }
        );
    }
    eprintln!("all bounded positive witnesses replayed {total}");
    eprintln!("policy by lock count {dist:?}");
    eprintln!("no early branch {low:?}");
    eprintln!("worst by hole triple {maxes:?}");
}
