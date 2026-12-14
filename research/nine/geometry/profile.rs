// Offline attribution. Do not cache or skip any call in this build.
use std::cell::RefCell;
use std::collections::HashSet;
thread_local! { static CALLS: RefCell<Vec<(FastBoard, [u8;2], [u64;3])>> = RefCell::new(Vec::new()); }
fn ns() -> u64 {
    let mut t = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    assert_eq!(
        unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut t) },
        0
    );
    t.tv_sec as u64 * 1_000_000_000 + t.tv_nsec as u64
}
pub fn geo_begin() {
    CALLS.with(|v| v.borrow_mut().clear());
}
fn surface(mut b: FastBoard) -> FastBoard {
    let g = b.garbage_rows as usize;
    if g == 0 || g > 9 || b.rows >= 19 || g > b.rows as usize {
        return b;
    }
    if b.data[..g]
        .iter()
        .any(|&m| m.count_ones() != 15 || m & EMPTY_ROW != EMPTY_ROW)
        || b.data[..g].windows(2).any(|w| w[0] == w[1])
    {
        return b;
    }
    b.data[..g - 1].fill(EMPTY_ROW);
    b
}
pub fn geo_finish() -> serde_json::Value {
    let mut delays: Vec<_> = (0..4096)
        .map(|_| {
            let a = ns();
            ns() - a
        })
        .collect();
    delays.sort_unstable();
    let overhead = delays[2048];
    CALLS.with(|v|{
        let calls=v.borrow();
        let mut pair=HashSet::new();
        let mut full=HashSet::new();
        let mut small=HashSet::new();
        let mut hits=[0u64;3];
        let mut saved=[0u64;3];
        let mut height_saved=[0u64;3];
        let mut total=[0u64;2];
        let mut pieces=0;
        let mut raw=0;
        let mut changed=0;
        let mut increment=0;
        let mut no_height=0;
        for &(mut b,q,t) in calls.iter(){
            b.data[b.rows as usize..].fill(EMPTY_ROW);
            let reduced=surface(b);
            changed+=usize::from(b!=reduced);
            let repeated=!pair.insert((b,q));
            let mut all=[true;3];
            let h=t[0].saturating_sub(overhead);
            raw+=t[0];
            total[0]+=h;
            for j in 0..2 {
                if q[j]==7 || (j==1 && q[1]==q[0]) {continue;}
                pieces+=1;
                raw+=t[j+1];
                let cost=t[j+1].saturating_sub(overhead);
                total[1]+=cost;
                let hit=[repeated,!full.insert((b,q[j])),!small.insert((reduced,q[j]))];
                assert!(!hit[0] || hit[1]);
                assert!(!hit[1] || hit[2]);
                if hit[2] && !hit[1] { increment+=1; }
                for z in 0..3 {
                    all[z]&=hit[z];
                    if hit[z]{hits[z]+=1;saved[z]+=cost;}
                }
            }
            for z in 0..3 {
                if all[z]{saved[z]+=h;height_saved[z]+=h;}
            }
            if !all[2]{no_height+=h;}
        }
        serde_json::json!({"calls":calls.len(),"pairs":pair.len(),"single":pieces,"reducible_calls":changed,
            "timer_ns":overhead,"raw_ns":raw,"generation_ns":total,"hits":hits,"saved_ns":saved,
            "heights_ns":height_saved,"increment":increment,"optimistic_ns":saved[2]+no_height})
    })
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
        out.clear();
        let a = ns();
        let heights = b.col_heights();
        let clear = (b.rows as usize + 6).min(MAX_ROWS + 5);
        let x = ns();
        if let Some(p) = c {
            self.push_shape(fst, b, &heights, p, false, clear, out);
        }
        let y = ns();
        if let Some(p) = h {
            if h != c {
                self.push_shape(fst, b, &heights, p, true, clear, out);
            }
        }
        let z = ns();
        CALLS.with(|v| {
            v.borrow_mut()
                .push((*b, [c.unwrap_or(7), h.unwrap_or(7)], [x - a, y - x, z - y]))
        });
    }
}
