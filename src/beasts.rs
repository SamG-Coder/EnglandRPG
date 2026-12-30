//! A horse as the engine knows him: his joints, the places on him that others
//! ask for, and how a pose becomes a frame for the card. tools/beasts shapes
//! him from the same file, so a joint is the same one in both.
//!
//! He looks along -Y, his left is +X, and the origin lies on the ground below
//! the middle between his fore and his hind hooves.
use crate::people::{Frame, JOINTS, Rigid};
use anyhow::{Context, Result, ensure};
use glam::{Quat, Vec3};
use serde::Deserialize;
use std::f32::consts::FRAC_1_SQRT_2;

mod gait;
pub(crate) mod rein;
pub(crate) mod stand;
pub(crate) mod stride;

const PONY: &str = include_str!("../assets/life/beasts/pony.json");

pub(crate) const TRUNK: usize = 0;
pub(crate) const CROUP: usize = 1;
/// Three joints from the breast up. The head comes after them.
pub(crate) const NECK: usize = 2;
pub(crate) const HEAD: usize = 5;
pub(crate) const MUZZLE: usize = 7;
/// The right one, then the left one.
pub(crate) const EAR: usize = 9;
/// The upper and the lower one of the right eye, then those of the left.
pub(crate) const LID: usize = 13;
/// Six joints from the rump to the tips of the hair.
pub(crate) const TAIL: usize = 17;
pub(crate) const BELLY: usize = 23;
/// One for each joint of the neck. The forelock comes after them.
pub(crate) const MANE: usize = 24;
pub(crate) const FORELOCK: usize = 27;
pub(crate) const COUNT: usize = 52;

/// The joints of a fore limb, from `limb(left, false)` on.
pub(crate) const SHOULDER: usize = 1;
pub(crate) const ELBOW: usize = 2;
pub(crate) const KNEE: usize = 3;
/// The joints of a hind limb, from `limb(left, true)` on.
pub(crate) const HIP: usize = 0;
pub(crate) const STIFLE: usize = 1;
pub(crate) const HOCK: usize = 2;

/// The first joint of a limb: the blade of a fore one, the hip of a hind one.
pub(crate) const fn limb(left: bool, hind: bool) -> usize {
    28 + 11 * left as usize + 6 * hind as usize
}

/// The joint above the pastern. The coffin joint in the hoof comes next.
pub(crate) const fn fetlock(left: bool, hind: bool) -> usize {
    limb(left, hind) + 4 - hind as usize
}

/// The card keeps places in a box that is made for people. He lies in it on
/// his tail, and every joint sets him up again.
pub(crate) const STORED: Rigid = Rigid {
    rotation: Quat::from_xyzw(FRAC_1_SQRT_2, 0., 0., FRAC_1_SQRT_2),
    offset: Vec3::new(0., 0.7, 0.5),
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    version: u32,
    /// Metres from the ground to the withers.
    withers: f32,
    joints: Vec<Row>,
    points: Vec<Row>,
}

/// A joint, or a place that goes with one.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    name: String,
    /// The joint that carries it.
    by: Option<String>,
    at: [f32; 3],
    /// What a whole turn is of a lid or an ear: its axis with the degrees.
    #[serde(default)]
    turn: [f32; 3],
    /// So many metres from its root a hair goes with this joint alone, and
    /// nearer to it in proportion.
    #[serde(default)]
    hair: f32,
}

/// How far each joint is turned about its place, and moved, from where it is
/// when he stands square. Its carrier takes it along.
#[derive(Clone, Debug)]
pub(crate) struct Pose {
    pub turn: [Quat; COUNT],
    pub shift: [Vec3; COUNT],
}

impl Default for Pose {
    fn default() -> Self {
        Self {
            turn: [Quat::IDENTITY; COUNT],
            shift: [Vec3::ZERO; COUNT],
        }
    }
}

impl Pose {
    /// Turn a joint further, by degrees about X, then Y, then Z.
    pub(crate) fn bend(&mut self, joint: usize, degrees: [f32; 3]) {
        let [x, y, z] = degrees.map(f32::to_radians);
        let more = Quat::from_euler(glam::EulerRot::ZYX, z, y, x);
        self.turn[joint] = (more * self.turn[joint]).normalize();
    }
}

fn about(at: Vec3, turn: Quat, shift: Vec3) -> Rigid {
    Rigid {
        rotation: turn,
        offset: at + shift - turn * at,
    }
}

