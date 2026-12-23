//! What cuts the air beside him, and what comes down: the cords of a whip on
//! bare skin, and an axe that goes into oak. All of it is made here, sample by
//! sample, as the flames are.
use super::{Noise, mix::smoothing};
use glam::Vec2;
use std::f32::consts::TAU;

/// Something thin that goes through the air near his ears. Copied into every
/// update.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Swish {
    /// Metres a second, and how thick it is in metres.
    pub speed: f32,
    pub thick: f32,
    /// One within arm's reach, and less farther away.
    pub near: f32,
    /// From his left, below zero, to his right.
    pub side: f32,
}

/// Something has just come down.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Blow {
    /// So many cords on bare skin, one shortly after the other.
    Cords(u8),
    /// An axe on oak, after what was in its way.
    Axe,
}

/// A rod in the wind sheds so many whirls for every time that the air goes
/// past its thickness (Strouhal), which is the note that it sings.
const WHIRLS: f32 = 0.2;
/// Metres a second at which it is as loud as `SINGS`. It grows with the third
/// power of that.
const FAST: f32 = 25.;
const SINGS: f32 = 0.09;
/// The note goes over so much of its own pitch. The parts of one cord have
/// different speeds.
const BROAD: f32 = 0.36;

/// One sound that is made once. A note has its pitch in Hz, how loud it is and
/// how many seconds it takes to fade to a third. The two noises have the last
/// two of these: a bright one, and a dull one.
struct Sort {
    notes: [[f32; 3]; 3],
    bright: [f32; 2],
    dull: [f32; 2],
}

/// Three cords on a back, which gives a little under them.
const SLAP: Sort = Sort {
    notes: [[190., 0.10, 0.028], [0., 0., 1.], [0., 0., 1.]],
    bright: [0.62, 0.0065],
    dull: [0.50, 0.022],
};
/// A block of oak on turf.
const KNOCK: Sort = Sort {
    notes: [
        [178., 0.26, 0.055],
        [312., 0.20, 0.038],
        [523., 0.11, 0.024],
    ],
    bright: [0.42, 0.0036],
    dull: [0.95, 0.046],
};
/// Where the bright noise begins and where the dull one ends, in Hz.
const PARTS: [f32; 2] = [1100., 800.];
/// Seconds in which each of them begins, and those between two cords.
const BEGINS: f32 = 0.0005;
const BETWEEN: [f32; 2] = [0.005, 0.014];

#[derive(Clone, Copy)]
struct Hit {
    sort: &'static Sort,
    gain: f32,
    /// Seconds since it began. Below nothing it has yet to come.
    age: f32,
}

pub(super) struct Voice {
    rate: f32,
    noise: Noise,
    now: Swish,
    goal: Swish,
    response: f32,
    band: [f32; 2],
    hits: [Option<Hit>; 4],
    low: [f32; 2],
    edges: [f32; 2],
}

impl Voice {
    pub fn new(rate: u32) -> Self {
        Self {
            rate: rate as f32,
            noise: Noise(0x2545_f491),
            now: Swish::default(),
            goal: Swish::default(),
            response: smoothing(rate, 0.006),
            band: [0.; 2],
            hits: [None; 4],
            low: [0.; 2],
            edges: PARTS.map(|hz| smoothing(rate, 1. / (TAU * hz))),
        }
    }

    pub fn update(&mut self, swish: Swish, blow: Option<Blow>) {
        self.goal = swish;
        let (sort, count) = match blow {
            Some(Blow::Cords(count)) => (&SLAP, count),
            Some(Blow::Axe) => (&KNOCK, 1),
            None => return,
        };
        let mut age = 0.;
        for _ in 0..count {
            let [first, second] = std::array::from_fn(|_| self.noise.next().abs());
            let free = self.hits.iter_mut().find(|hit| hit.is_none());
            let Some(free) = free else {
                return;
            };
            *free = Some(Hit {
                sort,
                gain: 1. - 0.35 * first,
                age,
            });
            age -= BETWEEN[0] + (BETWEEN[1] - BETWEEN[0]) * second;
        }
    }

