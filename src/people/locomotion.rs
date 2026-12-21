//! Third-person locomotion consumes the displacement the world allowed.
//! The controller never pushes its own predictions back into collision.
mod contacts;
mod posture;

#[cfg(test)]
mod tests;

use super::{Frame, Rigid, Walk, ramp, skeleton::*, stride::side};
use contacts::{Foot, Pace};
use glam::{Quat, Vec2, Vec3};
use std::f32::consts::{PI, TAU};

pub(crate) struct Motion {
    pub frame: Frame,
    /// Anatomical side, left 0 and right 1. At most one impact per draw.
    pub landing: Option<usize>,
}

pub(crate) struct Locomotion {
    centre: Vec3,
    yaw: f32,
    bearing: Option<f32>,
    turn: f32,
    elapsed: f64,
    feet: Option<[Foot; 2]>,
    gait: Pace,
    height: f32,
    rise: f32,
}

fn wrap(angle: f32) -> f32 {
    (angle + PI).rem_euclid(TAU) - PI
}

fn gain(dt: f32, rate: f32) -> f32 {
    1. - (-dt * rate).exp()
}

impl Locomotion {
    /// Ground position under the pelvis, world yaw about Z. Forward is -Y.
    pub(crate) fn new(feet: Vec3, yaw: f32) -> Self {
        Self {
            centre: feet,
            yaw,
            bearing: None,
            turn: 0.,
            elapsed: 0.,
            feet: None,
            gait: Pace::default(),
            height: 0.,
            rise: 0.,
        }
    }

    /// Discard world-space support on a camera cut. The clock must advance
    /// enough for dependent cloth to discard the old motion as well.
    pub(crate) fn reset(&mut self, feet: Vec3, yaw: f32) {
        let elapsed = self.elapsed;
        *self = Self::new(feet, yaw);
        self.elapsed = elapsed + 0.25;
    }

    pub(crate) fn step(
        &mut self,
        rig: &Walk,
        feet: Vec3,
        dt: f32,
        ground: impl Fn(Vec2) -> f32,
    ) -> Motion {
        let mut landing = None;
        let span = feet - self.centre;
        let teleport =
            !dt.is_finite() || !(0.0..=0.25).contains(&dt) || span.length() > dt * 6. + 0.25;
        if teleport {
            self.reset(feet, self.yaw);
        }
        if self.feet.is_none() {
            if dt == 0. {
                self.centre = feet;
            }
            self.feet = Some(std::array::from_fn(|i| {
                Foot::planted(
                    i,
                    self.centre.truncate(),
                    self.yaw,
                    self.gait.guard,
                    &ground,
                )
            }));
            self.height = self.centre.z - rig.sole_z;
            self.balance(rig, 0.);
        }
        if dt > 0. && !teleport {
            // Keep impact timing and turn response independent of the display rate.
            let n = ((dt * 120. - 1e-5).ceil() as u32).max(1);
            let h = dt / n as f32;
            let velocity = span.truncate() / dt;
            let start = self.centre;
            for tick in 1..=n {
                self.centre = start.lerp(feet, tick as f32 / n as f32);
                self.elapsed += f64::from(h);
                self.steer(velocity, h);
                let contacts = self.feet.as_mut().unwrap();
                let impact = self.gait.advance(
                    contacts,
                    self.centre.truncate(),
                    self.yaw,
                    velocity,
                    h,
                    &ground,
                );
                // Limb 0 lies on -X, the wearer's right when looking along -Y.
                if let Some(i) = impact {
                    landing = Some(1 - i);
                }
                self.balance(rig, h);
            }
        }
        Motion {
            frame: self.pose(rig),
            landing,
        }
    }

    /// A combat stance turns into the camera bearing and can step sideways
    /// or retreat. Ground contacts still determine when either foot lifts.
    pub(crate) fn face(&mut self, direction: Vec2) {
        if direction.length_squared() > 1e-6 {
            self.bearing = Some(direction.x.atan2(-direction.y));
            self.gait.guard = true;
        }
    }

