//! The horses: whose they are, and where each of them stands. Somebody looks
//! after each and puts him where he belongs at this hour
//! (`assets/life/horses.json`), until he is led away and left somewhere else. A
//! horse is one of the things as well, so he can be bought, owed for and
//! stolen like any other.
use super::{
    At, Basis, Calling, Debt, Deed, HIM, Kinds, Moment, Parish, Place as Where, Sort, Thing, What,
    yard::{Place, is_yard},
};
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

/// Hours after which whoever looks after a horse has found him and brought him
/// home, from the village and from another place. C
const FOUND: f64 = 3.;
const SENT: f64 = 72.;
/// Metres from his place at which he is no longer where he belongs.
const PLACE: f32 = 9.;

/// Where he is put, and what he has on there.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Stay {
    at: String,
    wears: Vec<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Spell {
    hours: [f64; 2],
    at: String,
    wears: Vec<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Horse {
    /// The name of his kind, and that of his body in the cast.
    pub id: String,
    /// Whose he is on the first morning, and who looks after him.
    pub whose: String,
    pub keeper: String,
    /// "him" or "her".
    pub him: String,
    /// What his seller says of him.
    pub told: String,
    #[serde(default)]
    day: Vec<Spell>,
    /// Whoever goes about with a carrier has no stable in the village.
    #[serde(default)]
    night: Option<Stay>,
    /// What he has on when somebody takes him out.
    pub out: Vec<String>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

static HORSES: LazyLock<Vec<Horse>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        horses: Vec<Horse>,
    }
    let text = include_str!("../../assets/life/horses.json");
    let file: File = serde_json::from_str(text).expect("assets/life/horses.json");
    file.horses
});

/// Somebody has left a horse here.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Left {
    /// The middle between his hooves, and where he looks.
    pub at: [f32; 2],
    pub faces: [f32; 2],
    #[serde(default)]
    pub place: Where,
    pub since: Moment,
    /// What his rope is tied to.
    #[serde(default)]
    pub tie: Option<[f32; 3]>,
    #[serde(default)]
    pub saddled: bool,
    /// His keeper knows of it and comes for him as soon as nobody looks.
    #[serde(default)]
    pub fetched: bool,
}

/// Where a horse stands, and what he has on there.
#[derive(Clone, Debug, PartialEq)]
pub struct Stands {
    pub place: Place,
    pub wears: &'static [String],
    /// Nobody has tied him or put him behind a gate, and the end of his rope
    /// hangs down.
    pub loose: bool,
}

impl Left {
    fn is_in_yard(&self) -> bool {
        self.place == Where::Wharram && is_yard(self.at.into())
    }
}

impl Horse {
    pub fn of(id: &str) -> Option<&'static Self> {
        HORSES.iter().find(|it| it.id == id)
    }

    /// He has a saddle, or could have one.
    pub fn is_ridden(&self) -> bool {
        self.out.iter().any(|it| it == "saddle")
    }

    /// What he has on when somebody takes him out, with his saddle or without.
    pub fn wears(&self, saddled: bool) -> &[String] {
        let night = self.night.as_ref().filter(|_| !saddled);
        night.map_or(&self.out, |it| &it.wears)
    }

    /// He belongs to somebody on the road to the north, and is only where that
    /// one is.
    pub fn is_on_the_road(&self) -> bool {
        self.night.is_none()
    }

    /// Where his keeper puts him at this hour.
    pub fn home(&'static self, now: Moment) -> Option<Stands> {
        let night = self.night.as_ref()?;
        let hour = now.hour();
        let day = (self.day.iter()).find(|it| (it.hours[0]..it.hours[1]).contains(&hour));
        let (at, wears) = day.map_or((&night.at, &night.wears), |it| (&it.at, &it.wears));
        Some(Stands {
            place: Place::of(at).expect("a place in assets/life/yard.json"),
            wears,
            loose: false,
        })
    }
}

impl Deed {
    /// The horse that he took.
    fn horse(&self) -> Option<&'static Horse> {
        let with = self.with.as_deref().filter(|_| self.what == What::Took);
        with.and_then(Horse::of)
    }
}

