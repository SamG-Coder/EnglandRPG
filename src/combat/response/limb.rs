//! How much still holds across each limb. A cut is judged against the whole
//! section of the fitted body at that height. Several cuts add up.
use super::super::anatomy::{Anatomy, Share};
use glam::{Vec2, Vec3};
use serde::Serialize;

const PELVIS: usize = 0;
const RIGHT: usize = 5;
const FINGERS: usize = 21;
const NECK: usize = 3;
/// The skull, the eyes and their lids.
pub(super) use crate::people::FACE as HEAD;
pub(in super::super) const LIMBS: usize = 11;

/// Side 0 is the sword arm and the leg below it.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(in super::super) enum Site {
    Neck,
    Arm(usize),
    Forearm(usize),
    Thigh(usize),
    Shin(usize),
    /// Palm, fingers and thumb.
    Hand(usize),
}

impl Site {
    pub fn at(joint: usize) -> Option<Self> {
        if joint == NECK {
            return Some(Self::Neck);
        }
        if (FINGERS..FINGERS + 30).contains(&joint) {
            return Some(Self::Hand((joint - FINGERS) / 15));
        }
        if !(RIGHT..RIGHT + 16).contains(&joint) {
            return None;
        }
        let side = (joint - RIGHT) / 8;
        match (joint - RIGHT) % 8 {
            1 => Some(Self::Arm(side)),
            2 => Some(Self::Forearm(side)),
            3 => Some(Self::Hand(side)),
            4 => Some(Self::Thigh(side)),
            5.. => Some(Self::Shin(side)),
            _ => None,
        }
    }

    /// The part that a cut entered. The pelvis also moves the inside of both
    /// thighs, which are legs all the same.
    pub fn entered(joint: usize, entry: Vec3, anatomy: &Anatomy) -> Option<Self> {
        let leg = joint == PELVIS && entry.z < anatomy.hip - 0.05;
        Self::at(joint).or(leg.then(|| Self::Thigh(usize::from(entry.x > 0.))))
    }

    /// The joint whose bone a cut here went through, if `entered` is the one
    /// that the edge met first.
    pub fn joint(self, entered: usize) -> usize {
        match self {
            Self::Thigh(i) => RIGHT + 8 * i + 4,
            _ => entered,
        }
    }

    /// The side it is on, for a sum over one half of the body.
    pub fn side(self) -> f32 {
        match self {
            Self::Neck => 0.,
            Self::Arm(i) | Self::Forearm(i) | Self::Hand(i) | Self::Thigh(i) | Self::Shin(i) => {
                if i == 0 { -1. } else { 1. }
            }
        }
    }

    /// Share of the bone here that can go before the rest snaps. A shaft cut
    /// more than a third of the way in keeps about a quarter of its strength,
    /// and hard work alone takes that much. Where several bones lie side by
    /// side, the sound ones hold the others.
    fn spare(self) -> f32 {
        match self {
            Self::Arm(_) | Self::Thigh(_) | Self::Shin(_) => 0.36,
            Self::Neck | Self::Forearm(_) | Self::Hand(_) => 0.55,
        }
    }

    /// How far its bone leans in the bind pose, in metres away from the
    /// middle and back for every metre up. Taken from both fitted men.
    fn lean(self) -> Vec2 {
        let (out, back) = match self {
            Self::Neck => (0., -0.25),
            Self::Arm(_) => (-0.16, -0.10),
            Self::Forearm(_) => (-0.27, 0.20),
            Self::Hand(_) => (0.06, 0.18),
            Self::Thigh(_) => (0.135, -0.043),
            Self::Shin(_) => (-0.01, -0.038),
        };
        Vec2::new(out * self.side(), back)
    }

    pub fn index(self) -> usize {
        match self {
            Self::Neck => 0,
            Self::Arm(i) => 1 + i,
            Self::Forearm(i) => 3 + i,
            Self::Thigh(i) => 5 + i,
            Self::Shin(i) => 7 + i,
            Self::Hand(i) => 9 + i,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Neck => "neck",
            Self::Arm(_) => "arm",
            Self::Forearm(_) => "forearm",
            Self::Thigh(_) => "thigh",
            Self::Shin(_) => "shin",
            Self::Hand(_) => "hand",
        }
    }

