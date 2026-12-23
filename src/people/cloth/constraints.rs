//! Connect the moving offsets on each side of a thread. The fitted mesh
//! supplies the large deformation. Only the extra motion has to propagate.
use super::{Fabric, asset::Node};
use glam::Vec4;

#[derive(Clone, Copy)]
struct Thread {
    ends: [u16; 2],
    tension: f32,
    rest2: f32,
}

pub(super) struct Weave(Vec<Thread>);

impl Weave {
    pub fn new(nodes: &[Node], cells: &[[u16; 4]], fabric: Fabric, loose: bool) -> Self {
        let [weft, warp] = match fabric {
            Fabric::Linen => [0.30, 0.38],
            Fabric::Wool => [0.24, 0.31],
            Fabric::Leather => [0.41, 0.45],
            Fabric::Mail => [0.41, 0.45],
        };
        let mut threads = Vec::with_capacity(4 * cells.len());
        for cell in cells {
            // Wide hanging panels also need bias threads across each quad.
            for i in 0..if loose { 6 } else { 4 } {
                let (a, b) = if i < 4 {
                    (cell[i], cell[(i + 1) % 4])
                } else {
                    (cell[i - 4], cell[i - 2])
                };
                let l = nodes[a as usize].point.distance(nodes[b as usize].point);
                // Firmer on the short edges in a seam or tight turn.
                let tension = if i % 2 == 0 { weft } else { warp };
                threads.push(Thread {
                    ends: [a.min(b), a.max(b)],
                    rest2: (l * l).max(1.0e-10),
                    tension: (tension * (0.019 / l.max(0.001)).sqrt()).clamp(0.1, 0.49),
                });
            }
        }
        threads.sort_unstable_by_key(|l| l.ends);
        threads.dedup_by_key(|l| l.ends);
        // Threads that share no node come one after another, so the processor
        // can work on several of them at once.
        let mut taken = vec![0u32; nodes.len()];
        let mut turn = Vec::with_capacity(threads.len());
        for thread in &threads {
            let ends = thread.ends.map(usize::from);
            let free = !ends.iter().fold(0, |used, &k| used | taken[k]);
            let first = free.trailing_zeros();
            for k in ends {
                taken[k] |= 1u32.checked_shl(first).unwrap_or(0);
            }
            turn.push(first);
        }
        let mut order: Vec<_> = (0..threads.len()).collect();
        order.sort_by_key(|&i| turn[i]);
        Self(order.into_iter().map(|i| threads[i]).collect())
    }

    pub fn drape(&self, offset: &mut [Vec4], goal: &[Vec4]) {
        for link in &self.0 {
            let [i, j] = link.ends.map(usize::from);
            let (a, b) = (offset[i], offset[j]);
            let drift = a - b;
            let span = goal[i] - goal[j] + drift;
            let d = span.length_squared();
            // Symmetric strain is bounded even on a closing joint.
            let stretch = (d - link.rest2) / (d + link.rest2);
            let delta = drift * (link.tension * 0.24) + span * (stretch * 0.295);
            offset[i] = a - delta;
            offset[j] = b + delta;
        }
    }
}
