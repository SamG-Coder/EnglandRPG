//! A torch that has left his hand. It is a stiff stick with a thick end that
//! falls, knocks on the ground, slides a little and lies still. Its steps are
//! as short at any frame rate.
use crate::parish::Lying;
use glam::{Mat4, Vec2, Vec3};
use std::f32::consts::FRAC_PI_2;

const RATE: f32 = 240.;
const PULL: f32 = 9.81;
/// From the fist to the butt and to the crown, and how thick it is there.
pub(super) const ENDS: [f32; 2] = [-0.155, 0.545];
const THICK: [f32; 2] = [0.012, 0.034];
/// The butt weighs less than the head with its cloth.
const WEIGHT: [f32; 2] = [0.4, 0.6];
/// What a knock leaves of its speed, straight up and along the ground, and
/// how much of the speed along it the ground takes in a second.
const BOUNCE: f32 = 0.22;
const SLIDE: f32 = 0.55;
const RUBS: f32 = 9.;
/// It lies still when both ends have been slower than this for so long.
const SLOW: f32 = 0.05;
const STILL: f32 = 0.25;

#[derive(Clone, Debug)]
pub(super) struct Rod {
    ends: [Vec3; 2],
    speed: [Vec3; 2],
    /// Which way its flat side looks. It does not roll.
    flat: Vec3,
    ahead: f32,
    still: f32,
    /// Knocks on the ground in this picture, in metres a second.
    pub knock: f32,
}

impl Rod {
    /// It was here in this picture and there in the last one.
    pub fn let_go(now: Mat4, was: Mat4, dt: f32) -> Self {
        let ends = |m: Mat4| ENDS.map(|z| m.transform_point3(Vec3::Z * z));
        let (now_at, was_at) = (ends(now), ends(was));
        let dt = dt.max(1. / 240.);
        Self {
            ends: now_at,
            speed: [0, 1].map(|i| ((now_at[i] - was_at[i]) / dt).clamp_length_max(6.)),
            flat: now.y_axis.truncate(),
            ahead: 0.,
            still: 0.,
            knock: 0.,
        }
    }

    /// It lies there already, on the ground or on a table. Its head is to
    /// the left of the way that `turn` looks.
    pub fn lying(it: &Lying, ground: impl Fn(Vec2) -> f32) -> Self {
        let at = Vec3::from(it.at);
        let along = 0.5 * (ENDS[1] - ENDS[0]) * Vec2::from_angle(it.turn + FRAC_PI_2);
        let below = ground(at.truncate());
        let end = |i: usize| {
            let p = at.truncate() + [-1., 1.][i] * along;
            let on_the_ground = (at.z - below).abs() < 0.05;
            let floor = if on_the_ground { ground(p) } else { at.z };
            p.extend(floor + THICK[i])
        };
        Self {
            ends: [end(0), end(1)],
            speed: [Vec3::ZERO; 2],
            flat: Vec3::Z,
            ahead: 0.,
            still: STILL,
            knock: 0.,
        }
    }

    /// The same place and turn for something that lies about.
    pub fn spot(&self) -> ([f32; 3], f32) {
        let [a, b] = self.ends;
        let at = (a + b) / 2. - Vec3::Z * (THICK[0] + THICK[1]) / 2.;
        (at.to_array(), (b - a).truncate().to_angle() - FRAC_PI_2)
    }

    pub fn lies(&self) -> bool {
        self.still >= STILL
    }

    /// `shut` says where a wall stands.
    pub fn go(&mut self, dt: f32, ground: impl Fn(Vec2) -> f32, shut: impl Fn(Vec3) -> bool) {
        self.knock = 0.;
        if self.lies() {
            return;
        }
        self.ahead += dt * RATE;
        let whole = (self.ahead + 1e-3).floor();
        self.ahead = (self.ahead - whole).max(0.);
        for _ in 0..whole as u32 {
            self.step(&ground, &shut);
        }
    }

