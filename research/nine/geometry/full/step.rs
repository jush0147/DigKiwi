// A landing carries either its four-bit clear mask, COMPUTE, or ORIGINAL.
// The board used here must be the exact board passed to generate_for_state.
const ORIGINAL: u8 = 255;
const COMPUTE: u8 = 16;
const CHECK: u8 = 32;
thread_local! {static COUNTS: std::cell::Cell<[u64;5]>=std::cell::Cell::new([0;5]);}
impl FastPlace {
    fn annotate(&mut self, b: &FastBoard, fst: &FastShapeTable, template: bool, check: bool) {
        let i = self.norm_i as usize;
        let o = &fst.shapes[self.color_idx as usize].orients[self.tf.2 as usize];
        if i > b.rows as usize || i + o.mat_rows as usize > MAX_ROWS {
            return;
        }
        self.step = if template {
            let mut mask = 0;
            for r in 0..o.mat_rows as usize {
                if i + r < b.rows as usize
                    && (b.data[i + r] | (o.row_masks[r] << self.norm_j)) == FULL_ROW
                {
                    mask |= 1 << r;
                }
            }
            mask
        } else {
            COMPUTE
        };
        if check {
            self.step |= CHECK;
        }
    }
}
impl FastBoard {
    #[inline(always)]
    pub fn step_place(&mut self, o: &FastOrient, p: FastPlace) -> (u8, u8, bool) {
        if p.step == ORIGINAL {
            return self.place_and_sift(o, p.norm_i, p.norm_j);
        }
        if p.step & CHECK != 0 {
            let mut reference = *self;
            let want = reference.place_and_sift(o, p.norm_i, p.norm_j);
            let got = self.local_sift(o, p);
            assert_eq!(want, got);
            assert!(reference == *self);
            COUNTS.with(|c| {
                let mut x = c.get();
                x[0] += 1;
                x[1] += got.0 as u64;
                x[2] += got.1 as u64;
                x[3] += u64::from(got.0 > 1);
                x[4] += u64::from(got.2);
                c.set(x);
            });
            return got;
        }
        self.local_sift(o, p)
    }
    #[inline(always)]
    fn local_sift(&mut self, o: &FastOrient, p: FastPlace) -> (u8, u8, bool) {
        let i = p.norm_i as usize;
        let h = o.mat_rows as usize;
        let n = self.rows as usize;
        let end = n.max(i + h);
        let mut mask = p.step & 15;
        for r in 0..h {
            let row = if i + r < n {
                self.data[i + r]
            } else {
                EMPTY_ROW
            };
            let updated = row | (o.row_masks[r] << p.norm_j);
            self.data[i + r] = updated;
            if p.step & COMPUTE != 0 && updated == FULL_ROW {
                mask |= 1 << r;
            }
        }
        self.rows = end as u8;
        if mask == 0 {
            return (0, 0, false);
        }
        let mut dst = i;
        let mut ds = 0;
        for r in 0..h {
            if mask & (1 << r) != 0 {
                ds += u8::from(i + r < (self.garbage_rows as usize));
            } else {
                self.data[dst] = self.data[i + r];
                dst += 1;
            }
        }
        self.data.copy_within(i + h..end, dst);
        self.rows -= mask.count_ones() as u8;
        self.garbage_rows -= ds;
        self.data[self.rows as usize..end].fill(EMPTY_ROW);
        (mask.count_ones() as u8, ds, i == 0 && mask & 1 != 0)
    }
}
