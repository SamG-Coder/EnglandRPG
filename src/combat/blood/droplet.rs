//! Drops in the air. Each keeps its volume from where it left to where it
//! lands, on a person, on a blade of grass or on the floor.
use super::floor::Floor;
use glam::{Mat4, Quat, Vec2, Vec3};

/// Radius of the balls in scene/arms.rs.
const MESH: f32 = 0.001;
/// One cell of footing/chase/solid.rs and a little more.
const BLOCK: f32 = 0.066;

#[derive(Clone, Copy, Debug)]
pub(super) struct Drop {
    pub position: Vec3,
    pub velocity: Vec3,
    /// Cubic millimetres.
    pub volume: f32,
    pub age: f32,
}

#[derive(Clone, Copy, Debug)]
pub(super) struct Landing {
    pub point: Vec3,
    pub normal: Vec3,
    pub velocity: Vec3,
    pub volume: f32,
    /// On the ground, not on a wall or post.
    pub floor: bool,
}

impl Drop {
    /// Radius in metres of the same volume as a ball.
    pub fn radius(&self) -> f32 {
        (self.volume * 0.238_732_4).cbrt() * 0.001
    }

    /// Where it was `behind` seconds ago. The eye sees a falling drop drawn
    /// out a little along its path, though a small one never into a thread.
    pub fn transform(&self, behind: f32) -> Mat4 {
        let speed = self.velocity.length();
        let heading = self.velocity.normalize_or(Vec3::NEG_Z);
        let long = 1. + (speed * 0.0022 / self.radius()).min(1.2);
        let r = self.radius() / MESH;
        let wide = r / long.sqrt();
        Mat4::from_scale_rotation_translation(
            Vec3::new(wide, wide, r * long),
            Quat::from_rotation_arc(Vec3::Z, heading),
            self.position - self.velocity * behind,
        )
    }

    /// Semi-implicit ballistic travel. Small drops are slowed more by the
    /// air. Ends on the segment that hits, even for a long frame.
    pub fn advance(&mut self, dt: f32, floor: &Floor) -> Option<Landing> {
        self.age += dt;
        self.velocity.z -= 9.80665 * dt;
        let drag = 0.00028 / self.radius().max(0.0003);
        self.velocity /= 1. + dt * drag * self.velocity.length();
        let delta = self.velocity * dt;
        let next = self.position + delta;
        let land = |point, normal, floor| Landing {
            point,
            normal,
            velocity: self.velocity,
            volume: self.volume,
            floor,
        };
        let above = |p: Vec3| p.z - floor.ground_height(p.truncate());
        let (start, end) = (above(self.position), above(next));
        if end <= 0.001 {
            let t = (start / (start - end).max(1e-6)).clamp(0., 1.);
            let xy = self.position.lerp(next, t).truncate();
            let slope = |v| floor.ground_height(xy - v) - floor.ground_height(xy + v);
            let normal = Vec3::new(slope(Vec2::X * 0.014), slope(Vec2::Y * 0.014), 0.028);
            let point = xy.extend(floor.ground_height(xy));
            return Some(land(point, normal.normalize(), true));
        }
        // Solids are kept in blocks. A painted line or a flagstone reaches up
        // to one block above what can be seen of it, so none counts there.
        if start > BLOCK {
            let d = floor.solid_distance(self.position, next, 0.001);
            let dir = delta.normalize_or_zero();
            let point = self.position + dir * d;
            if d + 0.0001 < delta.length() && above(point) > BLOCK {
                return Some(land(point, -dir, false));
            }
        }
        self.position = next;
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::footing::Footing;

    fn level() -> Floor {
        let area = [Vec2::splat(-9.), Vec2::splat(9.)];
        Footing::level(area, Vec2::ZERO).unwrap().into()
    }

    #[test]
    fn flight_follows_the_same_gravity_at_three_rates() {
        let floor = level();
        for hz in [60, 120, 240] {
            let mut d = Drop {
                position: Vec3::Z,
                velocity: Vec3::X,
                volume: 40.,
                age: 0.,
            };
            let p = (0..hz)
                .find_map(|_| d.advance(1. / hz as f32, &floor))
                .unwrap();
            assert!(p.floor && p.point.z.abs() < 0.001 && p.volume == 40.);
            assert!((0.39..0.46).contains(&p.point.x), "{}", p.point.x);
            assert!((4.0..4.5).contains(&p.velocity.length()));
        }
    }

    #[test]
    fn a_drop_that_grazes_the_ground_lands_on_it() {
        let floor = level();
        for i in 0..200 {
            let mut d = Drop {
                position: Vec3::new(0., 0., 0.0011 + 0.0001 * i as f32),
                velocity: Vec3::new(1.5, 0.2, -0.01 * i as f32),
                volume: 0.3,
                age: 0.,
            };
            let l = (0..240).find_map(|_| d.advance(1. / 120., &floor)).unwrap();
            assert!(l.floor && l.point.z == 0., "{i} {l:?}");
        }
    }

    #[test]
    fn a_thin_line_on_the_floor_does_not_stop_a_drop_above_it() {
        let path = std::path::Path::new("fixtures/arms/showroom.json");
        let scene = crate::scene::Scene::load(path).unwrap();
        let mut floor = Footing::new(&scene).unwrap();
        floor.prepare_camera(&scene);
        let floor = Floor::from(floor);
        let part = scene
            .parts
            .iter()
            .find(|p| p.name.starts_with("Registration"));
        let line = scene.indices[3 * part.unwrap().first as usize] as usize;
        let mark = scene.vertices[line].position.truncate();
        for i in 0..400 {
            let aside = Vec3::new((i % 20) as f32 - 10., (i / 20) as f32 - 10., 0.) * 0.01;
            let mut d = Drop {
                position: mark + aside + Vec3::Z * 0.4,
                velocity: Vec3::new(aside.y, aside.x, 0.) * 4.,
                volume: 2.,
                age: 0.,
            };
            let l = (0..240).find_map(|_| d.advance(1. / 120., &floor)).unwrap();
            assert!(l.floor && l.point.z.abs() < 0.001, "{l:?}");
        }
    }

    #[test]
    fn a_drawn_out_drop_keeps_roughly_its_volume() {
        let mut d = Drop {
            position: Vec3::Z,
            velocity: Vec3::NEG_Z * 0.01,
            volume: 40.,
            age: 0.,
        };
        let still = d.transform(0.).determinant();
        d.velocity.z = -4.;
        let drawn = d.transform(0.01);
        assert!((drawn.determinant() / still - 1.).abs() < 0.35);
        assert!((drawn.w_axis.z - 1.04).abs() < 1e-5);
        assert!((d.radius() - 0.00212).abs() < 0.0001);
    }
}
