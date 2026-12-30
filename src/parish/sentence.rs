//! What the law does to him, and what he has had of it before. It grows harder
//! from one time to the next: they keep him for a night, he is whipped at the
//! pillory, and then he loses his head. Drawn blood begins with the whip, and
//! whoever kills dies for it. That order is the author's (C).
//! In York he sits in a cell twice before they whip him, and at Castle Urquhart
//! they only ever lock him in (`Court`).
//! docs/history/punishments.md says what is known of each of them.
use super::{Court, DAY, Known, Moment, Parish, Place, Slot, Thing, What};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// The hour of a sentence, when everybody can see it, and how many hours there
/// are between the arrest and that at the least. C
const HOUR: f64 = 9.;
const WAITS: f64 = 6. * 3600.;

/// The whip takes so much of his strength at first, and so many days it takes
/// until he no longer feels it. C
const SORE: f32 = 0.35;
const HEALS: f64 = 5.;

/// The lightest first.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Sentence {
    /// Until somebody answers for him, or until the morning.
    Kept,
    Whipped,
    Beheaded,
}

/// Something that he has already paid for.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Judged {
    pub sentence: Sentence,
    pub what: What,
    pub when: Moment,
    #[serde(default)]
    pub place: Place,
}

/// He stands in the pillory or kneels before the block.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Doom {
    pub sentence: Sentence,
    /// What they have taken off him for it.
    #[serde(default)]
    pub bared: BTreeMap<Slot, Thing>,
    /// They have let him go, and his clothes lie beside him.
    #[serde(default)]
    pub over: bool,
}

impl Parish {
    /// What this costs him after all that he has had before.
    pub fn sentence(&self, what: What) -> Sentence {
        let here: Vec<_> = (self.judged.iter())
            .filter(|it| it.place == self.place)
            .map(|it| it.sentence)
            .collect();
        let before = here.iter().copied().max();
        let court = Court::of(self.place);
        if court.is_some_and(|it| !it.is_hard()) {
            return Sentence::Kept;
        }
        let kept = court
            .and_then(|it| it.cells)
            .is_some_and(|it| here.len() < it);
        match (what, before) {
            // Only those who keep watch mind that.
            (What::Roamed | What::Trespassed, _) => Sentence::Kept,
            (What::Killed, _) => Sentence::Beheaded,
            _ if kept => Sentence::Kept,
            (What::Took | What::Wounded, Some(Sentence::Whipped | Sentence::Beheaded)) => {
                Sentence::Beheaded
            }
            (What::Wounded, _) => Sentence::Whipped,
            // Nobody dies for a blade that has drawn no blood.
            (_, Some(_)) => Sentence::Whipped,
            (_, None) => Sentence::Kept,
        }
    }

    /// He gets it. Being kept by the watch for where he was is no part of it.
    pub fn is_judged(&mut self, what: What) {
        let sentence = self.sentence(what);
        if !what.is_stay() {
            self.judged.push(Judged {
                sentence,
                what,
                when: self.now,
                place: self.place,
            });
        }
    }

    /// When it is done, in the light of the next morning. Not on a Sunday or
    /// a feast.
    pub fn day_of_it(&self) -> Moment {
        let mut day = self.now.next(HOUR);
        while day.since(self.now) < WAITS || day.rest_day().is_some() {
            day = day.after(DAY);
        }
        day
    }

    /// They have him there and do with him what they want.
    pub fn is_held(&self) -> bool {
        self.doom.as_ref().is_some_and(|it| !it.over)
    }

    /// They bring him there with nothing in his hands or at his side, bare to
    /// the waist and barefoot for the whip, and in his shirt for the axe.
    pub fn bring_to(&mut self, sentence: Sentence) {
        if self.is_held() {
            return;
        }
        self.takes_along();
        self.man.put_away();
        for thing in [self.man.torch.take(), self.man.scabbard.take()] {
            thing.into_iter().for_each(|it| self.man.carry(it));
        }
        let keeps = |slot: Slot| match slot {
            Slot::Braies | Slot::Hose => true,
            Slot::Shirt | Slot::Boots => sentence == Sentence::Beheaded,
            _ => false,
        };
        let off: Vec<Slot> = (self.man.worn.keys().copied())
            .filter(|slot| !keeps(*slot))
            .collect();
        let bared = (off.into_iter())
            .filter_map(|slot| Some((slot, self.man.worn.remove(&slot)?)))
            .collect();
        self.doom = Some(Doom {
            sentence,
            bared,
            over: false,
        });
    }

    /// It is over, and his clothes lie there for him.
    pub fn let_go(&mut self) {
        if let Some(doom) = &mut self.doom {
            doom.over = true;
        }
    }

