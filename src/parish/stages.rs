//! The days that the road north takes (`assets/life/stages.json`). He rides in
//! a quarter of an hour what took weeks. Nothing jumps while he is awake:
//! whoever goes from one stage of the road into the next owes the days between
//! them, and they go by when he next sleeps in a bed.
use super::{Basis, DAY, Parish, Place};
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
    #[serde(rename = "basis")]
    _basis: Basis,
}

pub static STOPS: LazyLock<Vec<Stop>> = LazyLock::new(|| {
    read(include_str!("../../assets/life/stages.json")).expect("assets/life/stages.json")
});

fn read(text: &str) -> Result<Vec<Stop>> {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        stages: Vec<Stop>,
    }
    let all = serde_json::from_str::<File>(text)?.stages;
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
    Ok(all)
}

/// The stage to which a place belongs.
fn of(place: Place) -> Option<usize> {
    STOPS.iter().position(|it| it.places.contains(&place))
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
            if self.owed.remove(&next).is_none() {
                let stop = &STOPS[next];
                let days = if rides { stop.rider } else { stop.slow };
                self.owed.insert(next, days);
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

    /// They have gone by. He has eaten and slept on the way as long as he could
    /// pay for it.
    pub fn has_come(&mut self) {
        let days = std::mem::take(&mut self.owed).into_values().sum();
        self.lives_on_the_road(days, false);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Kinds;

    fn he() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    #[test]
    fn the_stages_are_those_of_the_road() {
        assert_eq!(STOPS.len(), 6);
        assert_eq!(STOPS.iter().map(|it| it.rider).sum::<u32>(), 23);
        assert_eq!(STOPS.iter().map(|it| it.slow).sum::<u32>(), 30);
        assert!(STOPS.last().unwrap().kilometres > 600.);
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
    fn he_pays_for_his_beds_as_long_as_he_can() {
        let mut it = he();
        it.goes_a_stage(Place::Mounth, Place::Ness);
        let before = it.man.purse.sum();
        it.has_come();
        let paid = before - it.man.purse.sum();
        assert!(paid > 0 && paid <= 7 * 3 * crate::parish::money::PENNY);
        let text = serde_json::to_string(&it).unwrap();
        let again: Parish = serde_json::from_str(&text).unwrap();
        assert_eq!(again.days_owed(), 0);
    }
}
