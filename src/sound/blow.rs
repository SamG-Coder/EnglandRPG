//! What cuts the air beside him, and what comes down: the cords of a whip on
//! bare skin, an axe that goes into oak, hammers on hot iron, what goes with
//! them at a forge, and swords. There are several recordings of everything that
//! comes down. The air is made here, sample by sample, as its note follows
//! the speed of the blade.
use super::{
    Noise,
    bank::{BLOWS, Bank, RATE, Sort, Takes},
    mix::{SCALE, pcm, smoothing},
};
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
    /// A hatchet that goes into a green rod.
    Hatchet,
    /// A smith's hammer on hot iron, or the long one of his man.
    Iron {
        long: bool,
    },
    /// A hammer that taps the bare anvil.
    Anvil,
    /// Hot iron that goes into water.
    Quench,
    /// Charcoal that falls on charcoal.
    Coal,
    /// The foot of a staff on trodden earth.
    Staff,
    /// A hoof on stone, or on earth.
    Hoof {
        hard: bool,
    },
    /// A hand against a shut door, which shakes in its frame.
    Door,
    /// A fist that meets somebody.
    Fist,
    /// A blade that leaves its scabbard, or goes back into it.
    Draw,
    /// Two swords against each other, or two of wood.
    Blades,
    Sticks,
    /// A sword that cloth and flesh have stopped.
    Cut,
    /// One that mail or a plate has stopped.
    Mail,
    Plate,
    /// Something breaks the surface of water, or falls on it.
    Splash,
    /// Arms or legs that push water away under the surface.
    Stroke,
    /// A leg that wades.
    Wade,
    /// One drop.
    Drip,
}

/// A blow, and where it comes from: how near that is, and on which side, as
/// with a swish.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Strike {
    pub blow: Blow,
    pub near: f32,
    pub side: f32,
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

/// Blows that may be heard over each other.
const HITS: usize = 8;
/// How far apart the pitches and the loudness of two of a kind lie, as shares.
const APART: f32 = 0.05;
const SOFTER: f32 = 0.25;
/// The air takes more of what lies above `BRIGHT` Hz from a sound that comes
/// from afar.
const BRIGHT: f32 = 1100.;
const DULLS: f32 = 0.35;

impl Blow {
    /// Which recordings belong to it.
    fn sort(self) -> Sort {
        match self {
            Blow::Cords(_) => Sort::Cords,
            Blow::Axe => Sort::Axe,
            Blow::Hatchet => Sort::Hatchet,
            Blow::Iron { long: false } => Sort::Tap,
            Blow::Iron { long: true } => Sort::Pound,
            Blow::Anvil => Sort::Anvil,
            Blow::Quench => Sort::Quench,
            Blow::Coal => Sort::Coal,
            Blow::Staff => Sort::Staff,
            Blow::Hoof { hard: false } => Sort::Hoof,
            Blow::Hoof { hard: true } => Sort::Clop,
            Blow::Door => Sort::Door,
            Blow::Fist => Sort::Fist,
            Blow::Draw => Sort::Draw,
            Blow::Blades => Sort::Blades,
            Blow::Sticks => Sort::Staff,
            Blow::Cut => Sort::Cut,
            Blow::Mail => Sort::Mail,
            Blow::Plate => Sort::Plate,
            Blow::Splash => Sort::Splash,
            Blow::Stroke => Sort::Stroke,
            Blow::Wade => Sort::Legs,
            Blow::Drip => Sort::Drip,
        }
    }

    /// Three cords are the whole whip, and fewer are softer.
    fn loud(self) -> f32 {
        match self {
            Blow::Cords(count) => (f32::from(count) / 3.).sqrt().min(1.2),
            _ => 1.,
        }
    }

    /// What it is made of: recordings, how much faster than they were made each
    /// of them goes, and how loud it is.
    fn made_of(self) -> impl Iterator<Item = (Sort, f32, f32)> {
        let (own, crack) = match self {
            // Sticks are shorter than a staff, so they knock higher, and where
            // they meet it cracks as when a hatchet goes into a rod.
            Blow::Sticks => ((Sort::Staff, 2.1, 4.2), Some((Sort::Hatchet, 0.6, 0.5))),
            _ => ((self.sort(), 1., self.loud()), None),
        };
        [Some(own), crack].into_iter().flatten()
    }
}

/// One take that is heard now.
#[derive(Clone, Copy)]
struct Hit {
    sort: Sort,
    take: usize,
    at: f32,
    pace: f32,
    /// How loud it is on each side, and what is bright in it beside that.
    gain: Vec2,
    clear: f32,
    dull: f32,
}

/// The same from both sides, or more from one.
pub(super) fn sides(side: f32) -> Vec2 {
    let side = 0.6 * side.clamp(-1., 1.);
    Vec2::new((1. - side).sqrt(), (1. + side).sqrt())
}

