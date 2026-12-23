//! What a fist does to a man. It opens nothing and breaks nothing here, so
//! nobody dies of it. A blow to the head takes his senses for a moment, and
//! every blow leaves some pain behind. Several good ones, or one with the
//! whole body behind it that he has not seen coming, put him on the ground.
use super::{HEAD, Response, Site, State, region};

/// Joules to the head that take all his senses, if he sees them coming. A
/// quick blow brings about 25, a heavy one 70, and that of an Olympic boxer
/// 120 (Walilko 2005: 2.9 kg at 9.1 m/s). C
const SENSES: f32 = 130.;
/// His head turns so much faster when his neck is not braced, by 1.22 to 1.41
/// (Homayounpour 2021), and so much more of it reaches his senses.
const UNSEEN: f32 = 1.4;
/// Pain of each joule in the head, in the trunk and in a limb. C
const ACHES: [f32; 3] = [0.0045, 0.0060, 0.0018];
/// A fresh man goes down with this share of his senses gone, and one in pain
/// sooner. C
const LOSES: f32 = 1.;
const SOONER: f32 = 1.2;

impl Response {
    /// The share of his strength that pain takes.
    pub fn pain(&self) -> f32 {
        0.60 * (1. - (-1.4 * self.shock).exp())
    }

    /// A fist met this joint and left so many joules there.
    pub fn punched(&mut self, joint: usize, joules: f32, seen: bool) {
        let place = region(joint);
        let neck = Site::at(joint) == Some(Site::Neck);
        let [head, trunk, limb] = ACHES;
        if place == HEAD || neck {
            let braced = if seen { 1. } else { UNSEEN };
            self.daze = (self.daze + braced * joules / SENSES).min(1.);
            self.shock += head * joules;
        } else if place == 0 {
            self.shock += trunk * joules;
        } else {
            self.shock += limb * joules;
        }
        if self.daze > LOSES - SOONER * self.pain() && !self.down() {
            self.state = State::Fallen;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::joint::{CHEST, HEAD, limb};

    fn after(blows: &[(usize, f32, bool)], apart: f32) -> Response {
        let mut man = Response::default();
        for &(joint, joules, seen) in blows {
            man.punched(joint, joules, seen);
            for _ in 0..(apart * 120.) as usize {
                man.advance(1. / 120.);
            }
        }
        man
    }

    #[test]
    fn good_blows_to_the_head_put_him_down_and_never_kill_him() {
        let many = |n| vec![(HEAD, 25., true); n];
        assert!(!after(&many(3), 0.4).down());
        assert_eq!(after(&many(8), 0.4).state, State::Fallen);
        // With time to come to himself he stands for longer.
        assert!(!after(&many(5), 2.).down());
        // A heavy one that he sees leaves him on his feet, and a good one that
        // he does not see does not. Nor does a second one right after it.
        let heavy = (HEAD, 70., true);
        assert!(!after(&[heavy], 0.1).down());
        assert_eq!(after(&[(HEAD, 70., false)], 0.1).state, State::Fallen);
        assert_eq!(after(&[heavy, heavy], 0.8).state, State::Fallen);
        let worst = after(&vec![(HEAD, 400., false); 40], 0.1);
        assert_eq!((worst.state, worst.lost), (State::Fallen, 0.));
    }

    #[test]
    fn ribs_hurt_and_arms_take_little() {
        let left = |joint| after(&[(joint, 32., true); 5], 0.4);
        let [ribs, arm] = [left(CHEST), left(limb(0) + 2)];
        assert!(!ribs.down() && !arm.down());
        assert!(arm.capacity() > 0.75 && ribs.capacity() < arm.capacity() - 0.1);
    }
}
