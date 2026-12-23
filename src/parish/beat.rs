//! A night on the watch for the constable, as far as it has gone.
use super::{Moment, Parish, Rounds};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

/// The trade in which he keeps it, and the hours between which one of the
/// watch may be in the lane.
const TRADE: &str = "watch";
const LANE: [f64; 2] = [19., 6.];

/// What he did with somebody who was out without a light.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Met {
    Sent,
    Passed,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Beat {
    /// The first midnight of the day whose night it is.
    pub night: Option<Moment>,
    /// He has the constable's lantern and staff.
    pub out: bool,
    /// He has been at the other end of the lane on this round.
    pub turned: bool,
    /// The staff lies on the ground, with its foot there and in this
    /// direction.
    pub lies: Option<[f32; 3]>,
    /// The doors that he has tried on this round.
    pub tried: BTreeSet<usize>,
    /// Somebody has been on his way without a light in this night.
    pub came: bool,
    pub met: Option<Met>,
    /// The gate stood open, and he has shut it or not.
    pub gate: Option<bool>,
    /// Last time he did not bring them back.
    pub kept: bool,
}

impl Parish {
    /// Whether the player is one of the watch in this night, by turns with his
    /// neighbours or for the constable.
    pub fn is_his_night(&self) -> bool {
        let [from, to] = LANE;
        let night = self.now.hour() >= from || self.now.hour() < to;
        let serves = self.service.with.as_deref() == Some(TRADE);
        serves && night || Rounds::all().his_night(self.now)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Calling, folk::tests::parish};

    #[test]
    fn whoever_serves_the_constable_is_one_of_the_watch_at_night() {
        // Nobody of his house has a turn in this night.
        let night = |hour| {
            let mut it = parish(hour, &[]);
            let turn = it.is_his_night();
            assert!(it.serve(Calling::of(TRADE).unwrap()).is_some());
            [turn, it.is_his_night()]
        };
        assert_eq!([20., 23.5].map(night), [[false, true]; 2]);
        assert_eq!(night(14.), [false; 2]);
    }
}
