//! A display of fireworks over a place. A file says what flies when and where,
//! and everything that is seen of it follows from the time since it began, so
//! any moment of it can be looked at. The card draws the stars
//! (`renderer::show`), and this says which shells are open, what lights up the
//! place, and where their smoke has got to.
use anyhow::{Context, Result, ensure};
use glam::{Vec3, Vec4};
use serde::Deserialize;
use std::{path::Path, sync::Arc};

/// The most in one picture. See show.glsl.
pub const LIGHTS: usize = 48;
pub const PUFFS: usize = 160;
pub const BURSTS: usize = 1024;
/// Seconds for which smoke is seen at the most.
const SMOKES: f32 = 34.;

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "kebab-case")]
#[repr(u32)]
pub enum Kind {
    /// Stars to all sides.
    Ball,
    Ring,
    /// Upwards from the ground, in a cone.
    Jet,
    /// The same for a while.
    Fountain,
    /// A curtain of sparks from a line.
    Fall,
    /// Every star breaks into four.
    Split,
    /// Every star ends with a snap.
    Crackle,
    /// One that climbs with a tail.
    Comet,
    /// Stars that turn about their way.
    Whirl,
}

/// One shell, fountain or tail. Metres and seconds.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Piece {
    pub kind: Kind,
    /// When it opens.
    pub t: f32,
    pub at: [f32; 3],
    #[serde(default)]
    pub carry: [f32; 3],
    pub count: u32,
    #[serde(default)]
    pub seed: u32,
    /// How long a star burns, how fast it is thrown out, by how much the air
    /// holds it back for every metre, and how fast it falls in the end.
    pub life: f32,
    pub speed: f32,
    #[serde(default = "drag")]
    pub drag: f32,
    #[serde(default = "sinks")]
    pub sinks: f32,
    #[serde(default)]
    pub uneven: f32,
    pub hue: [f32; 3],
    #[serde(default = "one")]
    pub bright: f32,
    /// The colour after a share of its life.
    #[serde(default)]
    pub turn: [f32; 4],
    /// Seconds of its way that are seen, how bright they are, in so many
    /// pieces, and how far the sparks fly aside.
    #[serde(default)]
    pub trail: [f32; 4],
    /// 1: the trail has the colour of the star, 2: it is silver.
    #[serde(default)]
    pub looks: u32,
    /// More than nothing: so many flashes a second. Less: it glitters.
    #[serde(default)]
    pub flicker: f32,
    #[serde(default = "up")]
    pub axis: [f32; 4],
    /// For how long a fountain runs.
    #[serde(default)]
    pub lasts: f32,
    #[serde(default = "size")]
    pub size: f32,
    /// What it throws on everything around, and how much smoke it leaves.
    #[serde(default)]
    pub power: f32,
    #[serde(default)]
    pub smoke: f32,
}

/// Eyes that look at bursts see little of the moon and the night sky, and in
/// every house there is a light.
pub fn darkens(pose: &mut crate::motion::Pose) {
    let Some([night, lamps]) = pose.show.as_ref().map(|it| [it.night, it.lamps]) else {
        return;
    };
    if let Some(hour) = &mut pose.hour {
        hour.sky *= night;
        pose.light[3] *= Vec3::splat(night).extend(1.);
        // Nor do they lose the colours, as they would in the dark.
        hour.words[5].z *= 0.1;
        hour.words[5].w *= 0.4;
    }
    pose.fire_power *= lamps;
}

