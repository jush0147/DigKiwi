//! Recover scalar witnesses to a specified handoff and optionally one more dig.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type State = (Cap, usize, char);
type Query = (
    Hist,
    String,
    String,
    usize,
    usize,
    usize,
    char,
    Vec<u16>,
    bool,
);
type Edges = BTreeMap<(bool, Cap), String>;
struct Recover {
    lib: Lib,
    cache: HashMap<(Cap, usize, char, u8), Rc<Edges>>,
}
impl Recover {
    fn edges(&mut self, (b, g, p): State, x: u8) -> Rc<Edges> {
        let key = (b, g, p, x);
        if let Some(v) = self.cache.get(&key) {
            return v.clone();
        }
        let z = Rc::new(self.lib[&p].scalar(&b, g, x, false).1);
        if self.cache.len() > 60000 {
            self.cache.clear();
        }
        self.cache.insert(key, z.clone());
        z
    }
    fn find(
        &mut self,
        start: State,
        tape: &[char],
        holes: &[u8],
        turn: usize,
        goal: State,
    ) -> Option<Vec<String>> {
        if tape.is_empty() {
            return (start == goal).then(Vec::new);
        }
        let (b, g, h) = start;
        let x = holes[0];
        let need = turn == 1 || tape.len() == 1;
        for (p, u) in choices(h, tape[0]) {
            if tape.len() == 1 && u != goal.2 {
                continue;
            }
            if need {
                let s = &self.lib[&p];
                // Cheap necessary condition before scalar BFS.
                if !s.cells.iter().enumerate().any(|(r, cells)| {
                    let &(y, col) = cells.iter().min().unwrap();
                    s.guard(&b, Pos(-y, i16::from(x) - col, r as i32)) >> x & 1 != 0
                }) {
                    continue;
                }
            }
            let edges = self.edges((b, g, p), x);
            for (&(d, v), key) in edges.iter() {
                if d != need {
                    continue;
                }
                let ng = if d {
                    (g - 1).max(3)
                } else {
                    advance(&b, &v, g, 53)
                };
                if let Some(mut tail) = self.find(
                    (v, ng, u),
                    &tape[1..],
                    &holes[usize::from(d)..],
                    turn.saturating_sub(1),
                    goal,
                ) {
                    tail.insert(
                        0,
                        if p == tape[0] {
                            key.clone()
                        } else {
                            format!("H{key}")
                        },
                    );
                    return Some(tail);
                }
            }
        }
        None
    }
    fn one(&mut self, (path, word, garbage, t, n, g, h, b, extra): Query) -> Vec<String> {
        let pieces: Vec<_> = word.chars().collect();
        let holes: Vec<_> = garbage.bytes().map(|x| x - 48).collect();
        let mut state = (cap(&[513]), 3, 'L');
        let mut d = 0;
        let mut keys = vec![];
        for (i, (p, dig, rows, a, u)) in path.iter().enumerate() {
            let c = pieces[i];
            assert!(choices(state.2, c).any(|z| z == (*p, *u)));
            let v = cap(rows);
            let edge = self.edges((state.0, state.1, *p), holes[d]);
            let k = &edge[&(*dig, v)];
            keys.push(if *p == c { k.clone() } else { format!("H{k}") });
            d += usize::from(*dig);
            state = (v, *a, *u);
        }
        assert_eq!(d, 5);
        let goal = (cap(&b), g, h);
        keys.extend(
            self.find(
                state,
                &pieces[path.len()..n],
                &holes[d..],
                t - path.len(),
                goal,
            )
            .unwrap(),
        );
        if extra {
            for (p, _) in choices(h, pieces[n]) {
                let edges = self.edges((goal.0, g, p), holes[7]);
                if let Some((_, key)) = edges.iter().find(|((a, _), _)| *a) {
                    keys.push(if p == pieces[n] {
                        key.clone()
                    } else {
                        format!("H{key}")
                    });
                    break;
                }
            }
        }
        assert_eq!(keys.len(), n + usize::from(extra));
        assert!(keys.iter().all(|k| k.len() <= 40));
        keys
    }
}
fn main() {
    let mut r = Recover {
        lib: library(),
        cache: HashMap::new(),
    };
    for l in io::stdin().lock().lines() {
        let z = r.one(serde_json::from_str(&l.unwrap()).unwrap());
        println!("{}", serde_json::to_string(&z).unwrap());
    }
}
