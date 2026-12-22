//! Eyelids of a fitted head. They turn about the centre of each eye.
use super::{Rigid, Walk, skeleton::*, stride::side};
use glam::{Quat, Vec3};

/// Turn of a fully weighted upper and lower lid that brings them together,
/// in radians about the eye. The largest fitted opening needs a little less.
const SHUT: [f32; 2] = [0.60, 0.11];

impl Walk {
    /// Between the eyes in the bind pose.
    pub(super) fn bridge(&self) -> Vec3 {
        Vec3::new(0., -0.095, 1.600 + self.stature)
    }

    /// Centre of an eye in the bind pose.
    pub(super) fn eye(&self, i: usize) -> Vec3 {
        self.bridge() + Vec3::X * (0.0317 * side(i))
    }
}

/// Put the lids where the head and both eyes already are, 0 open to 1 shut.
/// Whatever moves the head has to do this last, or the lids stay behind.
pub(super) fn settle(j: &mut [Rigid; JOINTS], eyes: [Vec3; 2], shut: f32) {
    let shut = shut.clamp(0., 1.);
    let head = j[HEAD];
    for (i, eye) in eyes.into_iter().enumerate() {
        // The upper lid rides on the eye. The lower one mostly stays.
        let ray = head.rotation.conjugate() * j[EYE + i].rotation * Vec3::NEG_Y;
        let upper = -0.80 * ray.z * (1. - shut) + SHUT[0] * shut;
        let lower = -0.35 * ray.z * (1. - shut) - SHUT[1] * shut;
        j[LID + i] = head.child(eye, Quat::from_rotation_x(upper));
        j[LID + 2 + i] = head.child(eye, Quat::from_rotation_x(lower));
    }
}

#[cfg(test)]
mod tests;
