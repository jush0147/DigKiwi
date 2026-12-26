#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde_json::json;
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    for (p, h) in [('I', 'O'), ('O', 'I')] {
        for (b, _) in native(&rules, [972, 4, 0, 0, 0, 0, 0, 0, 0], 5, 3, p, false) {
            println!("{}", json!([b, h]))
        }
    }
}
