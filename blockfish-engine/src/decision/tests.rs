use super::*;

fn opening() -> Observation {
    Observation {
        rows: [
            991, 959, 767, 959, 1007, 767, 1015, 959, 1019, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
        current: 'T',
        next: ['S', 'L', 'J', 'I', 'Z'],
        hold: None,
        garbage_rows: 9,
        remaining: 100,
        locked: 0,
    }
}

#[test]
fn default_is_bc4_including_research_builds() {
    assert_eq!(Strategy::default(), Strategy::Bc4);
    let mut engine = Engine::new(Strategy::default()).unwrap();
    let cfg = &engine.ai.beam_config;
    assert_eq!((cfg.root_pimc_horizon, cfg.root_pimc_width), (8, 28));
    assert_eq!((cfg.root_pimc_worlds, cfg.root_pimc_cvar_pct), (16, 25));
    assert!(cfg.jstris_official_rules && cfg.spatial_model.is_some());
    assert!(engine.pilot.is_none());
    assert!("random".parse::<Strategy>().is_err());

    // Differential check against H8/B28 without cached geometry, MLP
    // pruning, a margin panel or the stateless bag reconstruction.
    let mut plain = cfg.clone();
    plain.exact_mlp_bound = false;
    let obs = opening();
    let expected = FastAI::new(plain)
        .best_move(&obs.snapshot().unwrap(), Some(9), Some(100))
        .unwrap();
    let Decision::Play { inputs, .. } = engine.decide(&obs, None).unwrap() else {
        panic!("missing opening move");
    };
    assert_eq!(inputs, expected.inputs);
}

#[test]
fn reconstruct_bag_from_six_draws_with_and_without_hold() {
    use crate::ai::BagTracker;
    let mut obs = opening();
    for first_hold in [0, 1, 2, 3, 4, 5, 6, 20, 100] {
        let mut tracker = BagTracker::new();
        for turn in 0..40 {
            obs.locked = turn;
            obs.hold = (turn > first_hold).then_some('T');
            let offset = usize::from(turn) + usize::from(obs.hold.is_some());
            let mut q = "IOTSZJLLJZSTOI".chars().cycle().skip(offset);
            obs.current = q.next().unwrap();
            for c in &mut obs.next {
                *c = q.next().unwrap();
            }
            let snapshot = obs.snapshot().unwrap();
            assert_eq!(
                obs.bag_mask().unwrap(),
                tracker.observe(snapshot.hold, &snapshot.queue)
            );
        }
    }
}

#[test]
fn reject_extra_information_and_invalid_states() {
    use serde_json::json;
    let value = json!(opening());
    for key in ["seed", "bag_mask", "future_holes", "next6"] {
        let mut bad = value.clone();
        bad[key] = json!(1);
        assert!(serde_json::from_value::<Observation>(bad).is_err());
    }
    let mut missing = value.clone();
    missing.as_object_mut().unwrap().remove("hold");
    assert!(serde_json::from_value::<Observation>(missing).is_err());
    for next in ["SLJI", "SLJIZO"] {
        let mut bad = value.clone();
        bad["next"] = json!(next.chars().collect::<Vec<_>>());
        assert!(serde_json::from_value::<Observation>(bad).is_err());
    }
    let mut obs = opening();
    obs.next[0] = 'T';
    assert!(obs.validate().is_err());
    obs.next[0] = 'Ā';
    assert!(obs.validate().is_err());
    let mut obs = opening();
    obs.rows[1] = obs.rows[0];
    assert!(obs.validate().is_err());
    let mut obs = opening();
    obs.rows[19] = 1024;
    assert!(obs.validate().is_err());
    for remaining in [0, 8, 99, 101] {
        assert!(Observation {
            remaining,
            ..opening()
        }
        .validate()
        .is_err());
    }
}

#[test]
fn bound_is_opt_in_and_strict() {
    let obs = opening();
    let tight = Bound { target: 115 };
    let short = Bound { target: 114 };
    assert_eq!(tight.upper(&obs).unwrap(), 100);
    assert!(!tight.should_stop(&obs).unwrap());
    assert!(short.should_stop(&obs).unwrap());
    assert_eq!(Bound { target: 0 }.upper(&obs).unwrap(), 0);
    for arm in [
        Strategy::Bc4,
        Strategy::Flux,
        Strategy::Kite,
        Strategy::Tilt,
    ] {
        let mut engine = Engine::new(arm).unwrap();
        assert_eq!(
            engine.decide(&obs, Some(short)).unwrap(),
            Decision::Stop { upper: 99 }
        );
        let without = engine.decide(&obs, None).unwrap();
        assert!(matches!(without, Decision::Play { .. }));
        assert_eq!(engine.decide(&obs, Some(tight)).unwrap(), without);
    }
}

#[test]
fn bound_matches_explicit_best_case_bags() {
    let mut checked = 0;
    for mask in 1u8..=127 {
        let residual: String = "ITSZJLO"
            .chars()
            .filter(|&c| mask & (1 << color_to_idx(color(c).unwrap())) != 0)
            .collect();
        for held in [None, Some('O'), Some('T')] {
            for q in ["IOTSZJ", "OOIJLT", "TSZJLI"] {
                for left in 0..25 {
                    let source = held.into_iter().chain(q.chars());
                    let best = source
                        .clone()
                        .chain(residual.chars())
                        .chain("ITSZJLO".chars().cycle())
                        .take(left + 1)
                        .filter(|&c| c != 'O')
                        .count()
                        .min(left);
                    assert_eq!(supply(left, source, mask), best);
                    checked += 1;
                }
            }
        }
    }
    assert_eq!(checked, 28575);
}

#[test]
#[cfg(feature = "extreme")]
fn sprint_reuses_no_prior_observation_and_switches_to_wide() {
    let mut player = Engine::new(Strategy::Sprint).unwrap();
    let obs = opening();
    let first = player.decide(&obs, None).unwrap();
    let rating = player.prefix_rating().unwrap();
    let mut late = opening();
    late.locked = 105;
    late.remaining = 40;
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    assert_eq!(player.decide(&late, None), wide.decide(&late, None));
    assert_eq!(player.prefix_rating(), wide.prefix_rating());
    assert_eq!(player.decide(&obs, None).unwrap(), first);
    assert_eq!(player.prefix_rating(), Some(rating));
    player.decide(&obs, Some(Bound { target: 100 })).unwrap();
    assert_eq!(player.prefix_rating(), None);
}
