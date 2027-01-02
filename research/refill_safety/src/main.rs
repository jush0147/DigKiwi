// Optional discovery on synthetic caps after DD. Neither placeholder action
// is part of a replay. Scores use only the suffix after the second dig.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/suffix.rs"));
#[path = "../../sixth_preview/src/high.rs"]
mod high;
fn main() {
    let lib = library();
    for (id, line) in io::stdin().lock().lines().enumerate() {
        let (b, h, w, u): (Vec<u16>, u8, String, String) =
            serde_json::from_str(&line.unwrap()).unwrap();
        let mut tree = Tree {
            lib: &lib,
            hs: &[0, 0, h],
            queue: format!("----{}", &w[1..]).chars().collect(),
            us: u.chars().collect(),
            left: 90,
            cost: Cost::default(),
            routes: vec![],
            moves: vec![('I', vec![1]), ('I', b.clone())],
            slow: false,
        };
        tree.visit(
            cap(&b),
            7,
            w.chars().next().unwrap(),
            2,
            5,
            0,
            1 << h,
            false,
        );
        assert_eq!(tree.cost.upper, 0);
        let mut possible =
            std::collections::BTreeMap::<Action, std::collections::BTreeSet<Action>>::new();
        for (m, at, _) in &tree.routes {
            if *at == 2 && mass(&cap(&m[2].1)) == mass(&cap(&b)) + 4 {
                possible
                    .entry(m[2].clone())
                    .or_default()
                    .insert(m[3].clone());
            }
        }
        if possible.values().any(|v| v.len() >= 3) {
            println!(
                "{}",
                serde_json::to_string(&(
                    0,
                    id,
                    u,
                    vec![('O', 'O', vec![1], tree.routes)],
                    tree.cost
                ))
                .unwrap()
            )
        }
    }
}
