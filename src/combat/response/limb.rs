//! How much still holds across each limb. A cut is judged against the whole
//! section of the fitted body at that height. Several cuts add up.
use super::super::anatomy::Anatomy;
use serde::Serialize;

const RIGHT: usize = 5;
const FINGERS: usize = 21;
const NECK: usize = 3;
/// Head and eyes.
pub(super) const HEAD: [usize; 3] = [4, 51, 52];
pub(in super::super) const LIMBS: usize = 9;

/// Side 0 is the sword arm and the leg below it.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(in super::super) enum Site {
    Neck,
    Arm(usize),
    Forearm(usize),
    Thigh(usize),
    Shin(usize),
}

impl Site {
    pub fn at(joint: usize) -> Option<Self> {
        if joint == NECK {
            return Some(Self::Neck);
        }
        if (FINGERS..FINGERS + 30).contains(&joint) {
            return Some(Self::Forearm((joint - FINGERS) / 15));
        }
        if !(RIGHT..RIGHT + 16).contains(&joint) {
            return None;
        }
        let side = (joint - RIGHT) / 8;
        match (joint - RIGHT) % 8 {
            1 => Some(Self::Arm(side)),
            2 | 3 => Some(Self::Forearm(side)),
            4 => Some(Self::Thigh(side)),
            5.. => Some(Self::Shin(side)),
            _ => None,
        }
    }

    pub fn index(self) -> usize {
        match self {
            Self::Neck => 0,
            Self::Arm(i) => 1 + i,
            Self::Forearm(i) => 3 + i,
            Self::Thigh(i) => 5 + i,
            Self::Shin(i) => 7 + i,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Neck => "neck",
            Self::Arm(_) => "arm",
            Self::Forearm(_) => "forearm",
            Self::Thigh(_) => "thigh",
            Self::Shin(_) => "shin",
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
            Self::Thigh(i) => [vec![k(i, 4)], vec![k(i, 5), k(i, 6), k(i, 7)], vec![0]],
            Self::Shin(i) => [vec![k(i, 4), k(i, 5)], vec![k(i, 6), k(i, 7)], vec![0]],
        }
    }

    /// Joints whose cells make up the section where the cut went in.
    fn across(self) -> Vec<usize> {
        let [own, beyond, _] = self.chain();
        match self {
            Self::Arm(_) => own[1..].to_vec(),
            Self::Forearm(_) => own[2..].iter().copied().chain(beyond).collect(),
            Self::Shin(_) => own[1..].iter().copied().chain(beyond).collect(),
            _ => own,
        }
    }
}

/// Shares cut through at the worst place, from nothing to one.
#[derive(Default, Debug, Clone, Copy, PartialEq, Serialize)]
pub(in super::super) struct Limb {
    pub muscle: f32,
    pub bone: f32,
    /// Nothing holds it any more.
    pub off: bool,
}

impl Limb {
    /// What is left of a shaft this thin snaps under load.
    pub fn broken(self) -> bool {
        self.bone > 0.55
    }

    /// Strength left when losing every muscle here would cost `share` of it.
    pub fn strength(self, share: f32) -> f32 {
        if self.off {
            0.
        } else if self.broken() {
            0.04
        } else {
            1. - share * self.muscle
        }
    }

    pub(super) fn cut(&mut self, site: Site, height: f32, anatomy: &Anatomy) {
        if self.off {
            return;
        }
        let [whole, parted] = anatomy.section(height, &site.across());
        let share = |a: f32, b: f32| if b > 0. { a / b } else { 0. };
        self.muscle = self.muscle.max(share(parted.muscle, whole.muscle));
        self.bone = self.bone.max(share(parted.bone, whole.bone));
        // The last shreds of skin and muscle cannot carry the weight. An arm
        // may still touch the chest below the cut, which holds nothing.
        self.off = self.bone > 0.97 && self.muscle > 0.93;
        if !self.off && self.bone > 0.85 && self.muscle > 0.75 {
            let [own, beyond, toward] = site.chain();
            self.off = !anatomy.joined(&beyond, &own, &toward);
        }
    }
}
