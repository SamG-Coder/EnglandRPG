//! What a place with officers of its own does about him (`Court`): the city of
//! York, and Castle Urquhart. For a broken peace they take money first. Whoever
//! does not pay goes to prison, each time for longer. If he gets away there is a
//! price on his head, and whoever keeps the peace there knows him when he comes
//! back. docs/history/york.md and punishments.md say what is known of it.
use super::{
    Court, DAY, Deed, HIM, How, Known, Moment, Parish, Place, Sentence, Thing, What, close,
    deeds::Hints, money::SHILLING, rounds::Rounds,
};
use serde::{Deserialize, Serialize};

/// The sword at the side of an officer. C
const SWORD: &str = "durham";
/// Nobody pays more than so many times the first fine. Older deeds than this do
/// not count, in seconds. C
const MOST: usize = 4;
const FORGOTTEN: f64 = 60. * DAY;
/// They keep him for so many days: the first time, for blood, and what each
/// time before adds to it. C
const DAYS: [f64; 3] = [1., 3., 2.];
/// The bread of the prison leaves him no hungrier and no more tired than this.
/// C
const FED: f32 = 0.55;

/// They have locked him in.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Cell {
    /// Until this moment.
    pub until: Moment,
    /// What is done to him then, if they do not only let him go.
    #[serde(default)]
    pub then: Option<Sentence>,
    /// They are letting him out.
    #[serde(default)]
    pub out: bool,
}

/// What a deed costs in York, in farthings. London took half a mark for a drawn
/// blade, three shillings for a blow and twenty for blood (E). A quarter of that
/// is a sum that he can earn (C). A death cannot be paid for, and that is the
/// price that whoever brings him gets.
fn price(what: What) -> u32 {
    match what {
        What::Roamed | What::Trespassed => 0,
        What::Struck => 3 * SHILLING / 4,
        What::Drew | What::Took => 5 * SHILLING / 3,
        What::Wounded => 5 * SHILLING,
        What::Killed => 40 * SHILLING,
    }
}

impl Parish {
    /// The officers of the place where he is have their swords at their sides.
    pub(super) fn arms_the_watch(&mut self) {
        if let Some(court) = Court::of(self.place) {
            for it in court.officers() {
                let own = self.swords.entry(it.id.clone());
                own.or_insert_with(|| Thing::new(SWORD));
            }
        }
    }

    /// He has got away from them, or comes back. Whoever keeps the peace there
    /// has heard of it by now and knows whom to look for, but not where he is.
    pub(super) fn is_named(&mut self, now: Moment) {
        let court = Court::of(self.place);
        for deed in self.deeds.iter_mut().filter(|it| it.is_open()) {
            let knows = |(who, it): &(&String, &Known)| it.who && !close(who, HIM);
            let Some((by, known)) = deed.known.iter().find(knows) else {
                continue;
            };
            let news = Known {
                how: How::Told(by.clone()),
                since: now,
                at: known.at,
                who: true,
                there: known.there,
                lost: Some(now.after(-DAY)),
                why: Hints::new(),
            };
            if let Some(court) = court {
                for it in court.officers().filter(|it| !self.buried.contains(&it.id)) {
                    let known = deed.known.entry(it.id.clone()).or_insert(news.clone());
                    (known.who, known.lost) = (true, news.lost);
                }
            }
        }
    }

    /// He leaves with deeds for which somebody would still take him.
    pub(super) fn gets_away(&mut self) {
        for deed in self.deeds.iter_mut().filter(|it| it.is_open()) {
            if deed
                .known
                .iter()
                .any(|(who, it)| it.who && !close(who, HIM))
            {
                deed.fled = true;
                deed.force = None;
                deed.refused.clear();
            }
        }
    }

