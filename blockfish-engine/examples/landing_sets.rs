//! landing_sets COUNT SEED     Random boards above one garbage row with every resting place the engine finds, to check other move generators.
//! Output: piece hole rows(10, bottom first, comma) then for each distinct form index the cells as row:mask pairs, one place per word (cells sorted).
use blockfish::ai::fast::{FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW};
fn main() {
    let mut a = std::env::args().skip(1).map(|x| x.parse::<u64>().unwrap());
    let (n, mut s) = (a.next().unwrap(), a.next().unwrap());
    let mut next = move || {
        s = s.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = s;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        z ^ (z >> 31)
    };
    let fst = FastShapeTable::jstris_180();
    let mut gen = FastPlaceGen::new();
    let mut moves = vec![];
    for _ in 0..n {
        let hole = (next() % 10) as u32;
        let high = (next() % 9) as usize;
        let dense = 1 + next() % 8;
        let mut b = FastBoard::empty();
        b.garbage_rows = 1;
        b.data[0] = EMPTY_ROW | 1023 ^ (1 << hole);
        b.rows = 1;
        for y in 0..high {
            let mut r = 0u16;
            for c in 0..10 {
                if next() % 10 < dense {
                    r |= 1 << c;
                }
            }
            if r == 1023 {
                r ^= 1 << (next() % 10);
            }
            if r == 0 {
                break;
            }
            b.data[y + 1] = EMPTY_ROW | r;
            b.rows = (y + 2) as u8;
        }
        for p in 0..7u8 {
            gen.generate_for_state(&fst, &b, Some(p), None, &mut moves);
            let mut words: Vec<String> = moves
                .iter()
                .map(|m| {
                    let o = &fst.shapes[p as usize].orients[m.tf.2 as usize];
                    (0..o.mat_rows as usize)
                        .map(|i| format!("{}:{}", m.norm_i as usize + i, (o.row_masks[i] as u32) << m.norm_j))
                        .collect::<Vec<_>>()
                        .join("/")
                })
                .collect();
            words.sort();
            words.dedup();
            let rows: Vec<String> = b.data[1..=10].iter().map(|x| (x & 1023).to_string()).collect();
            println!("{} {} {} {}", p, hole, rows.join(","), words.join(" "));
        }
    }
}
