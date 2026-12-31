//! The days that the road north takes (`assets/life/stages.json`). He rides in
//! a quarter of an hour what took weeks. Nothing jumps while he is awake:
//! whoever goes from one stage of the road into the next owes the days between
//! them, and they go by when he next sleeps in a bed.
use super::{Basis, DAY, Horse, Parish, Place, money::PENNY};
use anyhow::{Result, ensure};
use serde::Deserialize;
use std::sync::LazyLock;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Stop {
    pub name: String,
    places: Vec<Place>,
    /// From York.
    pub kilometres: f32,
    /// Days from the stage before it, on a horse of his own and otherwise.
    rider: u32,
    slow: u32,
    /// Pence for a night in the house beside the road, if one stands there.
    #[serde(default)]
    bed: Option<f32>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

/// What a day on the road costs him, and what it costs him for his horse, in
/// pence.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Costs {
    day: f32,
    horse: f32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Road {
    #[serde(rename = "about")]
    _about: String,
    costs: Costs,
    stages: Vec<Stop>,
}

static ROAD: LazyLock<Road> = LazyLock::new(|| {
    read(include_str!("../../assets/life/stages.json")).expect("assets/life/stages.json")
});

fn read(text: &str) -> Result<Road> {
    let road: Road = serde_json::from_str(text)?;
    let all = &road.stages;
    ensure!(all.len() > 1, "a road has two ends");
    for (i, stop) in all.iter().enumerate() {
        let known = |place: &Place| all[..i].iter().any(|it| it.places.contains(place));
        ensure!(
            !stop.places.iter().any(known),
            "{} is there twice",
            stop.name
        );
        let first = i == 0;
        ensure!(
            first == (stop.rider == 0) && stop.rider <= stop.slow,
            "nobody comes to {} in these days",
            stop.name
        );
        ensure!(
            first || stop.kilometres > all[i - 1].kilometres,
            "{} lies behind the one before it",
            stop.name
        );
    }
    Ok(road)
}

/// The same in farthings.
fn farthings(pence: f32) -> u32 {
    (pence * PENNY as f32).round() as u32
}

/// What a day on any road costs him, in farthings.
pub(super) fn day() -> u32 {
    farthings(ROAD.costs.day)
}

/// The stage to which a place belongs.
fn of(place: Place) -> Option<usize> {
    let mut all = ROAD.stages.iter();
    all.position(|it| it.places.contains(&place))
}

impl Parish {
    /// He goes on from one place into another one on his own way. If he comes
    /// back before he has slept, it is as if he had not been there.
    pub(super) fn goes_a_stage(&mut self, from: Place, to: Place) {
        let Some((from, to)) = of(from).zip(of(to)) else {
            return;
        };
        // Whoever goes with a carrier comes no faster than that one, even on the
        // back of one of his ponies.
        let rides = self.mounted.is_some() || self.rope.is_some();
        let rides = rides && self.paid.is_none();
        for next in from.min(to) + 1..=from.max(to) {
            let along = self.fodder.remove(&next);
            if self.owed.remove(&next).is_none() {
                debug_assert!(!along);
                let stop = &ROAD.stages[next];
                let days = if rides { stop.rider } else { stop.slow };
                self.owed.insert(next, days);
                if rides {
                    self.fodder.insert(next);
                }
            }
        }
    }

    /// So many days lie behind him that have not gone by yet.
    pub fn days_owed(&self) -> u32 {
        self.owed.values().sum()
    }

    /// The seconds that go by if he sleeps until this moment of the next
    /// morning, with the days of the road.
    pub fn sleeps_off(&self, night: f64) -> f64 {
        night + f64::from(self.days_owed()) * DAY
    }

    /// They have gone by, and so has this night. He has eaten and slept on the way
    /// as long as he could pay for it, and so has his horse. Returns what all of it
    /// has cost him, in farthings.
    pub fn has_come(&mut self) -> u32 {
        let had = self.man.purse.sum();
        let horse = farthings(ROAD.costs.horse);
        let fodder = std::mem::take(&mut self.fodder);
        let owed = std::mem::take(&mut self.owed).into_iter();
        let costs = owed.flat_map(|(stage, days)| {
            let along = if fodder.contains(&stage) { horse } else { 0 };
            (0..days).map(move |_| day() + along)
        });
        self.lives_on_the_road(costs.collect(), false);
        let bed = of(self.place).and_then(|it| ROAD.stages[it].bed);
        if let Some(bed) = bed {
            // Nobody is sent out into the night who has less.
            let along = if self.has_his_horse_here() { horse } else { 0 };
            let sum = (farthings(bed) + along).min(self.man.purse.sum());
            let paid = self.man.purse.pay(sum);
            debug_assert!(paid);
        }
        had - self.man.purse.sum()
    }

    /// One that he has brought himself stands in this place.
    fn has_his_horse_here(&self) -> bool {
        let mut here = self.left.iter().filter(|(_, it)| it.place == self.place);
        here.any(|(id, _)| Horse::of(id).is_some_and(|it| !it.is_on_the_road()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Kinds, money::Purse};
    use glam::Vec2;

    fn he() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    #[test]
    fn the_stages_are_those_of_the_road() {
        let stops = &ROAD.stages;
        assert_eq!(stops.len(), 6);
        assert_eq!(stops.iter().map(|it| it.rider).sum::<u32>(), 23);
        assert_eq!(stops.iter().map(|it| it.slow).sum::<u32>(), 30);
        assert!(stops.last().unwrap().kilometres > 600.);
        // The legs of the older journey count their days themselves.
        assert_eq!(of(Place::Galtres), None);
    }

    #[test]
    fn he_owes_the_days_until_he_sleeps() {
        let mut it = he();
        it.goes_a_stage(Place::York, Place::Vale);
        assert_eq!(it.days_owed(), 0);
        it.mounted = Some("brown".into());
        it.goes_a_stage(Place::Vale, Place::Wear);
        it.goes_a_stage(Place::Wear, Place::Tweed);
        assert_eq!(it.days_owed(), 9);
        assert_eq!(it.sleeps_off(3600.), 3600. + 9. * DAY);
        // On his own feet the last part is slower.
        it.mounted = None;
        it.goes_a_stage(Place::Tweed, Place::Tay);
        assert_eq!(it.days_owed(), 16);
        it.has_come();
        assert_eq!(it.days_owed(), 0);
        it.goes_a_stage(Place::Tay, Place::Tweed);
        assert_eq!(it.days_owed(), 7);
    }

    #[test]
    fn whoever_turns_round_owes_nothing() {
        let mut it = he();
        for _ in 0..3 {
            it.goes_a_stage(Place::Vale, Place::Wear);
            assert_eq!(it.days_owed(), 5);
            it.goes_a_stage(Place::Wear, Place::Vale);
            assert_eq!(it.days_owed(), 0);
        }
    }

    #[test]
    fn his_horse_eats_on_the_way_and_where_he_sleeps() {
        let mut it = he();
        let brown = Horse::of("brown").unwrap();
        it.man.purse = Purse::of(1000 * PENNY);
        it.man.beasts.push(crate::parish::Thing::new("brown"));
        let cost = |it: &mut Parish| it.has_come() as f32 / PENNY as f32;
        // On his own feet: five days, and a bed at the end of them.
        it.place = Place::Vale;
        it.goes_a_stage(Place::Vale, Place::Wear);
        it.arrives(Place::Wear);
        assert_eq!(cost(&mut it), 5. * 3. + 0.5);
        // Another night there costs him his bed.
        assert_eq!(cost(&mut it), 0.5);
        // With her he is there sooner, and pays for both of them.
        it.mounted = Some("brown".into());
        it.goes_a_stage(Place::Wear, Place::Tweed);
        it.arrives(Place::Tweed);
        it.mounted = None;
        it.leaves(brown, [Vec2::ZERO, Vec2::Y], None, true);
        assert_eq!(cost(&mut it), 5. * 6. + 3.5);
        assert_eq!(cost(&mut it), 3.5);
        // Whoever turns round pays for no day, for her neither.
        it.rope = Some("brown".into());
        it.goes_a_stage(Place::Tweed, Place::Tay);
        it.goes_a_stage(Place::Tay, Place::Tweed);
        assert!(it.fodder.is_empty() && it.days_owed() == 0);
        // In a place of his own, or with an empty purse, he pays nothing.
        it.rope = None;
        it.arrives(Place::York);
        assert_eq!(cost(&mut it), 0.);
        it.arrives(Place::Tay);
        it.man.purse = Purse::of(1);
        assert_eq!(cost(&mut it), 0.25);
        assert_eq!(cost(&mut it), 0.);
    }

    #[test]
    fn he_pays_for_his_beds_as_long_as_he_can() {
        let mut it = he();
        it.goes_a_stage(Place::Mounth, Place::Ness);
        let paid = it.has_come();
        assert!(paid > 0 && paid <= 7 * 3 * crate::parish::money::PENNY);
        let text = serde_json::to_string(&it).unwrap();
        let again: Parish = serde_json::from_str(&text).unwrap();
        assert_eq!(again.days_owed(), 0);
    }
}
