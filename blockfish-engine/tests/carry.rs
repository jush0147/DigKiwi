#![cfg(all(feature = "carry-study", not(feature = "ledge-study")))]
use blockfish::decision::{Bound, Decision, Engine, Observation, Strategy};

fn probe() -> Observation {
    // An audited-out development opening, after 31 locks.
    Observation {
        current: 'S',
        hold: Some('T'),
        locked: 31,
        remaining: 79,
        garbage_rows: 9,
        next: ['J', 'Z', 'L', 'O', 'J'],
        rows: [
            767, 1021, 1007, 959, 895, 767, 1021, 1015, 1021, 1021, 897, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
    }
}

#[test]
fn changes_a_legal_first_action_and_resets() {
    let mut player = Engine::new("carry".parse().unwrap()).unwrap();
    let mut baseline = Engine::new(Strategy::Wide).unwrap();
    let o = probe();
    let initial = player.decide(&o, None).unwrap();
    assert_ne!(initial, baseline.decide(&o, None).unwrap());
    assert!(matches!(
        initial,
        Decision::Play {
            piece: 'T',
            row: 11,
            column: 0,
            ..
        }
    ));
    let lost = Observation {
        locked: 101,
        ..o.clone()
    };
    assert!(matches!(
        player.decide(&lost, Some(Bound { target: 159 })).unwrap(),
        Decision::Stop { .. }
    ));
    assert_eq!(initial, player.decide(&o, None).unwrap());
}

#[test]
fn rejects_private_inputs() {
    for key in ["seed", "deadline", "spawned", "hole"] {
        let mut x = serde_json::to_value(probe()).unwrap();
        x[key] = serde_json::json!(1);
        assert!(serde_json::from_value::<Observation>(x).is_err());
    }
    let mut x = serde_json::to_value(probe()).unwrap();
    x["next"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!("I"));
    assert!(serde_json::from_value::<Observation>(x).is_err());
}
