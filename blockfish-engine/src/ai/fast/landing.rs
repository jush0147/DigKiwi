//! One table per BeamSearcher::search. Only the searcher's private, immutable
//! FastShapeTable is passed for the duration of that call. Never cache a child board.
//! Ported from Astra commit 7491f4f (5d80239) for Astra + Neon independent integration candidate.
use super::{FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum LandingCache {
    #[default]
    Off,
    On,
    /// Regenerate every ordered list for differential testing.
    Verify,
}

pub(crate) struct Generator {
    plain: FastPlaceGen,
    table: Option<Box<Table>>,
}
impl Generator {
    pub(crate) fn new() -> Self {
        Self {
            plain: FastPlaceGen::new(),
            table: None,
        }
    }
    pub(crate) fn begin(&mut self, mode: LandingCache) {
        self.table = (mode != LandingCache::Off).then(|| {
            Box::new(Table {
                slots: std::iter::repeat_with(|| None).take(SLOTS).collect(),
                verify: mode == LandingCache::Verify,
                reference: FastPlaceGen::new(),
                expected: Vec::new(),
                checked: 0,
                bypass: 0,
                hits: 0,
            })
        });
    }
    pub(crate) fn finish(&mut self) {
        self.table = None;
    }
}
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
    hits: u64,
    bypass: u64,
    checked: u64,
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
impl Generator {
    pub(crate) fn generate_for_state(
        &mut self,
        fst: &FastShapeTable,
        b: &FastBoard,
        c: Option<u8>,
        h: Option<u8>,
        out: &mut Vec<FastPlace>,
    ) {
        let Some(a) = self.table.as_mut() else {
            return self.plain.generate_for_state(fst, b, c, h, out);
        };
        if let Some((key, hash)) = surface_key(*b) {
            out.clear();
            let mut heights = None;
            for (item, hold) in [(c, false), (h, true)] {
                let Some(piece) = item else { continue };
                if hold && c == item {
                    continue;
                }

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
                self.plain.push_shape(
                    fst,
                    b,
                    heights.get_or_insert_with(|| b.col_heights()),
                    piece,
                    hold,
                    b.rows as usize + 6,
                    out,
                );
                if out.len() - start > 64 {
                    continue;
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
            self.plain.generate_for_state(fst, b, c, h, out);
        }
        if a.verify {
            a.reference
                .generate_for_state(fst, b, c, h, &mut a.expected);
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
    }
}

#[test]
fn boundary_checks() {
    let fst = FastShapeTable::from_shape_table(&crate::shape::srs());
    let mut gen = Generator::new();
    let mut out = Vec::new();
    gen.begin(LandingCache::Verify);
    for g in 1..=9usize {
        for hole in 0..10 {
            for cap in [0u16, 0x2a1, 0x060, 0x3fb] {
                let mut a = FastBoard::empty();
                a.garbage_rows = g as u8;
                a.rows = (g + usize::from(cap != 0)) as u8;
                a.data[g] |= cap;
                let mut b = a;
                for j in 0..g {
                    a.data[g - 1 - j] = !(1 << ((hole + j) % 10));
                    b.data[g - 1 - j] = !(1 << ((hole + 9 * j) % 10));
                }
                assert!(surface_key(a).unwrap() == surface_key(b).unwrap());
                for p in 0..7 {
                    let c = Some(p);
                    let h = Some((p + 1) % 7);
                    for (board, x, y) in [
                        (&a, c, h),
                        (&b, h, c),
                        (&b, c, c),
                        (&a, c, None),
                        (&b, None, c),
                    ] {
                        gen.generate_for_state(&fst, board, x, y, &mut out);
                    }
                }
            }
        }
    }
    let mut invalid = FastBoard::empty();
    for (n, g, m) in [(0, 0, 0), (2, 2, 0x3fe), (1, 1, 0x3fc), (19, 1, 0x3fe)] {
        invalid.rows = n;
        invalid.garbage_rows = g;
        invalid.data[..n as usize].fill(EMPTY_ROW | m);
        assert!(surface_key(invalid).is_none());
        gen.generate_for_state(&fst, &invalid, Some(3), None, &mut out);
    }
    let v = gen.table.as_ref().unwrap();
    assert_eq!(v.bypass, 4);
    assert_eq!(v.checked, 12604);
    assert!(v.hits > 10000);
    gen.finish();
    assert!(gen.table.is_none());
    gen.begin(LandingCache::On);
    assert!(gen
        .table
        .as_ref()
        .unwrap()
        .slots
        .iter()
        .all(Option::is_none));
    gen.begin(LandingCache::Off);
    assert!(gen.table.is_none());
}
