//! Fictional, dimensionless injury and recovery rules. All integration
//! uses simulation time. A grazing impact, accumulating loss and an
//! immediate collapse are distinct outcomes, independent of the HUD.
use super::anatomy::Hit;
use crate::people::Guard;
use glam::{Quat, Vec3};

#[derive(Default, Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum State {
    #[default]
    Standing,
    Fallen,
    Catastrophic,
    BledOut,
}

#[derive(Default)]
pub(super) struct Response {
    pub state: State,
    pub shock: f32,
    pub lost: f32,
    pub flow: f32,
    pub impact: Vec3,
    /// Joint of the last blow.
    joint: usize,
    pub stagger: f32,
    onset: f32,
    pub wounds: u32,
}

impl Response {
    pub fn hit(&mut self, hit: Hit) {
        if self.down() || hit.energy == 0. {
            return;
        }
        self.stagger = (0.12 + hit.energy * 0.33).min(0.46);
        self.onset = 0.;
        self.impact = hit.velocity.normalize_or_zero() * hit.energy;
        self.joint = hit.joint;
        self.shock += hit.shock();
        if hit.cuts() {
            self.wounds += 1;
            self.flow = (self.flow + 0.124 * hit.loss()).min(0.30);
        }
        if self.shock >= 1. {
            self.state = State::Catastrophic;
        }
    }

    /// The last blow went to the neck or the head.
    pub fn head(&self) -> bool {
        matches!(self.joint, 3 | 4)
    }

    pub fn down(&self) -> bool {
        self.state != State::Standing
    }

    pub fn advance(&mut self, dt: f32) {
        self.onset = (self.onset + dt * 13.).min(1.);
        self.stagger = (self.stagger - dt).max(0.);
        if matches!(self.state, State::Catastrophic | State::BledOut) {
            return;
        }
        self.lost = (self.lost + self.flow * dt).min(1.);
        // Small cuts slow down. Sustained loss can still end the fight,
        // including after both weapons have stopped moving.
        self.flow = (self.flow - 0.00046 * dt).max(0.);
        self.shock = (self.shock - 0.023 * dt).max(0.);
        if self.lost >= 1. {
            self.state = State::BledOut;
        }
    }

    pub fn capacity(&self) -> f32 {
        (1. - 0.24 * self.shock - 0.54 * self.lost).clamp(0.24, 1.)
    }

    pub fn react(&self, pose: &mut Guard, facing: Quat) {
        let jolt = (self.stagger * 3.3).min(1.) * self.onset * self.onset * (3. - 2. * self.onset);
        let v = facing.conjugate() * self.impact * jolt;
        pose.grip.z -= 0.24 * jolt + 0.12 * self.lost;
        pose.turn -= 0.41 * v.x;
        pose.bank += 0.24 * v.x;
        pose.lean += -0.25 * v.y + 0.17 * self.lost;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn impact(power: f32, layers: u8) -> Hit {
        Hit {
            joint: 2,
            point: Vec3::ZERO,
            rest: Vec3::ZERO,
            entry: Vec3::ZERO,
            along: 0.5,
            velocity: Vec3::Y,
            fraction: 0.4,
            energy: power,
            layers,
            spine: Vec3::Z,
            inward: Vec3::Y,
            depth: 0.,
            through: Default::default(),
        }
    }
    #[test]
    fn three_different_outcomes() {
        let mut near = Response::default();
        near.hit(impact(0., 2));
        near.advance(600.);
        assert!(!near.down() && near.wounds == 0 && near.lost == 0.);
        let mut one = Response::default();
        one.hit(impact(0.8, 1 | 8 | 32));
        assert!(!one.down());
        for _ in 0..2400 {
            one.advance(1. / 120.);
        }
        assert_eq!(one.state, State::BledOut);
        let mut heavy = Response::default();
        heavy.hit(impact(1.1, 1 | 16));
        assert_eq!(heavy.state, State::Catastrophic);
        assert_eq!(heavy.lost, 0.);
    }
}
