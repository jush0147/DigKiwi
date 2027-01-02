// Reuse the pinned move generator at the two-dig boundary, preserving its frontier.
mod base {
    include!("../incremental_refill/build.rs");
    pub fn make() {
        main();
    }
}
fn main() {
    base::make();
    let source = "../sixth_preview/src/main.rs";
    println!("cargo:rerun-if-changed={source}");
    let s = std::fs::read_to_string(source).unwrap();
    let t = &s[s.find("include!(").unwrap()..s.find("fn solve(").unwrap()];
    let dst = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    std::fs::write(dst.join("suffix.rs"), t).unwrap();
}
