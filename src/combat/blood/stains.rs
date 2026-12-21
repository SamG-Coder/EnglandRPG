//! Persistent surface transfer in the local chart of each receiver.
//! Capacity is divided by receiver so environmental flecks cannot evict
//! every garment mark during a long encounter.
use super::{Marks, Mat4, Vec3};
use bytemuck::Zeroable;

const RESERVE: [usize; 5] = [30, 12, 12, 5, 5];

#[derive(Clone, Copy)]
pub(super) struct Patch {
    pub centre: Vec3,
    pub major: Vec3,
    pub normal: Vec3,
    pub length: f32,
    pub width: f32,
    pub age: f32,
}

impl Patch {
    pub fn new(centre: Vec3, normal: Vec3, direction: Vec3, length: f32, width: f32) -> Self {
        let normal = normal.normalize_or(Vec3::Z);
        let major = direction
            .reject_from_normalized(normal)
            .normalize_or(normal.any_orthonormal_vector());
        Self {
            centre,
            major,
            normal,
            length,
            width,
            age: 0.,
        }
    }

    pub fn local(mut self, inverse: Mat4) -> Self {
        self.centre = inverse.transform_point3(self.centre);
        self.major = inverse.transform_vector3(self.major).normalize_or(Vec3::X);
        self.normal = inverse.transform_vector3(self.normal).normalize_or(Vec3::Z);
        self
    }

    fn area(&self) -> f32 {
        self.length * self.width
    }

    fn merge(&mut self, other: Self, cap: f32) {
        let mix = other.area() / (self.area() + other.area());
        let scale = (1. + other.area() / self.area()).sqrt();
        self.centre = self.centre.lerp(other.centre, mix);
        self.length = (self.length * scale).min(cap);
        self.width = (self.width * scale).min(cap).min(self.length);
        self.age *= 1. - mix;
    }
}

#[derive(Default)]
pub(super) struct Charts {
    receivers: [Vec<Patch>; 5],
}

impl Charts {
    pub fn len(&self) -> usize {
        self.receivers.iter().map(Vec::len).sum()
    }

    pub fn add(&mut self, group: usize, patch: Patch) {
        let list = &mut self.receivers[group];
        if let Some(prior) = list.iter_mut().find(|p| {
            p.centre.distance_squared(patch.centre) < (p.width + patch.width).powi(2) * 0.81
                && p.normal.dot(patch.normal) > 0.54
        }) {
            prior.merge(patch, if group == 0 { 0.18 } else { 0.125 });
            return;
        }
        if list.len() >= RESERVE[group] {
            let weight = |p: &Patch| p.area() / (1. + p.age * 0.25);
            let (index, lowest) = list
                .iter()
                .enumerate()
                .min_by(|(_, p), (_, q)| weight(p).total_cmp(&weight(q)))
                .unwrap();
            if weight(lowest) > weight(&patch) * 2. && lowest.age < 8. {
                return;
            }
            list.swap_remove(index);
        }
        list.push(patch);
    }

    pub fn tick(&mut self, dt: f32) {
        for mark in self.receivers.iter_mut().flatten() {
            mark.age += dt;
        }
    }

    pub fn pack(&self) -> Option<Box<Marks>> {
        if self.len() == 0 {
            return None;
        }
        let mut marks = Box::new(Marks::zeroed());
        let mut n = 0;
        for (group, list) in self.receivers.iter().enumerate() {
            if list.is_empty() {
                continue;
            }
            let first = n;
            let mut lo = Vec3::INFINITY;
            let mut hi = Vec3::NEG_INFINITY;
            let cloth = group == 1 || group == 2;
            for p in list {
                let wet = (-p.age * if cloth { 0.084 } else { 0.021 }).exp();
                let wick = if cloth {
                    1. - (-p.age * 1.34).exp()
                } else {
                    0.
                };
                let a = p.length * (1. + wick * 0.16);
                let b = p.width * (1. + wick * 0.52);
                marks.rows[n] = [p.centre.extend(a), p.major.extend(b), p.normal.extend(wet)];
                let span = 1.6 * a.max(b) + if cloth { 0.085 } else { 0.041 };
                lo = lo.min(p.centre - span);
                hi = hi.max(p.centre + span);
                n += 1;
            }
            marks.bounds[group] = [lo.extend(first as f32), hi.extend(n as f32)];
        }
        Some(marks)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn receivers_have_spatial_extent_and_independent_capacity() {
        let mut charts = Charts::default();
        assert!(charts.pack().is_none());
        for group in 0..5 {
            for i in 0..100 {
                charts.add(
                    group,
                    Patch::new(Vec3::X * i as f32, Vec3::Z, Vec3::X, 0.05, 0.02),
                );
            }
        }
        charts.tick(0.8);
        let marks = charts.pack().unwrap();
        let mut next = 0;
        for (i, [lo, hi]) in marks.bounds.iter().enumerate() {
            assert_eq!(lo.w as usize, next);
            next += RESERVE[i];
            assert_eq!(hi.w as usize, next);
            for row in &marks.rows[lo.w as usize..next] {
                assert!(row[0].truncate().cmpgt(lo.truncate()).all());
                assert!(row[0].truncate().cmplt(hi.truncate()).all());
                assert!(row[2].w > 0. && row[2].w < 1.);
            }
        }
        assert_eq!(next, marks.rows.len());
    }
}
