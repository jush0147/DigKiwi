#![cfg(all(feature = "convert-study", not(feature = "ledge-study")))]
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
    let mut w = Engine::new(Strategy::Wide).unwrap();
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
