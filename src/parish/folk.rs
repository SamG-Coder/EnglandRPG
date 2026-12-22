//! The people of the parish: where each of them is, and where he belongs at
//! each hour. A place is a spot where something is done. A round leads one
//! person through his places in the course of a day. Both are data in
//! `assets/life`, with the lanes that lead from one place to another.
use super::Moment;
use anyhow::{Context, Result, ensure};
use glam::Vec2;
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
    Work,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Person {
    /// Metres east and north.
    pub at: [f32; 2],
    /// The place where he is, or to which he goes.
    pub place: String,
    /// What he does there. Nothing while he is on his way.
    pub does: Option<Act>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Place {
    pub id: String,
    pub at: [f32; 2],
    /// The side that he has before him there.
    pub faces: [f32; 2],
    pub does: Act,
    /// Where it comes from.
    basis: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Lane {
    name: String,
    points: Vec<[f32; 2]>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Map {
    #[serde(rename = "about")]
    _about: String,
    lanes: Vec<Lane>,
    places: Vec<Place>,
}

/// He sets out at this hour, to this place.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Leg {
    from: f64,
    to: String,
    /// Its number in the list of places.
    #[serde(skip)]
    place: usize,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Round {
    who: String,
    /// Metres in a second.
    pub pace: f32,
    basis: String,
    /// The legs of a working day, from morning to night.
    work: Vec<Leg>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Days {
    #[serde(rename = "about")]
    _about: String,
    rounds: Vec<Round>,
}

/// Where somebody belongs.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Due {
    pub place: usize,
    /// Where he was before, and how many seconds ago he set out from there.
    pub before: usize,
    pub since: f64,
}

pub struct Rounds {
    pub places: Vec<Place>,
    pub lanes: Vec<Vec<Vec2>>,
    rounds: Vec<Round>,
}

impl Rounds {
    pub fn read() -> Result<Self> {
        Self::of(
            include_str!("../../assets/life/places.json"),
            include_str!("../../assets/life/rounds.json"),
        )
    }

    pub fn of(places: &str, rounds: &str) -> Result<Self> {
        let map: Map = serde_json::from_str(places).context("reading the places")?;
        let days: Days = serde_json::from_str(rounds).context("reading the daily rounds")?;
        let mut it = Self {
            places: map.places,
            lanes: vec![],
            rounds: days.rounds,
        };
        for Lane { name, points } in map.lanes {
            ensure!(points.len() > 1, "a lane needs two ends: {name}");
            it.lanes.push(points.into_iter().map(Vec2::from).collect());
        }
        for (i, place) in it.places.iter().enumerate() {
            ensure!(
                it.number(&place.id) == Some(i) && !place.basis.is_empty(),
                "{} is in the list twice or has no basis",
                place.id
            );
        }
        let numbers: BTreeMap<_, _> = (it.places.iter().zip(0..))
            .map(|(place, i)| (place.id.clone(), i))
            .collect();
        for round in &mut it.rounds {
            let who = &round.who;
            let hours: Vec<f64> = round.work.iter().map(|leg| leg.from).collect();
            ensure!(
                hours.len() > 1
                    && hours.is_sorted_by(|a, b| a < b)
                    && hours.iter().all(|hour| (0.0..24.).contains(hour))
                    && (0.5..2.).contains(&round.pace)
                    && !round.basis.is_empty(),
                "the round of {who} does not add up"
            );
            for leg in &mut round.work {
                let place = numbers.get(&leg.to);
                leg.place = *place.with_context(|| format!("{who} goes to {}", leg.to))?;
            }
        }
        Ok(it)
    }

    /// The number of a place.
    pub fn number(&self, id: &str) -> Option<usize> {
        self.places.iter().position(|place| place.id == id)
    }

    pub fn of_whom(&self, who: &str) -> Option<&Round> {
        self.rounds.iter().find(|round| round.who == who)
    }
}

impl Round {
    pub fn due(&self, now: Moment) -> Due {
        let hour = now.hour();
        // Until the first leg of the day the last one still counts.
        let last = self.work.len() - 1;
        let i = (self.work.iter().rposition(|leg| leg.from <= hour)).unwrap_or(last);
        Due {
            place: self.work[i].place,
            before: self.work[(i + last) % (last + 1)].place,
            since: (hour - self.work[i].from).rem_euclid(24.) * 3600.,
        }
    }

    /// From where to where he goes in the course of a day.
    pub fn legs(&self) -> impl Iterator<Item = [usize; 2]> + '_ {
        let to = self.work.iter().map(|leg| leg.place);
        to.clone().zip(to.cycle().skip(1)).map(|(a, b)| [a, b])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Date;

    #[test]
    fn everybody_works_by_day_eats_at_noon_and_sleeps_at_night() {
        let rounds = Rounds::read().unwrap();
        let day = Date {
            year: 1368,
            month: 9,
            day: 5,
        };
        for round in &rounds.rounds {
            let does = |hour| {
                let due = round.due(Moment::at(day, hour));
                rounds.places[due.place].does
            };
            for (hour, act) in [
                (0., Act::Sleep),
                (5., Act::Sleep),
                (8., Act::Work),
                (12.5, Act::Eat),
                (16., Act::Work),
                (19., Act::Eat),
                (23.9, Act::Sleep),
            ] {
                assert_eq!(does(hour), act, "{} at {hour}", round.who);
            }
        }
    }

    #[test]
    fn a_leg_counts_from_the_hour_at_which_he_sets_out() {
        let rounds = Rounds::read().unwrap();
        let round = rounds.of_whom("nicholas").unwrap();
        let day = Date {
            year: 1368,
            month: 9,
            day: 5,
        };
        let at = |hour| {
            let due = round.due(Moment::at(day, hour));
            let id = |i: usize| rounds.places[i].id.as_str();
            (id(due.before), id(due.place), due.since.round())
        };
        let (bed, hearth, stand) = ("north-house-bed", "north-house-hearth", "smith-stand");
        assert_eq!(at(5.75), (bed, stand, 0.));
        assert_eq!(at(11.75), (bed, stand, 6. * 3600.));
        assert_eq!(at(12.5), (stand, hearth, 1800.));
        // He went to bed on the day before.
        assert_eq!(at(1.4), (hearth, bed, 5. * 3600.));
        assert_eq!(round.legs().count(), 5);
        assert!(rounds.of_whom("nobody").is_none());
    }

    #[test]
    fn those_who_have_a_round_live_in_the_village() {
        let all = include_str!("../../assets/story/residents.json");
        let all: serde_json::Value = serde_json::from_str(all).unwrap();
        let people = all["people"].as_array().unwrap();
        for round in &Rounds::read().unwrap().rounds {
            let known = |p: &serde_json::Value| p["id"].as_str() == Some(&round.who);
            assert!(people.iter().any(known), "who is {}?", round.who);
        }
        // Somebody goes to a place that nobody knows.
        let rounds = include_str!("../../assets/life/rounds.json").replace("\"cart\"", "\"inn\"");
        let places = include_str!("../../assets/life/places.json");
        assert!(Rounds::of(places, &rounds).is_err());
    }
}
