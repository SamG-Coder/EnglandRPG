//! The seam is one row of particles. Warp, weft and shear connect each
//! panel. Opposite neighbours of a shared edge resist sharp bending.
use super::{Fabric, asset::Node};
use glam::Vec3;
use std::collections::BTreeMap;

struct Link {
    ends: [u16; 2],
    rest: f32,
    alpha: f32,
    lambda: f32,
}

#[derive(Default)]
pub(super) struct Links(Vec<Link>);

impl Links {
    pub fn new(nodes: &[Node], cells: &[[u16; 4]], fabric: Fabric) -> Self {
        let mut result = Self::default();
        // Compliance is stored relative to a unit free node at the fixed
        // solver timestep. Bend memory is softer than the bias diagonals.
        let [warp, weft, shear, bend] = match fabric {
            Fabric::Linen => [0.025, 0.04, 0.31, 3.5],
            Fabric::Wool => [0.053, 0.064, 0.44, 1.86],
            Fabric::Leather => [0.012, 0.015, 0.19, 0.55],
        };
        let mut shared = BTreeMap::new();
        let mut add = |a: u16, b: u16, alpha| {
            let rest = nodes[a as usize].point.distance(nodes[b as usize].point);
            if rest > 1e-6 {
                result.0.push(Link {
                    ends: [a, b],
                    rest,
                    alpha,
                    lambda: 0.,
                });
            }
        };
        for cell in cells {
            for i in 0..4 {
                let [a, b, c, d] = std::array::from_fn(|k| cell[(i + k) % 4]);
                if let Some((u, v)) = shared.remove(&(b, a)) {
                    add(d, v, bend);
                    add(c, u, bend);
                } else {
                    shared.insert((a, b), (d, c));
                    add(a, b, if i % 2 == 0 { weft } else { warp });
                }
            }
            add(cell[0], cell[2], shear);
            add(cell[1], cell[3], shear);
        }
        result
    }

    pub fn reset(&mut self) {
        for link in &mut self.0 {
            link.lambda = 0.;
        }
    }

    // Regularise relative motion on the warp and weft. A tight fold
    // cannot collapse a whole cell of the fine displaced surface.
    pub fn relax(&self, x: &mut [Vec3], target: &[Vec3], mass: &[f32]) {
        for l in &self.0 {
            if l.alpha > 0.1 {
                continue;
            }
            let [i, j] = l.ends.map(usize::from);
            let d = (x[i] - target[i]) - (x[j] - target[j]);
            let len = d.length();
            if len > l.rest * 0.31 {
                let delta = d * ((len - l.rest * 0.31) / len / (mass[i] + mass[j] + 0.16));
                x[i] -= delta * mass[i];
                x[j] += delta * mass[j];
            }
        }
    }

    pub fn project(&mut self, points: &mut [Vec3], mass: &[f32]) {
        for l in &mut self.0 {
            let [i, j] = l.ends.map(usize::from);
            let d = points[i] - points[j];
            let len = d.length().max(1e-8);
            let dl = (l.rest - len - l.lambda * l.alpha) / (mass[i] + mass[j] + l.alpha);
            l.lambda += dl;
            let correction = d * (dl / len);
            points[i] += correction * mass[i];
            points[j] -= correction * mass[j];
        }
    }
}
