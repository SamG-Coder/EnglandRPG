//! How the joints of the wearer carry the nodes of a garment.
use super::{
    Bend, Vec3, Weights,
    lanes::{Lane, Points, Turns, WIDE, columns},
};

/// The joints, and behind them the far side of every broken bone.
pub(super) type Bones = [[[f32; 4]; 2]];

/// Up to three joints for every slot.
#[derive(Clone)]
pub(super) struct Bound {
    pub joint: Vec<[u8; 4]>,
    share: [Vec<f32>; 3],
    /// Joints that carry any of the next eight slots.
    count: Vec<u8>,
}

impl Bound {
    pub fn new(size: usize) -> Self {
        Self {
            joint: vec![[0; 4]; size],
            share: [vec![1.; size], vec![0.; size], vec![0.; size]],
            count: vec![1; size.div_ceil(WIDE)],
        }
    }

    pub fn set(&mut self, i: usize, w: Weights) {
        let [a, b] = w.weight.map(|v| f32::from(v) / 65535.);
        self.joint[i] = w.joint;
        let count = &mut self.count[i / WIDE];
        for (k, v) in [a, b, (1. - a - b).max(0.)].into_iter().enumerate() {
            self.share[k][i] = v;
            if v > 0. {
                *count = (*count).max(k as u8 + 1);
            }
        }
    }

    /// Give part of what a broken bone carries at `p` to its far side.
    pub fn split(&mut self, i: usize, bend: &Bend, row: u8, p: Vec3) {
        let part = |k: usize| (65535. * self.share[k][i]).round() as u16;
        let whole = Weights {
            joint: self.joint[i],
            weight: [part(0), part(1)],
        };
        self.set(i, whole.split(bend.joint as u8, row, bend.share(p)));
    }

    /// The same signed dual-quaternion blend as `Weights::resolve`, for eight
    /// slots from a multiple of eight on.
    #[inline(always)]
    pub fn blend(&self, bones: &Bones, i: usize) -> (Turns, Points) {
        let zero = Lane::all(0.);
        let mut sum = [zero; 8];
        for k in 0..usize::from(self.count[i / WIDE]) {
            let joint: &[[u8; 4]; WIDE] = self.joint[i..i + WIDE].try_into().unwrap();
            let part = columns(joint.map(|j| Lane(bytemuck::cast(bones[usize::from(j[k])]))));
            let w = Lane::load(&self.share[k], i);
            let mut dot = zero;
            for m in 0..4 {
                dot = dot + sum[m] * part[m];
            }
            let w = dot.below(zero, zero - w, w);
            for m in 0..8 {
                sum[m] = sum[m] + part[m] * w;
            }
        }
        let [x, y, z, w, a, b, c, d] = sum;
        let size = (x * x + y * y + z * z + w * w + Lane::all(1e-12)).sqrt();
        let scale = Lane::all(1.) / size;
        let turn = Turns {
            v: Points { x, y, z } * scale,
            w: w * scale,
        };
        let dual = Points { x: a, y: b, z: c } * scale;
        let offset = dual * turn.w - turn.v * (d * scale) - dual.cross(turn.v);
        (turn, offset * Lane::all(2.))
    }
}
