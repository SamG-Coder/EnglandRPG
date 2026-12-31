//! The people of the parish: where each of them is, what he does there, and
//! what others can ask about him.
use super::{Moment, Parish, Rounds};
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// Everybody by his name in `assets/story/residents.json`.
pub type Folk = BTreeMap<String, Person>;

/// What is done in a place.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Act {
    Sleep,
    Eat,
    /// His trade, or whatever else has to be done.
    Work,
    /// He sits or stands about, alone or with others.
    Rest,
    Pray,
    /// He keeps watch at night.
    Watch,
    /// He is outside of the parish. Nobody here sees or hears him.
    Away,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Person {
    /// Metres east and north.
    pub at: [f32; 2],
    /// The side that he has before him.
    #[serde(default)]
    pub faces: [f32; 2],
    /// The place where he is, or to which he goes.
    pub place: String,
    /// What he does there. Nothing while he is on his way.
    pub does: Option<Act>,
    /// Where somebody speaks to him or something is wrong, and until when he
    /// minds it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub called: Option<([f32; 2], Moment)>,
}

/// Somebody goes somewhere else than his day would lead him. Whoever sends him
/// keeps it up to date, and he goes back to his day once it is gone.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Errand {
    /// Metres east and north.
    pub to: [f32; 2],
    /// He stops so many metres before it, and turns to it there.
    pub near: f32,
    /// Metres in a second.
    pub pace: f32,
    /// He goes to that very point, because he has work to do there.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub post: Option<Stand>,
}

/// How somebody stands at his work.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Stand {
    /// The side before him, and what he looks at.
    pub faces: [f32; 2],
    pub looks: [f32; 3],
    /// He has his hands full, and turns round to nobody.
    pub busy: bool,
    /// He does something to somebody there, and comes as near to him as that
    /// takes.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub touches: bool,
    /// He sits there, if there is a seat, and stays so whoever speaks to him.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub sits: bool,
}

impl Errand {
    /// The same in a place whose measures lie so far from these.
    pub fn shifted(self, by: Vec3) -> Self {
        let post = self.post.map(|post| Stand {
            looks: (Vec3::from(post.looks) + by).into(),
            ..post
        });
        Self {
            to: (Vec2::from(self.to) + by.truncate()).into(),
            post,
            ..self
        }
    }
}

impl Person {
    /// He is in the parish.
    pub fn here(&self) -> bool {
        self.does != Some(Act::Away)
    }

    pub fn awake(&self) -> bool {
        self.here() && self.does != Some(Act::Sleep)
    }
}

/// What the other systems can ask.
impl Parish {
    /// Whether somebody is awake. Nobody is of whom nothing is known.
    pub fn awake(&self, who: &str) -> bool {
        self.folk.get(who).is_some_and(Person::awake)
    }

    /// Whether he is at his place of work and does it.
    pub fn at_work(&self, who: &str) -> bool {
        (self.folk.get(who)).is_some_and(|it| it.does == Some(Act::Work))
    }

    /// Whether he is in the house where he sleeps, or in its yard.
    pub fn at_home(&self, who: &str) -> bool {
        let all = Rounds::at(self.place);
        let home = || {
            let it = self.folk.get(who).filter(|it| it.does.is_some())?;
            let place = &all.places[all.place(&it.place)?];
            Some(place.house.as_ref()? == &all.rounds[all.number(who)?].home)
        };
        home().unwrap_or(false)
    }

    /// Somebody speaks to him from this point, or something is wrong there. He
    /// stops, turns round to it and minds it for so many seconds of the
    /// village. Whoever goes on speaking calls again.
    pub fn call(&mut self, who: &str, from: Vec2, seconds: f64) {
        let until = self.now.after(seconds);
        if let Some(it) = self.folk.get_mut(who).filter(|it| it.awake()) {
            it.called = Some((from.to_array(), until));
        }
    }
}

#[cfg(test)]
pub(super) mod tests;
