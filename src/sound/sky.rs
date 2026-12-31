//! What is heard of a display of fireworks. Every shot and every burst comes as
//! late as sound needs for its way, softer and darker the farther off it is,
//! and from its own side. What there is to hear, and when, lies beside the
//! file of the display, and the takes in the folder `sounds`.
use super::{
    bank,
    mix::{SCALE, pan, pcm, smoothing},
};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::{
    path::{Path, PathBuf},
    thread::{self, JoinHandle},
};

/// Metres that sound goes in a second.
const SOUND: f32 = 340.;
/// So many are heard at once. After that the oldest gives way.
const VOICES: usize = 64;
/// Seconds in which something that goes on comes and goes.
const FADES: f32 = 0.5;

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
enum Kind {
    Lift,
    Tail,
    Whistle,
    Boom,
    Report,
    Crackle,
    Sizzle,
    Fountain,
    Falls,
    Bell,
}

impl Kind {
    /// How loud it is beside a burst.
    fn loud(self) -> f32 {
        match self {
            Self::Boom => 1.,
            Self::Report => 1.15,
            Self::Lift => 0.55,
            Self::Crackle => 0.5,
            Self::Bell => 0.4,
            Self::Tail | Self::Whistle => 0.3,
            Self::Sizzle | Self::Falls => 0.28,
            Self::Fountain => 0.16,
        }
    }
}

#[derive(Debug, Deserialize)]
struct Heard {
    t: f32,
    kind: Kind,
    /// Up to one, for the largest shells that there are.
    size: f32,
    at: [f32; 3],
    lasts: f32,
    seed: u32,
}

#[derive(Debug, Deserialize)]
struct Named {
    kind: Kind,
    size: f32,
    file: PathBuf,
}

struct Take {
    kind: Kind,
    size: f32,
    pcm: &'static [i16],
}

/// All that is heard of one display, in the order of the clock.
pub struct Sky {
    takes: Vec<Take>,
    heard: Vec<Heard>,
    /// Up to here it has been heard.
    clock: f32,
}

/// One of them, as the mixer plays it.
pub(super) struct Shot {
    pcm: &'static [i16],
    gain: Vec2,
    /// What is above it does not come through the air, in Hz.
    dull: f32,
    pace: f32,
    /// How long it goes on, or nought if it is over by itself.
    lasts: f32,
}

impl Sky {
    /// Reads them beside the game. `show` is the file of the display.
    pub fn beside(show: &Path) -> JoinHandle<Result<Self>> {
        let show = show.to_path_buf();
        thread::spawn(move || Self::read(&show))
    }

    fn read(show: &Path) -> Result<Self> {
        let name = show.file_stem().context("a file")?.to_string_lossy();
        let list = show.with_file_name(format!("{name}-sound.json"));
        let folder = show.with_file_name("sounds");
        let text = std::fs::read_to_string(&list)
            .with_context(|| format!("reading {}", list.display()))?;
        let mut heard: Vec<Heard> = serde_json::from_str(&text)?;
        heard.sort_by(|a, b| a.t.total_cmp(&b.t));
        let named: Vec<Named> =
            serde_json::from_str(&std::fs::read_to_string(folder.join("takes.json"))?)?;
        let takes = named.into_iter().map(|it| {
            let pcm = bank::read(&std::fs::read(folder.join(&it.file))?)?;
            ensure!(pcm.len() > 4800, "{} is empty", it.file.display());
            // They are there for as long as the game is, and the mixer frees
            // nothing.
            Ok(Take {
                kind: it.kind,
                size: it.size,
                pcm: Box::leak(pcm.into_boxed_slice()),
            })
        });
        Ok(Self {
            takes: takes.collect::<Result<_>>()?,
            heard,
            clock: f32::MAX,
        })
    }

    /// The take that is nearest in size, one of the best few.
    fn take(&self, it: &Heard) -> Option<&Take> {
        let far = |take: &Take| (take.size - it.size).abs();
        let mut all: Vec<&Take> = self.takes.iter().filter(|x| x.kind == it.kind).collect();
        all.sort_by(|a, b| far(a).total_cmp(&far(b)));
        let few = all
            .iter()
            .take_while(|x| far(x) < far(all[0]) + 0.12)
            .count();
        all.get(it.seed as usize % few.max(1)).copied()
    }

