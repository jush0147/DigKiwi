//! Opt-in CPU and search counters for single-threaded benchmark calls.
use super::fast::FastPlace;
use serde::Serialize;
use std::cell::{Cell, RefCell};

pub fn cpu_ns() -> u64 {
    let mut time = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    // The clock writes into the initialized timespec for this thread.
    assert_eq!(
        unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut time) },
        0
    );
    (time.tv_sec as u64) * 1_000_000_000 + time.tv_nsec as u64
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Phase {
    Prepare,
    EndgameKnown,
    EndgameSampled,
    MainBeam,
    RootPimc,
    Output,
}

impl Phase {
    const ALL: [Self; 6] = [
        Self::Prepare,
        Self::EndgameKnown,
        Self::EndgameSampled,
        Self::MainBeam,
        Self::RootPimc,
        Self::Output,
    ];
}

#[derive(Serialize)]
pub struct PhaseProfile {
    phase: Phase,
    cpu_ns: u64,
    placement_simulations: u64,
    feature_extractions: u64,
    linear_evals: u64,
    mlp_evals: u64,
    features_with_unspawned: u64,
}

#[derive(Default, Serialize)]
pub struct Branches {
    pub actual_remaining: u16,
    pub root_hold_available: bool,
    pub planned_remaining: u16,
    pub branch_remaining: u16,
    pub refill_forecast: bool,
    pub dedicated_endgame: bool,
    pub wide_endgame: bool,
    pub beam_width: usize,
    pub stratify_rem_g: bool,
    pub stratify_reserve: bool,
    pub world_promotions: usize,
    pub final_piece_probe: bool,
    pub known_goal_before_pimc: bool,
    pub finite_pimc_skip: bool,
    pub root_pimc_worlds: usize,
    pub root_pimc_slots: usize,
    pub root_pimc_original_hold_mask: u8,
    pub hold_reservation: bool,
    pub hold_reservation_would_win: bool,
    pub hold_reservation_confirmed: bool,
    pub hold_reservation_played: bool,
    pub garbage_worlds: usize,
    pub endgame_worlds: usize,
}

#[derive(Serialize)]
pub struct SearchProfile {
    pub branches: Branches,
    pub phases: [PhaseProfile; 6],
}

struct Capture {
    data: SearchProfile,
    current: Phase,
    started: u64,
    last_counts: [u64; 5],
}

thread_local! {
    static COUNTS: Cell<[u64; 5]> = const { Cell::new([0; 5]) };
    static CAPTURE: RefCell<Option<Capture>> = const { RefCell::new(None) };
    static ROOTS: RefCell<Option<RootTrace>> = const { RefCell::new(None) };
}

#[derive(Default)]
pub struct RootTrace {
    pub search_seed: u64,
    pub world_queues: Vec<Vec<u8>>,
    pub generated: Vec<FastPlace>,
    pub main_beam: Vec<FastPlace>,
    pub main_scores: Vec<i64>,
    pub sampled: Vec<FastPlace>,
    /// Root, pre-PIMC score, and unsorted costs in common world order.
    pub world_scores: Vec<(FastPlace, i64, Vec<i64>)>,
    pub final_order: Vec<FastPlace>,
}

/// Capture the candidate stages of a single search, independently of CPU profiling.
pub fn trace_roots<T>(run: impl FnOnce() -> T) -> (T, RootTrace) {
    ROOTS.with(|state| assert!(state.borrow_mut().replace(RootTrace::default()).is_none()));
    let result = run();
    let trace = ROOTS.with(|state| state.borrow_mut().take().unwrap());
    (result, trace)
}

pub(super) fn roots(update: impl FnOnce(&mut RootTrace)) {
    ROOTS.with(|state| {
        if let Some(trace) = state.borrow_mut().as_mut() {
            update(trace);
        }
    });
}

#[inline]
fn count<const INDEX: usize>() {
    COUNTS.with(|c| {
        let mut counts = c.get();
        counts[INDEX] += 1;
        c.set(counts);
    });
}

#[inline]
pub(super) fn count_placement() {
    count::<0>();
}

#[inline]
pub(super) fn count_features(with_unspawned: bool) {
    COUNTS.with(|c| {
        let mut counts = c.get();
        counts[1] += 1;
        counts[4] += u64::from(with_unspawned);
        c.set(counts);
    });
}

#[inline]
pub(super) fn count_linear() {
    count::<2>();
}

#[inline]
pub(super) fn count_mlp() {
    count::<3>();
}

#[inline]
pub(super) fn count_full_model() {
    COUNTS.with(|c| {
        let mut counts = c.get();
        counts[2] += 1;
        counts[3] += 1;
        c.set(counts);
    });
}

impl Capture {
    fn stop_phase(&mut self) {
        let now = cpu_ns();
        let counts = COUNTS.with(Cell::get);
        let span = &mut self.data.phases[self.current as usize];
        span.cpu_ns += now - self.started;
        span.placement_simulations += counts[0] - self.last_counts[0];
        span.feature_extractions += counts[1] - self.last_counts[1];
        span.linear_evals += counts[2] - self.last_counts[2];
        span.mlp_evals += counts[3] - self.last_counts[3];
        span.features_with_unspawned += counts[4] - self.last_counts[4];
        self.last_counts = counts;
        self.started = now;
    }
}

pub(super) fn mark(phase: Phase) {
    CAPTURE.with(|state| {
        if let Some(capture) = &mut *state.borrow_mut() {
            capture.stop_phase();
            capture.current = phase;
        }
    });
}

pub(super) fn branches(update: impl FnOnce(&mut Branches)) {
    CAPTURE.with(|state| {
        if let Some(capture) = &mut *state.borrow_mut() {
            update(&mut capture.data.branches);
        }
    });
}

pub fn measure<T>(search: impl FnOnce() -> T) -> (T, SearchProfile) {
    CAPTURE.with(|state| {
        let mut slot = state.borrow_mut();
        assert!(slot.is_none(), "nested search profiling");
        let last_counts = COUNTS.with(Cell::get);
        *slot = Some(Capture {
            data: SearchProfile {
                branches: Branches::default(),
                phases: Phase::ALL.map(|phase| PhaseProfile {
                    phase,
                    cpu_ns: 0,
                    placement_simulations: 0,
                    feature_extractions: 0,
                    linear_evals: 0,
                    mlp_evals: 0,
                    features_with_unspawned: 0,
                }),
            },
            current: Phase::Prepare,
            started: cpu_ns(),
            last_counts,
        });
    });
    let result = search();
    let profile = CAPTURE.with(|state| {
        let mut capture = state.borrow_mut().take().unwrap();
        capture.stop_phase();
        capture.data
    });
    (result, profile)
}