pub(super) struct Voice {
    rate: f32,
    noise: Noise,
    now: Swish,
    goal: Swish,
    response: f32,
    band: [f32; 2],
    recorded: &'static [Takes; BLOWS],
    last: [usize; BLOWS],
    hits: [Option<Hit>; HITS],
    edge: f32,
}

impl Voice {
    pub fn new(rate: u32, bank: &'static Bank) -> Self {
        Self {
            rate: rate as f32,
            noise: Noise(0x2545_f491),
            now: Swish::default(),
            goal: Swish::default(),
            response: smoothing(rate, 0.006),
            band: [0.; 2],
            recorded: &bank.blows,
            last: [usize::MAX; BLOWS],
            hits: [None; HITS],
            edge: smoothing(rate, 1. / (TAU * BRIGHT)),
        }
    }

    pub fn update(&mut self, swish: Swish, strike: Option<Strike>) {
        self.goal = swish;
        let Some(Strike { blow, near, side }) = strike else {
            return;
        };
        for (sort, faster, loud) in blow.made_of() {
            let Some(free) = self.hits.iter_mut().find(|hit| hit.is_none()) else {
                return;
            };
            let count = self.recorded[sort as usize].count();
            let take = self.noise.other(&mut self.last[sort as usize], count);
            let [softer, higher] = std::array::from_fn(|_| self.noise.next());
            *free = Some(Hit {
                sort,
                take,
                at: 0.,
                pace: faster * (1. + 0.5 * APART * higher) * RATE as f32 / self.rate,
                gain: sides(side) * (near * loud * (1. - SOFTER * softer.abs()) * SCALE),
                clear: near.min(1.).powf(DULLS),
                dull: 0.,
            });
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
        loud * even * *band * sides(side)
    }

    fn strikes(&mut self) -> Vec2 {
        let mut all = Vec2::ZERO;
        for free in &mut self.hits {
            let Some(hit) = free else {
                continue;
            };
            let data = self.recorded[hit.sort as usize].take(hit.take);
            let x = pcm(data, hit.at);
            hit.dull += (x - hit.dull) * self.edge;
            all += hit.gain * (hit.dull + (x - hit.dull) * hit.clear);
            hit.at += hit.pace;
            if hit.at >= (data.len() - 1) as f32 {
                *free = None;
            }
        }
        all
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        self.sings() + self.strikes()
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
                let mut voice = Voice::new(rate, Bank::shared().unwrap());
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

    /// Right before him.
    fn here(blow: Blow) -> Option<Strike> {
        let (near, side) = (1., 0.);
        Some(Strike { blow, near, side })
    }

    /// How it is in one part after the other.
    fn heard<const N: usize>(rate: u32, blow: Blow, parts: [f32; N]) -> [[f32; 3]; N] {
        let mut voice = Voice::new(rate, Bank::shared().unwrap());
        voice.update(Swish::default(), here(blow));
        parts.map(|part| listen(&mut voice, part))
    }

    #[test]
    fn every_blow_has_takes_that_begin_at_once_and_end_in_silence() {
        for (i, sort) in Bank::shared().unwrap().blows.iter().enumerate() {
            assert!(sort.count() >= 3, "{i}");
            for take in (0..sort.count()).map(|take| sort.take(take)) {
                let most = |part: &[i16]| part.iter().map(|x| x.unsigned_abs()).max().unwrap();
                let begins = take.len().min(RATE as usize / 4);
                assert!(most(&take[..begins]) > 400, "{i}");
                assert!(most(&take[take.len() - 240..]) < 60, "{i}");
            }
        }
    }

    #[test]
    fn a_blow_is_short_and_an_axe_lower_than_cords() {
        for rate in [44_100, 48_000, 96_000] {
            let all = [Blow::Cords(1), Blow::Cords(3), Blow::Axe];
            let all = all.map(|blow| heard(rate, blow, [0.05, 0.7, 0.1]));
            println!("{rate}: {all:.3?}");
            let [one, cords, axe] = all.map(|it| it[0]);
            assert!(cords[0] > 1.1 * one[0] && axe[2] < 0.7 * cords[2]);
            assert!(all.iter().all(|it| it[2] == [0.; 3]));
            for it in [cords, axe] {
                assert!((0.2..1.1).contains(&it[1]), "{it:?}");
            }
        }
    }

    #[test]
    fn hot_iron_is_duller_than_the_anvil_and_a_quench_takes_its_time() {
        for rate in [44_100, 48_000, 96_000] {
            let blows = [
                Blow::Anvil,
                Blow::Iron { long: false },
                Blow::Iron { long: true },
            ];
            let all = blows.map(|blow| heard(rate, blow, [0.05, 0.15, 1.2, 0.2]));
            println!("{rate}: {all:.4?}");
            let [bare, tap, long] = all;
            // The bare one is brighter and goes on ringing.
            assert!(bare[0][2] > 1.3 * tap[0][2] && bare[2][0] > 1.5 * tap[2][0]);
            assert!(long[1][0] > 1.5 * tap[1][0]);
            for it in all {
                assert!((0.2..1.2).contains(&it[0][1]) && it[3] == [0.; 3]);
            }
            let hiss = heard(rate, Blow::Quench, [0.3, 1., 1., 2.4, 0.2]);
            let coal = heard(rate, Blow::Coal, [0.3, 0.4, 0.8, 0.2]);
            println!("{rate}: water {hiss:.3?}, coal {coal:.3?}");
            assert!(hiss[..3].is_sorted_by(|a, b| a[0] > b[0]) && hiss[1][0] > 0.01);
            assert!(hiss[4] == [0.; 3] && coal[3] == [0.; 3] && coal[0][0] > 0.015);
        }
    }

    #[test]
    fn a_door_that_shakes_is_louder_and_longer_than_the_foot_of_a_staff() {
        for rate in [44_100, 48_000, 96_000] {
            let all = [Blow::Staff, Blow::Door, Blow::Fist];
            let all = all.map(|blow| heard(rate, blow, [0.05, 0.2, 0.7, 0.2]));
            println!("{rate}: {all:.3?}");
            let [staff, door, fist] = all;
            assert!(fist[0][0] > 1.3 * staff[0][0] && fist[1][0] < door[1][0]);
            assert!(door[0][0] > 3. * staff[0][0] && door[1][0] > 5. * staff[1][0]);
            assert!(staff[0][1] > 0.02 && all.iter().all(|it| it[3] == [0.; 3]));
        }
    }

    #[test]
    fn a_splash_is_louder_than_a_stroke_and_a_drop_is_over_at_once() {
        for rate in [44_100, 48_000, 96_000] {
            let all = [Blow::Splash, Blow::Stroke, Blow::Wade, Blow::Drip];
            let all = all.map(|blow| heard(rate, blow, [0.35, 1.6, 0.2]));
            println!("{rate}: {all:.3?}");
            let [splash, stroke, wade, drip] = all.map(|it| it[0][0]);
            assert!(splash > 1.3 * stroke && splash > 1.3 * wade);
            assert!(drip > 0.001 && drip < 0.3 * stroke);
            assert!(all[3][1] == [0.; 3] && all.iter().all(|it| it[2] == [0.; 3]));
        }
    }

    #[test]
    fn a_sword_leaves_its_scabbard_softly_and_no_blow_lasts() {
        for rate in [44_100, 48_000, 96_000] {
            let all = [Blow::Blades, Blow::Plate, Blow::Mail, Blow::Cut, Blow::Draw];
            let all = all.map(|blow| heard(rate, blow, [0.05, 0.15, 0.9, 0.2]));
            println!("{rate}: {all:.3?}");
            let [blades, _, mail, cut, draw] = all;
            assert!(blades[0][0] > cut[0][0] && mail[0][0] > 1.5 * cut[0][0]);
            // It slides on for a while, and is softer than any blow.
            assert!(draw[1][0] > draw[0][0] && draw[1][1] < 0.6 * blades[0][1]);
            assert!(all.iter().all(|it| it[3] == [0.; 3]));
        }
    }

    #[test]
    fn sticks_knock_where_swords_ring() {
        let all = [Blow::Sticks, Blow::Blades, Blow::Staff, Blow::Fist];
        let all = all.map(|blow| heard(48_000, blow, [0.05, 0.15, 0.9]));
        println!("{all:.3?}");
        let [sticks, blades, staff, fist] = all;
        // Louder than a staff on the ground, lower than two swords, and over at
        // once.
        assert!(sticks[0][0] > 2. * staff[0][0] && sticks[0][0] > 0.5 * fist[0][0]);
        assert!(sticks[0][2] < 0.7 * blades[0][2] && sticks[0][2] > fist[0][2]);
        assert!(sticks[1][0] < 0.5 * blades[1][0] && sticks[0][1] < 0.95);
    }

    #[test]
    fn what_is_far_away_is_quiet_and_comes_from_there() {
        let heard = |near: f32, side: f32| {
            let mut voice = Voice::new(48_000, Bank::shared().unwrap());
            let blow = Blow::Iron { long: true };
            voice.update(Swish::default(), Some(Strike { blow, near, side }));
            let all = (0..9600).map(|_| voice.sample()).map(|it| it * it);
            all.sum::<Vec2>()
        };
        let [here, far] = [heard(1., 0.), heard(0.1, 0.)];
        assert!(far.x < 0.011 * here.x && far.x > 0.);
        let left = heard(1., -1.);
        assert!(left.x > 3. * left.y);
    }
}
