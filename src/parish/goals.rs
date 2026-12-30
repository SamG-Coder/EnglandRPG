//! What waits for him somewhere, and where that is, for the compass: whoever has
//! something to say to him in the story, his work, what he owes, and the way
//! home.
use super::{DAY, Lock, PEOPLE, Parish, Place, Rounds, deeds::HIM, money::written, rounds::Days};
use glam::Vec2;
use std::collections::VecDeque;

/// He hears of his work so many hours before it begins, and of a debt so many
/// days before it is due.
const SOON: f64 = 3. * 3600.;
const DUE: f64 = 14. * DAY;
/// So near his bed he needs nobody to show him the way home, in metres.
const AT_HOME: f32 = 25.;

/// What kind of thing it is. Its colour and its letter say so on the compass.
/// None of the letters is one of a point of the compass.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
#[repr(u8)]
pub enum Kind {
    /// The story goes on there.
    Story,
    /// Somebody has asked him for something.
    Favour,
    /// The work that he has taken on.
    Work,
    /// Somebody wants money or an answer from him for what he has done.
    Law,
    /// His bed.
    Home,
}

impl Kind {
    pub const ALL: [Self; 5] = [Self::Story, Self::Favour, Self::Work, Self::Law, Self::Home];

    pub fn letter(self) -> char {
        match self {
            Self::Story => 'M',
            Self::Favour => 'F',
            Self::Work => 'J',
            Self::Law => 'L',
            Self::Home => 'H',
        }
    }

    /// As the screen shows it: gold, blue, green, red and linen.
    pub fn colour(self) -> [f32; 3] {
        match self {
            Self::Story => [0.76, 0.56, 0.17],
            Self::Favour => [0.22, 0.42, 0.64],
            Self::Work => [0.30, 0.50, 0.24],
            Self::Law => [0.66, 0.18, 0.14],
            Self::Home => [0.86, 0.80, 0.68],
        }
    }

    pub fn is_pale(self) -> bool {
        self == Self::Home
    }
}

/// Where it is.
#[derive(Clone, Debug, PartialEq)]
pub enum Aim {
    /// Wherever this one is now.
    Who(String),
    /// Metres east and north.
    At(Vec2),
}

#[derive(Clone, Debug, PartialEq)]
pub struct Goal {
    pub kind: Kind,
    /// A few words, such as the name of the one who waits.
    pub name: String,
    pub place: Place,
    pub aim: Aim,
}

/// The first road on the shortest way from one place to another.
pub fn road(from: Place, to: Place) -> Option<&'static Lock> {
    let mut seen = vec![from];
    let mut open: VecDeque<_> = Lock::out_of(from).map(|it| (it, it)).collect();
    while let Some((first, last)) = open.pop_front() {
        if last.to == to {
            return Some(first);
        }
        if !seen.contains(&last.to) {
            seen.push(last.to);
            open.extend(Lock::out_of(last.to).map(|it| (first, it)));
        }
    }
    None
}

impl Parish {
    /// All of it. What is worth more comes first.
    pub fn goals(&self) -> Vec<Goal> {
        let mut all: Vec<_> = self.talks_wait().collect();
        all.extend(self.work_waits());
        all.extend(self.law_waits());
        all.extend(self.bed_waits());
        all.sort_by_key(|it| it.kind);
        // Somebody may have two things to say. One sign is enough for him.
        let mut seen = vec![];
        all.retain(|it| {
            let new = !seen.contains(&(it.kind, it.aim.clone()));
            seen.push((it.kind, it.aim.clone()));
            new
        });
        all
    }

