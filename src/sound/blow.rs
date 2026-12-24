//! What cuts the air beside him, and what comes down: the cords of a whip on
//! bare skin, an axe that goes into oak, hammers on hot iron, what goes with
//! them at a forge, and swords. All of it is made here, sample by sample, as the
//! flames are.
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
    /// Two swords against each other.
    Blades,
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

/// One sound that is made once. A note has its pitch in Hz, how loud it is and
/// how many seconds it takes to fade to a third. The two noises have the last
/// two of these: a bright one, and a dull one. They may come in grains: so
/// many in a second, the seconds in which each fades, and how much of the
/// noise that is. It begins and is over in so many seconds.
struct Sort {
    notes: [[f32; 3]; 4],
    bright: [f32; 2],
    dull: [f32; 2],
    grains: [f32; 3],
    begins: f32,
    over: f32,
    /// Hardly anything of the noise of water is above `SOFT`.
    soft: bool,
    /// How far apart the pitches of two of them lie, as a share.
    apart: f32,
}

const NONE: [f32; 3] = [0., 0., 1.];
/// What all of them have that say nothing else.
const SHORT: Sort = Sort {
    notes: [NONE; 4],
    bright: [0., 1.],
    dull: [0., 1.],
    grains: [0., 1., 0.],
    begins: 0.0005,
    over: 0.5,
    soft: false,
    apart: 0.04,
};
/// Three cords on a back, which gives a little under them.
const SLAP: Sort = Sort {
    notes: [[190., 0.10, 0.028], NONE, NONE, NONE],
    bright: [0.62, 0.0065],
    dull: [0.50, 0.022],
    ..SHORT
};
/// A block of oak on turf.
const KNOCK: Sort = Sort {
    notes: [
        [178., 0.26, 0.055],
        [312., 0.20, 0.038],
        [523., 0.11, 0.024],
        NONE,
    ],
    bright: [0.42, 0.0036],
    dull: [0.95, 0.046],
    ..SHORT
};
/// A rod as thick as a thumb, which is wet and gives way. It sounds higher
/// than oak and is over sooner.
const CHOPS: Sort = Sort {
    notes: [
        [410., 0.13, 0.020],
        [735., 0.09, 0.013],
        [1240., 0.04, 0.008],
        NONE,
    ],
    bright: [0.30, 0.0042],
    dull: [0.44, 0.017],
    over: 0.25,
    ..SHORT
};
/// A small anvil on its block. It rings high, as it is so short, and the wood
/// knocks under it. Hot iron between them takes most of the ring away.
const RINGS: Sort = Sort {
    notes: [
        [2350., 0.15, 0.17],
        [3870., 0.10, 0.11],
        [5900., 0.05, 0.05],
        [142., 0.10, 0.030],
    ],
    bright: [0.26, 0.0016],
    dull: [0.28, 0.010],
    over: 0.9,
    ..SHORT
};
const TAPS: Sort = Sort {
    notes: [
        [2350., 0.060, 0.060],
        [3870., 0.030, 0.034],
        [142., 0.24, 0.035],
        NONE,
    ],
    bright: [0.28, 0.0040],
    dull: [0.60, 0.018],
    ..SHORT
};
const POUNDS: Sort = Sort {
    notes: [
        [2350., 0.085, 0.075],
        [3870., 0.040, 0.040],
        [112., 0.42, 0.052],
        [205., 0.14, 0.030],
    ],
    bright: [0.38, 0.0050],
    dull: [0.92, 0.030],
    ..SHORT
};
/// It boils round the iron until that is cold.
const HISSES: Sort = Sort {
    bright: [0.34, 0.80],
    dull: [0.24, 0.50],
    grains: [210., 0.010, 0.65],
    begins: 0.05,
    over: 4.,
    ..SHORT
};
/// Lumps as light as glass, one after the other.
const RATTLES: Sort = Sort {
    bright: [0.42, 0.20],
    dull: [0.42, 0.15],
    grains: [120., 0.0035, 1.],
    begins: 0.08,
    over: 1.1,
    ..SHORT
};
/// Ash on earth, which takes nearly all of it.
const THUDS: Sort = Sort {
    notes: [[92., 0.075, 0.030], [236., 0.022, 0.016], NONE, NONE],
    bright: [0.012, 0.0030],
    dull: [0.13, 0.018],
    over: 0.25,
    ..SHORT
};
/// Two hundred kilograms on horn and trodden earth or turf, and the same on
/// stone, where the hollow of the hoof sounds too. C
const TREADS: Sort = Sort {
    notes: [
        [68., 0.30, 0.040],
        [127., 0.16, 0.024],
        [286., 0.04, 0.012],
        NONE,
    ],
    bright: [0.035, 0.0060],
    dull: [0.52, 0.026],
    begins: 0.002,
    over: 0.3,
    ..SHORT
};
const CLOPS: Sort = Sort {
    notes: [
        [640., 0.15, 0.022],
        [1130., 0.10, 0.013],
        [2050., 0.04, 0.007],
        [118., 0.16, 0.026],
    ],
    bright: [0.24, 0.0026],
    dull: [0.42, 0.015],
    over: 0.3,
    ..SHORT
};
/// Flesh over bone gives a little and hardly sounds, with a short slap of
/// skin on it.
const PUNCH: Sort = Sort {
    notes: [[104., 0.16, 0.030], [187., 0.06, 0.018], NONE, NONE],
    bright: [0.16, 0.0032],
    dull: [0.62, 0.021],
    over: 0.25,
    ..SHORT
};
/// Steel slides over wood and leather, and the blade hums a little with it.
const SLIDES: Sort = Sort {
    notes: [[2870., 0.010, 0.13], NONE, NONE, NONE],
    bright: [0.13, 0.17],
    dull: [0.05, 0.12],
    begins: 0.07,
    over: 0.9,
    ..SHORT
};
/// Two blades ring at once, but a hand on each hilt soon stills them.
const CLASHES: Sort = Sort {
    notes: [
        [1460., 0.15, 0.09],
        [2790., 0.16, 0.14],
        [4530., 0.11, 0.08],
        [6200., 0.04, 0.05],
    ],
    bright: [0.42, 0.0022],
    dull: [0.30, 0.007],
    over: 0.7,
    ..SHORT
};
/// The edge goes through cloth into flesh, which hardly rings at all.
const CUTS: Sort = Sort {
    notes: [[92., 0.13, 0.032], NONE, NONE, NONE],
    bright: [0.12, 0.009],
    dull: [0.62, 0.034],
    over: 0.3,
    ..SHORT
};
/// Hundreds of small rings strike each other over the quilting, which takes
/// the blow.
const JINGLES: Sort = Sort {
    notes: [[118., 0.15, 0.030], [3350., 0.035, 0.040], NONE, NONE],
    bright: [0.55, 0.045],
    dull: [0.62, 0.028],
    grains: [620., 0.0022, 0.6],
    over: 0.4,
    ..SHORT
};
/// A thin bowl of iron with a head in it.
const CLANKS: Sort = Sort {
    notes: [
        [890., 0.16, 0.050],
        [1730., 0.13, 0.042],
        [3080., 0.07, 0.030],
        [155., 0.12, 0.028],
    ],
    bright: [0.36, 0.0026],
    dull: [0.40, 0.014],
    ..SHORT
};
/// Water closes over a hole, and what has flown up falls back as a patter.
const SPLASHES: Sort = Sort {
    notes: [[240., 0.05, 0.05], [410., 0.03, 0.035], NONE, NONE],
    bright: [0.30, 0.16],
    dull: [0.52, 0.15],
    grains: [150., 0.008, 0.62],
    begins: 0.010,
    over: 1.1,
    soft: true,
    apart: 0.5,
};
/// It swirls and gurgles, and hardly anything of it is bright.
const SWIRLS: Sort = Sort {
    notes: [[205., 0.030, 0.09], [330., 0.024, 0.06], NONE, NONE],
    bright: [0.060, 0.17],
    dull: [0.40, 0.19],
    grains: [42., 0.022, 0.66],
    begins: 0.06,
    over: 1.1,
    soft: true,
    apart: 0.6,
};
const WADES: Sort = Sort {
    notes: [[270., 0.012, 0.05], NONE, NONE, NONE],
    bright: [0.085, 0.12],
    dull: [0.30, 0.14],
    grains: [80., 0.012, 0.66],
    begins: 0.035,
    over: 0.9,
    soft: true,
    apart: 0.5,
};
/// The bubble under a drop sings for a moment (M. Minnaert, 1933).
const DRIPS: Sort = Sort {
    notes: [[1310., 0.030, 0.016], [2050., 0.012, 0.009], NONE, NONE],
    bright: [0.020, 0.0020],
    over: 0.2,
    apart: 0.7,
    ..SHORT
};
/// Broad planks sound low, and the bar behind them rattles after it.
const SHAKES: Sort = Sort {
    notes: [
        [74., 0.42, 0.095],
        [131., 0.24, 0.060],
        [207., 0.12, 0.040],
        [418., 0.05, 0.022],
    ],
    bright: [0.07, 0.030],
    dull: [0.62, 0.050],
    grains: [46., 0.012, 0.55],
    begins: 0.002,
    over: 0.7,
    ..SHORT
};
/// Where the bright noise begins and where the dull one ends, in Hz.
const PARTS: [f32; 2] = [1100., 800.];
/// Seconds between two cords.
const BETWEEN: [f32; 2] = [0.005, 0.014];
const SOFT: f32 = 3800.;
/// The air takes more of what is bright from a sound that comes from afar.
const DULLS: f32 = 0.35;

