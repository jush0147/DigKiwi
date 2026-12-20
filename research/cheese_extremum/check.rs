// Independent reader. Use the repository physics, with an explicit tape instead
// of a PRNG. Keep one continuous Stacker for the entire certificate.
use block_stacker::{Ruleset, Stacker};
use serde_json::{json, Value};
use std::{env, fs, rc::Rc};

fn rows(s: &Stacker) -> [u16; 20] {
    assert!(!s.is_top_out());
    assert!(s.deadline().iter().all(|&c| c == ' '));
    let mut out = [0; 20];
    for ((y, x), _) in s.matrix() {
        out[y as usize] |= 1 << x;
    }
    out
}

fn verify(path: &str) {
    let text = fs::read_to_string(path).unwrap();
    let mut items = text.lines().map(|s| serde_json::from_str::<Value>(s).unwrap());
    let spec = items.next().unwrap();
    let holes: Vec<u16> = spec["holes"].as_str().unwrap().chars()
        .map(|x| x.to_digit(10).unwrap() as u16).collect();
    assert!(holes.windows(2).all(|w| w[0] != w[1]));
    let mut tape = Vec::new();
    for bag in spec["bags"].as_array().unwrap() {
        let mut draws: Vec<char> = bag.as_str().unwrap().chars().collect();
        tape.extend_from_slice(&draws);
        draws.sort_unstable();
        assert_eq!(draws, ['I','J','L','O','S','T','Z']);
    }
    assert!(!matches!((tape[0],tape[1]), ('S','Z') | ('Z','S')));
    let rules = Rc::new(Ruleset::jstris_180());
    let mut s = Stacker::from_jstris_state(
        rules.clone(), &[], &[], tape[0], None, &tape[1..]);
    let mut spawned = holes.len().min(9);
    for &x in &holes[..spawned] {
        s.push_garbage_line(x);
    }

    let (mut digs, mut locks, mut normal, mut keys, mut peak) = (0, 0, 0, 0, 0);
    for row in items {
        assert!(digs < holes.len());
        let obs = json!({
            "current": s.current_piece_type().unwrap(),
            "hold": s.held(), "next": &s.next()[..5],
            "locked": locks, "remaining": holes.len()-digs,
            "garbage_rows": s.garbage_rows(), "rows": rows(&s)
        });
        assert_eq!(obs, row["observation"], "before lock {}", locks+1);
        let actions = row["inputs"].as_array().unwrap();
        keys += actions.len();
        assert_eq!(actions.last().unwrap(), "HD");
        for (i, act) in actions[..actions.len()-1].iter().enumerate() {
            assert!(match act.as_str().unwrap() {
                "Hold" if i == 0 => s.hold(),
                "Right" => s.move_horizontal(1),
                "Left" => s.move_horizontal(-1),
                "CW" => s.rotate(1),
                "CCW" => s.rotate(-1),
                "Rot180" => s.rotate(2),
                _ => panic!("unexpected key"),
            });
        }
        let (p, _, x, r) = s.current_piece_ghost().unwrap();
        let left = x + rules.coords(p,r).map(|(_,j)| j as i16).min().unwrap();
        assert_eq!(row["move"], format!("{}{}{}", p, r.rem_euclid(4), left));
        let (lines, dig) = s.hard_drop();
        assert_eq!(row["lines"], lines);
        assert_eq!(row["dig"], dig);
        assert!(dig <= 1);
        locks += 1;
        digs += dig;
        normal += lines - dig;

        // Explicit-state Stacker disables random refill. Apply the official
        // 9/3 rule to the actual clear counts and push the exact hole columns.
        let g = s.garbage_rows();
        assert_eq!(g, spawned-digs);
        let add = if lines == 0 { 9-g } else { usize::from(dig > 0 && g < 3) };
        for _ in 0..add.min(holes.len()-spawned) {
            s.push_garbage_line(holes[spawned]);
            spawned += 1;
        }
        let g = s.garbage_rows();
        assert_eq!(row["garbage_after"], g);
        let board = rows(&s);
        for (y, h) in holes[digs..spawned].iter().rev().enumerate() {
            assert_eq!(board[y], 1023 ^ (1 << h));
        }
        let mut cap = &board[g..];
        while cap.last() == Some(&0) {
            cap = &cap[..cap.len()-1];
        }
        peak = peak.max(cap.len());
        assert_eq!(row["cap_after"], json!(cap));
        let mass: usize = cap.iter().map(|m| m.count_ones() as usize).sum();
        assert_eq!(mass + 10*normal + digs, 4*locks);
    }
    assert_eq!(holes.len(), digs);
    let leftover = 4*locks - 10*normal - digs;
    if holes.iter().copied().eq([1,0].into_iter().cycle().take(digs)) {
        assert_eq!(locks, digs + (7*(digs-2)).div_ceil(4));
        assert_eq!(s.held(), None);
    } else {
        assert_eq!(locks, digs + ((digs-1)/6).saturating_sub(1));
        assert_eq!(leftover, 0);
        assert!(peak <= 3);
    }
    println!("{} digs={digs} locks={locks} keys={keys} normal={normal} left={leftover} peak={peak}",
             std::path::Path::new(path).file_name().unwrap().to_str().unwrap());
}

