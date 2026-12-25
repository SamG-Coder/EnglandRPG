//! A lantern hangs from the grip in his fist and swings to both sides when he
//! walks. Its candle shines through the horn.
use crate::renderer::{FLAME_POINTS, Flame};
use glam::{Mat3, Mat4, Quat, Vec3};

const PULL: f32 = 9.81;
/// From the grip to the middle of its weight, in metres, and how much of the
/// swing is lost in a second.
const HANGS: f32 = 0.225;
const CALMS: f32 = 1.4;
/// The swing goes on in steps at least this short.
const STEP: f32 = 1. / 240.;
/// Lower and upper end of the horn, from the grip. See lantern.py.
const PANE: [f32; 2] = [-0.317, -0.133];
/// Seconds until the candle burns well, or is out.
const CATCHES: f32 = 0.6;
const ROUND: f32 = 512.;

#[derive(Default)]
pub(super) struct Lamp {
    /// How far it hangs aside, and how fast it swings, in radians.
    angle: f32,
    speed: f32,
    /// Where the grip was, and how fast it went.
    last: Option<(Vec3, Vec3)>,
    burns: f32,
    clock: f32,
    was: Option<Mat4>,
    seen: Option<Flame>,
}

impl Lamp {
    pub fn shift(&mut self, by: Vec3) {
        self.last = self.last.map(|(at, speed)| (at + by, speed));
        self.was = self.was.map(|at| Mat4::from_translation(by) * at);
        self.seen.iter_mut().for_each(|flame| flame.shift(by));
    }

    /// Where it hangs from this grip after so many seconds. +X is up on it.
    pub fn hang(&mut self, grip: Mat4, dt: f32) -> Mat4 {
        let along = grip.z_axis.truncate().normalize_or(Vec3::NEG_Y);
        let up = Vec3::Z.reject_from_normalized(along).normalize_or(Vec3::X);
        let aside = along.cross(up);
        let at = grip.w_axis.truncate();
        let last = self
            .last
            .filter(|(was, _)| was.distance(at) < 0.4 + 9. * dt);
        if dt > 0. {
            let (was, before) = last.unwrap_or((at, Vec3::ZERO));
            let now = (at - was) / dt;
            let drag = last.map_or(0., |_| ((now - before) / dt).dot(aside).clamp(-25., 25.));
            let steps = (dt / STEP).ceil().max(1.);
            for _ in 0..steps as u32 {
                let (sin, cos) = self.angle.sin_cos();
                let pull = (drag * cos - PULL * sin) / HANGS - CALMS * self.speed;
                self.speed += pull * dt / steps;
                self.angle += self.speed * dt / steps;
            }
            self.last = Some((at, now));
        }
        let (sin, cos) = self.angle.sin_cos();
        let x = up * cos + aside * sin;
        Mat4::from_mat3_translation(Mat3::from_cols(x, along.cross(x), along), at)
    }

    /// The light of the candle, while the lantern hangs there.
    pub fn shine(&mut self, at: Mat4, lit: bool, dt: f32) {
        let step = dt / CATCHES;
        self.burns += (f32::from(u8::from(lit)) - self.burns).clamp(-step, step);
        self.clock = (self.clock + dt) % ROUND;
        let was = self.was.replace(at).unwrap_or(at);
        let point = |m: Mat4, i: usize| {
            let part = i as f32 / (FLAME_POINTS - 1) as f32;
            m.transform_point3(Vec3::X * (PANE[0] + (PANE[1] - PANE[0]) * part))
        };
        let [x, y, z] = [at.x_axis, at.y_axis, at.z_axis].map(|v| v.truncate());
        self.seen = (self.burns > 0.).then(|| Flame {
            line: std::array::from_fn(|i| point(at, i).extend(0.)),
            was: std::array::from_fn(|i| point(was, i)),
            clock: self.clock,
            power: self.burns,
            size: 1.,
            smoke: 0.,
            glow: 0.,
            day: 0.,
            lantern: Some(Quat::from_mat3(&Mat3::from_cols(z, -y, x))),
            coals: None,
        });
    }

    pub fn flame(&self) -> Option<Flame> {
        self.seen
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The grip of a man who walks: it points ahead and sways to the side.
    fn grip(t: f32) -> Mat4 {
        let sway = 0.02 * (std::f32::consts::TAU * 0.9 * t).sin();
        let at = Vec3::new(0.3 + sway, -1.4 * t, 0.8);
        let turn = Mat3::from_cols(Vec3::NEG_X, Vec3::Z, Vec3::NEG_Y);
        Mat4::from_mat3_translation(Mat3::from_cols(turn.y_axis, -turn.x_axis, turn.z_axis), at)
    }

    #[test]
    fn it_swings_a_little_in_a_walk_and_comes_to_rest_at_any_frame_rate() {
        let after = |hz: f32| {
            let mut lamp = Lamp::default();
            let mut most: f32 = 0.;
            for i in 0..(6. * hz) as usize {
                let at = lamp.hang(grip(i as f32 / hz), 1. / hz);
                assert!(at.x_axis.z > 0.7 && at.z_axis.y < -0.99, "{at}");
                most = most.max(lamp.angle.abs());
            }
            let swings = lamp.angle;
            for _ in 0..(8. * hz) as usize {
                lamp.hang(grip(6.), 1. / hz);
            }
            (most, swings, lamp.angle)
        };
        let best = after(240.);
        for hz in [30., 60., 144.] {
            let (most, swings, rest) = after(hz);
            println!("{hz}: {most:.3} {swings:.3} {rest:.4}");
            assert!((0.05..0.35).contains(&most) && rest.abs() < 0.01);
            assert!((most - best.0).abs() < 0.05 && (swings - best.1).abs() < 0.06);
        }
    }

    #[test]
    fn its_light_stands_in_the_horn_whichever_way_it_hangs() {
        let mut lamp = Lamp::default();
        for i in 0..90 {
            let at = lamp.hang(grip(i as f32 / 30.), 1. / 30.);
            lamp.shine(at, i < 60, 1. / 30.);
            let Some(flame) = lamp.flame() else {
                assert!(i > 60);
                continue;
            };
            let turn = flame.lantern.unwrap();
            let up = (flame.line[7] - flame.line[0]).truncate();
            assert!((up.length() - 0.184).abs() < 1e-4);
            assert!((turn * Vec3::Z).distance(up.normalize()) < 1e-4);
            assert!((turn * Vec3::X).distance(at.z_axis.truncate()) < 1e-4);
        }
        assert!(lamp.flame().is_none());
    }
}
