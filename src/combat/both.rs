//! A sword with room for both hands. The second one comes to the handle as
//! soon as it is free and leaves it when he needs it elsewhere. Without it he
//! fights on with one, slowly, as with any heavy sword.
use super::{Duel, Fighter, stroke::FARTHER};

/// A hurt arm lets the handle go with less than this share of its strength,
/// and takes hold of it again with so much.
const LEAST: [f32; 2] = [0.25, 0.4];

impl Fighter {
    /// Whether he uses both hands from now on, and what the second one can do.
    pub(super) fn joins(&mut self) -> f32 {
        let left = self.response.second();
        let [lets_go, takes] = LEAST;
        let least = if self.reached.both { lets_go } else { takes };
        let sound = !self.one_hand && left > least;
        let uses = sound && self.sword.held() && self.plea.is_none();
        let place = self.sword.make.left.filter(|_| uses);
        // At first it still has the scabbard.
        let rests = self.gird.as_ref().is_none_or(|gird| gird.rests());
        self.arm.other.place = place.filter(|_| rests);
        self.reached.both = place.is_some();
        self.reached.waits = place.is_some() && !self.arm.other.there();
        left
    }

    /// His blade cuts best so much farther from him than one for one hand.
    pub(super) fn farther(&self) -> f32 {
        if self.reached.both { FARTHER } else { 0. }
    }
}

impl Duel {
    /// The player's left hand has something else to hold.
    pub(crate) fn one_hand(&mut self, only: bool) {
        self.fighters[0].one_hand = only;
    }
}
