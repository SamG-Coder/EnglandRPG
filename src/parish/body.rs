//! Hunger and tiredness. They make him slower and weaker by an amount he
//! feels, and never kill him.
use serde::{Deserialize, Serialize};

/// Hours from a full meal until he is as hungry as he gets, and from a full
/// night until he is as tired as he gets. A night's sleep takes this long.
const FAST: f64 = 14.;
const AWAKE: f64 = 20.;
const NIGHT: f64 = 7.5;
/// What he loses of his strength at the most, to each of the two.
const HUNGRY: f32 = 0.18;
const TIRED: f32 = 0.22;

/// Both go from nothing to one.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Body {
    pub hunger: f32,
    pub tired: f32,
}

impl Default for Body {
    fn default() -> Self {
        Self {
            hunger: 0.4,
            tired: 0.05,
        }
    }
}

impl Body {
    /// So many seconds of the village go by.
    pub fn pass(&mut self, seconds: f64, asleep: bool) {
        let hours = seconds / 3600.;
        let slow = if asleep { 0.5 } else { 1. };
        self.hunger = (self.hunger + (slow * hours / FAST) as f32).clamp(0., 1.);
        let rest = if asleep { -1. / NIGHT } else { 1. / AWAKE };
        self.tired = (self.tired + (rest * hours) as f32).clamp(0., 1.);
    }

    /// Eat or drink. `fill` is the share of a full meal.
    pub fn eat(&mut self, fill: f32) {
        self.hunger = (self.hunger - fill.max(0.)).max(0.);
    }

    /// What is left of his strength and his breath, up to one. The first
    /// hours do nothing.
    pub fn vigour(self) -> f32 {
        let felt = |x: f32| {
            let t = ((x - 0.45) / 0.55).clamp(0., 1.);
            t * t * (3. - 2. * t)
        };
        (1. - HUNGRY * felt(self.hunger)) * (1. - TIRED * felt(self.tired))
    }

    /// Whether he feels that he is hungry, and that he is tired.
    pub fn feels(self) -> [bool; 2] {
        [self.hunger > 0.72, self.tired > 0.76]
    }

    /// What he feels, if anything.
    pub fn told(self) -> Option<&'static str> {
        match self.feels() {
            [true, true] => Some("You are hungry and tired"),
            [true, _] => Some("You are hungry"),
            [_, true] => Some("You are tired"),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_day_makes_him_hungry_and_a_night_rests_him() {
        let mut it = Body {
            hunger: 0.,
            tired: 0.,
        };
        it.pass(3. * 3600., false);
        assert_eq!((it.vigour(), it.told()), (1., None));
        it.pass(13. * 3600., false);
        assert!(it.vigour() < 0.8 && it.vigour() > 0.6);
        assert_eq!(it.told(), Some("You are hungry and tired"));
        it.eat(1.);
        it.pass(8. * 3600., true);
        assert_eq!(it.tired, 0.);
        assert!(it.hunger < 0.4 && it.told().is_none());
        // It stays bearable however long he goes on.
        it.pass(90. * 3600., false);
        assert!(it.vigour() > 0.6);
    }

    #[test]
    fn small_steps_add_up_to_the_same_day() {
        let [mut small, mut large] = [Body::default(); 2];
        for _ in 0..6000 {
            small.pass(6., false);
        }
        large.pass(36000., false);
        assert!((small.hunger - large.hunger).abs() < 1e-3);
        assert!((small.tired - large.tired).abs() < 1e-3);
    }
}
