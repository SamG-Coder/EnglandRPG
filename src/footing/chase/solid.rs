//! Sparse 6.25 cm cells. A brick stores 8 x 8 vertical columns of 64 bits.
//! Store only occupied heights, so a sight line can pass over a waist-high
//! fence and under its neighbour's eaves in the same horizontal cell.

use crate::scene::Vertex;
use glam::{IVec3, Vec2, Vec3};
use std::collections::HashMap;

const SCALE: f32 = 16.;
const SIZE: IVec3 = IVec3::new(8, 8, 64);

type Brick = [u64; 64];

#[derive(Default)]
pub(super) struct Solids {
    index: HashMap<IVec3, usize>,
    bricks: Vec<Brick>,
    last: Option<(IVec3, usize)>,
}

fn key(cell: IVec3) -> IVec3 {
    IVec3::new(cell.x >> 3, cell.y >> 3, cell.z >> 6)
}

impl Solids {
    #[cfg(test)]
    pub(super) fn storage(&self) -> usize {
        self.bricks.capacity() * size_of::<Brick>()
            + self.index.capacity() * size_of::<(IVec3, usize)>()
    }

    // Independent work queues stamp into private maps. Merging occupied
    // columns by OR avoids locks and is independent of scheduling order.
    pub(super) fn build(vertices: &[Vertex], runs: &[&[u32]]) -> Self {
        // A flat wall covers more cells than a thousand pebbles. Give the
        // worker pool small batches so it can steal those uneven workloads.
        if runs.len() > 8 && rayon_core::current_num_threads() > 1 {
            let (left, right) = runs.split_at(runs.len() / 2);
            let (mut a, mut b) = rayon_core::join(
                || Self::build(vertices, left),
                || Self::build(vertices, right),
            );
            if a.bricks.len() < b.bricks.len() {
                std::mem::swap(&mut a, &mut b);
            }
            for (key, id) in b.index {
                let brick = a.brick(key);
                for (column, &mask) in brick.iter_mut().zip(&b.bricks[id]) {
                    *column |= mask;
                }
            }
            return a;
        }
        let point = |i: u32| vertices[i as usize].position.truncate();
        let mut result = Self::default();
        for ids in runs {
            for t in ids.chunks_exact(3) {
                result.triangle(point(t[0]), point(t[1]), point(t[2]));
            }
        }
        result
    }

    fn brick(&mut self, k: IVec3) -> &mut Brick {
        if let Some((last, id)) = self.last
            && last == k
        {
            return &mut self.bricks[id];
        }
        let id = *self.index.entry(k).or_insert_with(|| {
            self.bricks.push([0; 64]);
            self.bricks.len() - 1
        });
        self.last = Some((k, id));
        &mut self.bricks[id]
    }

    #[inline]
    fn fill(brick: &mut Brick, min: IVec3, max: IVec3) {
        let mask = (u64::MAX << min.z) & (u64::MAX >> (63 - max.z));
        for row in min.y..=max.y {
            for col in min.x..=max.x {
                brick[(row * 8 + col) as usize] |= mask;
            }
        }
    }

    fn stamp(&mut self, lo: IVec3, hi: IVec3) {
        let begin = key(lo);
        let end = key(hi);
        if begin == end {
            let base = begin * SIZE;
            Self::fill(self.brick(begin), lo - base, hi - base);
            return;
        }
        for z in begin.z..=end.z {
            for y in begin.y..=end.y {
                for x in begin.x..=end.x {
                    let k = IVec3::new(x, y, z);
                    let tile = k * SIZE;
                    let min = (lo - tile).max(IVec3::ZERO);
                    let max = (hi - tile).min(SIZE - 1);
                    Self::fill(self.brick(k), min, max);
                }
            }
        }
    }

    pub(super) fn stem(&mut self, base: Vec3, radius: f32, height: f32) {
        let half = Vec3::new(radius, radius, 0.);
        self.stamp(
            ((base - half) * SCALE).floor().as_ivec3(),
            ((base + half + Vec3::Z * height) * SCALE)
                .floor()
                .as_ivec3(),
        );
    }

