//! The streets of a town have names, and whoever turns into one hears which it
//! is.
use crate::site::Street;
use glam::Vec2;

/// A street is not wider than this from its houses to the other side, the
/// market place included, in metres.
const WIDE: f32 = 22.;
/// Seconds that he has to be in a street, and until it is named again.
const STAYS: f32 = 1.2;
const AGAIN: f32 = 240.;

#[derive(Default)]
pub(super) struct Streets {
    all: Vec<Street>,
    /// The street in which he is, and since when.
    here: Option<usize>,
    since: f32,
    /// Seconds since each was named.
    told: Vec<f32>,
}

impl Street {
    fn away(&self, at: Vec2) -> f32 {
        let legs = self.line.windows(2).map(|leg| {
            let [a, b] = [leg[0], leg[1]].map(Vec2::from);
            let along = (at - a).dot(b - a) / (b - a).length_squared().max(1e-6);
            at.distance(a.lerp(b, along.clamp(0., 1.)))
        });
        legs.fold(f32::INFINITY, f32::min)
    }
}

impl Streets {
    pub fn new(all: &[Street]) -> Self {
        Self {
            told: vec![AGAIN; all.len()],
            all: all.to_vec(),
            ..Default::default()
        }
    }

    /// The name to say now, if he has just turned into a street. While he has
    /// something else to hear it waits.
    pub fn enters(&mut self, at: Vec2, dt: f32, quiet: bool) -> Option<String> {
        self.told.iter_mut().for_each(|since| *since += dt);
        let far = self.all.iter().map(|it| it.away(at)).enumerate();
        let near = far.min_by(|a, b| a.1.total_cmp(&b.1));
        let here = near.filter(|(_, far)| *far < WIDE).map(|(i, _)| i);
        let name = |i: Option<usize>| i.map(|i| &self.all[i].name);
        if name(here) != name(self.here) {
            self.since = 0.;
        }
        (self.here, self.since) = (here, self.since + dt);
        let name = self.all[here?].name.clone();
        let same = |i: &usize| self.all[*i].name == name;
        let every: Vec<_> = (0..self.all.len()).filter(same).collect();
        let told = every.iter().any(|i| self.told[*i] < AGAIN);
        let stays = self.since > STAYS;
        let says = !told && quiet && stays;
        if says || told && stays {
            // The time until it is named again begins when he leaves it.
            every.into_iter().for_each(|i| self.told[i] = 0.);
        }
        says.then_some(name)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn town() -> Streets {
        let street = |name: &str, line: [[f32; 2]; 2]| Street {
            name: name.into(),
            line: line.to_vec(),
        };
        Streets::new(&[
            street("Goodramgate", [[0., 0.], [0., 80.]]),
            street("Goodramgate", [[6., 0.], [6., 80.]]),
            street("Petergate", [[0., 90.], [-60., 90.]]),
        ])
    }

    /// Walks for so many seconds, and says which names are heard.
    fn walk(streets: &mut Streets, from: [f32; 2], to: [f32; 2], seconds: f32) -> Vec<String> {
        let steps = (seconds * 20.) as usize;
        let at = |i: usize| Vec2::from(from).lerp(to.into(), i as f32 / steps as f32);
        (0..steps)
            .filter_map(|i| streets.enters(at(i), 0.05, true))
            .collect()
    }

    #[test]
    fn a_street_is_named_once_when_he_turns_into_it() {
        let mut town = town();
        assert_eq!(walk(&mut town, [3., 2.], [3., 78.], 40.), ["Goodramgate"]);
        assert_eq!(walk(&mut town, [3., 78.], [-40., 93.], 30.), ["Petergate"]);
        // He only looks back round the corner.
        assert!(walk(&mut town, [-3., 88.], [3., 70.], 10.).is_empty());
        assert!(walk(&mut town, [200., 0.], [260., 0.], 20.).is_empty());
    }

    #[test]
    fn a_name_waits_until_he_has_heard_the_rest() {
        let mut town = town();
        for _ in 0..200 {
            assert_eq!(town.enters(Vec2::new(3., 10.), 0.05, false), None);
        }
        let name = town.enters(Vec2::new(3., 10.), 0.05, true);
        assert_eq!(name.as_deref(), Some("Goodramgate"));
    }

    #[test]
    fn the_village_has_no_named_streets() {
        let mut none = Streets::new(&[]);
        assert_eq!(none.enters(Vec2::ZERO, 10., true), None);
    }
}