    /// He puts them on again. What he has put on since then he keeps on.
    pub fn puts_on(&mut self) {
        let Some(doom) = self.doom.take_if(|it| it.over) else {
            return;
        };
        let bare = |(slot, _): &(_, _)| !self.man.worn.contains_key(slot);
        let (on, spare): (Vec<_>, Vec<_>) = doom.bared.into_iter().partition(bare);
        self.man.worn.extend(on);
        for (_, thing) in spare {
            self.man.carry(thing);
        }
    }

    /// He goes away as he is and has them under his arm, which is in his pack.
    pub fn takes_along(&mut self) {
        let doom = self.doom.take_if(|it| it.over);
        for thing in doom.into_iter().flat_map(|it| it.bared.into_values()) {
            self.man.carry(thing);
        }
    }

    /// What he has of his strength, as far as he has eaten and slept, and as
    /// far as his back lets him.
    pub fn vigour(&self) -> f32 {
        let whipped = |it: &&Judged| it.sentence == Sentence::Whipped;
        let last = self.judged.iter().rev().find(whipped);
        let since = last.map_or(HEALS, |it| self.now.since(it.when) / DAY);
        let sore = 1. - (since / HEALS).clamp(0., 1.) as f32;
        self.man.body.vigour() * (1. - SORE * sore)
    }

