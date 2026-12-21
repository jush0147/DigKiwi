use std::{env, process::Command};
fn main() {
    let dir = env::var("OUT_DIR").unwrap();
    let obj = format!("{dir}/plan.o");
    for file in ["plan.cpp", "front.hpp", "support.hpp", "../rolling_graph/graph.hpp", "../beam_transfer/beam.hpp", "../refill_windows/reuse.hpp", "../overlap/plan.cpp", "../nine_seams/kernel.hpp", "../nine_seams/motion.hpp"] {
        println!("cargo:rerun-if-changed={file}");
    }
    assert!(Command::new("g++").args(["-O3","-std=c++17","-march=x86-64-v3","-Wall","-Wextra","-c","plan.cpp","-o",&obj]).status().unwrap().success());
    assert!(Command::new("ar").args(["rcs",&format!("{dir}/libplan.a"),&obj]).status().unwrap().success());
    println!("cargo:rustc-link-search=native={dir}");
    println!("cargo:rustc-link-lib=static=plan");
    println!("cargo:rustc-link-lib=dylib=stdc++");
}
