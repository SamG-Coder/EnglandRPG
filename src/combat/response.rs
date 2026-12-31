//! What a cut takes from a man. Bleeding, pain and the use of each limb all
//! follow from the area parted in every tissue, so a slightly better blow is
//! only slightly worse to receive. Standing or falling is decided by his
//! legs and balance. These are game rules on a simulation clock.
mod fist;
mod knock;
mod limb;

use super::{
    anatomy::Anatomy,
    wound::{Depths, Hit},
};
use crate::people::{Cause, Guard};
use glam::{Quat, Vec2, Vec3};
pub(super) use limb::{LIMBS, Limb, Site};

/// The trunk, eleven places where a part can come off, and the head.
pub(super) const REGIONS: usize = LIMBS + 2;
pub(super) const HEAD: usize = LIMBS + 1;

pub(super) fn region(joint: usize) -> usize {
    match Site::at(joint) {
        Some(site) => 1 + site.index(),
        None if limb::HEAD.contains(&joint) => HEAD,
        None => 0,
    }
}

#[derive(Default, Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum State {
    #[default]
    Standing,
    /// His legs or his balance gave way.
    Fallen,
    /// Head or neck destroyed.
    Catastrophic,
    BledOut,
}

/// Pain of one square metre of muscle.
pub(super) const FLESH: f32 = 40.;

/// Share of his blood lost each second for one square metre of each tissue.
fn bleeding(a: Depths) -> f32 {
    3. * a.muscle + 45. * a.vessels + 30. * a.organs + 1. * a.skin + 2. * a.bone
}

impl Hit {
    /// Pain and jolt, which wear off. An opened muscle hurts as well, though
    /// far less than a bone for the same area.
    pub fn shock(self) -> f32 {
        let flesh = FLESH * (self.area.muscle + 0.5 * self.area.skin);
        self.joules * 0.011 + 130. * self.area.bone + 110. * self.area.organs + flesh
    }
}

#[derive(Default)]
pub(super) struct Response {
    pub state: State,
    pub shock: f32,
    pub lost: f32,
    pub flow: f32,
    pub impact: Vec3,
    pub stagger: f32,
    onset: f32,
    /// A blow to the head clears within seconds, if he is still standing.
    daze: f32,
    pub wounds: u32,
    pub limbs: [Limb; LIMBS],
}