    /// There is a way on from here. Nobody knows of anything for which he would
    /// have to die, and nobody has him.
    pub fn has_hope(&self) -> bool {
        let dies = |what: What| self.sentence(what) == Sentence::Beheaded;
        // What he took he can still give back.
        let lost = (self.deeds.iter()).any(|it| {
            let known = it.known.values().any(Known::blames);
            it.is_open() && known && it.what != What::Took && dies(it.what)
        });
        let locked = self.cell.is_some();
        !lost && !locked && self.led.is_none() && self.doom.is_none() && self.asked.is_none()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{How, Kinds};
    use Sentence::*;
    use glam::Vec3;

    fn parish() -> Parish {
        let items = [
            "short-linen",
            "linen-shirt",
            "wool-hose-right",
            "wool-hose-left",
            "laced-boot-right",
            "laced-boot-left",
            "leather-girdle",
            "iron-buckle",
            "leather-purse",
        ];
        let items = items.map(str::to_owned);
        Parish::begin(&Kinds::read().unwrap(), &items)
    }

    /// He gets what each of these costs him, one after the other.
    fn course(all: &[What]) -> Vec<Sentence> {
        let mut it = parish();
        for &what in all {
            it.is_judged(what);
        }
        it.judged.iter().map(|it| it.sentence).collect()
    }

    #[test]
    fn it_grows_harder_every_time() {
        use What::*;
        assert_eq!(course(&[Took, Took, Took]), [Kept, Whipped, Beheaded]);
        assert_eq!(course(&[Wounded, Wounded]), [Whipped, Beheaded]);
        assert_eq!(course(&[Wounded, Took]), [Whipped, Beheaded]);
        assert_eq!(course(&[Struck, Wounded, Took]), [Kept, Whipped, Beheaded]);
        assert_eq!(course(&[Killed]), [Beheaded]);
        // A blade alone never costs him his head.
        let drawn = [Drew, Drew, Struck, Drew];
        assert_eq!(course(&drawn), [Kept, Whipped, Whipped, Whipped]);
        // Nor does the watch count what only they mind.
        assert_eq!(course(&[Roamed, Trespassed, Roamed]), []);
        assert_eq!(course(&[Roamed, Took]), [Kept]);
    }

    #[test]
    fn york_locks_him_up_twice_and_knows_nothing_of_the_village() {
        use What::*;
        let mut it = parish();
        it.is_judged(Wounded);
        it.arrives(Place::York);
        for (what, gets) in [
            (Struck, Kept),
            (Wounded, Kept),
            (Struck, Whipped),
            (Wounded, Beheaded),
            (Killed, Beheaded),
        ] {
            assert_eq!(it.sentence(what), gets, "{what:?}");
            it.is_judged(what);
        }
        it.arrives(Place::Wharram);
        assert_eq!(it.sentence(Struck), Whipped);
    }

    #[test]
    fn it_is_done_on_the_next_morning_on_which_people_work() {
        let mut it = parish();
        let day = |it: &Parish| (it.day_of_it().date().day, it.day_of_it().hour().round());
        // It begins on Tuesday the fifth.
        it.now = it.now.next(14.);
        assert_eq!(day(&it), (6, 9.));
        it.now = it.now.next(2.);
        assert_eq!(day(&it), (6, 9.));
        // Too early for the same day.
        it.now = it.now.next(8.);
        assert_eq!(day(&it), (7, 9.));
        // The next day is a Sunday.
        while it.now.weekday() != 5 {
            it.now = it.now.after(DAY);
        }
        assert_eq!((it.now.date().day, day(&it)), (9, (11, 9.)));
    }

    #[test]
    fn he_feels_the_whip_for_days() {
        let mut it = parish();
        it.is_judged(What::Took);
        let whole = it.man.body.vigour();
        assert_eq!(it.vigour(), whole);
        it.is_judged(What::Took);
        let mut last = 0.6 * whole;
        for _ in 0..5 {
            assert!(it.vigour() > last && it.vigour() < whole);
            last = it.vigour();
            it.now = it.now.after(DAY);
        }
        assert_eq!(it.vigour(), whole);
    }

    #[test]
    fn a_morning_is_kept_for_him_until_it_is_too_late() {
        let mut it = parish();
        let first = it.now;
        it.dawns();
        assert_eq!(it.morning.as_ref().unwrap().now, first);
        it.now = first.after(DAY);
        it.is_judged(What::Took);
        it.is_judged(What::Took);
        it.dawns();
        it.now = first.after(2. * DAY);
        it.bury("nicholas");
        it.bring_to(Beheaded);
        // They have him already, and nothing leads on from here.
        it.dawns();
        let text = serde_json::to_string(&it).unwrap();
        let mut it: Parish = serde_json::from_str(&text).unwrap();
        // He can go back there as often as he likes.
        for _ in 0..2 {
            assert!(it.is_held() && it.is_dead("nicholas"));
            it.goes_back();
            assert_eq!((it.now, it.judged.len()), (first.after(DAY), 2));
            assert!(it.has_hope() && !it.is_dead("nicholas"));
            assert!(it.morning.as_ref().unwrap().morning.is_none());
            it.bury("nicholas");
            it.bring_to(Beheaded);
        }
    }

    #[test]
    fn he_gets_everything_back_that_they_took_off_him() {
        let mut it = parish();
        it.man.torch = Some(Thing::new("torch"));
        it.man.held = Some(Thing::new("loaf"));
        let worn = it.man.worn.clone();
        it.hand_over();
        let pieces = |it: &Parish| it.man.things().map(|(_, thing)| thing.count).sum::<u32>();
        let count = pieces(&it);
        it.bring_to(Whipped);
        let man = &it.man;
        assert!(man.torch.is_none() && man.held.is_none() && man.sword.is_none());
        let wears = |it: &Parish| it.man.worn.keys().copied().collect::<Vec<_>>();
        assert_eq!(wears(&it), [Slot::Braies, Slot::Hose]);
        it.check(&Kinds::read().unwrap()).unwrap();
        let text = serde_json::to_string(&it).unwrap();
        assert_eq!(serde_json::from_str::<Parish>(&text).unwrap(), it);
        // Whoever loads it brings him there once more.
        let doom = it.doom.clone();
        it.bring_to(Whipped);
        assert!(it.is_held() && it.doom == doom);
        // Nobody dresses while he is held.
        it.puts_on();
        assert_eq!(it.doom, doom);
        it.let_go();
        assert!(!it.is_held());
        // Only his sword stays with the constable, whether he puts them on or
        // goes away with them.
        let mut goes = it.clone();
        goes.takes_along();
        assert!(goes.doom.is_none() && goes.man.worn.len() == 2);
        assert_eq!(pieces(&goes), count);
        it.puts_on();
        assert!(it.doom.is_none());
        assert_eq!(it.man.worn, worn);
        assert_eq!(pieces(&it), count);
        // They are not lost either when he is brought there again.
        it.bring_to(Whipped);
        it.let_go();
        it.bring_to(Beheaded);
        assert_eq!(wears(&it), [Slot::Braies, Slot::Hose]);
        assert_eq!(pieces(&it), count);
        it.let_go();
        it.takes_along();
        it.man.worn.clone_from(&worn);
        it.bring_to(Beheaded);
        assert_eq!(
            wears(&it),
            [Slot::Braies, Slot::Hose, Slot::Shirt, Slot::Boots]
        );
    }

    #[test]
    fn there_is_hope_until_somebody_knows_what_he_has_to_die_for() {
        let mut it = parish();
        assert!(it.has_hope());
        let known = |it: &mut Parish, what: What| {
            let deed = it.did(what, Some("alan"), None, Vec3::ZERO);
            assert!(it.has_hope(), "nobody knows of it");
            let news = Known {
                how: How::Saw,
                since: it.now,
                at: [0.; 2],
                who: true,
                there: [0.; 2],
                lost: None,
                why: Default::default(),
            };
            it.deeds[deed].known.insert("nicholas".into(), news);
            deed
        };
        // The first wound costs him no more than his skin.
        let first = known(&mut it, What::Wounded);
        assert!(it.has_hope());
        it.is_judged(What::Wounded);
        assert!(!it.has_hope());
        it.deeds[first].settled = Some(it.now);
        assert!(it.has_hope());
        known(&mut it, What::Took);
        assert!(it.has_hope(), "he can give it back");
        known(&mut it, What::Killed);
        assert!(!it.has_hope());
    }
}
