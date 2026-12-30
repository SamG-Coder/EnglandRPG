//! Preserve the finer lane under a boot without retaining the terrain mesh.
//! Only touched cells get a second level. Both grids use the same diagonal
//! as the exporter. A cap such as a flagstone may add a walkable surface.

use super::super::Floor;
use crate::scene::Vertex;
use glam::{IVec2, Vec2, Vec3};
use std::collections::{HashMap, HashSet};

#[derive(Default)]
pub(super) struct Support {
    patches: HashMap<usize, [f32; 9]>,
    /// Cells whose surface is masonry instead of soil.
    firm: HashSet<usize>,
    pub(super) rise: f32,
}

/// Earth that lies so far below the field, in metres, has a floor or a bridge
/// over it, and nobody stands on it.
const COVERED: f32 = 0.25;

fn triangle(z: &[f32], cols: usize, uv: Vec2) -> f32 {
    let cross = uv.x - uv.y;
    let edge = if cross >= 0. { z[1] } else { z[cols] };
    z[0] * (1. - uv.max_element()) + edge * cross.abs() + z[cols + 1] * uv.min_element()
}

impl Floor {
    // A toe can extend past the walker's centre at a map boundary. Sample
    // the last valid triangle including its outer edge in that case.
    fn cell(&self, p: Vec2) -> (usize, Vec2) {
        let max = Vec2::new(self.cols as f32, (self.heights.len() / self.cols) as f32) - 1.;
        let grid = ((p - self.bounds.lo) * self.scale).clamp(Vec2::ZERO, max);
        let cell = grid.floor().min(max - 1.);
        (cell.y as usize * self.cols + cell.x as usize, grid - cell)
    }

    pub(super) fn grade(&self, p: Vec2) -> f32 {
        let (index, uv) = self.cell(p);
        triangle(&self.heights[index..], self.cols, uv)
    }
}

impl Support {
    pub(super) fn build(
        floor: &Floor,
        vertices: &[Vertex],
        ground: &[&[u32]],
        caps: &[(&[u32], bool)],
    ) -> Self {
        // The walking field stores the original terrain. Preserve extra
        // sub-cell samples only where the source mesh is finer.
        let mut support = Self::default();
        let point = |id: u32| vertices[id as usize].position.truncate();
        let mut seen = vec![0u64; vertices.len().div_ceil(64)];
        for &ids in ground {
            for &id in ids {
                let word = &mut seen[id as usize / 64];
                let bit = 1u64 << (id & 63);
                if *word & bit == 0 {
                    *word |= bit;
                    support.terrain(floor, point(id));
                }
            }
        }
        for (ids, firm) in caps {
            for t in ids.chunks_exact(3) {
                support.cap(floor, point(t[0]), point(t[1]), point(t[2]), *firm);
            }
        }
        support
    }

    #[cfg(test)]
    pub(super) fn storage(&self) -> usize {
        self.patches.capacity() * size_of::<(usize, [f32; 9])>()
    }

    pub(super) fn height(&self, floor: &Floor, p: Vec2) -> f32 {
        let (index, uv) = floor.cell(p);
        if let Some(z) = self.patches.get(&index) {
            let local = uv * 2.;
            let cell = local.floor().min(Vec2::ONE);
            let at = cell.x as usize + 3 * cell.y as usize;
            triangle(&z[at..], 3, local - cell)
        } else {
            triangle(&floor.heights[index..], floor.cols, uv)
        }
    }

    /// Whether blood or water can sink into the surface at this point.
    pub(super) fn earthen(&self, floor: &Floor, p: Vec2) -> bool {
        !self.firm.contains(&floor.cell(p).0)
    }

    pub(super) fn ceiling(&self, index: usize, base: f32) -> f32 {
        self.patches
            .get(&index)
            .map_or(base, |z| z.iter().copied().fold(base, f32::max))
    }