    /// Long sloping beams must not seal an opening under their bounding box.
    /// Subdivide in the longest direction until at most one dimension spans
    /// more than a cell. An axis-aligned post needs no subdivision.
    pub(super) fn triangle(&mut self, a: Vec3, b: Vec3, c: Vec3) {
        self.cover(a * SCALE, b * SCALE, c * SCALE);
    }

    fn cover(&mut self, a: Vec3, b: Vec3, c: Vec3) {
        let lo = a.min(b).min(c);
        let hi = a.max(b).max(c);
        if (hi - lo).cmpgt(Vec3::ONE).bitmask().count_ones() <= 1 {
            self.stamp(lo.floor().as_ivec3(), hi.floor().as_ivec3());
            return;
        }
        let ab = a.distance_squared(b);
        let ac = a.distance_squared(c);
        let bc = b.distance_squared(c);
        let (p, q, r) = if ab >= ac && ab >= bc {
            (a, b, c)
        } else if ac >= bc {
            (a, c, b)
        } else {
            (b, c, a)
        };
        let mid = 0.5 * (p + q);
        self.cover(p, mid, r);
        self.cover(mid, q, r);
    }

    /// Solid cells over a rectangle, joined into larger boxes. Gaps of up to
    /// three cells between the stones of a wall are closed. A gap between
    /// two fence rails stays open. Whatever ends below `least` is left out,
    /// cell by cell, so the answer does not depend on the rectangle.
    pub(super) fn boxes(&self, lo: Vec3, hi: Vec3, least: impl Fn(Vec2) -> f32) -> Vec<[Vec3; 2]> {
        let a = (lo * SCALE).floor().as_ivec3();
        let b = (hi * SCALE).floor().as_ivec3();
        let mut all: Vec<[IVec3; 2]> = Vec::new();
        for tall in a.z >> 6..=b.z >> 6 {
            let base = tall << 6;
            let mask =
                (u64::MAX << (a.z - base).max(0)) & (u64::MAX >> (63 - (b.z - base).min(63)));
            for y in a.y..=b.y {
                let mut row: Vec<[IVec3; 2]> = Vec::new();
                let mut brick = None;
                for x in a.x..=b.x {
                    if x == a.x || x & 7 == 0 {
                        brick = self.index.get(&IVec3::new(x >> 3, y >> 3, tall));
                    }
                    let Some(&id) = brick else { continue };
                    let cells = self.bricks[id][((y & 7) * 8 + (x & 7)) as usize] & mask;
                    let wide = cells | cells << 1 | cells << 2 | cells << 3;
                    let mut bits = cells | (wide & wide >> 1 & wide >> 2 & wide >> 3);
                    if bits == 0 {
                        continue;
                    }
                    let middle = (Vec2::new(x as f32, y as f32) + 0.5) / SCALE;
                    let least = least(middle) * SCALE;
                    while bits != 0 {
                        let low = bits.trailing_zeros();
                        let high = low + (bits >> low).trailing_ones();
                        bits &= u64::MAX.checked_shl(high).unwrap_or(0);
                        let (low, high) = (base + low as i32, base + high as i32);
                        if (high as f32) < least {
                            continue;
                        }
                        let same = |b: &&mut [IVec3; 2]| {
                            b[1].x == x && (b[0].z - low).abs() <= 1 && (b[1].z - high).abs() <= 1
                        };
                        if let Some(b) = row.iter_mut().find(same) {
                            b[0].z = b[0].z.min(low);
                            b[1] = IVec3::new(x + 1, y + 1, b[1].z.max(high));
                        } else {
                            row.push([IVec3::new(x, y, low), IVec3::new(x + 1, y + 1, high)]);
                        }
                    }
                }
                for [low, high] in row {
                    let same = |b: &&mut [IVec3; 2]| {
                        b[1].y == y
                            && (b[0].x, b[1].x, b[0].z, b[1].z) == (low.x, high.x, low.z, high.z)
                    };
                    match all.iter_mut().find(same) {
                        Some(b) => b[1].y = y + 1,
                        None => all.push([low, high]),
                    }
                }
            }
        }
        all.iter().map(|b| b.map(|p| p.as_vec3() / SCALE)).collect()
    }

