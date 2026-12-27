//! A flame that is carried about: a low flutter with a crackle now and then, the
//! roar of it when it goes through the air, and drops that hiss on it. There is
//! a recording of each, and they go over into each other.
use super::{
    bank::Bank,
    mix::{Head, SCALE, smoothing},
};
use glam::Vec2;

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

/// How loud a torch is that is held still, how much louder with every metre a
/// second, and how loud the drops are.
const STILL: f32 = 0.135;
const FASTER: f32 = 0.33;
const HISS: f32 = 0.375;
/// So fast through the air it only roars.
const ROARS: f32 = 2.2;

/// One of its recordings, and where he is in it.
struct Ring {
    data: &'static [i16],
    head: Head,
}

impl Ring {
    #[inline]
    fn sample(&mut self) -> f32 {
        self.head.read(self.data) * SCALE
    }
}

pub(super) struct Voice {
    still: Ring,
    roar: Ring,
    drops: Ring,
    now: Flame,
    goal: Flame,
    response: f32,
}

impl Voice {
    pub fn new(rate: u32, bank: &'static Bank) -> Self {
        let [still, roar, drops] = bank.flames.each_ref().map(|data| Ring {
            data,
            head: Head::new(data.len(), rate, 0., 1.),
        });
        Self {
            still,
            roar,
            drops,
            now: Flame::default(),
            goal: Flame::default(),
            response: smoothing(rate, 0.05),
        }
    }

    pub fn update(&mut self, flame: Flame) {
        self.goal = flame;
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
        let fast = (air / ROARS).min(1.);
        let fast = fast * fast * (3. - 2. * fast);
        let fire = self.still.sample() * (1. - fast).sqrt() + self.roar.sample() * fast.sqrt();
        let all = burns * (STILL + FASTER * air) * fire + HISS * hiss * self.drops.sample();
        let side = side.clamp(-1., 1.);
        all * Vec2::new((1. - 0.6 * side).sqrt(), (1. + 0.6 * side).sqrt())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f32::consts::TAU;

    /// How loud one second of it is, all of it and what is above 3 kHz.
    fn loud(flame: Flame, rate: u32) -> [f32; 2] {
        let mut voice = Voice::new(rate, Bank::shared().unwrap());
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
