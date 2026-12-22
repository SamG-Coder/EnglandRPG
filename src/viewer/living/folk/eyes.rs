//! Whom somebody looks at. People notice who comes near them, have a look and
//! go on with what they do. Nobody stares.
use glam::Vec2;

/// Metres within which he notices somebody from where he stands, and on his
/// way.
const NEAR: f32 = 5.5;
const MEETS: f32 = 7.;
/// The cosine of how far to the side he sees somebody come, and of how far he
/// looks after him.
const COMES: f32 = 0.2;
const GOES: f32 = -0.2;
/// Seconds until he looks up, those of the first look and of later ones, and
/// those between two looks at the same person and at anybody.
const STARTS: [f32; 2] = [0.2, 0.9];
const FIRST: [f32; 2] = [1.4, 2.6];
const LATER: [f32; 2] = [0.7, 1.4];
const SAME: [f32; 2] = [12., 30.];
const ANY: [f32; 2] = [4., 9.];
/// Seconds after which somebody who comes back is a new face again.
const GONE: f32 = 25.;

/// What he remembers of one of the others.
#[derive(Clone, Copy, Default)]
struct Known {
    /// Seconds until he looks at him again, and since he was near.
    rest: f32,
    away: f32,
    /// He has seen him come, and has had a look at him.
    comes: bool,
    met: bool,
}

pub(super) struct Eyes {
    /// Whom he looks at, and for how many seconds more.
    on: Option<(usize, f32)>,
    known: Vec<Known>,
    /// Seconds until he has eyes for people whom he has already seen.
    busy: f32,
    dice: u32,
}

impl Eyes {
    pub fn new(seed: usize) -> Self {
        Self {
            on: None,
            known: vec![],
            busy: 0.,
            dice: 7919 * seed as u32 + 97,
        }
    }

    /// The same in every run.
    fn between(&mut self, [least, most]: [f32; 2]) -> f32 {
        self.dice = self.dice.wrapping_mul(1664525).wrapping_add(1013904223);
        least + (most - least) * (self.dice >> 8) as f32 / 16777216.
    }

    /// This one is in his way, or has done something.
    pub fn turn_to(&mut self, whom: usize) {
        self.on = Some((whom, self.between(FIRST)));
    }

    /// Whom he looks at now. `all` is where everybody is, himself included,
    /// and his body faces `front`.
    pub fn advance(
        &mut self,
        me: usize,
        front: Vec2,
        walks: bool,
        all: &[Vec2],
        dt: f32,
    ) -> Option<usize> {
        self.known.resize(all.len(), Known::default());
        self.busy -= dt;
        let reach = if walks { MEETS } else { NEAR };
        let far = |k: usize| all[k].distance(all[me]);
        let aside = |k: usize| front.dot((all[k] - all[me]).normalize_or_zero());
        for (k, it) in self.known.iter_mut().enumerate() {
            it.rest -= dt;
            it.away = if far(k) < reach { 0. } else { it.away + dt };
            if it.away > GONE {
                (it.comes, it.met) = (false, false);
            }
        }
        if let Some((k, left)) = self.on {
            if left > dt && aside(k) > GOES {
                self.on = Some((k, left - dt));
                return Some(k);
            }
            self.on = None;
            self.known[k].rest = self.between(SAME);
            self.busy = self.between(ANY);
        }
        let ready = |k: &usize| {
            let it = &self.known[*k];
            *k != me
                && it.away == 0.
                && it.rest <= 0.
                && aside(*k) > COMES
                && (self.busy <= 0. || !it.met)
        };
        let next = (0..all.len())
            .filter(ready)
            .min_by(|a, b| far(*a).total_cmp(&far(*b)))?;
        let Known { comes, met, .. } = self.known[next];
        if comes {
            self.on = Some((next, self.between(if met { LATER } else { FIRST })));
            self.known[next].met = true;
        } else {
            self.known[next].comes = true;
            self.known[next].rest = self.between(STARTS);
        }
        self.on.map(|(k, _)| k)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The share of the time that he looks at the other one, and the longest
    /// look. The other is where `at` says, and he himself in the middle.
    fn watch(hz: f32, seconds: f32, walks: bool, at: impl Fn(f32) -> Vec2) -> [f32; 2] {
        let mut eyes = Eyes::new(3);
        let (mut sum, mut long, mut now) = (0f32, 0f32, 0f32);
        for i in 0..(seconds * hz) as usize {
            let all = [at(i as f32 / hz), Vec2::ZERO];
            let looks = eyes.advance(1, Vec2::Y, walks, &all, 1. / hz);
            now = if looks == Some(0) { now + 1. / hz } else { 0. };
            sum += now.min(1. / hz);
            long = long.max(now);
        }
        [sum / seconds, long]
    }

    #[test]
    fn he_has_a_look_at_who_comes_and_does_not_stare() {
        for hz in [30., 60., 144.] {
            // Somebody stands before him for ten minutes.
            let [share, long] = watch(hz, 600., false, |_| Vec2::new(0.5, 2.));
            assert!((0.02..0.12).contains(&share), "{hz} Hz: {share}");
            assert!((1.4..2.7).contains(&long), "{hz} Hz: {long} s");
            // Somebody comes past, and he meets somebody on his way.
            let past = |t: f32| Vec2::new(-9. + 1.4 * t, 2.5);
            let [_, long] = watch(hz, 12., false, past);
            assert!((1.4..2.7).contains(&long), "{hz} Hz: {long} s");
            let meets = |t: f32| Vec2::new(0.8, 12. - 2.6 * t);
            let [_, long] = watch(hz, 6., true, meets);
            assert!((1.1..2.7).contains(&long), "{hz} Hz: {long} s");
            // Whoever is behind him or far away is nothing to him.
            for at in [Vec2::new(0., -2.), Vec2::new(0., 9.)] {
                assert_eq!(watch(hz, 60., true, |_| at)[1], 0.);
            }
        }
    }

    #[test]
    fn in_a_crowd_he_still_minds_his_work() {
        let mut eyes = Eyes::new(5);
        let all: Vec<Vec2> = (0..9)
            .map(|k| Vec2::from_angle(0.35 * k as f32) * if k == 0 { 0. } else { 3. })
            .collect();
        let mut looks = 0;
        for _ in 0..600 * 30 {
            let on = eyes.advance(0, Vec2::Y, false, &all, 1. / 30.);
            looks += usize::from(on.is_some());
        }
        let share = looks as f32 / (600. * 30.);
        assert!((0.05..0.25).contains(&share), "{share}");
    }
}