impl Parish {
    /// Where a horse stands, if nobody has him by the rope. Nowhere here, if he
    /// is in another place.
    pub fn stands(&self, horse: &'static Horse) -> Option<Stands> {
        let left = self.left.get(&horse.id);
        let away = left.map_or(Where::Wharram, |it| it.place) != self.place;
        if away || self.is_hitched(&horse.id) {
            return None;
        }
        left.map_or_else(
            || horse.home(self.now),
            |left| {
                Some(Stands {
                    place: Place {
                        at: left.at.into(),
                        faces: left.faces.into(),
                        tie: left.tie.map(Into::into),
                    },
                    wears: horse.wears(left.saddled),
                    loose: left.tie.is_none() && !left.is_in_yard(),
                })
            },
        )
    }

    /// Whether the horse with this name is in that place, by himself or with
    /// him.
    pub fn is_there(&self, id: &str, place: Where) -> bool {
        self.left.get(id).map_or(Where::Wharram, |it| it.place) == place
    }

    pub fn owns(&self, horse: &Horse) -> bool {
        self.man.beasts.iter().any(|it| it.kind == horse.id)
    }

    /// Where somebody would look for him.
    pub fn whereabouts(&self, horse: &'static Horse) -> &'static str {
        if self.rope.as_ref() == Some(&horse.id) {
            "with you"
        } else if self.is_hitched(&horse.id) {
            "before the cart"
        } else if self.left.get(&horse.id).is_none_or(Left::is_in_yard) {
            "at le Stable"
        } else {
            "where you left it"
        }
    }

    /// Whose he is now.
    pub fn owner<'a>(&self, horse: &'a Horse) -> &'a str {
        if self.owns(horse) { HIM } else { &horse.whose }
    }

    /// He may lead him: he is his own, or he serves whoever looks after him.
    pub fn may_lead(&self, horse: &Horse) -> bool {
        let serves = |it: &Calling| it.master == horse.keeper;
        self.owns(horse) || self.rents(&horse.id) || self.on_duty().is_ok_and(serves)
    }

    /// He has led off a horse that is not his, from this place. Returns the
    /// deed, if it is one. In York only he himself can have brought it.
    pub fn leads_off(&mut self, horse: &Horse, from: Vec3) -> Option<usize> {
        let to = self.owner(horse).to_owned();
        let theirs = self.is_in_village() && !self.may_lead(horse);
        theirs.then(|| self.did(What::Took, Some(&to), Some(&horse.id), from))
    }

    /// He lets go of him here, or ties him to something.
    pub fn leaves(
        &mut self,
        horse: &Horse,
        [at, faces]: [Vec2; 2],
        tie: Option<Vec3>,
        saddled: bool,
    ) {
        let left = Left {
            at: at.into(),
            faces: faces.into(),
            place: self.place,
            since: self.now,
            tie: tie.map(Into::into),
            saddled,
            fetched: false,
        };
        self.left.insert(horse.id.clone(), left);
    }

    /// His keeper takes him home once nobody looks: from his own yard at once,
    /// and from elsewhere when he has found him. The player's own horse stays
    /// where he has left him.
    pub fn is_fetched(&self, horse: &Horse) -> bool {
        let found = |left: &Left| {
            let village = left.place == Where::Wharram;
            let after = if village { FOUND } else { SENT };
            let late = self.now.since(left.since) > 3600. * after;
            left.fetched || left.is_in_yard() || late && !self.owns(horse)
        };
        self.left.get(&horse.id).is_some_and(found)
    }

    /// Whoever sold him a horse takes him back when he has not been paid in
    /// time. Returns who that is, and the horse.
    pub fn takes_back(&mut self) -> Option<(String, &'static Horse)> {
        let late = |it: &Debt| it.own() && it.due <= self.now;
        let i = (self.debts.iter()).position(|it| late(it) && Horse::of(&it.of).is_some())?;
        let debt = self.debts.remove(i);
        let horse = Horse::of(&debt.of)?;
        let own = &mut self.man.beasts;
        let thing = own.iter().position(|it| it.kind == horse.id)?;
        let thing = own.remove(thing);
        let chest = self.chests.entry(debt.to.clone()).or_default();
        chest.things.push(thing);
        if let Some(left) = self.left.get_mut(&horse.id) {
            left.fetched = true;
        }
        Some((debt.to, horse))
    }

    /// Whether a horse that he took is with him, and where he is otherwise.
    pub(super) fn has_taken(&self, deed: &Deed) -> Option<Option<At>> {
        let horse = deed.horse()?;
        Some((self.rope.as_ref() == Some(&horse.id)).then_some(At::Rope))
    }

    /// Whether a horse is back where he was taken, and where he stands if he
    /// is not.
    pub(super) fn strays(&self, deed: &Deed) -> Option<Option<Vec2>> {
        let horse = deed.horse()?;
        let left = self.left.get(&horse.id).filter(|it| !it.fetched);
        // Whoever looks for one that is in another place begins where he was
        // taken.
        let from = Vec3::from(deed.at).truncate();
        let away = |it: &Left| it.place != Where::Wharram;
        let there = |it: &Left| if away(it) { from } else { it.at.into() };
        let far = |it: &&Left| away(it) || there(it).distance(from) > PLACE;
        Some(left.filter(far).map(there))
    }

    /// He lets go of the rope, and the owner takes his horse home.
    pub(super) fn hands_over(&mut self, deed: usize) -> bool {
        let Some(horse) = self.deeds.get(deed).and_then(Deed::horse) else {
            return false;
        };
        if self.rope.as_ref() == Some(&horse.id) {
            self.rope = None;
        }
        if let Some(left) = self.left.get_mut(&horse.id) {
            left.fetched = true;
        }
        self.deeds[deed].over = Some(self.now);
        true
    }

    /// Whether what is written about the horses adds up.
    pub(super) fn horses_are_sound(&self, kinds: &Kinds) -> bool {
        let horse = |it: &Thing| kinds.of(it).is_some_and(|kind| kind.sort == Sort::Horse);
        self.man.beasts.iter().all(horse)
            && self.mounted.iter().all(|id| self.left.contains_key(id))
            && self.left.iter().all(|(id, it)| {
                let place = it.at.iter().chain(&it.faces).chain(it.tie.iter().flatten());
                Horse::of(id).is_some() && it.since.is_sound() && place.copied().all(f32::is_finite)
            })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Wants, traders};

    fn parish(day: i64, hour: f64) -> (Parish, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        (it, kinds)
    }

    #[test]
    fn no_two_horses_are_put_in_one_place_at_any_hour() {
        let (mut it, kinds) = parish(5, 0.);
        for _ in 0..96 {
            it.now = it.now.after(900.);
            let mut all = vec![];
            for horse in HORSES.iter().filter(|it| !it.is_on_the_road()) {
                assert!(kinds.get(&horse.id).is_some_and(|k| k.sort == Sort::Horse));
                let there = it.stands(horse).unwrap().place.at;
                let near = |other: &Vec2| other.distance(there) < 1.;
                assert!(!all.iter().any(near), "{} at {}", horse.id, it.now.hour());
                all.push(there);
            }
        }
        // By night all of them are under the roof.
        let night = |horse: &'static Horse| it.stands(horse).unwrap().place.tie.is_some();
        assert!(HORSES.iter().filter(|it| !it.is_on_the_road()).all(night));
    }

    #[test]
    fn a_horse_that_is_led_off_is_missed_and_comes_home() {
        let (mut it, kinds) = parish(5, 9.);
        let grey = Horse::of("grey").unwrap();
        let from = it.stands(grey).unwrap().place.at;
        assert!(!it.may_lead(grey) && !it.owns(grey));
        it.rope = Some("grey".into());
        let deed = it.leads_off(grey, from.extend(-7.)).unwrap();
        assert_eq!(it.deeds[deed].to.as_deref(), Some("henry-rogerson"));
        assert_eq!(it.loot(deed), Some(At::Rope));
        // He lets go of her in the lane, and she is found after some hours.
        let lane = Vec2::new(-1., 10.);
        it.rope = None;
        it.leaves(grey, [lane, Vec2::Y], None, false);
        assert_eq!(it.stands(grey).unwrap().place.at, lane);
        assert!(it.loot(deed).is_none() && !it.is_back(deed) && !it.is_fetched(grey));
        assert_eq!(it.stray(deed).map(Vec3::truncate), Some(lane));
        it.check(&kinds).unwrap();
        let kept = serde_json::to_string(&it).unwrap();
        let again: Parish = serde_json::from_str(&kept).unwrap();
        assert_eq!(again.left, it.left);
        it.now = it.now.after(4. * 3600.);
        assert!(it.is_fetched(grey));
        // Whoever gives her back sees her go home sooner.
        it.now = again.now;
        assert!(it.give_back(deed) && it.is_fetched(grey) && it.is_back(deed));
        // In the yard she is where she belongs.
        it.leaves(grey, [from + Vec2::X, Vec2::Y], None, false);
        assert!(it.is_back(deed) && it.is_fetched(grey) && it.stray(deed).is_none());
        it.left.insert("mule".into(), it.left["grey"].clone());
        assert!(it.check(&kinds).is_err());
        assert!(Wants::Back != Wants::Come);
    }

    #[test]
    fn a_horse_that_somebody_leaves_in_york_is_sent_home_after_days() {
        let (mut it, _) = parish(5, 9.);
        let grey = Horse::of("grey").unwrap();
        it.arrives(Where::York);
        it.leaves(grey, [Vec2::new(20., 35.), Vec2::Y], None, true);
        assert!(it.leads_off(grey, Vec3::ZERO).is_none());
        let saved = serde_json::to_value(&it.left["grey"]).unwrap();
        assert_eq!(saved["place"], "york");
        // A game from before there was a York says nothing of a place.
        let mut old = saved;
        old.as_object_mut().unwrap().remove("place");
        let old: Left = serde_json::from_value(old).unwrap();
        assert_eq!(old.place, Where::Wharram);
        it.arrives(Where::Wharram);
        assert!(it.stands(grey).is_none() && !it.is_fetched(grey));
        it.now = it.now.after(10. * 3600.);
        assert!(!it.is_fetched(grey));
        it.now = it.now.after(SENT * 3600.);
        assert!(it.is_fetched(grey));
    }

    #[test]
    fn a_horse_can_be_bought_and_goes_back_if_nobody_pays() {
        let (mut it, kinds) = parish(6, 9.);
        let brown = Horse::of("brown").unwrap();
        let house = traders().find(|it| it.who == "john-carter").unwrap();
        let mut visit = crate::parish::Visit::new(house);
        let row = |it: &Parish, visit: &crate::parish::Visit| {
            let all = visit.wares(it, &kinds);
            let at = all.iter().position(|line| line.kind.id == "brown");
            at.map(|at| (at, all[at].price, all[at].no, all[at].due))
        };
        // He has not enough money, and pays at Martinmas or before.
        assert!(it.man.purse.sum() < 640 && it.worked.is_empty());
        let (at, price, no, due) = row(&it, &visit).unwrap();
        let (price, due) = (price.unwrap(), due.unwrap());
        assert!(no.is_none() && price == 640);
        assert!(visit.buy(&mut it, &kinds, at) && it.owns(brown) && it.may_lead(brown));
        assert_eq!((it.owes("john-carter"), it.owner(brown)), (price, HIM));
        assert!(row(&it, &visit).is_none() && it.man.pack.iter().all(|t| t.kind != "brown"));
        it.check(&kinds).unwrap();
        // His own horse stays where he has left her.
        it.leaves(brown, [Vec2::new(-1., 10.), Vec2::Y], None, true);
        assert!(it.takes_back().is_none());
        it.now = due.after(-60.);
        assert!(!it.is_fetched(brown) && it.takes_back().is_none());
        it.now = due.after(60.);
        let (to, horse) = it.takes_back().unwrap();
        assert_eq!((to.as_str(), &horse.id), ("john-carter", &brown.id));
        assert!(!it.owns(brown) && it.owes("john-carter") == 0 && it.is_fetched(brown));
        assert!(row(&it, &visit).is_some());
        it.check(&kinds).unwrap();
    }
}
