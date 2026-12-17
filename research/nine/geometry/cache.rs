// Only linked into the single ruleset, single thread experiment.
use std::cell::RefCell;
const SLOTS: usize = 8192;
struct Entry {
    key: FastBoard,
    piece: u8,
    moves: Vec<FastPlace>,
}
struct Table {
    slots: Vec<Option<Entry>>,
    verify: bool,
    reference: FastPlaceGen,
    expected: Vec<FastPlace>,
    calls: u64,
    probes: u64,
    hits: u64,
    replaced: u64,
    large: u64,
    bypass: u64,
    checked: u64,
}
thread_local! { static TABLE: RefCell<Option<Table>>=RefCell::new(None); }
pub fn geo_begin() {
    let verify = std::env::var("GEO_MODE").unwrap() == "cache_verify";
    TABLE.with(|t| {
        *t.borrow_mut() = Some(Table {
            slots: std::iter::repeat_with(|| None).take(SLOTS).collect(),
            verify,
            reference: FastPlaceGen::new(),
            expected: Vec::new(),
            calls: 0,
            probes: 0,
            hits: 0,
            replaced: 0,
            large: 0,
            bypass: 0,
            checked: 0,
        })
    });
}
pub fn geo_finish() -> serde_json::Value {
    TABLE.with(|t| {
        let a = t.borrow_mut().take().unwrap();
        serde_json::json!({"calls":a.calls,"probes":a.probes,"hits":a.hits,"replaced":a.replaced,
        "large":a.large,"bypass":a.bypass,"checked":a.checked})
    })
}
fn surface_key(mut b: FastBoard) -> Option<(FastBoard, u64)> {
    let g = b.garbage_rows as usize;
    let n = b.rows as usize;
    if g == 0
        || g > 9
        || n >= 19
        || g > n
        || b.data[..g]
            .iter()
            .any(|&m| m.count_ones() != 15 || m & EMPTY_ROW != EMPTY_ROW)
        || b.data[..g].windows(2).any(|w| w[0] == w[1])
    {
        return None;
    }
    b.data[..g - 1].fill(EMPTY_ROW);
    b.data[n..].fill(EMPTY_ROW);
    let mut hash = g as u64;
    for &m in &b.data[g - 1..n] {
        hash = (hash ^ m as u64).wrapping_mul(0x9e3779b97f4a7c15);
    }
    Some((b, hash))
}
impl FastPlaceGen {
    pub fn generate_for_state(
        &mut self,
        fst: &FastShapeTable,
        b: &FastBoard,
        c: Option<u8>,
        h: Option<u8>,
        out: &mut Vec<FastPlace>,
    ) {
        TABLE.with(|cell| {
            let mut guard = cell.borrow_mut();
            let Some(a) = guard.as_mut() else {
                return self.original_generate(fst, b, c, h, out);
            };
            a.calls += 1;
            if let Some((key, hash)) = surface_key(*b) {
                out.clear();
                let mut heights = None;
                for (item, hold) in [(c, false), (h, true)] {
                    let Some(piece) = item else { continue };
                    if hold && c == item {
                        continue;
                    }
                    a.probes += 1;
                    let index = (hash
                        .wrapping_add(piece as u64)
                        .wrapping_mul(0x9e3779b97f4a7c15)
                        >> 51) as usize;
                    let slot = &mut a.slots[index];
                    let start = out.len();
                    if let Some(e) = slot.as_ref() {
                        if e.key == key && e.piece == piece {
                            a.hits += 1;
                            out.extend_from_slice(&e.moves);
                            for m in &mut out[start..] {
                                m.did_hold = hold;
                            }
                            continue;
                        }
                    }
                    self.push_shape(
                        fst,
                        b,
                        heights.get_or_insert_with(|| b.col_heights()),
                        piece,
                        hold,
                        b.rows as usize + 6,
                        out,
                    );
                    if out.len() - start > 64 {
                        a.large += 1;
                        continue;
                    }
                    if slot.is_some() {
                        a.replaced += 1;
                    }
                    let e = slot.get_or_insert_with(|| Entry {
                        key,
                        piece,
                        moves: Vec::with_capacity(64),
                    });
                    e.key = key;
                    e.piece = piece;
                    e.moves.clear();
                    e.moves.extend_from_slice(&out[start..]);
                }
            } else {
                a.bypass += 1;
                self.original_generate(fst, b, c, h, out);
            }
            if a.verify {
                a.reference.original_generate(fst, b, c, h, &mut a.expected);
                assert_eq!(a.expected.len(), out.len());
                for (x, y) in a.expected.iter().zip(out.iter()) {
                    assert!(
                        x.tf == y.tf
                            && x.color_idx == y.color_idx
                            && x.norm_i == y.norm_i
                            && x.norm_j == y.norm_j
                            && x.did_hold == y.did_hold
                    );
                }
                a.checked += 1;
            }
        });
    }
}
