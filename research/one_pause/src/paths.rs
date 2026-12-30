use super::*;
mod engine {
    include!("../../visible_bridges/native.rs");
    pub fn all(
        r: &Rc<Ruleset>,
        b: super::Cap,
        h: u8,
        g: usize,
        p: char,
        dig: bool,
    ) -> BTreeMap<super::Cap, String> {
        assert!(super::highest(&b) <= 9);
        native(r, b[..9].try_into().unwrap(), h, g, p, dig)
            .into_iter()
            .map(|(v, k)| (super::cap(&v), k))
            .collect()
    }
}
type Move = (char, char, Vec<u16>, String);
struct Routes<'a> {
    cards: Vec<char>,
    holes: Vec<u8>,
    lib: &'a Lib,
    output: Vec<(String, Vec<Move>)>,
    engine: Option<Rc<Ruleset>>,
}
impl Routes<'_> {
    fn run(&mut self, b: Cap, hold: char, hist: &mut Vec<Move>, hs: &mut String) {
        let n = hist.len();
        if n == 6 {
            return;
        }
        let g = if n == 0 { self.holes.len() } else { 10 - n };
        let curr = self.cards[n + 1];
        for h in 0..10 {
            if n <= self.holes.len() {
                if h != self.holes[n.saturating_sub(1)] {
                    continue;
                }
            } else if hs.as_bytes().last() == Some(&(48 + h)) {
                continue;
            }
            if n > 0 {
                hs.push((48 + h) as char)
            }
            for (p, next) in choices(hold, curr) {
                let options = if let Some(r) = &self.engine {
                    engine::all(r, b, h, g, p, n != 0)
                } else {
                    let s = &self.lib[&p];
                    let mut v = BTreeMap::new();
                    let ok = enumerate(s, &b, g, h, n != 0, Legal);
                    if !ok.is_empty() {
                        let paths = s.scalar(&b, g, h, false).1;
                        for x in ok {
                            if n > 0 || mass(&x) == mass(&b) + 4 {
                                v.insert(x, paths[&(n != 0, x)].clone());
                            }
                        }
                    }
                    v
                };
                for (x, path) in options {
                    let keys = if p == curr { path } else { format!("H{path}") };
                    hist.push((p, next, small(&x).to_vec(), keys));
                    if n > self.holes.len() {
                        self.output.push((hs.clone(), hist.clone()));
                    }
                    self.run(x, next, hist, hs);
                    hist.pop();
                }
            }
            if n > 0 {
                hs.pop();
            }
        }
    }
}
pub(super) fn trial(lib: &Lib, row: Row, eng: bool) {
    let (game, k, _, (b, w, holes), _) = row;
    if w.starts_with('-') || holes.len() > 4 {
        return;
    }
    let mut s = Routes {
        cards: seq(&w),
        holes,
        lib,
        output: vec![],
        engine: eng.then(|| Rc::new(Ruleset::jstris_180())),
    };
    s.run(cap(&b), s.cards[0], &mut vec![], &mut String::new());
    println!("{}", serde_json::to_string(&(game, k, s.output)).unwrap())
}
