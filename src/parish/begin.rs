//! Where a new game can begin, and as whom. The beginnings stand in
//! `assets/story/beginnings.json`, with much more than what is read here.
use super::{Date, Kinds, Moment, Parish, Place, Purse, Thing, money::PENNY};
use glam::Vec2;
use serde::Deserialize;
use std::sync::LazyLock;

const FILE: &str = include_str!("../../assets/story/beginnings.json");

#[derive(Debug, Deserialize)]
pub struct Beginning {
    pub id: String,
    /// The person whom one plays.
    pub who: String,
    pub town: String,
    /// What stands under his picture.
    pub line: String,
    date: String,
    /// The hour of the sun.
    hour: f64,
    /// Without it nobody can begin there yet.
    first: Option<First>,
    /// The beginning before which this one is played.
    #[serde(default)]
    then: Option<String>,
    /// What stands in the dark between the two, such as how much later it is.
    #[serde(default)]
    between: String,
}

/// What he has when it begins, and where he is.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct First {
    place: Place,
    /// Metres east and north, and what he looks at.
    at: [[f32; 2]; 2],
    pence: u32,
    wears: Vec<String>,
    pack: Vec<String>,
    sword: Option<String>,
}

pub fn beginnings() -> &'static [Beginning] {
    static ALL: LazyLock<Vec<Beginning>> = LazyLock::new(|| {
        #[derive(Deserialize)]
        struct Book {
            beginnings: Vec<Beginning>,
        }
        let book: Book = serde_json::from_str(FILE).expect("the beginnings of the story");
        book.beginnings
    });
    &ALL
}

/// What is played before one of them, in another place and year.
fn before() -> &'static [Beginning] {
    static ALL: LazyLock<Vec<Beginning>> = LazyLock::new(|| {
        #[derive(Deserialize)]
        struct Book {
            #[serde(default)]
            before: Vec<Beginning>,
        }
        let book: Book = serde_json::from_str(FILE).expect("what is before the beginnings");
        book.before
    });
    &ALL
}

/// What stands in the dark before this one begins after another.
pub fn between(id: &str) -> &'static str {
    let mut all = before().iter();
    let it = all.find(|it| it.then.as_deref() == Some(id));
    it.map_or("", |it| it.between.as_str())
}

impl Beginning {
    pub fn is_ready(&self) -> bool {
        self.first.is_some()
    }

    /// What is played before it, and in which place.
    pub fn before(&self) -> Option<(&'static Self, Place)> {
        let follows = |it: &&Self| it.then.as_ref() == Some(&self.id);
        let it = before().iter().find(follows)?;
        Some((it, it.first.as_ref()?.place))
    }
}

impl Parish {
    /// He goes on at another beginning, with what he has said and learnt until
    /// then.
    pub fn begins_again(&self, kinds: &Kinds, id: &str) -> Option<Self> {
        let it = beginnings().iter().find(|it| it.id == id)?;
        let mut next = Self::begins(kinds, it)?;
        next.story = self.story.clone();
        next.man.skills = self.man.skills.clone();
        next.open = self.open.clone();
        Some(next)
    }

    /// Nothing of the story has happened yet, and it begins there. Nothing if
    /// nobody can begin there so far.
    pub fn begins(kinds: &Kinds, it: &Beginning) -> Option<Self> {
        let first = it.first.as_ref()?;
        let mut parish = Self::begin(kinds, &[]);
        parish.now = Moment::at(Date::read(&it.date), it.hour);
        parish.story.who.clone_from(&it.who);
        parish.place = first.place;
        // On the next morning there is bread and ale again.
        parish.laid = Some(parish.now);
        let [at, to] = first.at.map(Vec2::from);
        parish.stood = Some([at.extend(0.), (to - at).extend(0.)].map(Into::into));
        let man = &mut parish.man;
        man.purse = Purse::of(first.pence * PENNY);
        man.pack = first.pack.iter().map(|kind| Thing::new(kind)).collect();
        // Nobody has seen to it for a year.
        man.sword = first.sword.as_deref().map(|kind| Thing {
            worn: 0.6,
            ..Thing::new(kind)
        });
        for kind in &first.wears {
            let slot = kinds.get(kind).and_then(|it| it.slot)?;
            man.worn.insert(slot, Thing::new(kind));
        }
        man.put_girdle_on(kinds);
        Some(parish)
    }
}

#[cfg(test)]
mod tests {
    use super::super::{PEOPLE, Road};
    use super::*;

    #[test]
    fn everybody_who_can_be_played_begins_whole() {
        let kinds = Kinds::read().unwrap();
        let ready: Vec<_> = beginnings().iter().filter(|it| it.is_ready()).collect();
        assert!(ready.iter().any(|it| it.id == "wharram"));
        for it in beginnings() {
            assert!(PEOPLE.contains_key(&it.who) && !it.town.is_empty() && it.line.len() < 77);
            let parish = Parish::begins(&kinds, it);
            assert_eq!(parish.is_some(), it.is_ready(), "{}", it.id);
            let Some(parish) = parish else { continue };
            parish.check(&kinds).unwrap();
            assert_eq!(parish.story.who, it.who);
            // Somebody has something to say to him on the first day.
            let first = parish.who_is_due().next();
            assert!(first.is_some_and(|talk| talk.by == it.who), "{}", it.id);
            // And the way to the others is open to him.
            if parish.place != Place::Wharram {
                assert!(Road::between(parish.place, Place::Wharram).is_some());
            }
        }
    }

    #[test]
    fn he_comes_home_on_the_evening_before_the_first_morning() {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begins(&kinds, &beginnings()[0]).unwrap();
        let first = Parish::begin(&kinds, &[]).now;
        assert!((6.0..12.).contains(&(first.since(it.now) / 3600.)));
        assert_eq!(it.now.day_name(), "Monday the 4th of September");
        // Richard is the first with something to say, and nobody else before.
        let due: Vec<_> = it.who_is_due().map(|talk| talk.id.as_str()).collect();
        assert_eq!(due, ["home-richard"]);
        assert!(!it.table_waits());
        it.now = first;
        assert!(it.table_waits());
        it.now = Moment::at(Date::read("1368-09-04"), 19.);
        it.has_had("home-richard");
        it.has_had("home-margaret");
        assert_eq!(it.talk_with("margaret").unwrap().id, "home-table");
    }
}