    /// What reaches his ears between the last picture and this one. `right` is
    /// to his right.
    pub(super) fn advance(&mut self, clock: f32, ear: Vec3, right: Vec3) -> Vec<Shot> {
        // After a jump nothing is made up for.
        let from = if (0. ..1.).contains(&(clock - self.clock)) {
            self.clock
        } else {
            clock
        };
        self.clock = clock;
        let first = self.heard.partition_point(|it| it.t < from - 9.);
        let near = self.heard[first..].iter().take_while(|it| it.t <= clock);
        near.filter_map(|it| {
            let way = Vec3::from(it.at) - ear;
            let far = way.length().max(1.);
            let comes = it.t + far / SOUND;
            if !(from..clock).contains(&comes) {
                return None;
            }
            let loud = it.kind.loud() * (0.3 + 0.9 * it.size) * (240. / (far + 40.)).min(2.2);
            let one = ((it.seed % 101) as f32 - 50.) / 50.;
            Some(Shot {
                pcm: self.take(it)?.pcm,
                gain: pan(0.7 * way.dot(right) / far) * loud,
                dull: 15_000. / (1. + far / 260.),
                pace: 1. + 0.05 * one,
                lasts: it.lasts,
            })
        })
        .collect()
    }
}

struct Voice {
    shot: Shot,
    at: f32,
    /// Seconds since it has begun.
    age: f32,
    held: f32,
    share: f32,
}

/// Plays them. It makes and frees nothing while it does.
pub(super) struct Voices {
    all: Vec<Voice>,
    rate: u32,
}

impl Voices {
    pub fn new(rate: u32) -> Self {
        Self {
            all: Vec::with_capacity(VOICES),
            rate,
        }
    }

    pub fn begins(&mut self, shot: Shot) {
        if self.all.len() == VOICES {
            self.all.remove(0);
        }
        let share = smoothing(self.rate, 1. / (std::f32::consts::TAU * shot.dull));
        self.all.push(Voice {
            shot,
            at: 0.,
            age: 0.,
            held: 0.,
            share,
        });
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        let rate = self.rate as f32;
        let mut sum = Vec2::ZERO;
        let mut i = 0;
        while i < self.all.len() {
            let it = &mut self.all[i];
            let lasts = it.shot.lasts;
            let fade = if lasts > 0. {
                (it.age / FADES)
                    .min((lasts - it.age) / FADES + 1.)
                    .clamp(0., 1.)
            } else {
                1.
            };
            it.held += (pcm(it.shot.pcm, it.at) - it.held) * it.share;
            sum += it.shot.gain * (it.held * fade * SCALE);
            it.at += it.shot.pace * bank::RATE as f32 / rate;
            it.age += 1. / rate;
            let end = (it.shot.pcm.len() - 1) as f32;
            if it.at >= end && lasts > 0. {
                it.at -= end;
            }
            if it.at >= end || lasts > 0. && it.age > lasts + FADES {
                self.all.swap_remove(i);
            } else {
                i += 1;
            }
        }
        sum
    }
}

#[test]
fn a_burst_is_heard_once_and_as_late_as_its_way_is_long() {
    let quiet: &'static [i16] = &[8000; 9600];
    let mut sky = Sky {
        takes: vec![Take {
            kind: Kind::Boom,
            size: 0.5,
            pcm: quiet,
        }],
        heard: vec![Heard {
            t: 10.,
            kind: Kind::Boom,
            size: 0.5,
            at: [680., 0., 0.],
            lasts: 0.,
            seed: 3,
        }],
        clock: 9.,
    };
    let mut at = vec![];
    let mut voices = Voices::new(48_000);
    for i in 1..300 {
        let clock = 9. + i as f32 / 60.;
        for shot in sky.advance(clock, Vec3::ZERO, Vec3::X) {
            assert!(shot.gain.y > 2. * shot.gain.x);
            at.push(clock);
            voices.begins(shot);
        }
    }
    assert!(at.len() == 1 && (at[0] - 12.).abs() < 0.03, "{at:?}");
    let loud = (0..10_400).map(|_| voices.sample().y).fold(0., f32::max);
    assert!(loud > 0.05 && voices.all.is_empty(), "{loud}");
}
