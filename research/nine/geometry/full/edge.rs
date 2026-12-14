// Link against the pilot build. Exercise bottom removal and four-line compaction.
use blockfish::ai::fast::*;
fn main() {
    let fst = FastShapeTable::jstris_180();
    let mut gen = FastPlaceGen::new();
    let mut moves = Vec::new();
    for mode in ["touch_verify", "template_verify"] {
        std::env::set_var("GEO_MODE", mode);
        geo_begin();
        let mut bottoms = 0;
        let mut fours = 0;
        for g in 1..=9usize {
            for top in 0..10usize {
                for cap in 0..=3usize {
                    for step in [1, 9] {
                        let mut b = FastBoard::empty();
                        b.rows = (g + cap) as u8;
                        b.garbage_rows = g as u8;
                        for j in 0..g {
                            b.data[g - 1 - j] = !(1 << ((top + step * j) % 10));
                        }
                        b.data[g..g + cap].fill(!(1 << top));
                        for c in 0..7 {
                            gen.generate_for_state(&fst, &b, Some(c), None, &mut moves);
                            for &fp in &moves {
                                let o = &fst.shapes[c as usize].orients[fp.tf.2 as usize];
                                let mut child = b;
                                let (lines, _, bottom) = child.step_place(o, fp);
                                bottoms += usize::from(bottom);
                                fours += usize::from(lines == 4);
                            }
                        }
                    }
                }
            }
        }
        let report = geo_finish();
        assert!(bottoms > 0 && fours > 0);
        assert_eq!(report["steps"][4], bottoms);
        println!("{mode} bottom={bottoms} four={fours} {report}");
    }
}
