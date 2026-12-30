//! Local, metre-scale joint poses shared by the interactive and replay paths.
//! A footfall is a patch on the ground, never a recorded joint trajectory.
mod aloft;
pub(crate) use aloft::{Grasp, LeftArm};
mod bare;
pub(crate) use bare::Bare;
mod binding;
pub(crate) mod board;
mod bound;
pub(crate) use bound::{BEFORE, BEHIND, Block, Board, Held};
mod carry;
pub(crate) use carry::Hold;
pub(crate) mod cloth;
mod curve;
pub(crate) use curve::Curve;
mod digits;
pub(crate) use digits::grip_bends;
pub(crate) mod eat;
pub(crate) use eat::{Eating, Food, Served};
mod fall;
mod fists;
pub(crate) use fall::{Cause, Fall, Ground, Wall};
pub(crate) use fists::{Boxing, Swing};
mod gaze;
mod girdle;
pub(crate) mod landmarks;
pub(crate) mod lids;
mod life;
mod locomotion;
pub(crate) mod mouth;
mod record;
pub use record::Recorded;
mod rest;
pub(crate) use rest::{Posture, Press, Seat, check_seats, seats};
pub(crate) mod ride;
mod shoulders;
pub(crate) use shoulders::{NUMBER_ROWS, Rule, Shoulders};
mod skeleton;
pub(crate) mod speech;
mod stance;
mod stride;
pub(crate) mod stroke;
pub(crate) use stance::{Sole, Stance};
mod plea;
mod poise;
pub(crate) use poise::Strain;
mod swim;
pub(crate) use swim::Swims;
pub(crate) mod sword;
pub(crate) use sword::{Guard, WeaponArm};
pub(crate) mod under;
pub(crate) mod work;

pub(crate) use binding::{Region, Weights, weights};
pub(crate) use locomotion::{Locomotion, Motion, treads};
pub(crate) use skeleton::{FACE, Frame, JOINTS};
/// One bit for everybody in a scene, people and horses.
pub(crate) type Crew = u128;
/// Numbers of the bones that carry a body, as wounds name them.
pub(crate) mod joint {
    pub(crate) use super::skeleton::{
        ARM, CHEST, FACE, FOOT, FOREARM, HAND, HEAD, NECK, PELVIS, THIGH, TOE, WAIST, finger, limb,
    };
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

    pub(crate) fn moved(by: Vec3) -> Self {
        Self {
            offset: by,
            ..Self::ID
        }
    }

    fn about(pivot: Vec3, rotation: Quat) -> Self {
        Self {
            rotation,
            offset: pivot - rotation * pivot,
        }
    }

    fn child(self, pivot: Vec3, rotation: Quat) -> Self {
        self.then(Self::about(pivot, rotation))
    }

    pub(crate) fn then(self, local: Self) -> Self {
        Self {
            rotation: (self.rotation * local.rotation).normalize(),
            offset: self.point(local.offset),
        }
    }

    pub(crate) fn undo(self) -> Self {
        let rotation = self.rotation.conjugate();
        Self {
            rotation,
            offset: rotation * -self.offset,
        }
    }

    pub(crate) fn point(self, p: Vec3) -> Vec3 {
        self.rotation * p + self.offset
    }

    pub(crate) fn matrix(self) -> Mat4 {
        Mat4::from_rotation_translation(self.rotation, self.offset)
    }

    /// Follow the screw motion from one placement to the next. Offsets are
    /// measured from the feet, so blending them apart from the rotation
    /// would pull a fast hand off its forearm.
    pub(crate) fn between(self, end: Self, t: f32) -> Self {
        if self == end || t <= 0. {
            return self;
        }
        if t >= 1. {
            return end;
        }
        let [a, moved_a] = self.dual().map(Quat::from_array);
        let [b, moved_b] = end.dual().map(Quat::from_array);
        let sign = if a.dot(b) < 0. { -1. } else { 1. };
        let turn = a + (b * sign - a) * t;
        let moved = moved_a + (moved_b * sign - moved_a) * t;
        let scale = turn.length_recip();
        let rotation = turn * scale;
        Self {
            rotation,
            offset: (moved * (2. * scale) * rotation.conjugate()).xyz(),
        }
    }
}