    /// What each of the open deeds of one place costs him now that somebody
    /// there knows of. It grows with every one that he has paid for lately, and
    /// whoever has run away pays half as much again.
    fn fines<'a>(&self, deeds: &'a [Deed]) -> impl Iterator<Item = (usize, u32)> + 'a {
        let now = self.now;
        let known = |it: &Deed| it.known.iter().any(|(who, it)| it.who && !close(who, HIM));
        let counts = move |it: &&Deed| !it.what.is_stay() && known(it);
        let paid = |it: &&Deed| !it.is_open() && now.since(it.when) < FORGOTTEN;
        let before = deeds.iter().filter(counts).filter(paid).count();
        let times = 1 + before.min(MOST - 1) as u32;
        let open = move |(_, it): &(usize, &'a Deed)| it.is_open() && counts(it);
        (deeds.iter().enumerate().filter(open)).map(move |(d, it)| {
            let own = price(it.what) * times;
            (d, if it.fled { own + own / 2 } else { own })
        })
    }

    /// What is on his head in the place where he is.
    pub fn bounty(&self) -> u32 {
        self.fines(&self.deeds).map(|(_, sum)| sum).sum()
    }

    /// The same for every place that has a price on his head.
    pub fn bounties(&self) -> Vec<(Place, u32)> {
        let here = (&self.place, &self.deeds);
        let all = self.cases.iter().chain([here]);
        let sum = |deeds| self.fines(deeds).map(|(_, sum)| sum).sum();
        let mut all: Vec<_> = all.map(|(place, deeds)| (*place, sum(deeds))).collect();
        all.retain(|(_, sum)| *sum > 0);
        all.sort_unstable();
        all
    }

    /// Until when they keep him in prison for this. Each time it is longer.
    pub fn term(&self, what: What) -> Moment {
        let before = self.judged.iter().filter(|it| it.place == self.place);
        let [once, blood, more] = DAYS;
        let first = match what {
            What::Killed => Court::of(self.place).map_or(blood, |it| it.killing),
            What::Wounded => blood,
            _ => once,
        };
        let days = first + more * before.count() as f64;
        let dawn = self.now.next(self.place.daylight(self.now)[0] + 1.);
        dawn.after((days - 1.) * DAY)
    }

    /// He has had bread and water, and straw to sleep on.
    pub fn fed(&mut self) {
        let body = &mut self.man.body;
        (body.hunger, body.tired) = (body.hunger.min(FED), body.tired.min(FED));
    }

    /// The point where somebody stands in one of the places here.
    pub fn spot_of(&self, place: &str) -> Option<[glam::Vec2; 2]> {
        let all = Rounds::at(self.place);
        let [at, front] = all.places[all.place(place)?].spot(0);
        Some([at, at + front])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Kinds;
    use glam::Vec3;

    fn court() -> &'static Court {
        Court::of(Place::York).unwrap()
    }

    fn york() -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.arrives(Place::York);
        it
    }

    /// Somebody of York sees it.
    fn seen(it: &mut Parish, what: What) -> usize {
        let deed = it.did(what, Some("york-alan-cundall"), None, Vec3::ZERO);
        let known = Known {
            how: How::Saw,
            since: it.now,
            at: [0.; 2],
            who: true,
            there: [0.; 2],
            lost: None,
            why: Hints::new(),
        };
        it.deeds[deed].known.insert("york-peter-drax".into(), known);
        deed
    }

    #[test]
    fn york_has_officers_with_swords_and_the_village_has_none_of_them() {
        assert!(court().officers().count() >= 6);
        assert!(
            court()
                .officers()
                .all(|it| it.id.starts_with("york-") && it.is_man())
        );
        let village = Parish::begin(&Kinds::read().unwrap(), &[]);
        assert!(
            court()
                .officers()
                .all(|it| !village.swords.contains_key(&it.id))
        );
        let it = york();
        assert!(
            court()
                .officers()
                .all(|who| it.swords.contains_key(&who.id))
        );
        it.check(&Kinds::read().unwrap()).unwrap();
    }

    #[test]
    fn whoever_runs_away_has_a_price_on_his_head_until_he_pays() {
        let mut it = york();
        assert!(it.bounty() == 0 && it.bounties().is_empty());
        it.did(What::Struck, Some("york-alan-cundall"), None, Vec3::ZERO);
        assert_eq!(it.bounty(), 0, "nobody knows of it");
        let blow = seen(&mut it, What::Struck);
        let blood = seen(&mut it, What::Wounded);
        let fines: Vec<_> = it.fines(&it.deeds).collect();
        assert_eq!(fines, [(blow, 36), (blood, 240)]);
        assert_eq!(it.bounty(), 276);
        it.deeds[blood].force = Some(it.now);
        it.arrives(Place::Way);
        assert_eq!(it.bounty(), 0);
        assert_eq!(it.bounties(), [(Place::York, 54 + 360)]);
        let text = serde_json::to_string(&it).unwrap();
        let mut it: Parish = serde_json::from_str(&text).unwrap();
        it.arrives(Place::York);
        // Every officer knows him now, and nobody goes for him before he sees
        // him.
        for who in court().officers() {
            let known = it.deeds[blood].knows(&who.id).unwrap();
            assert!(known.lost.is_some());
        }
        assert!(it.deeds[blood].force.is_none() && !it.is_hunted());
        for deed in [blow, blood] {
            it.deeds[deed].settled = Some(it.now);
        }
        assert!(it.bounties().is_empty());
        // The next time it is dearer.
        seen(&mut it, What::Struck);
        assert_eq!(it.bounty(), 3 * 36);
    }

    #[test]
    fn they_keep_him_longer_every_time() {
        let mut it = york();
        let mut last = 0.;
        for _ in 0..3 {
            let long = it.term(What::Struck).since(it.now);
            assert!(long > last + if last > 0. { DAY } else { 0. });
            assert!(it.term(What::Wounded).since(it.now) > long);
            last = long;
            it.is_judged(What::Struck);
        }
    }
}
