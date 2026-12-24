#![cfg(feature = "convert-study")]
use blockfish::decision::{Bound, Decision, Engine, Observation, Strategy};

fn fork() -> Observation {
    // Historical development snapshot. No seed or unseen stream.
    Observation {
        current: 'I',
        garbage_rows: 9,
        hold: Some('T'),
        locked: 77,
        next: ['J', 'Z', 'O', 'L', 'S'],
        remaining: 58,
        rows: [
            767, 1007, 1021, 895, 767, 1015, 959, 1021, 959, 31, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
    }
}

#[test]
fn action_is_real_and_repeated_requests_are_independent() {
    let o = fork();
    let mut c = Engine::new("convert".parse().unwrap()).unwrap();
    let mut w = Engine::new(Strategy::WideV2).unwrap();
    let f = Engine::new(Strategy::Flux)
        .unwrap()
        .decide(&o, None)
        .unwrap();
    assert_ne!(w.decide(&o, None).unwrap(), f);
    assert_eq!(c.decide(&o, None).unwrap(), f);
    let stats = c.allocation();
    assert_eq!(stats[0], 2);
    let other = Observation {
        locked: 126,
        remaining: 31,
        ..o.clone()
    };
    assert_eq!(
        c.decide(&other, None).unwrap(),
        w.decide(&other, None).unwrap()
    );
    assert_eq!(c.allocation(), [0; 8]);
    assert_eq!(c.decide(&o, None).unwrap(), f);
    assert_eq!(c.allocation(), stats);
    assert!(matches!(
        c.decide(&o, Some(Bound { target: 80 })).unwrap(),
        Decision::Stop { .. }
    ));
    assert_eq!(c.allocation(), [0; 8]);
}

#[test]
fn hidden_fields_and_sixth_preview_are_rejected() {
    let mut o = serde_json::to_value(fork()).unwrap();
    o["next"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!("Z"));
    assert!(serde_json::from_value::<Observation>(o).is_err());
    for k in ["seed", "spawned", "deadline", "holes"] {
        let mut o = serde_json::to_value(fork()).unwrap();
        o[k] = serde_json::json!(1);
        assert!(serde_json::from_value::<Observation>(o).is_err());
    }
}

#[test]
fn threads_never_change_a_decision() {
    let o = fork();
    let late = Observation {
        locked: 168,
        remaining: 11,
        ..o.clone()
    };
    let play = |times, threads| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(times, threads);
        [&o, &late, &o].map(|o| e.decide(o, None).unwrap())
    };
    for times in [1, 4] {
        assert_eq!(play(times, 1), play(times, 3));
    }
    let stock = Engine::new(Strategy::WideV2).unwrap().decide(&o, None);
    assert_eq!(play(1, 1)[0], stock.unwrap());
}

#[test]
fn learned_score_changes_moves_but_threads_do_not() {
    let o = fork();
    let late = Observation { locked: 126, remaining: 31, ..o.clone() };
    let play = |leaf: bool, threads| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, threads);
        if leaf {
            e.learn()
        }
        [&o, &late, &o].map(|o| e.decide(o, None).unwrap())
    };
    let plus = play(true, 1);
    assert_eq!(plus, play(true, 3));
    assert_eq!(plus[0], plus[2]);
    assert_ne!(plus, play(false, 1));
}
