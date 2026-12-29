// Widen the ordinary layer in the generated file to avoid truncating preparations.
fn main() {
    let src = "../prep_timing/edges.rs";
    println!("cargo:rerun-if-changed={src}");
    let s = std::fs::read_to_string(src).unwrap();
    assert_eq!(s.matches('9').count(), 6);
    let dst = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("end_moves.rs");
    std::fs::write(dst, s.replace('9', "15")).unwrap();
    let old = "../contact_transfer/src/main.rs";
    println!("cargo:rerun-if-changed={old}");
    let t = std::fs::read_to_string(old).unwrap();
    let src = &t[t.find("include!(").unwrap()..t.find("fn main()").unwrap()];
    let out = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    std::fs::write(out.join("closure.rs"), src).unwrap();
    let old = "../exit_requests/src/main.rs";
    println!("cargo:rerun-if-changed={old}");
    let t = std::fs::read_to_string(old).unwrap();
    let src = &t[t.find("include!(").unwrap()..t.find("struct Search").unwrap()];
    std::fs::write(out.join("audit.rs"), src).unwrap();
}