    pub(super) fn cast(&self, arm: &mut Arm) {
        let (lo, hi) = arm.bounds();
        let begin = key((lo * SCALE).floor().as_ivec3());
        let end = key((hi * SCALE).floor().as_ivec3());
        for z in begin.z..=end.z {
            for y in begin.y..=end.y {
                for x in begin.x..=end.x {
                    let k = IVec3::new(x, y, z);
                    let base = (k * SIZE).as_vec3() / SCALE;
                    let Some((entry, exit)) = arm.interval(base, base + SIZE.as_vec3() / SCALE)
                    else {
                        continue;
                    };
                    let Some(&id) = self.index.get(&k) else {
                        continue;
                    };
                    let a = arm.at(entry);
                    let b = arm.at(exit);
                    let first = ((a.min(b) - arm.radius - base) * SCALE)
                        .floor()
                        .as_ivec3()
                        .max(IVec3::ZERO);
                    let last = ((a.max(b) + arm.radius - base) * SCALE)
                        .floor()
                        .as_ivec3()
                        .min(SIZE - 1);
                    for row in first.y..=last.y {
                        for col in first.x..=last.x {
                            let mut bits = self.bricks[id][(row * 8 + col) as usize];
                            while bits != 0 {
                                let lower = bits.trailing_zeros();
                                let upper = lower + (bits >> lower).trailing_ones();
                                let corner = Vec3::new(col as f32, row as f32, lower as f32);
                                let size = Vec3::new(1., 1., (upper - lower) as f32);
                                arm.stop(base + corner / SCALE, base + (corner + size) / SCALE);
                                bits &= u64::MAX.checked_shl(upper).unwrap_or(0);
                            }
                        }
                    }
                }
            }
        }
    }
}

/// A segment parameterised in metres. Inflate the box for broad phase, then
/// advance against its true rounded edge to avoid snags at door jambs.
pub(super) struct Arm {
    origin: Vec3,
    direction: Vec3,
    inverse: Vec3,
    radius: f32,
    pub(super) length: f32,
}

impl Arm {
    pub(super) fn new(origin: Vec3, end: Vec3, radius: f32) -> Self {
        let delta = end - origin;
        let direction = delta.normalize_or_zero();
        Self {
            origin,
            direction,
            radius,
            inverse: Vec3::select(
                direction.cmpeq(Vec3::ZERO),
                Vec3::splat(1.0e20),
                direction.recip(),
            ),
            length: delta.length(),
        }
    }

    pub(super) fn radius(&self) -> f32 {
        self.radius
    }

    pub(super) fn at(&self, t: f32) -> Vec3 {
        self.origin + t * self.direction
    }

    pub(super) fn bounds(&self) -> (Vec3, Vec3) {
        let end = self.at(self.length);
        (
            self.origin.min(end) - self.radius,
            self.origin.max(end) + self.radius,
        )
    }

    pub(super) fn interval(&self, lo: Vec3, hi: Vec3) -> Option<(f32, f32)> {
        let a = (lo - self.radius - self.origin) * self.inverse;
        let b = (hi + self.radius - self.origin) * self.inverse;
        let start = a.min(b).max_element().max(0.);
        let end = a.max(b).min_element().min(self.length);
        (start <= end).then_some((start, end))
    }

    pub(super) fn stop(&mut self, lo: Vec3, hi: Vec3) {
        let Some((mut t, end)) = self.interval(lo, hi) else {
            return;
        };
        for _ in 0..6 {
            let p = self.at(t);
            let delta = p - p.clamp(lo, hi);
            let distance = delta.length();
            if distance <= self.radius + 0.0001 {
                break;
            }
            let closing = -self.direction.dot(delta);
            if closing <= 0. {
                return;
            }
            // The supporting plane at the nearest point bounds how far
            // the sphere can safely advance, even when that point changes.
            t += distance * (distance - self.radius) / closing;
            if t > end {
                return;
            }
        }
        self.length = self.length.min(t);
    }
}
