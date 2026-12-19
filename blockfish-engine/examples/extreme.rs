//! Offline Neon prefix screen. stdin is a stream of little-endian u64 seeds.
//! Each output byte is the index of the first failed gate, or GATES.len().
//! After those bytes, JSON lists the progress, scores and path hashes of
//! survivors. Only a fresh digkiwi-play process can establish a result.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    io::{self, Read, Write},
    rc::Rc,
};

// All gates, including the last one, are heuristic.
const GATES: &[(u16, i32)] = &[
    (0, 1500),
    (3, 3200),
    (9, 6650),
    (15, 9950),
    (22, 13900),
    (32, 19850),
    (42, 25800),
    (54, 32700),
    (65, 39500),
    (76, 46200),
    (88, 53200),
    (100, 60300),
    (112, 67300),
];

fn observation(st: &Stacker, remaining: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining,
        locked,
        rows,
    }
}

// Same route fingerprint as the paired V2 study. Include HD and newline.
fn extend(mut hash: u64, keys: &[Input]) -> u64 {
    for code in keys
        .iter()
        .map(|key| match key {
            Input::Left => b'L',
            Input::Right => b'R',
            Input::CW => b'C',
            Input::CCW => b'W',
            Input::Rot180 => b'2',
            Input::SD => b'S',
            Input::HD => b'H',
            Input::Hold => b'O',
        })
        .chain([b'\n'])
    {
        hash = (hash ^ u64::from(code)).wrapping_mul(0x100000001b3);
    }
    hash
}

#[derive(serde::Serialize)]
struct Prefix {
    cleared: u16,
    estimates: [i32; GATES.len()],
    route: String,
}

fn screen(mut st: Stacker, player: &mut Engine) -> Result<Prefix, u8> {
    let mut remaining = 100;
    let mut gate = 0;
    let mut estimates = [0; GATES.len()];
    let mut hash = 0xcbf29ce484222325;
    for locked in 0..=GATES.last().unwrap().0 {
        if st.is_top_out() {
            return Err(254);
        }
        // A very early finish, if ever encountered, must go to the runner.
        if remaining == 0 {
            break;
        }
        let o = observation(&st, remaining, locked);
        let Decision::Play { mut inputs, .. } = player.decide(&o, None).unwrap() else {
            return Err(255);
        };
        if GATES[gate].0 == locked {
            // Centre at six planned locks. The shared-world beam after
            // lock 55 can stop the known prefix at the last visible hole.
            let ext =
                i32::from(o.bag_mask().unwrap().count_ones() == 1) - i32::from(o.hold.is_none());
            let depth = (6 + ext).min(i32::from(o.garbage_rows));
            let correction = if locked < 56 { ext } else { depth - 6 };
            let value = i32::from(101 - remaining) * 1000
                - player.prefix_rating().unwrap()
                - 510 * correction;
            if value < GATES[gate].1 {
                return Err(gate as u8);
            }
            estimates[gate] = value;
            gate += 1;
            if gate == GATES.len() {
                break;
            }
        }
        hash = extend(hash, &inputs);
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        let dug = st.hard_drop().1;
        assert!(dug <= 1);
        remaining -= dug as u16;
    }
    Ok(Prefix {
        cleared: 100 - remaining,
        estimates,
        route: format!("{hash:016x}"),
    })
}

fn main() {
    let mut buf = Vec::new();
    io::stdin().read_to_end(&mut buf).unwrap();
    assert_eq!(buf.len() % 8, 0);
    let rules = Rc::new(Ruleset::jstris_180());
    let mut player = Engine::new(Strategy::Sprint).unwrap();
    let mut stages = Vec::with_capacity(buf.len() / 8);
    let mut passed = Vec::new();
    for (index, raw) in buf.chunks_exact(8).enumerate() {
        let seed = u64::from_le_bytes(raw.try_into().unwrap());
        let st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        stages.push(match screen(st, &mut player) {
            Err(stage) => stage,
            Ok(prefix) => {
                passed.push((index, prefix));
                GATES.len() as u8
            }
        });
    }
    let mut out = io::stdout().lock();
    out.write_all(&stages).unwrap();
    serde_json::to_writer(out, &passed).unwrap();
}
