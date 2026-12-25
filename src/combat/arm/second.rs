//! The other hand on a long handle. Together with the first one it makes a
//! couple. One hand pushes and the other pulls, and neither wrist has to turn
//! the sword alone.
use super::{Angles, Drive};
use crate::people::sword::Links;
use glam::Vec3;

/// What an arm in front of him pushes or pulls with at most, in newtons, and
/// the speed at which nothing of that is left.
const MOST_N: f32 = 180.;
const FAST: f32 = 6.5;
/// How firmly it brings the handle to where he means to have it.
const STIFF: f32 = 4200.;
const DAMPS: f32 = 105.;

/// The left hand on the handle, as far as it can help.
#[derive(Clone, Copy)]
pub(in super::super) struct Second {
    /// Metres along the handle from the middle of the right hand.
    pub place: f32,
    most: f32,
}

impl Drive<'_> {
    /// Nothing while the hand is not there or the arm cannot.
    pub fn helps(&self) -> Option<Second> {
        Second::of(self.target.second, self.second)
    }
}

impl Second {
    pub fn of(hand: Option<crate::people::sword::Second>, strength: f32) -> Option<Self> {
        let hand = hand?;
        let there = ((hand.share - 0.8) / 0.2).clamp(0., 1.);
        let most = MOST_N * there * hand.meets * strength;
        (most > 1.).then_some(Self {
            place: hand.place,
            most,
        })
    }

    /// Where the hand is on a sword whose handle points along `axis`.
    fn arm(&self, links: &Links) -> Vec3 {
        links.hilt.z_axis.truncate() * self.place
    }

    /// The force that spares the first hand this moment about its middle,
    /// with the handle going at `speed` here.
    pub fn couple(&self, links: &Links, moment: Vec3, speed: Vec3) -> Vec3 {
        let arm = self.arm(links);
        self.limit(moment.cross(arm) / arm.length_squared(), speed)
    }

    /// No more than the arm gives while its hand goes at `speed`.
    fn limit(&self, force: Vec3, speed: Vec3) -> Vec3 {
        let along = speed.dot(force.normalize_or_zero());
        force.clamp_length_max(self.most * (1. - along / FAST).clamp(0., 1.2))
    }

    /// The whole force, with what it takes to bring the handle to where he
    /// means it to be. Offset and speed are what is missing there.
    pub fn force(&self, given: Vec3, offset: Vec3, missing: Vec3, speed: Vec3) -> Vec3 {
        self.limit(given + offset * STIFF + missing * DAMPS, speed)
    }

    /// How fast that place goes with these joint rates on a still shoulder.
    pub fn speed(&self, links: &Links, rate: Angles) -> Vec3 {
        let arm = self.arm(links);
        rate.into_iter()
            .enumerate()
            .map(|(i, rate)| links.carry(i, arm).0 * rate)
            .sum()
    }

    /// What this force does to joint `i` of the first arm.
    pub fn at(&self, links: &Links, i: usize, force: Vec3) -> f32 {
        links.carry(i, self.arm(links)).0.dot(force)
    }

    /// The moment about the first hand, and about each joint of its arm,
    /// that it takes over at most.
    pub fn spares(&self, links: &Links) -> (f32, f32, Angles) {
        let at = links.hilt.w_axis.truncate() + self.arm(links);
        let joints =
            std::array::from_fn(|i| self.most * links.axis[i].cross(at - links.pivot[i]).length());
        (self.most * self.place.abs(), self.most, joints)
    }
}