    /// The air that is torn past it, round the note that it sings.
    fn sings(&mut self) -> Vec2 {
        let (now, goal) = (&mut self.now, self.goal);
        for (at, to) in [
            (&mut now.speed, goal.speed),
            (&mut now.thick, goal.thick),
            (&mut now.near, goal.near),
            (&mut now.side, goal.side),
        ] {
            *at += (to - *at) * self.response;
        }
        let Swish {
            speed,
            thick,
            near,
            side,
        } = self.now;
        let loud = SINGS * near * (speed / FAST).min(1.3).powi(3);
        if loud < 1e-4 {
            self.band = [0.; 2];
            return Vec2::ZERO;
        }
        let hz = (WHIRLS * speed / thick.max(1e-3)).clamp(40., 4000.);
        let bend = 2. * (0.5 * TAU * hz / self.rate).sin();
        let [low, band] = &mut self.band;
        *low += bend * *band;
        let high = self.noise.next() - *low - BROAD * *band;
        *band += bend * high;
        // Whatever the pitch and the rate, one is as loud as the other.
        let even = (6. * BROAD * self.rate / (TAU * hz)).sqrt();
        let side = side.clamp(-1., 1.);
        loud * even * *band * Vec2::new((1. - 0.6 * side).sqrt(), (1. + 0.6 * side).sqrt())
    }

    fn strikes(&mut self) -> f32 {
        if self.hits.iter().all(Option::is_none) {
            return 0.;
        }
        let noise = self.noise.next();
        for (low, edge) in self.low.iter_mut().zip(self.edges) {
            *low += (noise - *low) * edge;
        }
        let [bright, dull] = [noise - self.low[0], self.low[1]];
        let mut all = 0.;
        for free in &mut self.hits {
            let Some(hit) = free else {
                continue;
            };
            hit.age += 1. / self.rate;
            if hit.age <= 0. {
                continue;
            }
            let fades = |[loud, long]: [f32; 2]| loud * (-hit.age / long).exp();
            let Sort { notes, .. } = hit.sort;
            let mut sum = fades(hit.sort.bright) * bright + fades(hit.sort.dull) * dull;
            for &[hz, loud, long] in notes {
                sum += fades([loud, long]) * (TAU * hz * hit.age).sin();
            }
            all += hit.gain * (hit.age / BEGINS).min(1.) * sum;
            if hit.age > 0.5 {
                *free = None;
            }
        }
        all
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        self.sings() + Vec2::splat(self.strikes())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// How loud it is over so many seconds, at its loudest, and how often it
    /// goes through nothing in a second.
    fn listen(voice: &mut Voice, seconds: f32) -> [f32; 3] {
        let count = (seconds * voice.rate) as usize;
        let (mut all, mut most, mut turns, mut last) = (0., 0f32, 0, 0f32);
        for _ in 0..count {
            let x = voice.sample().x;
            assert!(x.is_finite());
            (all, most) = (all + x * x, most.max(x.abs()));
            turns += u32::from(x * last < 0.);
            last = x;
        }
        [(all / count as f32).sqrt(), most, turns as f32 / seconds]
    }

    #[test]
    fn a_cord_sings_higher_and_louder_the_faster_it_goes() {
        let flies = |speed: f32, thick: f32| Swish {
            speed,
            thick,
            near: 1.,
            side: 0.,
        };
        for rate in [44_100, 48_000, 96_000] {
            let sound = |swish: Swish| {
                let mut voice = Voice::new(rate);
                voice.update(swish, None);
                listen(&mut voice, 0.1);
                listen(&mut voice, 1.)
            };
            assert_eq!(sound(Swish::default()), [0.; 3]);
            let [slow, fast, axe] = [(12., 0.0065), (25., 0.0065), (12., 0.02)]
                .map(|(speed, thick)| sound(flies(speed, thick)));
            println!("{rate}: {slow:.3?} {fast:.3?}, axe {axe:.3?}");
            assert!(fast[0] > 5. * slow[0] && (0.06..0.12).contains(&fast[0]));
            assert!(fast[1] < 0.6 && fast[2] > 1.4 * slow[2] && axe[2] < 0.8 * slow[2]);
        }
    }

    #[test]
    fn a_blow_is_short_and_an_axe_lower_than_cords() {
        for rate in [44_100, 48_000, 96_000] {
            let sound = |blow: Blow| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), Some(blow));
                let first = listen(&mut voice, 0.05);
                listen(&mut voice, 0.6);
                assert_eq!(listen(&mut voice, 0.1), [0.; 3]);
                first
            };
            let [one, cords, axe] = [Blow::Cords(1), Blow::Cords(3), Blow::Axe].map(sound);
            println!("{rate}: one {one:.3?}, three {cords:.3?}, axe {axe:.3?}");
            assert!(cords[0] > 1.1 * one[0] && axe[2] < 0.7 * cords[2]);
            for it in [cords, axe] {
                assert!((0.35..1.1).contains(&it[1]), "{it:?}");
            }
        }
    }
}