    /// Joints that carry this part, those past it and those it hangs from.
    fn chain(self) -> [Vec<usize>; 3] {
        let k = |side: usize, bone: usize| RIGHT + 8 * side + bone;
        let fingers = |side: usize| FINGERS + 15 * side..FINGERS + 15 * (side + 1);
        match self {
            Self::Neck => [vec![NECK], HEAD.to_vec(), vec![2]],
            Self::Arm(i) => [
                vec![k(i, 0), k(i, 1)],
                [k(i, 2), k(i, 3)].into_iter().chain(fingers(i)).collect(),
                vec![2],
            ],
            Self::Forearm(i) => [
                vec![k(i, 0), k(i, 1), k(i, 2), k(i, 3)],
                fingers(i).collect(),
                vec![2],
            ],
            Self::Hand(i) => [vec![k(i, 2), k(i, 3)], fingers(i).collect(), vec![k(i, 1)]],
            Self::Thigh(i) => [vec![k(i, 4)], vec![k(i, 5), k(i, 6), k(i, 7)], vec![PELVIS]],
            Self::Shin(i) => [vec![k(i, 4), k(i, 5)], vec![k(i, 6), k(i, 7)], vec![PELVIS]],
        }
    }

    /// Where to measure a cut that went in at `height`. The bones taper off
    /// towards the top of the shoulder and the fingertips. A cut there only
    /// takes the end, and counts against the full section beside it.
    fn level(self, height: f32, anatomy: &Anatomy) -> f32 {
        const END: f32 = 0.045;
        let [low, high] = anatomy.span(&self.across());
        match self {
            Self::Arm(_) => height.min(high - END),
            Self::Hand(_) => height.max(low + END),
            _ => height,
        }
    }

    /// Joints whose cells make up the section where the cut went in.
    fn across(self) -> Vec<usize> {
        let [own, beyond, _] = self.chain();
        match self {
            Self::Arm(_) => own[1..].to_vec(),
            Self::Forearm(_) => own[2..].iter().copied().chain(beyond).collect(),
            Self::Shin(_) => own[1..].iter().copied().chain(beyond).collect(),
            Self::Hand(_) => own.into_iter().chain(beyond).collect(),
            Self::Thigh(_) => vec![own[0], PELVIS],
            Self::Neck => own,
        }
    }
}

/// Shares cut through at the worst place, from nothing to one.
#[derive(Default, Debug, Clone, Copy, PartialEq, Serialize)]
pub(in super::super) struct Limb {
    pub muscle: f32,
    pub bone: f32,
    /// What was left of the bone has snapped.
    pub broken: bool,
    /// Nothing holds it any more.
    pub off: bool,
}

impl Limb {
    /// Strength left when losing every muscle here would cost `share` of it.
    pub fn strength(self, share: f32) -> f32 {
        if self.off {
            0.
        } else if self.broken {
            0.04
        } else {
            1. - share * self.muscle
        }
    }

    pub(in super::super) fn cut(&mut self, site: Site, height: f32, anatomy: &Anatomy) {
        if self.off {
            return;
        }
        let side = site.side();
        let across = site.across();
        let part = Share {
            joints: &across,
            side,
        };
        let level = site.level(height, anatomy);
        let [whole, parted] = anatomy.section(level, part, site.lean());
        let share = |a: f32, b: f32| if b > 0. { a / b } else { 0. };
        let bone = share(parted.bone, whole.bone);
        // What moves a finger lies further up. A finger cut to the bone has
        // lost its tendons.
        let bare = site == Site::Hand(usize::from(side > 0.)) && whole.muscle < 2e-4;
        let muscle = if bare {
            bone
        } else {
            share(parted.muscle, whole.muscle)
        };
        self.muscle = self.muscle.max(muscle);
        self.bone = self.bone.max(bone);
        self.broken |= self.bone > site.spare();
        // The last shreds of skin and muscle cannot carry the weight. An arm
        // may still touch the chest below the cut, which holds nothing.
        self.off = self.bone > 0.97 && self.muscle > 0.93;
        if !self.off && self.bone > 0.85 && self.muscle > 0.75 {
            let [own, beyond, toward] = site.chain();
            // A slanting cut rises no further than this above its middle.
            let top = if toward == [PELVIS] {
                height + 0.08
            } else {
                0.
            };
            let own = Share { joints: &own, side };
            self.off = !anatomy.joined(&beyond, own, &toward, top);
        }
    }
}
