// Widen the ordinary layer in the generated file to avoid truncating preparations.
fn main() {
    let src = "../prep_timing/edges.rs";
    println!("cargo:rerun-if-changed={src}");
    let s = std::fs::read_to_string(src).unwrap();
    assert_eq!(s.matches('9').count(), 6);
    let dst = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("end_moves.rs");
    std::fs::write(dst, s.replace('9', "15")).unwrap();
}