fn one() -> f32 {
    1.
}
/// Of a star of twelve millimetres.
fn drag() -> f32 {
    0.021
}
fn sinks() -> f32 {
    21.5
}
fn mirrors() -> f32 {
    14.
}
fn night() -> f32 {
    0.055
}
fn lamps() -> f32 {
    5.
}
fn size() -> f32 {
    0.5
}
fn up() -> [f32; 4] {
    [0., 0., 1., 0.]
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    #[serde(default)]
    #[allow(dead_code)]
    about: String,
    wind: [f32; 3],
    #[serde(default)]
    haze: f32,
    /// How bright all stars are, and all that they light up.
    #[serde(default = "one")]
    bright: f32,
    #[serde(default = "one")]
    light: f32,
    /// How thick the smoke is.
    #[serde(default = "one")]
    smoke: f32,
    /// The height of the water that mirrors it, and how much of it.
    water: f32,
    #[serde(default = "mirrors")]
    mirror: f32,
    /// How much of the night's own light is left to eyes that look at it, and
    /// how much brighter the lamps in the houses are.
    #[serde(default = "night")]
    night: f32,
    #[serde(default = "lamps")]
    lamps: f32,
    pieces: Vec<Piece>,
}

/// All of it, in the order of the clock.
#[derive(Debug)]
pub struct Show {
    file: File,
    /// The longest that any of them is seen.
    longest: f32,
    pub lasts: f32,
}

/// What there is of it now.
#[derive(Clone, Debug, PartialEq)]
pub struct Now {
    pub clock: f32,
    pub wind: Vec3,
    pub haze: f32,
    pub bright: f32,
    pub water: f32,
    pub mirror: f32,
    pub night: f32,
    pub lamps: f32,
    /// Eight rows for each, as in show.glsl, and how many stars it has.
    pub bursts: Vec<([Vec4; 7], [u32; 4], Vec4)>,
    /// Where and how wide, then colour and how much of a glow it has itself.
    pub lights: Vec<[Vec4; 2]>,
    pub puffs: Vec<[Vec4; 2]>,
}

impl Piece {
    /// How long anything of it is seen.
    fn seen(&self) -> f32 {
        self.lasts + self.life * 1.15 + self.trail[0]
    }

    fn runs(&self) -> bool {
        matches!(self.kind, Kind::Fountain | Kind::Fall)
    }

    /// The middle of its stars after so many seconds, and how far they are
    /// out. The same flight as in stars.comp.
    fn middle(&self, wind: Vec3, age: f32) -> (Vec3, f32) {
        let carry = Vec3::from(self.carry);
        let a = (self.drag * self.speed.max(carry.length())).max(1e-4);
        let x = a * age;
        let (e, down) = if x < 0.05 {
            (age * (1. - 0.5 * x), age * age * (0.5 - x / 6.))
        } else {
            let e = x.ln_1p() / a;
            (e, 0.25 * age * age + 0.5 * (age - e) / a)
        };
        let down = 9.81 * down;
        let most = down / (self.sinks * age).max(1e-4);
        let down = down / (1. + most.powi(3)).cbrt();
        let at = Vec3::from(self.at) + carry * e + wind * (age - e) - Vec3::Z * down;
        let gone = e;
        match self.kind {
            Kind::Fountain => (Vec3::from(self.at) + Vec3::Z * 0.3 * self.speed, 3.),
            Kind::Fall => {
                let along = Vec4::from(self.axis).truncate();
                (
                    Vec3::from(self.at) + 0.5 * along - Vec3::Z * 5.,
                    0.4 * along.length(),
                )
            }
            Kind::Jet | Kind::Comet => {
                let way = Vec4::from(self.axis).truncate().normalize_or(Vec3::Z);
                let wide = self.speed * gone * self.axis[3].sin().abs();
                (at + way * self.speed * gone * 0.8, 1. + wide)
            }
            _ => (at, self.speed * gone * (1. - 0.4 * self.uneven)),
        }
    }

    /// How much light it gives of its most.
    fn shines(&self, age: f32) -> f32 {
        if self.runs() {
            let ends = self.lasts + 0.6 * self.life;
            return (age / 0.4)
                .min((ends - age) / (0.6 * self.life))
                .clamp(0., 1.);
        }
        let share = age / (self.life + 0.5 * self.trail[0]);
        if !(0.0..1.).contains(&share) {
            return 0.;
        }
        let burns = (age / 0.05).min(1.) * (1. - share).powf(0.8);
        let flash = if matches!(self.kind, Kind::Comet) {
            0.
        } else {
            2.6 * (-age * 15.).exp()
        };
        burns + flash
    }

