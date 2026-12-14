//! Offline arithmetic regression. No gameplay or selection.
use blockfish::ai::{
    fast::FastBoard,
    search_profile::cpu_ns,
    spatial_val::{extract_spatial_features_ex, Ordered, DENSE_DIM, SPARSE_DIM},
    SpatialValueModel,
};
use std::{hint::black_box, io::BufRead};
type Features = (Vec<u16>, [f32; DENSE_DIM]);

#[inline(never)]
fn batch(m: &SpatialValueModel, data: &[Features]) -> u64 {
    let start = cpu_ns();
    for _ in 0..64 {
        for (bits, dense) in data {
            black_box(m.predict_linear_extracted(bits, dense));
        }
    }
    cpu_ns() - start
}

fn edges(m: &SpatialValueModel) {
    let mut checked = m.clone();
    checked.ordered = Ordered::CheckBoth;
    let mut zeros = [0.0; DENSE_DIM];
    for j in (0..DENSE_DIM).step_by(2) {
        zeros[j] = -0.0;
    }
    checked.fast_lin_bias = -0.0;
    assert_eq!(
        checked.predict_linear_extracted(&[], &zeros).to_bits(),
        (-0.0f32).to_bits()
    );
    let mut seed = 123456789u64;
    for _ in 0..4096 {
        let mut d = [0.0; DENSE_DIM];
        for j in 0..DENSE_DIM {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            d[j] = match seed >> 61 {
                0 => 0.0,
                1 => -0.0,
                2 => checked.fast_min_d[j],
                3 => checked.fast_max_d[j],
                4 => f32::from_bits(1),
                5 => -f32::from_bits(1),
                _ => (seed as i64 % 100000) as f32 / 32.0,
            }
        }
        let bits = [0, 1, 300, 373, 374, 1590];
        let lin = checked.predict_linear_extracted(&bits, &d);
        assert!(checked
            .predict_mlp_with_lin_extracted(&bits, &d, lin)
            .is_finite());
    }
    let mut off = m.clone();
    off.active_h1 = 17;
    off.active_h2 = 9;
    let mut odd = off.clone();
    odd.ordered = Ordered::Both;
    let score = |x: &SpatialValueModel| {
        x.predict_mlp_with_lin_extracted(&[1, 2, 8], &zeros, 0.0)
            .to_bits()
    };
    assert_eq!(score(&odd), score(&off));
}

fn main() {
    let mut a = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    a.prepare_fast();
    edges(&a);
    let mut b = a.clone();
    b.ordered = Ordered::Linear;
    let mut data = vec![];
    for input in std::io::stdin().lock().lines() {
        let x: Vec<u16> = input
            .unwrap()
            .split_whitespace()
            .map(|v| v.parse().unwrap())
            .collect();
        let mut board = FastBoard::empty();
        board.garbage_rows = x[0] as u8;
        board.rows = (x.len() - 4) as u8;
        for (row, &mask) in board.data.iter_mut().zip(&x[4..]) {
            *row |= mask;
        }
        let mut bits = [0; SPARSE_DIM];
        let mut d = [0.0; DENSE_DIM];
        let h = if x[2] == 7 { None } else { Some(x[2] as u8) };
        let n =
            extract_spatial_features_ex(&board, x[1], h, x[3] as u8, a.needs_pe, &mut bits, &mut d);
        assert_eq!(
            a.predict_linear_extracted(&bits[..n], &d).to_bits(),
            b.predict_linear_extracted(&bits[..n], &d).to_bits()
        );
        data.push((bits[..n].to_vec(), d));
    }
    assert_eq!(data.len(), 352);
    batch(&a, &data);
    batch(&b, &data);
    for j in 0..24 {
        let order = if j % 2 == 0 { "ALLA" } else { "LAAL" };
        let times: Vec<_> = order
            .chars()
            .map(|m| batch(if m == 'A' { &a } else { &b }, &data))
            .collect();
        println!(
            "{} {} {} {} {}",
            order, times[0], times[1], times[2], times[3]
        );
    }
}
