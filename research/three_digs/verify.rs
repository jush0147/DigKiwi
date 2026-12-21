// Each row is an opening, its direct-drop witness and, if shorter,
// a sonic-drop witness. A 7 in the length column means > 6, not 7.
use block_stacker::{Ruleset, Stacker};
use std::{io::{self, BufRead}, rc::Rc};

pub fn start(rules: Rc<Ruleset>, bag: &str, word: usize) -> Stacker {
    let mut tape = bag.chars().chain("IJLOSTZ".chars());
    let current = tape.next().unwrap();
    let mut s = Stacker::from_jstris_state(rules, &[], &[], current, None,
                                          &tape.collect::<Vec<_>>());
    for d in [word/100, word/10%10, word%10] {
        s.push_garbage_line(d as u16);
    }
    for j in 1..=6 {
        s.push_garbage_line(((word+j)%10) as u16);
    }
    s
}

pub fn finish(s: &mut Stacker) -> usize {
    let (lines,dig) = s.hard_drop();
    if lines == 0 {
        while s.garbage_rows() < 9 {
            let mask: u16 = s.matrix().filter(|((i,_),_)| *i == 0)
                .map(|((_,j),_)| 1u16<<j).sum();
            s.push_garbage_line(((mask^1023).trailing_zeros() as u16+1)%10);
        }
    }
    dig
}

fn check(rules: Rc<Ruleset>, bag: &str, word: usize, n: usize, moves: &str) {
    let mut s = start(rules, bag, word);
    let mut d = 0;
    assert!(moves.ends_with('!'));
    let mut count = 0;
    for step in moves.split_terminator('!') {
        let mut chars = step.chars();
        let p = chars.next().unwrap();
        if s.current_piece_type() != Some(p) {
            assert!(s.hold());
        }
        assert_eq!(s.current_piece_type(), Some(p));
        for c in chars {
            assert!(match c {
                'l' => s.move_horizontal(-1),
                'r' => s.move_horizontal(1),
                '>' => s.rotate(1),
                '<' => s.rotate(-1),
                '2' => s.rotate(2),
                'd' => s.sonic_drop(),
                _ => panic!("invalid action"),
            }, "{word:03} {bag} {moves} {c}");
        }
        assert!(d < 3);
        d += finish(&mut s);
        assert!(!s.is_top_out());
        count += 1;
    }
    assert_eq!((count,d),(n,3),"{word:03} {bag} {moves}");
}

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut rows = 0;
    let mut straight = 0;
    let mut sonic = 0;
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let c: Vec<_> = line.split_whitespace().collect();
        let word: usize = c[0].parse().unwrap();
        let hi: usize = c[2].parse().unwrap();
        let val: usize = c[5].parse().unwrap();
        let lo: usize = c[4].parse().unwrap();
        assert!(3<=lo && lo<=val && val<=hi && hi<=7);
        if hi <= 6 {
            assert!(!c[3].contains('d'));
            check(rules.clone(),c[1],word,hi,c[3]);
            straight += 1;
        } else {
            assert_eq!(c[3],"-");
        }
        if val < hi {
            check(rules.clone(),c[1],word,val,c[6]);
            sonic += 1;
        } else {
            assert_eq!(c[6],"-");
        }
        rows += 1;
    }
    println!("rows {rows} straight {straight} shorter {sonic}");
}