    fn colour(&self, age: f32) -> Vec3 {
        let share = age / self.life;
        let hue = if self.turn[3] > 0. && share > self.turn[3] {
            Vec4::from(self.turn).truncate()
        } else {
            Vec3::from(self.hue)
        };
        // Long tails give more light than the stars that draw them.
        let own = self.looks & 1 != 0;
        let gold = if self.looks & 2 != 0 {
            Vec3::new(1., 0.95, 0.88)
        } else {
            Vec3::new(1., 0.58, 0.22)
        };
        let tails = (self.trail[0] * self.trail[1] * 0.45).min(0.85);
        let hue = if own { hue } else { hue.lerp(gold, tails) };
        // The burst itself is white.
        hue.lerp(Vec3::new(1., 0.93, 0.82), 0.75 * (-age * 11.).exp())
    }
}

impl Show {
    pub fn read(path: &Path) -> Result<Arc<Self>> {
        let text = std::fs::read_to_string(path)
            .with_context(|| format!("reading the display {}", path.display()))?;
        Self::of(&text).map(Arc::new)
    }

    fn of(text: &str) -> Result<Self> {
        let mut file: File = serde_json::from_str(text).context("a display of fireworks")?;
        ensure!(
            file.pieces.iter().all(|it| {
                it.life > 0.
                    && it.drag > 0.
                    && it.sinks > 0.
                    && it.count > 0
                    && it.t.is_finite()
                    && it.seen() < 120.
            }),
            "a piece of the display that burns for no time"
        );
        file.pieces.sort_by(|a, b| a.t.total_cmp(&b.t));
        let longest = file.pieces.iter().map(Piece::seen).fold(0., f32::max);
        let ends = file.pieces.iter().map(|it| it.t + it.seen());
        let lasts = ends.fold(0., f32::max);
        Ok(Self {
            file,
            longest,
            lasts,
        })
    }

    /// All that has opened within so many seconds.
    fn since(&self, clock: f32, seconds: f32) -> &[Piece] {
        let all = &self.file.pieces;
        let from = all.partition_point(|it| it.t < clock - seconds);
        let to = all.partition_point(|it| it.t <= clock);
        &all[from.min(to)..to]
    }

    pub fn now(&self, clock: f32) -> Now {
        let wind = Vec3::from(self.file.wind);
        let open = self.since(clock, self.longest);
        let open = open.iter().filter(|it| clock - it.t < it.seen());
        let bursts = open.clone().take(BURSTS).map(|it| {
            let rows = [
                Vec3::from(it.at).extend(clock - it.t),
                Vec3::from(it.carry).extend(it.life),
                Vec4::new(it.speed, it.drag, it.sinks, it.uneven),
                Vec3::from(it.hue).extend(it.bright),
                it.turn.into(),
                Vec4::new(it.trail[0], it.trail[1], it.trail[2], it.flicker),
                it.axis.into(),
            ];
            let more = Vec4::new(it.lasts, it.size, it.trail[3], 0.);
            (rows, [it.kind as u32, it.count, it.seed, it.looks], more)
        });
        let mut lights: Vec<_> = open
            .filter(|it| it.power > 0.)
            .filter_map(|it| {
                let age = clock - it.t;
                let shines = it.shines(age) * it.power * self.file.light;
                let (at, wide) = it.middle(wind, age);
                (shines > 1e-3).then(|| {
                    [
                        at.extend(wide.max(2.)),
                        (it.colour(age) * shines).extend(shines),
                    ]
                })
            })
            .collect();
        lights.sort_by(|a, b| b[1].w.total_cmp(&a[1].w));
        lights.truncate(LIGHTS);
        // The more of them there are at once, the less each adds to eyes that
        // are used to all of them.
        let all: f32 = lights.iter().map(|it| it[1].w).sum();
        for [_, light] in &mut lights {
            *light /= 1. + 0.14 * all;
        }
        let mut puffs: Vec<_> = self
            .since(clock, SMOKES)
            .iter()
            .filter(|it| it.smoke > 0.)
            .flat_map(|it| self.smoke(it, clock - it.t))
            .collect();
        puffs.sort_by(|a, b| (b[1].x * b[0].w).total_cmp(&(a[1].x * a[0].w)));
        puffs.truncate(PUFFS);
        Now {
            clock,
            wind,
            haze: self.file.haze,
            bright: self.file.bright,
            water: self.file.water,
            mirror: self.file.mirror,
            night: self.file.night,
            lamps: self.file.lamps,
            bursts: bursts.collect(),
            lights,
            puffs,
        }
    }