    fn set(&mut self, floor: &Floor, node: IVec2, height: f32, ground: bool) {
        let cols = floor.cols;
        let rows = floor.heights.len() / cols;
        // Grid edges belong to both adjacent cells. Make their samples
        // identical so a boot cannot jump on crossing the edge.
        let end = node / 2;
        let start = (node - IVec2::ONE) / 2;
        let z = &floor.heights;
        for y in start.y.max(0)..=end.y.min(rows as i32 - 2) {
            for x in start.x.max(0)..=end.x.min(cols as i32 - 2) {
                let at = y as usize * cols + x as usize;
                let patch = self.patches.entry(at).or_insert_with(|| {
                    let (a, b, c, d) = (z[at], z[at + 1], z[at + cols], z[at + cols + 1]);
                    [
                        a,
                        (a + b) * 0.5,
                        b,
                        (a + c) * 0.5,
                        (a + d) * 0.5,
                        (b + d) * 0.5,
                        c,
                        (c + d) * 0.5,
                        d,
                    ]
                });
                let slot = &mut patch[(node.x - 2 * x + 3 * (node.y - 2 * y)) as usize];
                if ground || height > *slot {
                    *slot = height;
                    let top = z[at].max(z[at + 1]).max(z[at + cols]).max(z[at + cols + 1]);
                    self.rise = self.rise.max(height - top);
                }
            }
        }
    }

    pub(super) fn terrain(&mut self, floor: &Floor, point: Vec3) {
        let grid = (point.truncate() - floor.bounds.lo) * (floor.scale * 2.);
        let rounded = grid.round();
        if (rounded - grid).abs().max_element() > 1.0e-4 || grid.min_element() < 0. {
            return;
        }
        let node = rounded.as_ivec2();
        let covered = point.z < floor.grade(point.truncate()) - COVERED;
        if (node.x | node.y) & 1 != 0 && !covered {
            self.set(floor, node, point.z, true);
        }
    }

    /// A low masonry or earthen floor is sometimes above the bare ground.
    /// Only accept upward faces close to grade, so the boot cannot climb
    /// furniture, wall caps or the underside of a stair.
    pub(super) fn cap(&mut self, floor: &Floor, a: Vec3, b: Vec3, c: Vec3, firm: bool) {
        let n = (b - a).cross(c - a);
        if n.z < 0.0006 || n.z * n.z < 0.5 * n.length_squared() {
            return;
        }
        let scale = floor.scale * 2.;
        let low = (a.min(b).min(c).truncate() - floor.bounds.lo) * scale;
        let high = (a.max(b).max(c).truncate() - floor.bounds.lo) * scale;
        let lo = low.ceil().max(Vec2::ZERO).as_ivec2();
        let hi = high
            .floor()
            .min((floor.bounds.hi - floor.bounds.lo) * scale)
            .as_ivec2();
        let u = (b - a).truncate();
        let v = (c - a).truncate();
        for y in lo.y..=hi.y {
            for x in lo.x..=hi.x {
                let node = IVec2::new(x, y);
                let p = node.as_vec2() / scale + floor.bounds.lo;
                let d = p - a.truncate();
                let s = d.perp_dot(v);
                let t = u.perp_dot(d);
                if s >= 0. && t >= 0. && s + t <= n.z {
                    let h = a.z + ((b.z - a.z) * s + (c.z - a.z) * t) / n.z;
                    if (0.0..=0.11).contains(&(h - floor.grade(p))) {
                        self.set(floor, node, h, false);
                        if firm {
                            self.firm.insert(floor.cell(p).0);
                        }
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A level field of cells a quarter of a metre wide.
    fn field(height: f32) -> Floor {
        Floor {
            bounds: super::super::super::Rect {
                lo: Vec2::ZERO,
                hi: Vec2::splat(2.),
            },
            scale: Vec2::splat(4.),
            cols: 9,
            heights: vec![height; 81],
        }
    }

    #[test]
    fn he_stands_on_the_bridge_and_not_on_the_earth_below() {
        let floor = field(11.2);
        let mut own = Support::default();
        // The bed of the ditch is drawn finer than the field, and so is the way
        // that leads to the bridge.
        for k in 0..16 {
            let along = 0.125 * k as f32;
            own.terrain(&floor, Vec3::new(along, 0.875, 5.3));
            own.terrain(&floor, Vec3::new(along, 0.125, 11.14));
        }
        for k in 0..30 {
            let x = 0.06 * k as f32;
            let bridge = own.height(&floor, Vec2::new(x, 0.875));
            assert!((bridge - 11.2).abs() < 1e-4, "{bridge}");
            let way = own.height(&floor, Vec2::new(x, 0.125));
            assert!((11.139..11.201).contains(&way), "{way}");
        }
        assert!(own.rise < 1e-4);
    }
}