/// Where his joints are, for a horse of one size.
#[derive(Debug)]
pub(crate) struct Build {
    names: Vec<String>,
    by: [Option<usize>; COUNT],
    at: [Vec3; COUNT],
    whole: [Vec3; COUNT],
    hair: [f32; COUNT],
    points: Vec<(String, usize, Vec3)>,
    /// Metres from the ground to the withers.
    pub withers: f32,
}

impl Build {
    /// The same horse, so many times as large.
    pub(crate) fn pony(size: f32) -> Result<Self> {
        let file: File = serde_json::from_str(PONY).context("reading the joints of a horse")?;
        ensure!(
            file.version == 1 && file.joints.len() == COUNT,
            "a horse has {COUNT} joints"
        );
        ensure!((0.8..=1.3).contains(&size), "no horse is of that size");
        let names: Vec<_> = file.joints.iter().map(|j| j.name.clone()).collect();
        let carrier = |row: &Row, before: usize| {
            let by = row.by.as_ref()?;
            Some(names[..before].iter().position(|name| name == by))
        };
        let mut it = Self {
            by: [None; COUNT],
            at: [Vec3::ZERO; COUNT],
            whole: [Vec3::ZERO; COUNT],
            hair: [0.; COUNT],
            points: vec![],
            withers: size * file.withers,
            names: vec![],
        };
        for (i, row) in file.joints.iter().enumerate() {
            let by = carrier(row, i).map(|by| by.context("a joint comes after its carrier"));
            it.by[i] = by.transpose()?;
            it.at[i] = size * Vec3::from(row.at);
            it.whole[i] = row.turn.into();
            it.hair[i] = size * row.hair;
        }
        for row in file.points {
            let by = carrier(&row, COUNT)
                .flatten()
                .context("a point without a joint")?;
            it.points.push((row.name, by, size * Vec3::from(row.at)));
        }
        it.names = names;
        Ok(it)
    }

    /// The number of a joint, by its name in the file.
    pub(crate) fn joint(&self, name: &str) -> Option<usize> {
        self.names.iter().position(|it| it == name)
    }

    /// Turn a lid or an ear by a share of its whole turn.
    pub(crate) fn turn(&self, pose: &mut Pose, joint: usize, share: f32) {
        let by = self.whole[joint] * share.to_radians();
        pose.turn[joint] = (Quat::from_scaled_axis(by) * pose.turn[joint]).normalize();
    }

    /// Let mane and forelock hang down again, however he holds his neck and his
    /// head. It comes after their turns.
    pub(crate) fn hang(&self, pose: &mut Pose) {
        let face = (self.at[MUZZLE] - self.at[HEAD]).normalize();
        for joint in MANE..=FORELOCK {
            let by = self.by[joint].map_or(Quat::IDENTITY, |by| self.place(pose, by).rotation);
            let down = by.conjugate() * Vec3::NEG_Z;
            // The forelock lies on the face until that leans over.
            let (was, is) = match joint {
                FORELOCK if down.dot(face.cross(Vec3::X)) < 0. => (face, face),
                FORELOCK => (face, down),
                _ => (Vec3::NEG_Z, down),
            };
            // All hairs turn about their own roots if their tips move by the
            // same way, because the joint carries more of a hair the longer it is.
            let way = self.hair[joint] * (is - was);
            pose.shift[joint] += Vec3::new(0., way.y, way.z);
        }
    }

    fn own(&self, pose: &Pose, joint: usize) -> Rigid {
        about(self.at[joint], pose.turn[joint], pose.shift[joint])
    }

    /// Where a joint has gone from the square stance, as seen from himself.
    pub(crate) fn place(&self, pose: &Pose, joint: usize) -> Rigid {
        let own = self.own(pose, joint);
        self.by[joint].map_or(own, |by| self.place(pose, by).then(own))
    }

    /// The pose for the card. He stands with his origin at `root` and is turned
    /// by `facing`. Nothing is done for a frame whose time has not changed.
    pub(crate) fn frame(&self, pose: &Pose, root: Vec3, facing: Quat, time: f32) -> Frame {
        let mut joints = [Rigid::ID; JOINTS];
        for i in 0..COUNT {
            let own = self.own(pose, i);
            joints[i] = self.by[i].map_or(own, |by| joints[by].then(own));
        }
        let back = STORED.undo();
        joints[..COUNT].iter_mut().for_each(|j| *j = j.then(back));
        Frame {
            time,
            root,
            facing: Some(facing),
            joints,
            press: None,
            bath: None,
            again: false,
        }
    }

    /// Out of sight below the ground, until somebody puts him somewhere.
    pub(crate) fn waits(&self) -> Frame {
        self.frame(&Pose::default(), Vec3::NEG_Z * 16., Quat::IDENTITY, 0.)
    }

