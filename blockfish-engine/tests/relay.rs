#![cfg(all(feature = "relay-study", not(feature = "ledge-study")))]
use blockfish::decision::{Bound, Decision, Engine, Observation, Strategy};

fn fork() -> Observation {
    Observation {
        current: 'I',
        garbage_rows: 8,
        hold: Some('O'),
        locked: 49,
        next: ['J', 'Z', 'T', 'L', 'S'],
        remaining: 74,
        rows: [
            1019, 767, 1022, 991, 1015, 959, 1015, 1019, 1011, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
    }
}

#[test]
fn public_only() {
    for key in ["seed", "deadline", "spawned", "future"] {
        let mut value = serde_json::to_value(fork()).unwrap();
        value[key] = serde_json::json!(7);
        assert!(serde_json::from_value::<Observation>(value).is_err());
    }
    let mut value = serde_json::to_value(fork()).unwrap();
    value["next"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!("O"));
    assert!(serde_json::from_value::<Observation>(value).is_err());
}

#[test]
fn check_and_reset() {
    let mut engine = Engine::new("relay".parse().unwrap()).unwrap();
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    let o = fork();
    let first = engine.decide(&o, None).unwrap();
    let log = engine.allocation();
    assert!(matches!(log[0], 2 | 3));
    assert_eq!(log[0] == 2, first != wide.decide(&o, None).unwrap());
    let dead = Observation {
        locked: 126,
        ..o.clone()
    };
    assert!(matches!(
        engine.decide(&dead, Some(Bound { target: 161 })).unwrap(),
        Decision::Stop { .. }
    ));
    assert_eq!(engine.allocation(), [0; 8]);
    assert_eq!(
        engine.decide(&dead, None).unwrap(),
        wide.decide(&dead, None).unwrap()
    );
    assert_eq!(engine.allocation(), [0; 8]);
    assert_eq!(engine.decide(&o, None).unwrap(), first);
    assert_eq!(engine.allocation(), log);
}
