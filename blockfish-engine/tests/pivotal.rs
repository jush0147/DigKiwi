#![cfg(feature = "pivotal-study")]

use blockfish::decision::{Bound, Decision, Engine, Observation, Strategy};

fn position() -> Observation {
    Observation {
        rows: [
            991, 959, 767, 959, 1007, 767, 1015, 959, 1019, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
        current: 'T',
        hold: None,
        next: ['S', 'L', 'J', 'I', 'Z'],
        garbage_rows: 9,
        remaining: 100,
        locked: 0,
    }
}

#[test]
fn every_study_arm_is_stateless_and_bound_preempts_allocation() {
    let a = position();
    let mut b = position();
    b.hold = Some('I');
    b.locked = 6;
    for strategy in [Strategy::Blend, Strategy::Pivot, Strategy::Haste] {
        let mut e = Engine::new(strategy).unwrap();
        let first = e.decide(&a, None).unwrap();
        let work = e.allocation();
        assert!((1..=5).contains(&work[0]));
        assert!(matches!(first, Decision::Play { .. }));
        assert!(matches!(e.decide(&b, None).unwrap(), Decision::Play { .. }));
        assert_eq!(first, e.decide(&a, None).unwrap());
        assert_eq!(e.allocation(), work);
        assert!(matches!(
            e.decide(&a, Some(Bound { target: 50 })).unwrap(),
            Decision::Stop { .. }
        ));
        assert_eq!(e.allocation(), [0; 8]);
        #[cfg(feature = "pivotal-audit")]
        assert!(e.alternative().is_none());
    }
}

#[test]
fn deadline_and_endgame_reuse_wide() {
    let mut o = position();
    o.locked = 146;
    o.hold = Some('L');
    for rem in [18, 12, 10] {
        o.remaining = rem;
        let expected = Engine::new(Strategy::Wide)
            .unwrap()
            .decide(&o, None)
            .unwrap();
        for strategy in [Strategy::Blend, Strategy::Pivot, Strategy::Haste] {
            let mut e = Engine::new(strategy).unwrap();
            assert_eq!(expected, e.decide(&o, None).unwrap());
            assert_eq!(e.allocation(), [0; 8]);
        }
    }
}

#[test]
fn controls_do_not_use_the_new_route() {
    for a in ["wide", "kite", "surge"] {
        let mut e = Engine::new(a.parse().unwrap()).unwrap();
        e.decide(&position(), None).unwrap();
        assert_eq!(e.allocation(), [0; 8]);
    }
}
