// Replay certificates with the repository engine and explicit refill.
// The evaluator supplies v,w. All choices before observing v are checked.
#[path = "../three_digs/verify.rs"]
#[allow(dead_code)]
mod previous;
use block_stacker::Ruleset;
use previous::{finish, start};
use std::{io::{self, BufRead}, rc::Rc};

const KINDS: &str = "IJLOSTZ";
fn play(rules: Rc<Ruleset>, j: usize, tape: &str, moves: &str, n: usize) -> String {
    let mut s = start(rules,tape,j);
    let mut prefix = String::new();
    let mut digs = 0;
    assert!(moves.ends_with('!'));
    let steps: Vec<_> = moves.split_terminator('!').collect();
    assert_eq!(steps.len(), n);
    for (i, step) in steps.into_iter().enumerate() {
        let active = i + usize::from(s.held().is_some());
        assert_eq!(&s.next()[..5], &tape[active+1..active+6].chars().collect::<Vec<_>>());
        if active+6 < 8 {
            prefix.push_str(step);
            prefix.push('!');
        }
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
            }, "{j:03} {tape} {moves} {c}");
        }
        assert!(digs < 3);
        digs += finish(&mut s);
        assert!(!s.is_top_out());
        assert!(s.matrix().all(|((row,_),_)|row < 16));
    }
    assert_eq!(digs,3,"{j:03} {tape} {moves}");
    prefix
}

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let (mut rows,mut base,mut late,mut safe7,mut safe8)=(0,0,0,0,0);
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let c:Vec<_> = line.split_whitespace().collect();
        let j:usize=c[0].parse().unwrap();
        let mask:usize=c[2].parse().unwrap();
        let score:usize=c[3].parse().unwrap();
        assert_eq!(c.len(), if mask==127 {5} else {12});
        let mut common=None;
        let mut hit=0;
        for (idx,v) in KINDS.chars().enumerate(){
            let enabled = mask>>idx&1 == 1;
            let mut fast=String::new();
            if mask!=127 && enabled {
                let parts:Vec<_>=c[4].split_inclusive('!').collect();
                assert_eq!(parts.len(),6+mask.count_ones() as usize);
                let suffix=parts[6..].iter().find(|x|x.starts_with(v)).unwrap();
                fast=parts[..6].concat()+suffix;
            }
            let route=if mask==127 {c[4]} else {c[5+idx]};
            let n=route.matches('!').count();
            assert!(n==8 || (n==7 && enabled));
            if n==7 {hit+=1;}
            for w in KINDS.chars().filter(|&x|x!=v){
                let rest:String=KINDS.chars().filter(|&x|x!=v&&x!=w).collect();
                let tape=format!("{}{v}{w}{rest}",c[1]);
                let pre=play(rules.clone(),j,&tape,route,n);
                assert_eq!(common.get_or_insert(pre.clone()),&pre);
                if mask==127 {base+=1;}
                else if n==7 {safe7+=1;} else {safe8+=1;}
                if !fast.is_empty(){
                    play(rules.clone(),j,&tape,&fast,7);
                    late+=1;
                }
            }
        }
        assert_eq!(hit,score);
        rows+=1;
    }
    println!("openings {rows} first_bag {base} late {late} safe7 {safe7} safe8 {safe8}");
}
