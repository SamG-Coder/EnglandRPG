//! History decisions shared by the viewer and recorded cameras.
//! Motion of a rigid surface is measured on the mesh, independently of
//! where the artist placed its pivot or the map origin.
use crate::{
    motion::Kind,
    scene::{Camera, Scene},
};
use glam::{Mat4, Vec3};

pub(super) struct Receiver {
    index: usize,
    corners: [Vec3; 8],
}

impl Receiver {
    fn new(index: usize, lo: Vec3, hi: Vec3) -> Self {
        let corners = std::array::from_fn(|i| {
            Vec3::new(
                if i & 1 == 0 { lo.x } else { hi.x },
                if i & 2 == 0 { lo.y } else { hi.y },
                if i & 4 == 0 { lo.z } else { hi.z },
            )
        });
        Self { index, corners }
    }

    pub(super) fn moving_parts(scene: &Scene) -> Vec<Self> {
        scene
            .parts
            .iter()
            .enumerate()
            .filter(|(_, p)| matches!(p.kind, Kind::Interactive | Kind::Rigid))
            .map(|(i, part)| {
                let mut lo = Vec3::splat(f32::INFINITY);
                let mut hi = -lo;
                let first = part.first as usize * 3;
                for &vertex in &scene.indices[first..first + part.count as usize * 3] {
                    let p = scene.vertices[vertex as usize].position.truncate();
                    lo = lo.min(p);
                    hi = hi.max(p);
                }
                Self::new(i, lo, hi)
            })
            .collect()
    }

    fn distance_squared(&self, a: Mat4, b: Mat4) -> f32 {
        if a == b {
            return 0.;
        }
        // The norm of an affine difference is convex. Its maximum over
        // the box occurs at a corner, including on a rotating door.
        let delta = a - b;
        self.corners
            .iter()
            .map(|p| (delta * p.extend(1.)).truncate().length_squared())
            .fold(0., f32::max)
    }
}

pub(super) fn travel(parts: &[Receiver], current: &[Mat4], previous: &[Mat4]) -> f32 {
    parts
        .iter()
        .map(|p| p.distance_squared(current[p.index], previous[p.index]))
        .fold(0., f32::max)
        .sqrt()
}

pub(super) fn continuous(a: Camera, b: Camera) -> bool {
    // Keep a full 4 m/s, 125 ms running step on a slope. Floor height is
    // independent of travel along the ground. Explicit landings still cut.
    let d = a.eye - b.eye;
    d.truncate().length_squared() <= 0.501_f32.powi(2)
        && d.z.abs() <= 0.5
        && a.forward.dot(b.forward) > 0.86
        && (a.fov - b.fov).abs() < 16.
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn jump_and_rapid_turn_cut_but_an_uphill_run_survives() {
        let a = Camera::new(Vec3::ZERO, Vec3::Y, 82.).unwrap();
        let mut b = a;
        b.eye = Vec3::new(0.3, 0.4, 0.22);
        assert!(continuous(a, b));
        b.eye.x += 0.1;
        assert!(!continuous(a, b));
        b.eye = Vec3::Z;
        assert!(!continuous(a, b));
        b.eye = Vec3::ZERO;
        b.forward = Vec3::X;
        assert!(!continuous(a, b));
    }

    #[test]
    fn rotation_cost_does_not_depend_on_distance_from_map_origin() {
        let half = Vec3::new(0.43, 0.21, 0.16);
        let angle = 2.65 / 60.;
        let expected = 2. * half.truncate().length() * f32::sin(angle * 0.5);
        for origin in [
            Vec3::ZERO,
            Vec3::new(-4.798, 15.806, 1.24),
            Vec3::new(111., -208., -3.),
        ] {
            let part = Receiver::new(1, origin - half, origin + half);
            let spin = Mat4::from_rotation_z(angle);
            let current = Mat4::from_translation(origin) * spin * Mat4::from_translation(-origin);
            let frames = [Mat4::IDENTITY; 2];
            let turn = travel(&[part], &[spin, current], &frames);
            assert!(
                (turn - expected).abs() < 0.00004,
                "motion {turn} at {origin}"
            );
        }
    }
}