#[derive(Clone, Copy)]
struct Hit {
    sort: &'static Sort,
    /// How loud all of it is on each side, and its bright noise beside that.
    gain: Vec2,
    clear: f32,
    pitch: f32,
    /// Seconds since it began. Below nothing it has yet to come.
    age: f32,
    grain: f32,
}

/// The same from both sides, or more from one.
fn sides(side: f32) -> Vec2 {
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
    hits: [Option<Hit>; 6],
    low: [f32; 2],
    edges: [f32; 2],
    /// The same for water, whose noise is softened twice.
    soft: [f32; 2],
    smooth: f32,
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
            hits: [None; 6],
            low: [0.; 2],
            edges: PARTS.map(|hz| smoothing(rate, 1. / (TAU * hz))),
            soft: [0.; 2],
            smooth: smoothing(rate, 1. / (TAU * SOFT)),
        }
    }

    pub fn update(&mut self, swish: Swish, strike: Option<Strike>) {
        self.goal = swish;
        let Some(Strike { blow, near, side }) = strike else {
            return;
        };
        let (sort, count) = match blow {
            Blow::Cords(count) => (&SLAP, count),
            Blow::Axe => (&KNOCK, 1),
            Blow::Hatchet => (&CHOPS, 1),
            Blow::Iron { long: false } => (&TAPS, 1),
            Blow::Iron { long: true } => (&POUNDS, 1),
            Blow::Anvil => (&RINGS, 1),
            Blow::Quench => (&HISSES, 1),
            Blow::Coal => (&RATTLES, 1),
            Blow::Staff => (&THUDS, 1),
            Blow::Hoof { hard: false } => (&TREADS, 1),
            Blow::Hoof { hard: true } => (&CLOPS, 1),
            Blow::Door => (&SHAKES, 1),
            Blow::Fist => (&PUNCH, 1),
            Blow::Draw => (&SLIDES, 1),
            Blow::Blades => (&CLASHES, 1),
            Blow::Cut => (&CUTS, 1),
            Blow::Mail => (&JINGLES, 1),
            Blow::Plate => (&CLANKS, 1),
            Blow::Splash => (&SPLASHES, 1),
            Blow::Stroke => (&SWIRLS, 1),
            Blow::Wade => (&WADES, 1),
            Blow::Drip => (&DRIPS, 1),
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
                gain: sides(side) * near * (1. - 0.35 * first),
                clear: near.powf(DULLS),
                pitch: 1. + sort.apart * (second - 0.5),
                age,
                grain: 0.,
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
        loud * even * *band * sides(side)
    }

    fn strikes(&mut self) -> Vec2 {
        if self.hits.iter().all(Option::is_none) {
            return Vec2::ZERO;
        }
        let noise = self.noise.next();
        for (low, edge) in self.low.iter_mut().zip(self.edges) {
            *low += (noise - *low) * edge;
        }
        let [bright, dull] = [noise - self.low[0], self.low[1]];
        self.soft[0] += (bright - self.soft[0]) * self.smooth;
        self.soft[1] += (self.soft[0] - self.soft[1]) * self.smooth;
        let mut all = Vec2::ZERO;
        for free in &mut self.hits {
            let Some(hit) = free else {
                continue;
            };
            hit.age += 1. / self.rate;
            if hit.age <= 0. {
                continue;
            }
            let sort = hit.sort;
            let [often, long, share] = sort.grains;
            if share > 0. {
                hit.grain *= 1. - (1. / (self.rate * long)).min(1.);
                let [falls, big] = std::array::from_fn(|_| self.noise.next().abs());
                if falls * self.rate < often {
                    hit.grain += (0.4 + 1.2 * big) / (often * long).max(1.);
                }
            }
            let age = hit.age;
            let fades = |[loud, long]: [f32; 2]| loud * (-age / long).exp();
            let bright = if sort.soft { self.soft[1] } else { bright };
            let noise = fades(sort.bright) * hit.clear * bright + fades(sort.dull) * dull;
            let mut sum = noise * (1. - share + share * hit.grain);
            for &[hz, loud, long] in &sort.notes {
                sum += fades([loud, long]) * (TAU * hz * hit.pitch * age).sin();
            }
            all += hit.gain * (age / sort.begins).min(1.) * sum;
            if age > sort.over {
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

    /// Right before him.
    fn here(blow: Blow) -> Option<Strike> {
        let (near, side) = (1., 0.);
        Some(Strike { blow, near, side })
    }

    #[test]
    fn a_blow_is_short_and_an_axe_lower_than_cords() {
        for rate in [44_100, 48_000, 96_000] {
            let sound = |blow: Blow| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), here(blow));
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

    #[test]
    fn hot_iron_is_duller_than_the_anvil_and_a_quench_takes_its_time() {
        for rate in [44_100, 48_000, 96_000] {
            let heard = |blow: Blow, parts: &[f32]| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), here(blow));
                Vec::from_iter(parts.iter().map(|part| listen(&mut voice, *part)))
            };
            let blows = [
                Blow::Anvil,
                Blow::Iron { long: false },
                Blow::Iron { long: true },
            ];
            let [bare, tap, long] = blows.map(|blow| heard(blow, &[0.05, 0.15, 0.8, 0.2]));
            println!("{rate}: bare {bare:.3?}, hot {tap:.3?}, long {long:.3?}");
            // The bare one goes on ringing, and what is left in the end is high.
            assert!(bare[1][0] > 3. * tap[1][0] && bare[2][0] > 5. * tap[2][0]);
            assert!(bare[2][2] > 1.5 * tap[2][2]);
            assert!(long[0][0] > 1.3 * tap[0][0]);
            for it in [&bare, &tap, &long] {
                assert!(
                    (0.25..1.2).contains(&it[0][1]) && it[3] == [0.; 3],
                    "{it:?}"
                );
            }
            let hiss = heard(Blow::Quench, &[0.3, 1., 1., 2., 0.2]);
            let coal = heard(Blow::Coal, &[0.3, 0.4, 0.5, 0.2]);
            println!("{rate}: water {hiss:.3?}, coal {coal:.3?}");
            assert!(hiss[..3].is_sorted_by(|a, b| a[0] > b[0]) && hiss[1][0] > 0.02);
            assert!(hiss[4] == [0.; 3] && coal[3] == [0.; 3] && coal[0][0] > 0.02);
        }
    }

    #[test]
    fn a_door_that_shakes_is_louder_and_longer_than_the_foot_of_a_staff() {
        for rate in [44_100, 48_000, 96_000] {
            let heard = |blow: Blow| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), here(blow));
                [0.05, 0.2, 0.5, 0.2].map(|part| listen(&mut voice, part))
            };
            let [staff, door, fist] = [Blow::Staff, Blow::Door, Blow::Fist].map(heard);
            println!("{rate}: staff {staff:.3?}, door {door:.3?}, fist {fist:.3?}");
            assert!(fist[0][0] > 2. * staff[0][0] && fist[1][0] < door[1][0]);
            assert!(fist[0][1] < 1.1 && fist[3] == [0.; 3]);
            assert!(door[0][0] > 3. * staff[0][0] && door[1][0] > 5. * staff[1][0]);
            assert!(staff[0][1] > 0.02 && door[0][1] < 1.2);
            assert!(staff[3] == [0.; 3] && door[3] == [0.; 3]);
        }
    }

    #[test]
    fn a_splash_is_louder_and_brighter_than_a_stroke_and_a_drop_is_over_at_once() {
        for rate in [44_100, 48_000, 96_000] {
            let heard = |blow: Blow| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), here(blow));
                [0.05, 0.2, 1.1, 0.2].map(|part| listen(&mut voice, part))
            };
            let all = [Blow::Splash, Blow::Stroke, Blow::Wade, Blow::Drip].map(heard);
            println!("{rate}: {all:.3?}");
            let [splash, stroke, wade, drip] = all;
            assert!(splash[0][0] > 2. * stroke[0][0] && splash[1][2] > stroke[1][2]);
            assert!(splash[1][0] > wade[1][0] && stroke[1][0] > 0.01);
            assert!(drip[0][0] > 0.001 && drip[0][0] < 0.3 * splash[0][0]);
            assert!(drip[2] == [0.; 3] && all.iter().all(|it| it[3] == [0.; 3]));
            assert!(all.iter().all(|it| it[0][1] < 1.1));
        }
    }

    #[test]
    fn swords_ring_and_what_they_cut_does_not() {
        for rate in [44_100, 48_000, 96_000] {
            let heard = |blow: Blow| {
                let mut voice = Voice::new(rate);
                voice.update(Swish::default(), here(blow));
                [0.05, 0.15, 0.7, 0.2].map(|part| listen(&mut voice, part))
            };
            let all = [Blow::Blades, Blow::Plate, Blow::Mail, Blow::Cut, Blow::Draw].map(heard);
            println!("{rate}: {all:.3?}");
            let [blades, plate, mail, cut, draw] = all;
            assert!(blades[1][0] > 2. * plate[1][0] && plate[1][0] > 2. * cut[1][0]);
            assert!(blades[2][0] > 10. * cut[2][0] && mail[0][2] > 1.5 * cut[0][2]);
            // It slides on for a while, and is softer than any blow.
            assert!(draw[1][0] > draw[2][0] && draw[1][1] < 0.6 * blades[0][1]);
            for it in all {
                assert!(it[0][1] < 1.2 && it[3][1] < 0.001, "{it:?}");
            }
        }
    }

    #[test]
    fn what_is_far_away_is_quiet_and_comes_from_there() {
        let heard = |near: f32, side: f32| {
            let mut voice = Voice::new(48_000);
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