    /// Where a joint has gone in the world. It takes a place of the square
    /// stance to the one it has now, and whatever hangs on the joint with it.
    pub(crate) fn carries(frame: &Frame, joint: usize) -> Rigid {
        frame.joint(joint).then(STORED)
    }

    /// A named place on him in the world, such as "seat" or "bit-left".
    pub(crate) fn point(&self, frame: &Frame, name: &str) -> Option<Vec3> {
        let (_, joint, at) = self.points.iter().find(|it| it.0 == name)?;
        Some(Self::carries(frame, *joint).point(*at))
    }

    /// The same place in the square stance, as seen from himself.
    pub(crate) fn rest(&self, name: &str) -> Option<Vec3> {
        self.points.iter().find(|it| it.0 == name).map(|it| it.2)
    }

    /// Take a stirrup so far to a foot that lies in it. `foot` is the place of
    /// its sole on the tread and how it is turned, in the square stance. The
    /// strap goes to it from the saddle, drawn up or let down as he needs it.
    pub(crate) fn stirrup(&self, frame: &mut Frame, left: bool, foot: Rigid, share: f32) {
        let (joint, name) = [(50, "tread-right"), (51, "tread-left")][usize::from(left)];
        let Some(tread) = self.rest(name) else {
            return;
        };
        let top = self.at[joint];
        let [hangs, wants] = [tread, tread.lerp(foot.offset, share)].map(|p| (p - top).normalize());
        let ahead = foot.rotation * Vec3::NEG_Y;
        let turned = Quat::from_rotation_z(share * ahead.x.atan2(-ahead.y));
        let rotation = Quat::from_rotation_arc(hangs, wants) * turned;
        let own = Rigid {
            rotation,
            offset: tread.lerp(foot.offset, share) - rotation * tread,
        };
        frame.joints[joint] = frame.joints[TRUNK]
            .then(STORED)
            .then(own)
            .then(STORED.undo());
    }

    /// Put a hoof where `hoof` takes it from the square stance. The limb folds
    /// at the elbow, or at the stifle together with the hock, and turns at its
    /// top. A knee that is bent stays so, and so does the pastern in the hoof.
    pub(crate) fn plant(&self, pose: &mut Pose, left: bool, hind: bool, hoof: Rigid) {
        let first = limb(left, hind);
        // A stifle that bends takes the shank back, an elbow takes the arm forward.
        let (top, folds): (usize, &[(usize, f32)]) = if hind {
            (first + HIP, &[(first + STIFLE, 1.), (first + HOCK, -1.)])
        } else {
            (first + SHOULDER, &[(first + ELBOW, -1.)])
        };
        let ankle = fetlock(left, hind);
        let at = &self.at;
        let pastern = hoof.then(self.own(pose, ankle + 1).undo());
        let carrier = self.by[top].map_or(Rigid::ID, |by| self.place(pose, by));
        let way = pastern.point(at[ankle]) - carrier.point(at[top] + pose.shift[top]);
        let folded = |pose: &Pose, by: f32| {
            let mut pose = pose.clone();
            for &(joint, sign) in folds {
                pose.turn[joint] = Quat::from_rotation_x(sign * by) * pose.turn[joint];
            }
            pose
        };
        let end = |pose: &Pose| {
            let chain = (top + 1..ankle).fold(Rigid::ID, |c, j| c.then(self.own(pose, j)));
            (chain.point(at[ankle]) - at[top], chain.rotation)
        };
        let reach = |by: f32| end(&folded(pose, by)).0.length();
        // It is longest while it is straight. From there on it only gets shorter.
        let (mut low, mut high) = (-1.1, 0.9);
        for _ in 0..24 {
            let [a, b] = [0.382, 0.618].map(|s| low + (high - low) * s);
            if reach(a) > reach(b) {
                high = b;
            } else {
                low = a;
            }
        }
        high = low + 2.4;
        for _ in 0..24 {
            let middle = 0.5 * (low + high);
            if reach(middle) > way.length() {
                low = middle;
            } else {
                high = middle;
            }
        }
        *pose = folded(pose, low);
        let (leg, cannon) = end(pose);
        let from = (pose.turn[top] * leg).normalize_or(Vec3::NEG_Z);
        let to = (carrier.rotation.conjugate() * way).normalize_or(from);
        pose.turn[top] = (Quat::from_rotation_arc(from, to) * pose.turn[top]).normalize();
        let shank = carrier.rotation * pose.turn[top] * cannon;
        pose.turn[ankle] = (shank.conjugate() * pastern.rotation).normalize();
    }
}

#[cfg(test)]
mod tests;
