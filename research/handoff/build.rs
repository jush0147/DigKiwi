// The endgame has at most four remaining rows. Widen just the ordinary layer
// so the previous nine-row implementation does not truncate preparations.
fn main() {
    let src = "../prep_timing/edges.rs";
    println!("cargo:rerun-if-changed={src}");
    let s = std::fs::read_to_string(src).unwrap();
    assert_eq!(s.matches('9').count(), 6);
    let dst = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("end_moves.rs");
    std::fs::write(dst, s.replace('9', "15")).unwrap();
}
