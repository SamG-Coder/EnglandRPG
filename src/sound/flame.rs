//! A flame that is carried about: a low flutter that swells when it goes
//! through the air, a crackle now and then, and drops that hiss on it. All of
//! it is made here, sample by sample.
use super::mix::smoothing;
use glam::Vec2;
use std::f32::consts::TAU;

/// How it is with the flames near his ears. Copied into every update.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Flame {
    /// How much of a good torch at arm's length burns here.
    pub burns: f32,
    /// How fast it goes through the air, in metres a second.
    pub air: f32,
    /// How loud drops hiss on it, up to one.
    pub hiss: f32,
    /// From his left, below zero, to his right.
    pub side: f32,
}

/// A torch puffs so often in a second when it stands still, about one and a
/// half times the inverse root of the width of its head in metres.
const PUFFS: f32 = 6.4;
/// Loudness of each part.
const FLUTTER: f32 = 0.34;
const HISS: f32 = 0.075;
const CRACK: f32 = 0.10;
/// Crackles in a second.
const CRACKS: f32 = 2.6;

/// A random line that bends from one value to the next at its own pace.
#[derive(Default)]
struct Wander {
    ends: [f32; 2],
    at: f32,
}

impl Wander {
    fn next(&mut self, step: f32, noise: f32) -> f32 {
        self.at += step;
        if self.at >= 1. {
            self.at -= 1.;
            self.ends = [self.ends[1], noise.abs()];
        }
        let t = self.at * self.at * (3. - 2. * self.at);
        self.ends[0] + (self.ends[1] - self.ends[0]) * t
    }
}

pub(super) struct Voice {
    rate: f32,
    seed: u32,
    now: Flame,
    goal: Flame,
    response: f32,
    puffs: Wander,
    drops: Wander,
    low: [f32; 3],
    high: f32,
    sharp: f32,
    crack: f32,
    fades: f32,
}

impl Voice {
    pub fn new(rate: u32) -> Self {
        Self {
            rate: rate as f32,
            seed: 0x9e37_79b9,
            now: Flame::default(),
            goal: Flame::default(),
            response: smoothing(rate, 0.05),
            puffs: Wander::default(),
            drops: Wander::default(),
            low: [0.; 3],
            high: 0.,
            sharp: smoothing(rate, 1. / (TAU * 2600.)),
            crack: 0.,
            fades: 1. - smoothing(rate, 0.0016),
        }
    }

    pub fn update(&mut self, flame: Flame) {
        self.goal = flame;
    }

    /// The next number between minus one and one.
    fn noise(&mut self) -> f32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        self.seed as f32 * (2. / u32::MAX as f32) - 1.
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        let (now, goal) = (&mut self.now, self.goal);
        for (at, to) in [
            (&mut now.burns, goal.burns),
            (&mut now.air, goal.air),
            (&mut now.hiss, goal.hiss),
            (&mut now.side, goal.side),
        ] {
            *at += (to - *at) * self.response;
        }
        if self.now.burns.max(self.now.hiss) < 1e-4 {
            return Vec2::ZERO;
        }
        let Flame {
            burns,
            air,
            hiss,
            side,
        } = self.now;
        let air = air.clamp(0., 8.);
        let [a, b, c] = std::array::from_fn(|_| self.noise());

        // Air that is torn along by the flame. The faster it passes, the
        // brighter and the more restless it sounds.
        let puff = self.puffs.next((PUFFS + 1.7 * air) / self.rate, b);
        let bend = (TAU * (150. + 95. * air) / self.rate).min(0.5);
        self.low[0] += (a - self.low[0]) * bend;
        self.low[1] += (self.low[0] - self.low[1]) * bend;
        self.low[2] += (self.low[1] - self.low[2]) * (TAU * 55. / self.rate);
        let rush = (self.low[1] - self.low[2]) / bend.sqrt();
        let flutter = FLUTTER * rush * (0.16 + puff * puff) * (0.20 + 0.23 * air);

        if self.noise().abs() < CRACKS * burns / self.rate {
            self.crack = 0.25 + 0.75 * c * c;
        }
        self.crack *= self.fades;
        let crack = CRACK * self.crack * a;

        // Each drop is a short breath of steam.
        self.high += (b - self.high) * self.sharp;
        let drops = self.drops.next(38. / self.rate, c);
        let steam = HISS * (b - self.high) * (0.25 + drops * drops) * hiss;

        let all = burns * (flutter + crack) + steam;
        let side = side.clamp(-1., 1.);
        all * Vec2::new((1. - 0.6 * side).sqrt(), (1. + 0.6 * side).sqrt())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// How loud one second of it is, all of it and what is above 3 kHz.
    fn loud(flame: Flame, rate: u32) -> [f32; 2] {
        let mut voice = Voice::new(rate);
        voice.update(flame);
        let sharp = smoothing(rate, 1. / (TAU * 3000.));
        let (mut all, mut high, mut low) = (0., 0., 0.);
        for i in 0..4 * rate {
            let x = voice.sample();
            assert!(x.is_finite() && x.abs().max_element() < 0.7);
            low += (x.x - low) * sharp;
            if i >= rate {
                all += x.x * x.x;
                high += (x.x - low) * (x.x - low);
            }
        }
        [all, high].map(|sum| (sum / (3 * rate) as f32).sqrt())
    }

    #[test]
    fn a_flame_flutters_louder_the_faster_it_goes_and_hisses_in_the_rain() {
        let burns = |air: f32, hiss: f32| Flame {
            burns: 1.,
            air,
            hiss,
            side: 0.,
        };
        assert_eq!(loud(Flame::default(), 48_000), [0.; 2]);
        for rate in [44_100, 48_000, 96_000] {
            let [still, walk, run] = [0., 1.85, 4.].map(|air| loud(burns(air, 0.), rate));
            let wet = loud(burns(0., 1.), rate);
            println!("{rate}: {still:.4?} {walk:.4?} {run:.4?}, wet {wet:.4?}");
            assert!(walk[0] > 1.5 * still[0] && run[0] > 1.3 * walk[0]);
            assert!((0.002..0.02).contains(&still[0]) && (0.015..0.08).contains(&run[0]));
            // The flutter is low, the hiss is high.
            assert!(run[1] < 0.35 * run[0] && wet[1] > 3. * still[1]);
        }
    }
}