    fn step(&mut self, ground: &impl Fn(Vec2) -> f32, shut: &impl Fn(Vec3) -> bool) {
        let dt = 1. / RATE;
        let before = self.ends;
        let mut to = before;
        for (at, speed) in to.iter_mut().zip(&mut self.speed) {
            speed.z -= PULL * dt;
            *at += *speed * dt;
        }
        let long = ENDS[1] - ENDS[0];
        let mut hit = [None; 2];
        for _ in 0..4 {
            let way = to[1] - to[0];
            let far = way.length().max(1e-4);
            let off = way * ((far - long) / far);
            // The lighter end gives way further.
            to[0] += off * WEIGHT[1];
            to[1] -= off * WEIGHT[0];
            for i in [0, 1] {
                let floor = ground(to[i].truncate()) + THICK[i];
                if to[i].z < floor {
                    to[i].z = floor;
                    hit[i] = Some(self.speed[i].z);
                }
            }
        }
        for (at, was) in to.iter_mut().zip(before) {
            if shut(*at) {
                *at = was.with_z(at.z);
            }
        }
        for i in [0, 1] {
            let mut speed = (to[i] - before[i]) / dt;
            if let Some(down) = hit[i] {
                if down < -0.35 {
                    speed = (speed.truncate() * SLIDE).extend(-down * BOUNCE);
                    self.knock = self.knock.max(-down);
                } else {
                    speed = (speed.truncate() * (1. - RUBS * dt)).extend(speed.z.min(0.));
                }
            }
            self.speed[i] = speed;
        }
        self.ends = to;
        let slow = self.speed.iter().all(|v| v.length() < SLOW);
        self.still = if slow && hit.iter().all(Option::is_some) {
            self.still + dt
        } else {
            0.
        };
    }

    /// Where the fist would be, pointing along Z.
    pub fn at(&self) -> Mat4 {
        let z = (self.ends[1] - self.ends[0]).normalize_or(Vec3::Z);
        let y = self.flat.reject_from_normalized(z);
        let y = y.try_normalize().unwrap_or(z.any_orthonormal_vector());
        let at = self.ends[0] - z * ENDS[0];
        Mat4::from_cols(
            y.cross(z).extend(0.),
            y.extend(0.),
            z.extend(0.),
            at.extend(1.),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Quat;

    /// Falls from his hand while he goes somewhere, for so many seconds.
    fn fallen(hz: usize, speed: Vec3, slope: f32) -> (Rod, f32) {
        let tilt = Quat::from_rotation_x(0.2) * Quat::from_rotation_y(-0.1);
        let now = Mat4::from_rotation_translation(tilt, Vec3::new(0.3, -0.4, 1.2));
        let was = Mat4::from_translation(-speed / hz as f32) * now;
        let mut rod = Rod::let_go(now, was, 1. / hz as f32);
        for i in 1..=6 * hz {
            rod.go(1. / hz as f32, |p| slope * p.x, |_| false);
            for (i, end) in rod.ends.iter().enumerate() {
                let over = end.z - slope * end.x - THICK[i];
                assert!(over > -1e-3, "an end is {over} under the ground");
            }
            if rod.lies() {
                return (rod, i as f32 / hz as f32);
            }
        }
        panic!("it never lies still: {rod:?}");
    }

    #[test]
    fn it_falls_and_comes_to_lie_on_the_ground() {
        for speed in [
            Vec3::ZERO,
            Vec3::new(0.3, -1.8, 0.),
            Vec3::new(1., -4., 0.5),
        ] {
            for slope in [0., 0.12] {
                let (rod, seconds) = fallen(60, speed, slope);
                let at = rod.at();
                println!("{speed} on {slope}: {seconds:.2} s, {:.2}", at.w_axis);
                assert!((0.5..3.5).contains(&seconds));
                let flat = at.z_axis.truncate().normalize();
                assert!(flat.z.abs() < 0.2, "it stands: {flat}");
                let far = at.w_axis.truncate().truncate().length();
                assert!(far < 1. + 0.8 * speed.length(), "it slid {far} metres");
                let long = rod.ends[0].distance(rod.ends[1]);
                assert!((long - (ENDS[1] - ENDS[0])).abs() < 2e-3);
            }
        }
    }

    #[test]
    fn it_does_not_go_into_a_wall() {
        // Its head leans towards the wall or away from it.
        for lean in [0.3, -0.3] {
            let tilt = Quat::from_rotation_y(lean);
            let now = Mat4::from_rotation_translation(tilt, Vec3::new(0.2, -0.4, 1.2));
            let was = Mat4::from_translation(Vec3::X * -0.05) * now;
            let mut rod = Rod::let_go(now, was, 1. / 60.);
            for _ in 0..360 {
                rod.go(1. / 60., |_| 0., |p| p.x > 0.5);
                assert!(rod.ends.iter().all(|end| end.x <= 0.5), "{rod:?}");
            }
            assert!(rod.lies(), "{lean}: {rod:?}");
        }
    }

    #[test]
    fn it_falls_the_same_way_at_any_frame_rate() {
        // The hand's speed is measured over a picture, so give it none.
        let best = fallen(240, Vec3::ZERO, 0.).0.at();
        for hz in [30, 60, 144] {
            let at = fallen(hz, Vec3::ZERO, 0.).0.at();
            for z in ENDS {
                let [a, b] = [best, at].map(|m| m.transform_point3(Vec3::Z * z));
                assert!(a.distance(b) < 0.02, "{hz}: {a} {b}");
            }
        }
    }
}
