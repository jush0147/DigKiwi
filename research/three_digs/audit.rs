//! A second search for the 030 / 969 pair, using actual Stacker states.
//! No order cache, no tile catalogue and no tests on future dig footprints.
#[allow(dead_code)]
mod verify;
use block_stacker::{Ruleset, Stacker};
use std::{collections::{HashSet, VecDeque}, rc::Rc};
use verify::{start, finish};

fn bottom(s: &Stacker) -> u16 {
    let g = s.garbage_rows();
    s.matrix().filter(|((i,_),_)| *i as usize == g)
        .map(|((_,j),_)| 1u16 << j).sum()
}

#[derive(Default)]
struct Stats {
    nodes: usize,
    outcomes: usize,
}

fn search<const N: usize>(s: &Stacker, used: usize, d: usize, erased: bool, stats: &mut Stats) -> bool {
    if d == 3 { return true; }
    if used + 3 - d > N { return false; }
    // In ABA, first and third digs share a column. Some ordinary
    // bottom row must disappear before dig three, and there is mass
    // for only one ordinary deletion before it.
    if !erased && bottom(s).count_ones() as usize + 3*(N-1-used)+1 < 10 {
        return false;
    }
    stats.nodes += 1;
    for swap in [false,true] {
        let mut a = s.clone();
        if swap && !a.hold() { continue; }
        let mut queue = VecDeque::from([a]);
        let mut seen = HashSet::new();
        let mut landings = HashSet::new();
        while let Some(b) = queue.pop_front() {
            let (p,y,x,r,gy) = b.current_piece().unwrap();
            if !seen.insert((y,x,r.rem_euclid(4))) { continue; }
            let g = b.garbage_rows() as i16;
            let mut cells: Vec<_> = b.ruleset().coords(p,r).map(|(v,u)| (gy+v as i16,x+u as i16)).collect();
            cells.sort_unstable();
            if landings.insert(cells.clone()) {
                let dig = usize::from(cells[0].0<g);
                let mut row = bottom(&b);
                for &(i,j) in &cells {
                    if i==g { row |= 1<<j; }
                }
                let clear = row==1023;
                let next_d = d+dig;
                // Reserve the last lock for a dig. A subsequent lock
                // can cover <= 3 bottom cells except the unique I.
                let need = usize::from(next_d<3 && !erased && !clear);
                if used+1+3-next_d<=N && (next_d!=3 || erased)
                    && (need==0 || row.count_ones() as usize+3*(N-2-used)+1>=10) {
                    let mut t = b.clone();
                    assert_eq!(finish(&mut t),dig);
                    stats.outcomes += 1;
                    if !t.is_top_out() && search::<N>(&t,used+1,next_d,erased||clear,stats) {
                        return true;
                    }
                }
            }
            for key in 0..6 {
                let mut t = b.clone();
                if match key {
                    0 => t.move_horizontal(-1),
                    1 => t.move_horizontal(1),
                    2 => t.sonic_drop(),
                    3 => t.rotate(1),
                    4 => t.rotate(-1),
                    _ => t.rotate(2),
                } {
                    queue.push_back(t);
                }
            }
        }
    }
    false
}

fn audit<const N: usize>(h: usize, b: &str, expect: bool) {
    let s = start(Rc::new(Ruleset::jstris_180()),b,h);
    let mut stats = Stats::default();
    let result = search::<N>(&s,0,0,false,&mut stats);
    println!("{h:03} {b} within{N}={result} nodes={} outcomes={}",stats.nodes,stats.outcomes);
    assert_eq!(result,expect);
}

// Track the actual two I kicks at the distinguishing lock.
fn trace(h: usize, b: &str, dr: i32) {
    let mut s = start(Rc::new(Ruleset::jstris_180()),b,h);
    let keys = if h==969 { "2rrrr!H>llll!<rr!" } else { "2lll!H<rrrrr!>l!" };
    for k in keys.chars() {
        assert!(match k {
            '!' => {finish(&mut s); true},
            'H' => s.hold(),
            '<' => s.rotate(-1),
            '>' => s.rotate(1),
            '2' => s.rotate(2),
            'l' => s.move_horizontal(-1),
            'r' => s.move_horizontal(1),
            _ => unreachable!(),
        });
    }
    let g = s.garbage_rows() as i16;
    let mut rows = [0u16; 3];
    for ((y,x),_) in s.matrix() {
        if y as i16 >= g { rows[(y as i16 - g) as usize] |= 1<<x; }
    }
    assert!(s.sonic_drop());
    println!("{h:03} {b} bottom-up={rows:?}");
    for _ in 0..2 {
        let (p,y,x,_,_) = s.current_piece().unwrap();
        assert_eq!(p,'I');
        assert!(s.rotate(dr));
        let (_,v,u,r,_) = s.current_piece().unwrap();
        println!("I origin=({},{x}) to=({},{u}) rot={} kick=({},{})",y-g,v-g,r.rem_euclid(4),v-y,u-x);
    }
    let (cleared,dig) = s.hard_drop();
    println!("I cleared={cleared} dig={dig}");
    assert_eq!(cleared,usize::from(h==969));
}

fn main() {
    if std::env::args().nth(1).as_deref()==Some("--deep") {
        audit::<6>(10,"JLOSIZT",false);
        audit::<6>(989,"LJOZIST",true);
        return;
    }
    audit::<5>(30,"LOSTIJZ",false);
    audit::<5>(969,"JOZTILS",true);
    trace(969,"JOZTILS",-1);
    trace(30,"LOSTIJZ",1);
}