    /// Whoever has something to say to him now, where that one lives.
    fn talks_wait(&self) -> impl Iterator<Item = Goal> + '_ {
        let open = self.who_is_due().filter(|it| !self.is_dead(&it.with));
        open.filter_map(|talk| {
            let who = PEOPLE.get(&talk.with)?;
            let lives = |place: &Place| Rounds::at(*place).number(&who.id).is_some();
            Some(Goal {
                kind: Kind::Story,
                name: who.known().into(),
                place: Place::ALL.into_iter().find(lives)?,
                aim: Aim::Who(who.id.clone()),
            })
        })
    }

    /// The master, from a while before it begins until he has done his day.
    fn work_waits(&self) -> Option<Goal> {
        let calling = self.follows()?;
        let soon = (self.next_duty()).is_some_and(|at| (0. ..SOON).contains(&at.since(self.now)));
        (soon || self.next_task().is_some()).then(|| Goal {
            kind: Kind::Work,
            name: calling.name.clone(),
            place: Place::Wharram,
            aim: Aim::Who(calling.master.clone()),
        })
    }

    /// Those who still have money to get from him. While somebody is after him
    /// already nobody has to show him to them.
    fn law_waits(&self) -> Vec<Goal> {
        let owed = self.owed();
        let due = |it: &super::Debt| it.due.since(self.now) < DUE;
        let mut all: Vec<Goal> = vec![];
        for (_, it) in owed.iter().filter(|(_, it)| due(it)) {
            let aim = Aim::Who(it.to.clone());
            if all.iter().all(|goal| goal.aim != aim) {
                let sum = owed
                    .iter()
                    .filter(|(_, more)| more.to == it.to && due(more));
                let sum = sum.map(|(_, it)| it.sum).sum();
                all.push(Goal {
                    kind: Kind::Law,
                    name: format!("Pay {}", written(sum)),
                    place: Place::Wharram,
                    aim,
                });
            }
        }
        all
    }

    fn bed_waits(&self) -> Option<Goal> {
        let place = (self.story.who == HIM).then_some(Place::Wharram)?;
        let rounds = Rounds::at(place);
        let mother = rounds.number("margaret")?;
        let bed = rounds.spot(mother, rounds.bed(mother)?)[0];
        Some(Goal {
            kind: Kind::Home,
            name: "Home".into(),
            place,
            aim: Aim::At(bed),
        })
    }

    /// All of it for a map, each thing in its own place.
    pub fn all_there(&self) -> Vec<(Kind, Place, Vec2)> {
        let there = |goal: Goal| Some((goal.kind, goal.place, self.lies(&goal)?));
        self.goals().into_iter().filter_map(there).collect()
    }

    /// The point in its own place, if anybody can tell.
    fn lies(&self, goal: &Goal) -> Option<Vec2> {
        let who = match &goal.aim {
            Aim::At(at) => return Some(*at),
            Aim::Who(who) if self.is_dead(who) => return None,
            Aim::Who(who) => who,
        };
        let seen = self.folk.get(who).filter(|_| goal.place == self.place);
        seen.map(|it| Vec2::from(it.at)).or_else(|| {
            let rounds = Rounds::at(goal.place);
            let days = Days::around(self.now);
            let number = rounds.number(who)?;
            Some(rounds.whereabouts(&days, number, self.now).0)
        })
    }

    /// Where he has to go for it from here: to the thing itself, or to the road
    /// that leads to its place, and whether it is here at all.
    pub fn leads_to(&self, goal: &Goal) -> Option<(Vec2, bool)> {
        if goal.place != self.place {
            return Some((road(self.place, goal.place)?.at(0.), false));
        }
        Some((self.lies(goal)?, true))
    }

    /// The same with how far it is, for somebody who stands at this point.
    pub fn signs(&self, from: Vec2) -> Vec<(Goal, Vec2)> {
        let mut all = vec![];
        for mut goal in self.goals() {
            let Some((at, here)) = self.leads_to(&goal) else {
                continue;
            };
            let far = at.distance(from);
            if goal.kind == Kind::Home && here && far < AT_HOME {
                continue;
            }
            // Nobody reads single metres from afar.
            let step = if far < 50. { 5. } else { 10. };
            goal.name = if here {
                format!("{}   {} m", goal.name, (far / step).round() * step)
            } else {
                format!("{}, {}", goal.name, goal.place.name())
            };
            all.push((goal, at));
        }
        all
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Calling, Kinds};

    fn begun() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    #[test]
    fn every_kind_has_a_letter_that_is_no_point_of_the_compass() {
        let mut letters: Vec<_> = Kind::ALL.iter().map(|it| it.letter()).collect();
        letters.sort_unstable();
        letters.dedup();
        assert_eq!(letters.len(), Kind::ALL.len());
        assert!(letters.iter().all(|it| !"NESW".contains(*it)));
        for (i, kind) in Kind::ALL.iter().enumerate() {
            assert_eq!(*kind as usize, i);
        }
    }

    #[test]
    fn the_road_to_york_begins_at_the_edge_of_the_village() {
        let out = road(Place::Wharram, Place::York).unwrap();
        assert_eq!(out.to, Place::Way);
        assert_eq!(road(Place::Way, Place::York).unwrap().to, Place::York);
        assert!(road(Place::Wharram, Place::Wharram).is_none_or(|it| it.from == Place::Wharram));
    }

    #[test]
    fn whoever_has_something_to_say_is_shown_until_it_is_said() {
        let kinds = Kinds::read().unwrap();
        let first = &crate::parish::beginnings()[0];
        let mut it = Parish::begins(&kinds, first).unwrap();
        let waits = |it: &Parish| -> Vec<String> {
            let all = it.goals().into_iter();
            (all.filter(|goal| goal.kind == Kind::Story)
                .map(|goal| goal.name))
            .collect()
        };
        // There is more than one Richard in the village.
        assert_eq!(waits(&it), ["Richard Dobson"]);
        it.has_had("home-richard");
        assert_eq!(waits(&it), ["Margaret"]);
        it.buried.insert("margaret".into());
        assert!(waits(&it).is_empty());
    }

    #[test]
    fn home_is_shown_from_afar_and_not_beside_his_bed() {
        let mut it = begun();
        let home = |it: &Parish, from| {
            (it.signs(from).into_iter()).find(|(goal, _)| goal.kind == Kind::Home)
        };
        let (goal, bed) = home(&it, Vec2::splat(400.)).unwrap();
        assert!(goal.name.starts_with("Home   ") && goal.name.ends_with(" m"));
        assert!(home(&it, bed).is_none());
        // From York it is the road that he has to find first.
        it.place = Place::York;
        let (goal, at) = home(&it, bed).unwrap();
        assert_eq!(at, road(Place::York, Place::Wharram).unwrap().at(0.));
        assert!(goal.name.starts_with("Home, "), "{}", goal.name);
    }

    #[test]
    fn his_work_waits_from_the_morning_until_it_is_done() {
        let mut it = begun();
        let waits = |it: &Parish| it.goals().iter().any(|goal| goal.kind == Kind::Work);
        assert!(!waits(&it));
        let smith = Calling::under("nicholas").unwrap();
        it.serve(smith);
        let duty = it.next_duty().unwrap();
        it.now = duty.after(-2. * 3600.);
        assert!(waits(&it));
        it.now = duty.after(-6. * 3600.);
        assert!(!waits(&it));
        it.now = duty.after(60.);
        assert!(waits(&it));
    }

    #[test]
    fn a_debt_is_shown_once_it_is_nearly_due() {
        let mut it = begun();
        let due = it.owed()[0].1.due;
        let waits = |it: &Parish| it.goals().iter().any(|goal| goal.kind == Kind::Law);
        it.now = due.after(-20. * DAY);
        assert!(!waits(&it));
        it.now = due.after(-10. * DAY);
        assert!(waits(&it));
    }
}
