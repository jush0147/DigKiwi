//! Fast multi-threaded 8-hole infinite-garbage self-play recorder for training
//! spatial / 8-hole leaf value networks (`ColNet` / `DEN8`) on top of `flux + leaf.bin`.
use super::{
    leaf::Leaf,
    net::{Net, Room},
    predict, sift, Search,
};
use crate::ai::fast::FastShapeTable;
use std::sync::Arc;

/// Compact 24-byte self-play record storing full 6x10 cap, 8 upcoming garbage holes,
/// hold, unseen bag mask, dig/reset flags, and shipped `flux+leaf` and `net.bin` values.
#[repr(C)]
#[derive(Clone, Copy, Debug)]
pub struct Rec8H {
    pub cap: u64,
    pub holes: u32, // 8 holes x 4 bits (nibble i = col 0..9 of hole i)
    pub hand: u8,   // 0..6
    pub bag: u8,       // 1..127 unseen pieces remaining in current 7-bag
    pub dug: u8,       // 0 or 1 garbage row dug on the transition INTO this state (from t-1 -> t)
    pub reset: u8,     // 1 if trajectory ends / resets after this state (do not bootstrap t -> t+1)
    pub base_val: f32, // flux + leaf.bin cost in rows (fade = 1.0)
    pub net_val: f32,  // shipped net.bin output in rows
}

#[derive(Clone, Copy)]
struct Node {
    cap: u64,
    hand: u8,
    d: u8,
    cost: i32,
    first_cap: u64,
    first_hand: u8,
    first_dig: u8,
}

#[inline]
fn xorshift64(s: &mut u64) -> u32 {
    *s ^= *s << 13;
    *s ^= *s >> 7;
    *s ^= *s << 17;
    (*s >> 32) as u32
}

#[inline]
fn next_hole(rng: &mut u64, prev_col: u8) -> u8 {
    loop {
        let x = ((xorshift64(rng) % 18 + 1) / 2) as u8;
        if x != prev_col {
            return x;
        }
    }
}

#[inline]
fn draw_bag(rng: &mut u64, bag: &mut u8) -> u8 {
    if *bag == 0 {
        *bag = 127;
    }
    let idx = xorshift64(rng) % bag.count_ones();
    let mut p = *bag;
    for _ in 0..idx {
        p &= p - 1;
    }
    let piece = p.trailing_zeros() as u8;
    *bag ^= 1 << piece;
    piece
}

#[inline]
fn pack_holes8(cols: &[u8]) -> u32 {
    let mut out = 0u32;
    for i in 0..8 {
        let c = cols.get(i).copied().unwrap_or(10).min(10) as u32;
        out |= c << (4 * i);
    }
    out
}

pub struct GenSummary {
    pub recs: Vec<Rec8H>,
    pub total_digs: u64,
    pub total_resets: u64,
}

/// Runs `locks_per_thread` locks on each of `threads` threads using Next-5 `H=6` beam search
/// of width `width` scored by `flux + leaf.bin + net.bin`.
pub fn generate_8h_selfplay(
    seed: u64,
    threads: usize,
    locks_per_thread: usize,
    width: usize,
    horizon: usize,
) -> GenSummary {
    let fst = Arc::new(FastShapeTable::jstris_180());
    let leaf = Arc::new(Leaf::new());
    let net = Arc::new(Net::new());
    let h = horizon.clamp(1, 6);

    let parts: Vec<GenSummary> = std::thread::scope(|scope| {
        let mut handles = Vec::with_capacity(threads);
        for tid in 0..threads {
            let fst = Arc::clone(&fst);
            let leaf = Arc::clone(&leaf);
            let net = Arc::clone(&net);
            handles.push(scope.spawn(move || {
                worker(seed, tid as u64, locks_per_thread, width, h, &fst, &leaf, &net)
            }));
        }
        handles.into_iter().map(|h| h.join().unwrap()).collect()
    });

    let total_len: usize = parts.iter().map(|p| p.recs.len()).sum();
    let mut recs = Vec::with_capacity(total_len);
    let mut total_digs = 0u64;
    let mut total_resets = 0u64;
    for p in parts {
        recs.extend(p.recs);
        total_digs += p.total_digs;
        total_resets += p.total_resets;
    }
    GenSummary {
        recs,
        total_digs,
        total_resets,
    }
}