fn ease(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Response {
    /// Be thrown by a blow of this many joules.
    pub fn jolt(&mut self, velocity: Vec3, joules: f32) {
        let energy = (joules / 30.).min(1.2);
        self.stagger = (0.10 + energy * 0.33).min(0.46);
        self.onset = 0.;
        // Even a light cut makes him start. A heavy one cannot throw him much
        // farther than that.
        self.impact = velocity.normalize_or_zero() * energy.sqrt();
    }

    /// Everything is as before a fight, and only what throws him goes on.
    #[cfg(test)]
    pub fn heals(&mut self) {
        *self = Self {
            impact: self.impact,
            stagger: self.stagger,
            onset: self.onset,
            ..Self::default()
        };
    }

    /// Be run into and pushed to this speed.
    pub fn shoved(&mut self, speed: Vec2) {
        self.stagger = self.stagger.max((0.10 + 0.14 * speed.length()).min(0.46));
        self.onset = 0.;
        self.impact = speed.extend(0.) * 0.3;
    }

    /// Take one opening. Returns the limb that it has just broken or taken
    /// off, and which of the two.
    pub fn hit(&mut self, hit: Hit, anatomy: &Anatomy) -> Option<(Site, bool)> {
        self.flow = (self.flow + bleeding(hit.area)).min(0.30);
        self.shock += hit.shock();
        self.wounds += u32::from(!hit.again && hit.cuts());
        let mut change = None;
        match Site::entered(hit.joint, hit.entry, anatomy) {
            Some(site) => {
                let limb = &mut self.limbs[site.index()];
                let before = *limb;
                limb.cut(site, hit.entry.z, anatomy);
                if limb.off && !before.off || limb.broken && !before.broken {
                    change = Some((site, limb.off));
                }
                if site == Site::Neck {
                    self.daze = self.daze.max(1.6 * limb.bone).min(1.);
                }
                if site == Site::Neck && limb.broken && self.lives() {
                    self.state = State::Catastrophic;
                }
            }
            None if limb::HEAD.contains(&hit.joint) => {
                self.daze = (self.daze + hit.joules / 30.).min(1.);
                // The field keeps no other organ in the head.
                if hit.area.organs > 1.5e-4 && self.lives() {
                    self.state = State::Catastrophic;
                }
            }
            None => {}
        }
        change
    }

    /// He is alive, on his feet or on the ground.
    fn lives(&self) -> bool {
        matches!(self.state, State::Standing | State::Fallen)
    }

    pub fn down(&self) -> bool {
        self.state != State::Standing
    }

    /// Why his body goes down. It decides how he falls. `legs` is what is
    /// left of each leg, the right one first.
    pub fn cause(&self, legs: [f32; 2]) -> Cause {
        let [right, left] = legs;
        match self.state {
            State::Catastrophic => Cause::Head,
            State::BledOut => Cause::Weakness,
            _ if self.daze > 0.5 => Cause::Head,
            _ if right.min(left) < 0.5 * right.max(left) => Cause::Leg(usize::from(left < right)),
            _ if right.max(left) > 0.5 => Cause::Stumble,
            _ if self.stagger > 0. => Cause::Blow,
            _ => Cause::Weakness,
        }
    }

    pub fn advance(&mut self, dt: f32) {
        self.onset = (self.onset + dt * 13.).min(1.);
        self.stagger = (self.stagger - dt).max(0.);
        self.daze = (self.daze - 0.35 * dt).max(0.);
        self.lost = (self.lost + self.flow * dt).min(1.);
        // Vessels tighten and small cuts close over a minute or two.
        self.flow *= (-dt / 85.).exp();
        self.shock *= (-dt / 24.).exp();
        if self.lost >= 1. && self.lives() {
            self.state = State::BledOut;
        }
    }

    #[cfg(test)]
    pub fn stun(&mut self, daze: f32) {
        self.daze = daze;
    }

    /// How clear his head is, from senseless to one.
    pub fn senses(&self) -> f32 {
        1. - self.daze
    }

    /// Use he has lost of his empty arm, from nothing to one.
    pub fn lame(&self) -> f32 {
        let [upper, fore] = [Site::Arm(1), Site::Forearm(1)].map(|s| self.limbs[s.index()]);
        1. - upper.strength(1.) * fore.strength(0.6)
    }

    /// What is left of his strength in a sound limb.
    pub fn capacity(&self) -> f32 {
        let pain = 0.60 * (1. - (-1.4 * self.shock).exp());
        let faint = 0.80 * ease(0.25, 1., self.lost);
        ((1. - pain) * (1. - faint) * (1. - 0.9 * self.daze)).max(0.02)
    }

    /// Strength left in one leg. Standing takes far less than a sound leg
    /// can give, so his knees go only once he has little left.
    pub fn leg(&self, i: usize) -> f32 {
        let [thigh, shin] = [Site::Thigh(i), Site::Shin(i)].map(|s| self.limbs[s.index()]);
        let reserve = ((self.capacity() - 0.08) * 1.45).clamp(0., 1.);
        reserve * thigh.strength(0.75) * shin.strength(0.6)
    }

    /// Strength left at the seven joints of the sword arm.
    pub fn arm(&self) -> [f32; 7] {
        let [upper, fore] = [Site::Arm(0), Site::Forearm(0)].map(|s| self.limbs[s.index()]);
        let shoulder = upper.strength(0.5);
        let elbow = upper.strength(0.9);
        let wrist = elbow.min(fore.strength(0.9));
        [shoulder, shoulder, shoulder, elbow, wrist, wrist, wrist]
    }

    /// Strength left in the fingers round the handle.
    pub fn grip(&self) -> f32 {
        self.fist(0)
    }

    /// The same for the other arm and its hand, where both of them hold it.
    pub fn second(&self) -> f32 {
        self.limbs[Site::Arm(1).index()].strength(0.9) * self.fist(1).min(1.)
    }

    fn fist(&self, side: usize) -> f32 {
        let [upper, fore, hand] =
            [Site::Arm(side), Site::Forearm(side), Site::Hand(side)].map(|s| self.limbs[s.index()]);
        let nerve = if [upper, fore, hand].iter().any(|limb| limb.off) {
            0.
        } else {
            1.
        };
        let muscle = upper.strength(0.45).max(0.25) * fore.strength(1.15).max(0.12);
        // Each finger holds its share, whatever became of the others.
        let fingers = 1. - 1.05 * hand.muscle.max(hand.bone);
        nerve * muscle * fingers.max(0.05)
    }

    pub fn disarmed(&self) -> bool {
        [Site::Arm(0), Site::Forearm(0), Site::Hand(0)]
            .iter()
            .any(|s| self.limbs[s.index()].off)
    }

    pub fn react(&self, pose: &mut Guard, facing: Quat) {
        let jolt = (self.stagger * 3.3).min(1.) * self.onset * self.onset * (3. - 2. * self.onset);
        let v = facing.conjugate() * self.impact * jolt;
        let weak = ease(0.15, 0.9, self.lost);
        let sag = 0.24 * jolt + 0.16 * weak;
        pose.grip.z -= sag;
        if let Some(arm) = &mut pose.joints {
            arm[0] -= 1.8 * sag;
        }
        // His trunk is thrown the way of the blow, faster than he would move
        // it himself. His hips go after it, and his knees give.
        pose.drive = pose.drive.max(jolt);
        pose.turn -= 0.62 * v.x;
        pose.bank += 0.40 * v.x;
        pose.lean += -0.45 * v.y + 0.19 * weak;
        pose.hips += Vec3::new(0.09 * v.x, 0.10 * v.y, -0.05 * jolt);
    }
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;

    pub(crate) fn blow(joint: usize, joules: f32, area: Depths) -> Hit {
        Hit {
            joint,
            point: Vec3::ZERO,
            velocity: Vec3::Y * 9.,
            entry: Vec3::ZERO,
            along: 0.6,
            layers: super::super::anatomy::SKIN,
            spine: Vec3::Z,
            inward: Vec3::Y,
            length: 0.12,
            depth: 0.04,
            through: Default::default(),
            area,
            joules,
            energy: joules / 30.,
            age: 0.01,
            again: false,
            held: 0,
        }
    }

    fn after(seconds: f32, area: Depths) -> Response {
        let walk = crate::people::tests::level(0.);
        let anatomy = super::super::anatomy::tests::mannequin(&walk);
        let mut man = Response::default();
        man.hit(blow(2, 18., area), &anatomy);
        for _ in 0..(seconds * 120.) as usize {
            man.advance(1. / 120.);
        }
        man
    }

    #[test]
    fn deeper_cuts_take_more_and_never_all_at_once() {
        let cut = |scale: f32| Depths {
            muscle: 22e-4 * scale,
            vessels: 3e-4 * scale,
            skin: 9e-4,
            ..Default::default()
        };
        let mut last = after(12., cut(0.)).capacity();
        for i in 1..=40 {
            let man = after(12., cut(i as f32 * 0.1));
            let left = man.capacity();
            assert!(left <= last && last - left < 0.09, "{i} {left} {last}");
            last = left;
        }
        // A flesh wound alone is survived. One across a vessel is not.
        let flesh = Depths {
            muscle: 22e-4,
            skin: 9e-4,
            ..Default::default()
        };
        assert_eq!(after(400., flesh).state, State::Standing);
        assert_eq!(after(40., cut(1.)).state, State::Standing);
        assert_eq!(after(120., cut(1.)).state, State::BledOut);
        // Pain passes when little was lost.
        assert!(after(90., cut(0.05)).capacity() > 0.93);
    }

    #[test]
    fn an_opened_skull_ends_it() {
        let walk = crate::people::tests::level(0.);
        let anatomy = super::super::anatomy::tests::mannequin(&walk);
        let head = |organs| {
            let mut man = Response::default();
            man.hit(
                blow(
                    4,
                    12.,
                    Depths {
                        organs,
                        bone: 9e-4,
                        ..Default::default()
                    },
                ),
                &anatomy,
            );
            man
        };
        assert!(!head(0.).down() && head(0.).capacity() < 0.6);
        assert_eq!(head(4e-4).state, State::Catastrophic);
    }

    #[test]
    fn whoever_lies_there_dies_of_a_cut_through_his_neck_too() {
        let walk = crate::people::tests::level(0.);
        let anatomy = super::super::anatomy::tests::mannequin(&walk);
        let whole = Depths {
            organs: 2e-4,
            bone: 9e-4,
            ..Default::default()
        };
        let mut man = Response {
            state: State::Fallen,
            ..Default::default()
        };
        man.hit(blow(limb::HEAD[0], 90., whole), &anatomy);
        assert!(man.state == State::Catastrophic);
        // Once he is dead nothing changes that.
        man.state = State::BledOut;
        man.hit(blow(limb::HEAD[0], 90., whole), &anatomy);
        assert!(man.state == State::BledOut);
    }
}