fn main() {
    assert!(env::args().len() > 1);
    for path in env::args().skip(1) {
        if path.ends_with("openings.tsv") {
            verify_openings(&path);
        } else {
            verify(&path);
        }
    }
}

// Distinct prefixes, then check the actual join to the best100 certificate.
fn verify_openings(path: &str) {
    use std::collections::HashSet;
    let reference = fs::read_to_string(std::path::Path::new(path)
        .with_file_name("best100.jsonl")).unwrap();
    let header: Value = serde_json::from_str(reference.lines().next().unwrap()).unwrap();
    let join: Value = serde_json::from_str(reference.lines().nth(14).unwrap()).unwrap();
    let rules = Rc::new(Ruleset::jstris_180());
    let mut seen = HashSet::new();
    let mut accepted = 0;
    let data = fs::read_to_string(path).unwrap();
    for line in data.lines().skip(1) {
        let cols: Vec<_> = line.split('\t').collect();
        let [bag, prefix, keys] = cols[..] else { panic!("bad TSV") };
        assert!(seen.insert(bag));
        let mut sorted: Vec<_> = bag.chars().collect();
        sorted.sort_unstable();
        assert_eq!(sorted, ['I','J','L','O','S','T','Z']);
        if !bag.starts_with("SZ") && !bag.starts_with("ZS") {
            accepted += 1;
        }
        assert_eq!(prefix.len(), 6);
        let tail = &header["holes"].as_str().unwrap()[12..];
        let holes: Vec<_> = format!("{prefix}967613{tail}").chars()
            .map(|x| x.to_digit(10).unwrap() as u16).collect();
        assert!(holes.windows(2).all(|w| w[0] != w[1]));
        let mut tape: Vec<_> = format!("{bag}OISZJTL").chars().collect();
        for b in &header["bags"].as_array().unwrap()[2..] {
            tape.extend(b.as_str().unwrap().chars());
        }
        let mut s = Stacker::from_jstris_state(
            rules.clone(), &[], &[], tape[0], None, &tape[1..]);
        let mut spawned = 0;
        let mut digs = 0;
        let mut locks = 0;
        let mut fresh = true;
        for &x in &holes[..9] {
            s.push_garbage_line(x);
            spawned += 1;
        }
        for key in keys.chars() {
            if key == '!' {
                let p = s.current_piece_type().unwrap();
                let (n, d) = s.hard_drop();
                assert_eq!(d, usize::from(p != 'O'));
                digs += d;
                locks += 1;
                let g = s.garbage_rows();
                let refill = if n == 0 { 9-g } else { usize::from(d > 0 && g < 3) };
                for _ in 0..refill {
                    s.push_garbage_line(holes[spawned]);
                    spawned += 1;
                }
                let board = rows(&s);
                if locks == 7 {
                    assert_eq!(digs, 6);
                    let g = s.garbage_rows();
                    assert_eq!(&board[g..g+2], &[415,31]);
                    assert!(board[g+2..].iter().all(|&m| m == 0));
                }
                fresh = true;
            } else {
                assert!(match key {
                    'H' if fresh => s.hold(),
                    'l' => s.move_horizontal(-1),
                    'r' => s.move_horizontal(1),
                    '>' => s.rotate(1),
                    '<' => s.rotate(-1),
                    '2' => s.rotate(2),
                    _ => panic!("bad key"),
                });
                fresh = false;
            }
        }
        assert!(fresh);
        assert_eq!((locks,digs,spawned), (13,12,15));
        assert_eq!(json!({
            "current": s.current_piece_type().unwrap(), "hold": s.held(),
            "next": &s.next()[..5], "locked": locks, "remaining": 100-digs,
            "garbage_rows": s.garbage_rows(), "rows": rows(&s)
        }), join["observation"]);
        assert_eq!(&s.next()[..tape.len()-15], &tape[15..]);
    }
    assert_eq!(seen.len(), 5040);
    assert_eq!(accepted, 4800);
    println!("openings.tsv permutations=5040 accepted=4800 prefix_locks=65520 joined=5040");
}