fn worker(
    seed: u64,
    tid: u64,
    locks: usize,
    width: usize,
    horizon: usize,
    fst: &FastShapeTable,
    leaf: &Leaf,
    net: &Net,
) -> GenSummary {
    let mut flux = Search::new(fst);
    flux.enable_v2_landings();

    let mut rng = (seed ^ (tid.wrapping_add(1).wrapping_mul(0x9e3779b97f4a7c15)))
        .wrapping_mul(0x9fb21c651e98df25)
        | 1;

    let mut room = Room::default();
    let mut recs: Vec<Rec8H> = Vec::with_capacity(locks);
    let mut total_digs = 0u64;
    let mut total_resets = 0u64;

    // Maintain a ring of upcoming holes (at least 20 ahead) and 6-piece visible queue.
    let mut bag_draw = 127u8;
    let mut hand = draw_bag(&mut rng, &mut bag_draw);
    let mut queue = [0u8; 6];
    for q in &mut queue {
        *q = draw_bag(&mut rng, &mut bag_draw);
    }
    // Unseen bag mask right after the current locked state (matching kite.rs `work.bag` semantics):
    // Track how many pieces have been placed/held in the current 7-bag.
    let mut bag_state = 127u8 ^ (1u8 << hand);

    let mut hole_cols = [0u8; 24];
    hole_cols[0] = ((xorshift64(&mut rng) % 18 + 1) / 2) as u8;
    for i in 1..24 {
        hole_cols[i] = next_hole(&mut rng, hole_cols[i - 1]);
    }
    let mut cap = 0u64;

    let mut layer: Vec<Node> = Vec::with_capacity(width * 2);
    let mut next_layer: Vec<Node> = Vec::with_capacity(width * 16);
    let mut table = vec![usize::MAX; 16384];
    let mut h_masks = [0u64; 24];

    // Warmup 20 locks without recording so initial empty-board transient is excluded.
    let warmup = 20usize;
    for step in 0..(locks + warmup) {
        for i in 0..24 {
            h_masks[i] = 1u64 << hole_cols[i];
        }
        // Compute unseen bag mask at depth 6 (after placing queue[0..6])
        let leaf_bag = if bag_draw == 0 { 127 } else { bag_draw };

        // 6-ply beam search over visible queue[0..6]
        layer.clear();
        layer.push(Node {
            cap,
            hand,
            d: 0,
            cost: 0,
            first_cap: 0,
            first_hand: 0,
            first_dig: 0,
        });

        for depth in 0..horizon {
            next_layer.clear();
            let c = queue[depth];
            let final_layer = depth + 1 == horizon;
            for parent in &layer {
                let d = parent.d as usize;
                let a = parent.cap;
                let hole_mask = h_masks[d];
                for swap in 0..2usize {
                    let (piece, new_hand) = if swap == 0 {
                        (c, parent.hand)
                    } else {
                        if parent.hand == c {
                            continue;
                        }
                        (parent.hand, c)
                    };
                    let p_obj = &flux.shapes[piece as usize];
                    let land = p_obj.landings(a, hole_mask);
                    for shape in &p_obj.forms {
                        let mut bits = land[shape.rot as usize];
                        while bits != 0 {
                            let i = bits.trailing_zeros() as usize;
                            bits &= bits - 1;
                            let (placed, dd) = if i < 10 {
                                (a | ((shape.mask >> 10) << i), d + 1)
                            } else {
                                (a | (shape.mask << (i - 10)), d)
                            };
                            let ncap = sift(placed);
                            let penalty = predict(ncap, new_hand, &h_masks[dd..], &flux.weights)
                                + 50 * (ncap >> 30).count_ones() as i32
                                + 5 * ncap.count_ones() as i32;
                            let cost = penalty - 1000 * dd as i32
                                + leaf.value_milli(
                                    ncap,
                                    new_hand,
                                    leaf_bag,
                                    &h_masks[dd..dd + 4],
                                    1000,
                                );
                            let (fc, fh, fd) = if depth == 0 {
                                (ncap, new_hand, (dd - d) as u8)
                            } else {
                                (parent.first_cap, parent.first_hand, parent.first_dig)
                            };
                            next_layer.push(Node {
                                cap: ncap,
                                hand: new_hand,
                                d: dd as u8,
                                cost,
                                first_cap: fc,
                                first_hand: fh,
                                first_dig: fd,
                            });
                        }
                    }
                }
            }
            if next_layer.is_empty() {
                layer.clear();
                break;
            }
            next_layer.sort_unstable_by_key(|x| x.cost);
            layer.clear();
            for x in &next_layer {
                let hash =
                    (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                let slot = &mut table[(hash >> 50) as usize];
                if let Some(y) = layer.get(*slot) {
                    if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                        continue;
                    }
                }
                if layer.len() < width {
                    *slot = layer.len();
                    layer.push(*x);
                } else {
                    break;
                }
            }
            for x in &layer {
                let hash =
                    (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                table[(hash >> 50) as usize] = usize::MAX;
            }
            if final_layer && !layer.is_empty() {
                let boards: Vec<_> = layer
                    .iter()
                    .map(|x| (x.cap, x.hand, &h_masks[x.d as usize..x.d as usize + 4]))
                    .collect();
                net.values(&mut room, &boards, leaf_bag, |i, v| {
                    layer[i].cost += (1000.0 * v) as i32;
                });
                layer.sort_unstable_by_key(|x| x.cost);
            }
        }

        // Advance game state
        let mut reset_flag = 0u8;
        let dug_now: u8;
        if let Some(best) = layer.first().copied() {
            cap = best.first_cap;
            hand = best.first_hand;
            dug_now = best.first_dig;
            total_digs += dug_now as u64;
            // Update bag_state for the piece that just left queue[0]
            let consumed = queue[0];
            if bag_state == 0 {
                bag_state = 127;
            }
            bag_state &= !(1u8 << consumed);
            if bag_state == 0 {
                bag_state = 127;
            }
            // Shift queue and draw 1 new piece
            for i in 0..5 {
                queue[i] = queue[i + 1];
            }
            queue[5] = draw_bag(&mut rng, &mut bag_draw);
            // Shift holes if dug
            if dug_now > 0 {
                let d = dug_now as usize;
                for i in 0..(24 - d) {
                    hole_cols[i] = hole_cols[i + d];
                }
                for i in (24 - d)..24 {
                    hole_cols[i] = next_hole(&mut rng, hole_cols[i - 1]);
                }
            }
        } else {
            // Top-out: mark previous record as reset and restart cleanly
            total_resets += 1;
            if let Some(last) = recs.last_mut() {
                last.reset = 1;
            }
            cap = 0;
            bag_draw = 127;
            hand = draw_bag(&mut rng, &mut bag_draw);
            for q in &mut queue {
                *q = draw_bag(&mut rng, &mut bag_draw);
            }
            bag_state = 127u8 ^ (1u8 << hand);
            hole_cols[0] = ((xorshift64(&mut rng) % 18 + 1) / 2) as u8;
            for i in 1..24 {
                hole_cols[i] = next_hole(&mut rng, hole_cols[i - 1]);
            }
            reset_flag = 1;
            dug_now = 0;
        }

        if step >= warmup && reset_flag == 0 {
            for i in 0..8 {
                h_masks[i] = 1u64 << hole_cols[i];
            }
            let base_milli = predict(cap, hand, &h_masks[..8], &flux.weights)
                + 50 * (cap >> 30).count_ones() as i32
                + 5 * cap.count_ones() as i32
                + leaf.value_milli(cap, hand, bag_state, &h_masks[..4], 1000);
            let mut net_v = 0.0f32;
            let b = [(cap, hand, &h_masks[..4])];
            net.values(&mut room, &b, bag_state, |_, v| net_v = v);
            recs.push(Rec8H {
                cap,
                holes: pack_holes8(&hole_cols[..8]),
                hand,
                bag: bag_state,
                dug: dug_now,
                reset: 0,
                base_val: base_milli as f32 / 1000.0,
                net_val: net_v,
            });
        }
    }

    if let Some(last) = recs.last_mut() {
        last.reset = 1;
    }
    GenSummary {
        recs,
        total_digs,
        total_resets,
    }
}
