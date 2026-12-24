//! Things that lie about: on the ground where he dropped them, or on a table
//! where somebody has put them.
use super::{Deed, HIM, Moment, Parish, Thing, What, close};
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
    /// It is not his, but he had it by right when he put it down.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub lent: bool,
}

impl Lying {
    /// It lies on the ground here, and not on a table.
    pub fn low(&self, ground: f32) -> bool {
        self.at[2] - ground < 0.3
    }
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
                lent: false,
            });
        }
    }

    /// He puts down one of the things that he has. What somebody has lent him
    /// he may take up again.
    pub fn puts_down(&mut self, thing: Thing, at: [f32; 3], turn: f32) {
        let taken = |it: &Deed| it.what == What::Took && it.over.is_none() && it.is_it(&thing);
        let lent = thing.whose.is_some() && !self.deeds.iter().any(taken);
        let before = self.lying.len();
        self.lay(thing, at, turn);
        for it in &mut self.lying[before..] {
            it.lent = lent;
        }
    }

    /// One of what lies there. The rest of the heap stays.
    pub(super) fn one_lying(&mut self, i: usize) -> Option<Lying> {
        let heap = self.lying.get_mut(i)?;
        let mut one = heap.clone();
        one.thing.count = 1;
        heap.thing.count -= 1;
        if heap.thing.count == 0 {
            self.lying.remove(i);
        }
        Some(one)
    }

    /// He takes one of the things that lie about into his hand, whoever owns
    /// it. The mark of the owner stays on it, and it is a deed unless they live
    /// in one house or it was lent to him. Nothing else takes them.
    pub fn take(&mut self, i: usize) -> Option<Thing> {
        let thing = self.lift(i)?;
        self.man.hold(thing.clone());
        Some(thing)
    }

    /// The same with a torch, which goes into his left hand.
    pub fn take_torch(&mut self, i: usize) -> Option<Thing> {
        let thing = self.lift(i)?;
        if let Some(before) = self.man.torch.replace(thing.clone()) {
            self.man.carry(before);
        }
        Some(thing)
    }

    /// He takes a load that lies there on his shoulder. False if he has one
    /// already or there is nothing.
    pub fn shoulders(&mut self, i: usize) -> bool {
        if self.man.shoulder.is_none() {
            self.man.shoulder = self.lift(i);
            return self.man.shoulder.is_some();
        }
        false
    }

    fn lift(&mut self, i: usize) -> Option<Thing> {
        let Lying {
            thing,
            at,
            turn,
            lent,
            ..
        } = self.one_lying(i)?;
        let owner = thing.whose.as_ref();
        if let Some(owner) = owner.filter(|owner| !lent && !close(owner, HIM)) {
            let deed = self.did(What::Took, Some(owner), Some(&thing.kind), at.into());
            self.deeds[deed].turn = turn;
        }
        Some(thing)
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
        assert_eq!(it.take(0), Some(Thing::new("loaf")));
        assert_eq!(it.man.held, Some(Thing::new("loaf")));
        // The next one goes into his hand and the first into the pack.
        assert_eq!(it.take(0).unwrap().kind, "linen-shirt");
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
        assert_eq!(taken.whose.as_deref(), Some("nicholas"));
        // One of the two is left.
        assert_eq!((taken.count, it.lying[0].thing.count), (1, 1));
        assert!(it.man.put_away());
        assert_eq!(it.man.pack, [taken]);
        // It does not become his when it lies among his own.
        it.man.carry(Thing::new("whetstone"));
        assert_eq!(it.man.pack.len(), 2);
    }

    #[test]
    fn what_was_lent_to_him_he_can_put_down_and_take_up_again() {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        it.lying.clear();
        it.man.pack.clear();
        it.lend(&kinds, &["quilted-aketon".into()]);
        assert!(it.fetch(it.stored().len() - 1));
        for _ in 0..2 {
            let aketon = it.man.give(At::Pack(0)).unwrap();
            assert!(aketon.whose.is_some());
            it.puts_down(aketon, [0.; 3], 0.);
            it = serde_json::from_str(&serde_json::to_string(&it).unwrap()).unwrap();
            assert!(it.take(0).is_some() && it.man.put_away());
        }
        assert!(it.deeds.is_empty());
        // Whoever puts down what he has stolen steals it once more.
        let stone = Thing {
            whose: Some("nicholas".into()),
            ..Thing::new("whetstone")
        };
        it.lay(stone, [0.; 3], 0.);
        it.take(0).unwrap();
        let stone = it.man.give(At::Hand).unwrap();
        it.puts_down(stone, [1., 0., 0.], 0.);
        it.take(0).unwrap();
        assert_eq!(it.deeds.len(), 2);
        it.check(&kinds).unwrap();
    }
}
