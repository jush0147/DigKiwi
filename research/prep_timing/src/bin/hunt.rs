#![allow(dead_code, unused_imports)]
// A discovery shortcut, independent of the unrestricted check for stress.in.
mod core {
    include!("../../timing.rs");
    pub fn stream() {
        let r = Rc::new(Ruleset::jstris_180());
        let shapes = TYPES
            .chars()
            .map(|p| (p, Shape::new(&r, p)))
            .collect::<BTreeMap<_, _>>();
        for line in io::stdin().lock().lines() {
            let input: Input = serde_json::from_str(&line.unwrap()).unwrap();
            let mut z = Solver {
                r: r.clone(),
                shapes: &shapes,
                mode: "relative".into(),
                cache: HashMap::new(),
                tape: input.tape.chars().collect(),
                q: input.q.chars().collect(),
                holes: input.holes.bytes().map(|x| x - 48).collect(),
                remaining: input.remaining,
                hits: BTreeMap::new(),
                old: BTreeMap::new(),
            };
            let mut base = Node {
                cap: [0; 9],
                hold: z.tape[0],
                d: 0,
                g: z.holes.len(),
                slot: -1,
                forced: false,
                kind: '-',
            };
            base.cap[..5].copy_from_slice(&input.pile);
            'find: for (p, c, swap) in pairs(base.hold, z.tape[1]) {
                for (&cap, k) in z.edges(base, z.holes[0], p, false).iter() {
                    if mass(&cap) != mass(&base.cap) + 4 || (cap, c) != (input.actual, input.carry)
                    {
                        continue;
                    }
                    let a = format!("{swap}{k}");
                    z.old.insert(a.clone(), 0);
                    z.walk(
                        Node {
                            cap,
                            hold: c,
                            g: 9,
                            ..base
                        },
                        &a,
                        "",
                        '-',
                        None,
                    );
                    break 'find;
                }
            }
            let actual = z.old.keys().next().unwrap();
            let hits = z
                .hits
                .into_iter()
                .map(|((a, b, j, f, k, q, x, r), m)| (a, b, j, f, k, q, x, r, m))
                .collect::<Vec<_>>();
            println!(
                "{}",
                json!({"id":input.id,"old":z.old,"actual":actual,"hits":hits})
            );
        }
    }
}
fn main() {
    core::stream()
}
