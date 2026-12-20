use block_stacker::{Config, Ruleset, Stacker};
use std::{
    io::{self, BufRead},
    rc::Rc,
};

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    if std::env::args().nth(1).as_deref() == Some("aba") {
        return verify_aba(rules);
    }
    for line in io::stdin().lock().lines() {
        let s = line.unwrap();
        let id = s.split(',').next().unwrap();
        if id == "seed" {
            continue;
        }
        let seed = id.rsplit('_').next().unwrap().parse().unwrap();
        let mut cfg = Config::jstris_100l(Some(seed));
        if id.starts_with("neon159_") {
            cfg.jstris_first_bag = false;
        }
        let game = Stacker::new(rules.clone(), cfg);
        let mut init = [0u16; 9];
        for ((y, x), _) in game.matrix() {
            init[y as usize] |= 1 << x;
        }
        let holes: String = init.iter().rev()
            .map(|r| (1023 ^ *r).trailing_zeros())
            .chain(game.peek_future_holes(91).into_iter().map(u32::from))
            .map(|i| char::from_digit(i, 10).unwrap())
            .collect();
        let pieces: String = game.peek_future_pieces(301).into_iter().collect();
        println!("{id} {pieces} {holes}");
    }
}

// The extra tape and holes only implement refills. The chosen four moves
// use the initial visible bag prefix and the first three holes exclusively.
fn verify_aba(rules: Rc<Ruleset>) {
    let mut count = 0;
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let fields: Vec<_> = line.split_whitespace().collect();
        let bag = fields[0];
        let ab = fields[1].as_bytes();
        let digits = |x: u8| u16::from(x - b'0');
        let tape: Vec<char> = bag.chars().chain("IJLOSTZ".chars()).collect();
        let mut game = Stacker::from_jstris_state(rules.clone(), &[], &[], tape[0], None, &tape[1..]);
        let holes: Vec<_> = (0..10).map(|i|digits(ab[i % 2])).collect();
        assert!(ab[0] == ab[2] && ab[0] != ab[1]);
        for &hole in &holes[..9] {
            game.push_garbage_line(hole);
        }
        let mut digs = 0;
        let mut normal = 0;
        let mut spawned = 9;
        assert_eq!(fields[2].len(), 12);
        for step in fields[2].as_bytes().chunks_exact(3) {
            let p = step[0] as char;
            if game.current_piece_type() != Some(p) {
                assert!(game.hold());
            }
            assert_eq!(game.current_piece_type(), Some(p));
            let rotation = [0, 1, 2, -1][digits(step[1]) as usize];
            if rotation != 0 {
                assert!(game.rotate(rotation));
            }
            let (_, _, col, r) = game.current_piece_ghost().unwrap();
            let left = col + rules.coords(p, r).map(|(_, j)|j as i16).min().unwrap();
            let distance = digits(step[2]) as i16 - left;
            for _ in 0..distance.abs() {
                assert!(game.move_horizontal(distance.signum()));
            }
            let (lines, dig) = game.hard_drop();
            assert_eq!(dig, usize::from(p != 'I'), "{line}");
            normal += lines - dig;
            digs += dig;
            if lines == 0 {
                while game.garbage_rows() < 9 {
                    game.push_garbage_line(holes[spawned]);
                    spawned += 1;
                }
            }
            assert!(!game.is_top_out());
        }
        assert_eq!((digs, normal), (3, 1));
        count += 1;
    }
    println!("Verified {count} four-lock ABA replays");
}
