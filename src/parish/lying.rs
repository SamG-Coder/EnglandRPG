//! Things that lie about: on the ground where he dropped them, or on a table
//! where somebody has put them.
use super::{Moment, Parish, Thing};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lying {
    pub thing: Thing,
    /// Where it touches the ground, in metres.
    pub at: [f32; 3],
    /// Radians round the vertical, against the clock from east.
    pub turn: f32,
    pub since: Moment,
}

impl Lying {
    /// It lies on the ground here, and not on a table.
    pub fn low(&self, ground: f32) -> bool {
        self.at[2] - ground < 0.3
    }
}

/// What he has picked up, with all that the law asks about it.
#[derive(Clone, Debug, PartialEq)]
pub struct Taken {
    /// `whose` says whom it was taken from. Nobody misses his own things.
    pub thing: Thing,
    pub at: [f32; 3],
    pub when: Moment,
}

impl Parish {
    pub fn lay(&mut self, thing: Thing, at: [f32; 3], turn: f32) {
        if thing.count > 0 {
            let since = self.now;
            self.lying.push(Lying {
                thing,
                at,
                turn,
                since,
            });
        }
    }

    /// He takes one of the things that lie about into his hand, whoever owns
    /// it. The mark of the owner stays on it. Nothing else takes them.
    pub fn take(&mut self, i: usize) -> Option<Taken> {
        let taken = self.lift(i)?;
        self.man.hold(taken.thing.clone());
        Some(taken)
    }

    /// The same with a torch, which goes into his left hand.
    pub fn take_torch(&mut self, i: usize) -> Option<Taken> {
        let taken = self.lift(i)?;
        if let Some(before) = self.man.torch.replace(taken.thing.clone()) {
            self.man.carry(before);
        }
        Some(taken)
    }

    fn lift(&mut self, i: usize) -> Option<Taken> {
        let heap = self.lying.get_mut(i)?;
        let at = heap.at;
        let thing = Thing {
            count: 1,
            ..heap.thing.clone()
        };
        heap.thing.count -= 1;
        if heap.thing.count == 0 {
            self.lying.remove(i);
        }
        Some(Taken {
            thing,
            at,
            when: self.now,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{At, Kinds};

    #[test]
    fn what_he_drops_lies_there_until_he_takes_it_again() {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &["linen-shirt".into()]);
        it.lying.clear();
        it.man.pack.clear();
        it.man.carry(Thing {
            count: 3,
            ..Thing::new("loaf")
        });
        let start = it.clone();
        let at = [1., 2., -0.4];
        for from in [At::Pack(0), At::Worn(crate::parish::Slot::Shirt)] {
            let thing = it.man.give(from).unwrap();
            it.lay(thing, at, 0.5);
        }
        assert_eq!((it.lying.len(), it.man.pack[0].count), (2, 2));
        assert_eq!(it.lying[0].since, it.now);
        it.check(&kinds).unwrap();
        it.pass(3600., false);
        let loaf = it.take(0).unwrap();
        assert_eq!((loaf.at, loaf.when), (at, it.now));
        assert_eq!(it.man.held, Some(Thing::new("loaf")));
        // The next one goes into his hand and the first into the pack.
        assert_eq!(it.take(0).unwrap().thing.kind, "linen-shirt");
        assert!(it.take(0).is_none() && it.lying.is_empty());
        assert_eq!(it.man.pack, start.man.pack);
        assert_eq!(it.man.held, Some(Thing::new("linen-shirt")));
    }

    #[test]
    fn whoever_owns_a_thing_still_owns_it_when_he_has_taken_it() {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        it.lying.clear();
        it.man.pack.clear();
        let theirs = Thing {
            count: 2,
            whose: Some("nicholas".into()),
            ..Thing::new("whetstone")
        };
        it.lay(theirs, [0.; 3], 0.);
        let taken = it.take(0).unwrap();
        assert_eq!(taken.thing.whose.as_deref(), Some("nicholas"));
        // One of the two is left.
        assert_eq!((taken.thing.count, it.lying[0].thing.count), (1, 1));
        assert!(it.man.put_away());
        assert_eq!(it.man.pack, [taken.thing]);
        // It does not become his when it lies among his own.
        it.man.carry(Thing::new("whetstone"));
        assert_eq!(it.man.pack.len(), 2);
    }
}