    fn steer(&mut self, velocity: Vec2, dt: f32) {
        if self.bearing.is_none() && velocity.length_squared() < 0.0001 {
            self.turn *= 1. - gain(dt, 16.);
            return;
        }
        let target = self
            .bearing
            .unwrap_or_else(|| velocity.x.atan2(-velocity.y));
        let delta = wrap(target - self.yaw);
        let speed = (delta * 14.).clamp(-8.4, 8.4);
        self.turn += (speed - self.turn) * gain(dt, 38.);
        let advance = (self.turn * dt).clamp(-delta.abs(), delta.abs());
        self.yaw = wrap(self.yaw + advance);
    }

    fn pelvis(&self, rig: &Walk) -> (Vec3, Rigid) {
        let g = &self.gait;
        let hip = Vec3::Z * (0.876 + 0.696 * rig.stature);
        let yaw = (0.094 + 0.023 * g.run) * g.swing;
        let roll = -0.040 * g.shift;
        let pelvis = Rigid::about(
            hip,
            Quat::from_rotation_z(yaw) * Quat::from_rotation_y(roll),
        );
        let sway = (0.030 - 0.014 * g.run) * g.shift;
        let centre = self.centre + Vec2::from_angle(self.yaw).extend(0.) * sway;
        (centre, pelvis)
    }

    fn balance(&mut self, rig: &Walk, dt: f32) {
        let (centre, pelvis) = self.pelvis(rig);
        let g = &self.gait;
        let angle = PI * g.phase;
        let walk = -0.010 - 0.046 * (angle + 0.04).cos().powi(2);
        let run = -0.022 - 0.062 * (angle + 1.09).sin().powi(2);
        let standing = centre.z - rig.sole_z;
        let flex = if g.guard { (1. - g.amount) * 0.061 } else { 0. };
        let target = standing - flex + g.amount * (walk + g.run * (run - walk) - 0.244 * g.grade);
        let inverse = Quat::from_rotation_z(-self.yaw);
        let mut limit = standing + 0.10;
        for (i, foot) in self.feet.as_ref().unwrap().iter().enumerate() {
            let sole = foot.local(centre, inverse, rig.sole_z);
            let leg = Leg::new(side(i), rig.stature);
            limit = limit.min(centre.z + leg.limit(pelvis, sole.foot));
        }
        // A damped centre of mass can follow terrain without following every
        // little rut. Never ask either leg to extend past its two-link reach.
        let cap = limit - 0.006 * g.amount;
        let blend = (g.amount * 0.018 - (target - cap).abs()).max(0.);
        let goal = target.min(cap) - blend * blend / 0.072;
        if dt == 0. {
            self.height = goal;
        } else {
            let rate = 35. + 13. * g.run;
            let lag = self.height - goal;
            let b = self.rise + rate * lag;
            let decay = (-dt * rate).exp();
            let z = goal + (lag + dt * b) * decay;
            self.rise = (self.rise - rate * b * dt) * decay;
            self.height = z.min(cap);
            if z > cap {
                self.rise = self.rise.min(0.);
            }
        }
    }

    fn pose(&self, rig: &Walk) -> Frame {
        let (mut root, pelvis) = self.pelvis(rig);
        root.z = self.height;
        let facing = Quat::from_rotation_z(self.yaw);
        let mut joints = [Rigid::ID; JOINTS];
        joints[PELVIS] = pelvis;
        for (i, foot) in self.feet.as_ref().unwrap().iter().enumerate() {
            let sole = foot.local(root, facing.conjugate(), rig.sole_z);
            let leg = &mut joints[limb(i)..];
            leg[FOOT] = sole.foot;
            leg[TOE] = sole.toe;
            Leg::new(side(i), rig.stature).solve(pelvis, leg);
        }
        let time = self.elapsed as f32;
        self.upper_body(rig, &mut joints, time);
        Frame {
            time,
            root,
            facing: Some(facing),
            joints,
        }
    }
}
