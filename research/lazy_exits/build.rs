// The endgame has at most six remaining rows. Widen just the ordinary layer
// so the previous nine-row implementation does not truncate preparations.
fn main() {
    let src = "../prep_timing/edges.rs";
    println!("cargo:rerun-if-changed={src}");
    let s = std::fs::read_to_string(src).unwrap();
    assert_eq!(s.matches('9').count(), 6);
    let dst = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("end_moves.rs");
    std::fs::write(dst, s.replace('9', "15")).unwrap();
    instrument();
}

// Retain the earlier solver byte for byte except for clocks around each root.
fn instrument() {
    let old = "../exit_choice/src/main.rs";
    println!("cargo:rerun-if-changed={old}");
    let s = std::fs::read_to_string(old).unwrap();
    let anchor = "let z: Root =";
    let end = "\n    }\n}";
    assert_eq!(s.matches(anchor).count(), 1);
    let s = s.replacen(
        anchor,
        &format!("let start=std::time::Instant::now(); {anchor}"),
        1,
    );
    let (a, b) = s.rsplit_once(end).unwrap();
    let s = format!(
        r#"{a}
        eprintln!("{{}}",start.elapsed().as_nanos());{end}{b}"#
    );
    let dir = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    std::fs::write(dir.join("ref.rs"), s).unwrap();
}
