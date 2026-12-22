//! Local, metre-scale joint poses shared by the interactive and replay paths.
//! A footfall is a patch on the ground, never a recorded joint trajectory.
mod binding;
pub(crate) mod cloth;
mod digits;
pub(crate) use digits::grip_bends;
mod fall;
pub(crate) use fall::Fall;
mod gaze;
mod locomotion;
mod skeleton;
mod stance;
mod stride;
pub(crate) use stance::{Sole, Stance};
pub(crate) mod sword;
pub(crate) use sword::{Guard, WeaponArm};

pub(crate) use binding::{Region, Weights, weights};
pub(crate) use locomotion::Locomotion;
pub(crate) use skeleton::{Frame, JOINTS};
/// Numbers of the bones that carry a body, as wounds name them.
pub(crate) mod joint {
    pub(crate) use super::skeleton::{ARM, FACE, FOOT, HAND, HEAD, NECK, THIGH, TOE, finger, limb};
}
pub(crate) use stride::Walk;

use glam::{Mat4, Quat, Vec3};

#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Rigid {
    pub rotation: Quat,
    pub offset: Vec3,
}

impl Rigid {
    pub(crate) fn dual(self) -> [[f32; 4]; 2] {
        let d = Quat::from_xyzw(self.offset.x, self.offset.y, self.offset.z, 0.) * self.rotation;
        [self.rotation.to_array(), (d * 0.5).to_array()]
    }

    pub const ID: Self = Self {
        rotation: Quat::IDENTITY,
        offset: Vec3::ZERO,
    };

    fn about(pivot: Vec3, rotation: Quat) -> Self {
        Self {
            rotation,
            offset: pivot - rotation * pivot,
        }
    }

    fn child(self, pivot: Vec3, rotation: Quat) -> Self {
        self.then(Self::about(pivot, rotation))
    }

    fn then(self, local: Self) -> Self {
        Self {
            rotation: (self.rotation * local.rotation).normalize(),
            offset: self.point(local.offset),
        }
    }

    pub(crate) fn point(self, p: Vec3) -> Vec3 {
        self.rotation * p + self.offset
    }

    pub(crate) fn matrix(self) -> Mat4 {
        Mat4::from_rotation_translation(self.rotation, self.offset)
    }
}

fn ramp(a: f32, b: f32, t: f32) -> f32 {
    let t = ((t - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// A source vertex must have exactly one deformation owner. Ranges refer
/// to the immutable global mesh, before the storage-buffer prefix split.
pub(crate) struct Piece {
    pub range: std::ops::Range<u32>,
    pub region: Region,
    pub cloth: Option<cloth::Pattern>,
}

pub(crate) struct Actor {
    pub walk: std::sync::Arc<Walk>,
    pub pieces: Vec<Piece>,
    pub rotation: Quat,
    pub spare: Option<Spare>,
}

/// Room in the shared buffers for the surfaces that a wound adds.
#[derive(Clone, Debug)]
pub(crate) struct Spare {
    pub vertices: std::ops::Range<u32>,
    pub parts: std::ops::Range<usize>,
}

#[cfg(test)]
mod tests;
