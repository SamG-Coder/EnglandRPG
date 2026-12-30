//! Where a patch of a body or a blade is now, and how that place moves.
use crate::people::{Frame, JOINTS, Rigid, Weights};
use glam::{Mat4, Quat, Vec3};

pub(super) const G: Vec3 = Vec3::new(0., 0., -9.80665);

/// The body in each room at one instant, blended in the same way as the
/// picture, up to the last room that anybody has had.
#[derive(Clone, Default)]
pub(super) struct Bodies {
    pub palettes: Vec<[[[f32; 4]; 2]; JOINTS]>,
    pub roots: Vec<Rigid>,
}

impl Bodies {
    /// Whoever has this room may be asked for from now on.
    pub fn reach(&mut self, room: usize) {
        let count = self.roots.len().max(room + 1);
        self.palettes.resize(count, [Rigid::ID.dual(); JOINTS]);
        self.roots.resize(count, Rigid::ID);
    }

    pub fn set(&mut self, actor: usize, frame: &Frame) {
        self.reach(actor);
        self.palettes[actor] = frame.joints.map(Rigid::dual);
        let root = frame.placement(false);
        self.roots[actor] = Rigid {
            rotation: Quat::from_mat4(&root).normalize(),
            offset: root.w_axis.truncate(),
        };
    }

    /// Too far above the soles for this point to lie on the ground.
    pub fn high(&self, actor: usize, at: Vec3) -> bool {
        at.z - self.roots[actor].offset.z > 0.5
    }

    pub fn place(&self, actor: usize, w: Weights) -> Rigid {
        let local = w.resolve(&self.palettes[actor]);
        let root = self.roots[actor];
        Rigid {
            rotation: root.rotation * local.rotation,
            offset: root.point(local.offset),
        }
    }
}

/// Gravity in the space of a moving patch, as a unit vector.
pub(super) fn down(place: Rigid) -> Vec3 {
    place.rotation.conjugate() * Vec3::NEG_Z
}

/// A blade with its first and second derivatives. Blood on it feels the
/// swing far more than its own weight.
#[derive(Clone, Copy)]
pub(super) struct Swing {
    pub place: Rigid,
    pub speed: Vec3,
    pub spin: Vec3,
    push: Vec3,
    twist: Vec3,
    known: u8,
}

impl Default for Swing {
    fn default() -> Self {
        Self {
            place: Rigid::ID,
            speed: Vec3::ZERO,
            spin: Vec3::ZERO,
            push: Vec3::ZERO,
            twist: Vec3::ZERO,
            known: 0,
        }
    }
}

impl Swing {
    pub fn follow(&mut self, now: Mat4, dt: f32) {
        let place = Rigid {
            rotation: Quat::from_mat4(&now).normalize(),
            offset: now.w_axis.truncate(),
        };
        if self.known > 0 {
            let speed = (place.offset - self.place.offset) / dt;
            let mut turn = place.rotation * self.place.rotation.conjugate();
            if turn.w < 0. {
                turn = -turn;
            }
            let spin = turn.xyz() * (2. / dt);
            if self.known > 1 {
                let ease = 1. - (-dt / 0.012).exp();
                self.push += ((speed - self.speed) / dt - self.push) * ease;
                self.twist += ((spin - self.spin) / dt - self.twist) * ease;
            }
            (self.speed, self.spin) = (speed, spin);
        }
        self.known = (self.known + 1).min(2);
        self.place = place;
    }

    /// Velocity of a point given in the space of the blade.
    pub fn velocity(&self, p: Vec3) -> Vec3 {
        self.speed + self.spin.cross(self.place.rotation * p)
    }

    /// Gravity less the motion of the surface, in the space of the blade.
    pub fn pull(&self, p: Vec3) -> Vec3 {
        let r = self.place.rotation * p;
        let a = self.push + self.twist.cross(r) + self.spin.cross(self.spin.cross(r));
        self.place.rotation.conjugate() * (G - a.clamp_length_max(400.))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn blood_on_a_steady_swing_feels_the_turn_and_its_weight() {
        let mut swing = Swing::default();
        for i in 0..60 {
            let angle = i as f32 / 120. * 6.;
            swing.follow(Mat4::from_rotation_y(angle), 1. / 120.);
        }
        let tip = Vec3::new(0., 0., 0.7);
        let v = swing.velocity(tip);
        assert!((v.length() - 4.2).abs() < 0.05, "{v}");
        let world = swing.place.rotation * swing.pull(tip);
        let out = world - G;
        let away = swing.place.rotation * Vec3::Z;
        assert!((out.dot(away) - 6. * 6. * 0.7).abs() < 0.6, "{out}");
        assert!(out.reject_from(away).length() < 1.5);
    }
}
