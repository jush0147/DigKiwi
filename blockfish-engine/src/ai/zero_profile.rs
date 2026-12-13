//! Linux, single-thread-per-game research instrumentation.
use serde::Serialize;
use std::cell::{Cell, RefCell};

thread_local! {
    static COUNTS: Cell<[u64; 5]> = const { Cell::new([0; 5]) };
    static TRACE: RefCell<Trace> = RefCell::new(Trace::default());
}

pub fn cpu_us() -> u64 {
    let mut t = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    assert_eq!(
        unsafe { libc::clock_gettime(libc::CLOCK_PROCESS_CPUTIME_ID, &mut t) },
        0
    );
    t.tv_sec as u64 * 1_000_000 + t.tv_nsec as u64 / 1000
}

#[inline]
pub(crate) fn prediction(index: usize) {
    increment(index, 1);
}

#[inline]
pub(crate) fn increment(index: usize, n: u64) {
    COUNTS.with(|c| {
        let mut counts = c.get();
        counts[index] += n;
        c.set(counts);
    });
}

#[derive(Default, Serialize)]
pub struct Trace {
    // Candidate/world calls, calls reaching six digs, total locks in best exits.
    six: [usize; 3],
    #[serde(skip_serializing_if = "Option::is_none")]
    pilot: Option<[usize; 2]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    rescue: Option<bool>,
    exact: bool,
    wide: bool,
    depth: usize,
    skip: Option<bool>,
    goal: Option<bool>,
    stages: Vec<(&'static str, u64, usize, [u64; 5])>,
    #[serde(skip)]
    current: &'static str,
    #[serde(skip)]
    started: u64,
    #[serde(skip)]
    previous: usize,
}

#[cfg(feature = "numeric-probe")]
pub(crate) fn rescue(value: bool) {
    TRACE.with(|t| t.borrow_mut().rescue = Some(value));
}

#[cfg(feature = "numeric-probe")]
pub(crate) fn pilot(before: usize, after: usize) {
    TRACE.with(|t| t.borrow_mut().pilot = Some([before, after]));
}

pub(crate) fn six_call() {
    TRACE.with(|t| t.borrow_mut().six[0] += 1);
}

pub(crate) fn six_exit(locks: usize) {
    TRACE.with(|t| {
        let mut trace = t.borrow_mut();
        trace.six[1] += 1;
        trace.six[2] += locks;
    });
}

pub fn begin() {
    COUNTS.with(|c| c.set([0; 5]));
    TRACE.with(|t| {
        *t.borrow_mut() = Trace {
            current: "setup",
            started: cpu_us(),
            ..Trace::default()
        }
    });
}

pub(crate) fn flags(exact: bool, wide: bool, depth: usize) {
    TRACE.with(|t| {
        let mut t = t.borrow_mut();
        t.exact = exact;
        t.wide = wide;
        t.depth = depth;
    });
}

pub(crate) fn gate(skip: bool, goal: bool) {
    TRACE.with(|t| {
        let mut t = t.borrow_mut();
        t.skip = Some(skip);
        t.goal = Some(goal);
    });
}

pub(crate) fn stage(name: &'static str, nodes: usize) {
    TRACE.with(|t| {
        let mut t = t.borrow_mut();
        if t.current.is_empty() {
            return;
        }
        let now = cpu_us();
        let row = (
            t.current,
            now - t.started,
            nodes.saturating_sub(t.previous),
            COUNTS.with(|c| c.replace([0; 5])),
        );
        t.stages.push(row);
        t.current = name;
        t.started = now;
        t.previous = nodes;
    });
}

pub fn finish(nodes: usize) -> Trace {
    stage("done", nodes);
    TRACE.with(|t| t.take())
}