fn ramp(a: f32, b: f32, t: f32) -> f32 {
    let t = ((t - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// When a part of somebody shows. Each of his fitted items has one bit, in
/// the order of his manifest.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) struct Wear {
    /// The item that it belongs to.
    pub item: u32,
    /// The items that lie over it and hide it.
    pub under: u32,
}

/// Beside the bits for what somebody wears: he is no longer in the picture.
pub(crate) const GONE: u32 = 1 << 31;

impl Wear {
    /// Whether it shows on a man who wears these items.
    pub(crate) fn shows(self, dress: u32) -> bool {
        dress & GONE == 0 && dress & self.item == self.item && dress & self.under == 0
    }
}

/// Vertices of a body that its file and the scene both keep side by side.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct Stretch {
    /// The first one in the file, and in the scene.
    pub from: u32,
    pub to: u32,
    pub count: u32,
}

/// A source vertex must have exactly one deformation owner. Ranges refer
/// to the immutable global mesh, before the storage-buffer prefix split.
pub(crate) struct Piece {
    pub range: std::ops::Range<u32>,
    pub wear: Wear,
    /// The items it was fitted over, if it closes in without them.
    pub over: u32,
    /// The items that lie over it and move by themselves. Under them it gives
    /// way a little.
    pub beneath: u32,
    /// The items that it was fitted round and that it closes in without, down
    /// to the skin: a belt that went over a shirt.
    pub round: Option<(under::Round, u32)>,
    /// The faces of its file that lie deep under all of them, in rising order.
    /// In the scene they follow the others, as a part of their own.
    pub deep: std::sync::Arc<[u32]>,
    pub region: Region,
    /// How much of each corner belongs to a sleeve, for Region::Sewn.
    pub sewn: Vec<f32>,
    /// So many corners in a row are one ring of mail and stay as they are to
    /// each other. A ring that followed an arm with one half would be drawn out
    /// to a thread.
    pub link: usize,
    pub cloth: Option<cloth::Pattern>,
    /// Points that move with the eyelids or the mouth.
    pub lids: lids::Overrides,
}

impl Piece {
    /// It is the skin of his body, over which he can wear something, or as
    /// close as that.
    pub fn has_skin(&self) -> bool {
        self.cloth.is_none() && (self.beneath != 0 || self.region == Region::Skin)
    }
}

pub(crate) struct Actor {
    pub walk: std::sync::Arc<Walk>,
    /// He walks on four legs (beasts.rs), and nobody asks for his `walk`.
    pub beast: Option<std::sync::Arc<crate::beasts::Build>>,
    pub pieces: Vec<Piece>,
    pub rotation: Quat,
    /// A blow meets the inside of him (`combat::anatomy`), so he can fight.
    pub fights: bool,
    /// A blade can open him as well. `Scene::rooms` has the place for what it
    /// bares. The light people of a crowd bleed, but nothing shows below their
    /// skin.
    pub flesh: bool,
    /// His fitted items by name, and which of them he wears at the start.
    pub items: Vec<String>,
    pub dress: u32,
    /// What shows of him instead when he is near, if he is one of a crowd.
    pub near: u32,
    /// How much farther his arms stand off for the sake of each item.
    pub wide: Vec<f32>,
    /// Where the loader has put the hairs of his body.
    pub strands: Vec<Stretch>,
    /// How his skin goes with his arms while nothing is worn over it, if he
    /// can take his shirt off.
    pub bare: Option<Bare>,
}

impl Actor {
    /// How much farther than in his rest pose his arms stand off while he
    /// wears these items.
    pub(crate) fn room(&self, dress: u32) -> f32 {
        room(&self.wide, dress)
    }
}

/// The widest of the items that he wears decides.
pub(crate) fn room(wide: &[f32], dress: u32) -> f32 {
    let worn = (wide.iter().enumerate()).filter(|(bit, _)| dress >> bit & 1 != 0);
    worn.map(|(_, wide)| *wide).fold(0., f32::max)
}

/// Room in the shared buffers for the surfaces that his wounds add.
#[derive(Clone, Debug)]
pub(crate) struct Spare {
    /// Numbers for new corners. See `scene::spare::LATER`.
    pub vertices: std::ops::Range<u32>,
    pub parts: std::ops::Range<usize>,
}

#[cfg(test)]
pub(crate) mod tests;
