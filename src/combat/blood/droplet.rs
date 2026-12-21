use super::{Footing, Mat4, Patch, Vec3};
use glam::{Quat, Vec2};

#[derive(Clone, Copy)]
pub(super) struct Drop {
    pub position: Vec3,
    pub velocity: Vec3,
    pub age: f32,
}

impl Drop {
    /// Where it was `behind` seconds ago. Gravity bends less than half a
    /// millimetre out of this line between two steps.
    pub fn transform(self, behind: f32) -> Mat4 {
        let heading = self.velocity.normalize_or(Vec3::NEG_Z);
        Mat4::from_rotation_translation(
            Quat::from_rotation_arc(Vec3::Z, heading),
            self.position - self.velocity * behind,
        )
    }

    fn land(&self, point: Vec3, normal: Vec3) -> Patch {
        let tangent = self.velocity.reject_from_normalized(normal);
        let incidence = tangent.length() / self.velocity.length().max(0.001);
        let size = 0.007 + 0.0015 * self.velocity.length().min(7.);
        let ratio = 1. + 1.34 * incidence * incidence;
        Patch::new(point, normal, tangent, size * ratio, size / ratio.sqrt())
    }

    /// Semi-implicit ballistic travel with speed-dependent air drag.
    /// Terminate on the segment hit, even for steep slopes and long frames.
    pub fn advance(&mut self, dt: f32, floor: &Footing) -> Option<Patch> {
        self.age += dt;
        self.velocity.z -= 9.80665 * dt;
        self.velocity /= 1. + dt * 0.15 * self.velocity.length();
        let delta = self.velocity * dt;
        let next = self.position + delta;
        let z = floor.ground_height(next.truncate());
        if next.z <= z + 0.001 {
            let start = self.position.z - floor.ground_height(self.position.truncate());
            let t = (start / (start + z - next.z).max(1e-6)).clamp(0., 1.);
            let xy = self.position.lerp(next, t).truncate();
            let slope = |v| floor.ground_height(xy - v) - floor.ground_height(xy + v);
            let normal =
                Vec3::new(slope(Vec2::X * 0.014), slope(Vec2::Y * 0.014), 0.028).normalize();
            return Some(self.land(xy.extend(floor.ground_height(xy)), normal));
        }
        let d = floor.camera_distance(self.position, next, 0.001);
        if d + 0.0001 < delta.length() {
            let dir = delta.normalize_or_zero();
            return Some(self.land(self.position + dir * d, -dir));
        }
        self.position = next;
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn flight_and_transfer_follow_the_same_gravity_at_three_rates() {
        let floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        for hz in [60, 120, 240] {
            let mut d = Drop {
                position: Vec3::Z,
                velocity: Vec3::X,
                age: 0.,
            };
            let p = (0..hz)
                .find_map(|_| d.advance(1. / hz as f32, &floor))
                .unwrap();
            assert!(p.centre.z.abs() < 0.001);
            assert!((0.39..0.46).contains(&p.centre.x));
            assert!(p.major.dot(Vec3::X) > 0.99 && p.width < p.length);
        }
    }
}