    /// What is left in the air: at first the smoke of the burst, and then a
    /// cloud that grows, thins out and goes with the wind.
    fn smoke(&self, it: &Piece, age: f32) -> Option<[Vec4; 2]> {
        let wind = Vec3::from(self.file.wind);
        let burns = if it.runs() { age.min(it.lasts) } else { 0. };
        let drifts = age - 0.5 * burns;
        let (at, wide) = it.middle(
            wind,
            if it.runs() {
                0.
            } else {
                age.min(0.9 * it.life)
            },
        );
        let still = if it.runs() {
            age
        } else {
            (age - 0.9 * it.life).max(0.)
        };
        let at = at + wind * (0.85 * still) + Vec3::Z * (0.5 * still);
        let first = 0.55 * wide.max(6.);
        let wide = first + 4.4 * drifts.max(0.).sqrt();
        let comes = (age / 1.2).clamp(0., 1.);
        let goes = (1. - age / SMOKES).clamp(0., 1.).powi(2);
        let thick =
            0.2 * self.file.smoke * it.smoke * comes * goes * (first / wide).powi(2) / first;
        (thick > 1e-5).then(|| {
            let own = (it.seed % 997) as f32 * 0.137;
            [at.extend(wide), Vec4::new(thick, own, age, 0.)]
        })
    }

    /// Where the last large burst is, for everybody who looks up, and seconds
    /// since it has opened.
    pub fn seen_from(&self, clock: f32) -> Option<(Vec3, f32)> {
        let big = |it: &&Piece| it.power > 0.25 && !matches!(it.kind, Kind::Comet);
        let it = self.since(clock, 6.).iter().rev().find(big)?;
        let age = clock - it.t;
        Some((it.middle(Vec3::from(self.file.wind), age.min(2.)).0, age))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const TEXT: &str = r#"{ "wind": [1, 0, 0], "water": -9.6, "pieces": [
        { "kind": "ball", "t": 2, "at": [0, 0, 100], "count": 80, "life": 2, "speed": 60,
          "hue": [1, 0.1, 0.1], "power": 1, "smoke": 1 },
        { "kind": "comet", "t": 0, "at": [0, 0, 0], "count": 1, "life": 2, "speed": 90,
          "hue": [1, 0.6, 0.2], "power": 0.1 }] }"#;

    #[test]
    fn a_shell_climbs_opens_lights_up_and_leaves_its_smoke() {
        let show = Show::of(TEXT).unwrap();
        let [climbs, opens, after] = [1., 2.1, 9.].map(|t| show.now(t));
        assert_eq!((climbs.bursts.len(), climbs.puffs.len()), (1, 0));
        assert!(opens.lights[0][1].w > climbs.lights[0][1].w * 5.);
        assert!(after.bursts.is_empty() && after.lights.is_empty());
        // The wind has taken it along by now, and it has grown.
        let [then, now] = [&opens, &after].map(|it| it.puffs[0][0]);
        assert!(now.x > then.x + 4. && now.w > then.w);
        assert!(show.seen_from(2.5).unwrap().0.z > 80. && show.seen_from(1.).is_none());
    }
}
