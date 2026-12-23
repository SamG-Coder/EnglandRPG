//! What glows, flies up and steams at the forge. The coals and the iron have
//! the heat that `heat` gives them, the bellows drive the flames, and a blow
//! on hot iron sends its scale to all sides.
use super::{
    super::torch::{plume::Plume, sparks::Sparks},
    heat::Coals,
};
use crate::{
    motion::Pose,
    renderer::{self, CARRIED, FLAME_POINTS, Flame, Iron},
};
use glam::{Mat4, Vec3, Vec4};

/// The middle of the burning coals, from the middle of the hearth on the
/// ground, and how wide they are, in metres. See tools/blender/forge.py.
const MIDDLE: Vec3 = Vec3::new(0.02, 0., 0.705);
const WIDE: f32 = 0.17;
/// Metres between two points of the line through the fire.
const APART: f32 = 0.03;
/// Boards that go down in a second and drive the flames as high as they get.
const HARD: f32 = 1.1;
/// Seconds in which the flames rise with the air, and sink without it.
const RISES: f32 = 0.10;
const SINKS: f32 = 0.42;
/// How well the coals burn at least when they are seen to glow at all.
const DEAD: f32 = 0.05;
/// The water of the tub from the ground, and seconds in which it steams.
const WATER: f32 = 0.34;
const STEAMS: f32 = 3.6;
/// What is hot on each stage of the iron has its middle there, along Y and Z
/// of the model.
const HOT: [[f32; 2]; 9] = [
    [0., 0.261],
    [-0.022, 0.241],
    [-0.041, 0.213],
    [-0.053, 0.171],
    [-0.063, 0.134],
    [-0.067, 0.117],
    [-0.063, 0.098],
    [-0.050, 0.080],
    [-0.049, 0.045],
];
const KELVIN: f32 = 273.15;
/// Iron that is colder than this sends out nothing that is seen, in degrees.
const DULL: f32 = 480.;
/// Its scale jumps off from this heat on, and one flake more for so many
/// degrees above it.
const LOOSE: f32 = 780.;
const MORE: f32 = 45.;
/// Seconds of one look, in which a spark draws a line.
const LOOK: f32 = 1. / 50.;
/// Everything begins again after so many seconds.
const ROUND: f32 = 512.;

#[derive(Default)]
pub(super) struct Glow {
    clock: f32,
    coals: Coals,
    /// How high the flames stand, up to one.
    blown: f32,
    hearth: Vec3,
    sparks: Sparks,
    steam: Option<Steam>,
}

#[derive(Default)]
struct Steam {
    age: f32,
    root: Vec3,
    plume: Plume,
    seen: ([Vec4; FLAME_POINTS], [Vec3; FLAME_POINTS]),
}

impl Glow {
    /// One picture goes by. So much air comes through the coals.
    pub fn go(&mut self, (coals, air): (Coals, f32), hearth: Vec3, dt: f32) {
        (self.coals, self.hearth) = (coals, hearth);
        self.clock = (self.clock + dt) % ROUND;
        let goal = coals.glow() * (0.30 + 0.70 * (air / HARD).min(1.));
        let seconds = if goal > self.blown { RISES } else { SINKS };
        self.blown += (goal - self.blown) * (1. - (-dt / seconds).exp());
        // They come up here and there among the coals.
        let (sin, cos) = (47. * self.clock).sin_cos();
        let among = Vec3::new(cos, sin, 0.) * (0.6 * WIDE * (31. * self.clock).sin().abs());
        let from = hearth + MIDDLE + among;
        let burns = if self.is_lit() {
            0.15 + 1.6 * self.blown
        } else {
            0.
        };
        self.sparks.go([from; 2], None, burns, dt);
        if let Some(steam) = &mut self.steam {
            steam.age += dt;
            steam.seen = steam.plume.follow(steam.root, 0., dt);
        }
        self.steam.take_if(|it| it.age > STEAMS);
    }

    fn is_lit(&self) -> bool {
        self.coals.glow() > DEAD
    }

    /// How loud it burns beside a torch, how fast the air comes up through it,
    /// and where.
    pub fn burns(&self) -> Option<(f32, f32, Vec3)> {
        let there = self.hearth + MIDDLE;
        (self.is_lit()).then_some((0.25 + 0.75 * self.blown, 3. * self.blown, there))
    }

    /// A hammer comes down on iron that has this heat, in degrees.
    pub fn falls(&mut self, at: Vec3, heat: f32, long: bool) {
        let flakes = ((heat - LOOSE) / MORE).clamp(0., 14.);
        let (count, hard) = if long {
            (flakes, 1.)
        } else {
            (0.5 * flakes, 0.7)
        };
        self.sparks.flakes(at, count.round() as usize, hard);
    }

    /// Something has been pushed into the coals.
    pub fn crackles(&mut self) {
        if self.is_lit() {
            self.sparks.burst(self.hearth + MIDDLE, 7);
        }
    }

    /// Hot iron goes into the water of a tub that stands there.
    pub fn hisses(&mut self, tub: Vec3) {
        self.steam = Some(Steam {
            root: tub + Vec3::Z * WATER,
            ..Steam::default()
        });
    }

    /// What is hot on iron at this stage, if one sees that it is.
    pub fn iron(at: Mat4, stage: usize, heat: f32, part: usize) -> Option<Iron> {
        let [y, z] = HOT[stage.min(HOT.len() - 1)];
        (heat > DULL).then(|| Iron {
            part,
            middle: at.transform_point3(Vec3::new(0., y, z)),
            kelvin: heat + KELVIN,
        })
    }

    pub fn show(&self, pose: &mut Pose) {
        let flame = |line: [Vec4; FLAME_POINTS], was| Flame {
            line,
            was,
            clock: self.clock,
            power: 0.,
            size: 0.,
            smoke: 0.,
            glow: 0.,
            day: 1.,
            lantern: None,
            coals: None,
        };
        let steam = self.steam.iter().filter(|it| it.age > 0.).map(|it| {
            let (line, was) = it.seen;
            let smoke = (it.age / 0.12).min(1.) * (1. - it.age / STEAMS).powi(2);
            Flame {
                smoke,
                ..flame(line, was)
            }
        });
        let root = self.hearth + MIDDLE;
        let line = std::array::from_fn(|i| {
            let up = APART * i as f32;
            (root + Vec3::Z * up).extend(up)
        });
        let fire = self.is_lit().then(|| Flame {
            power: 1.,
            size: self.blown,
            coals: Some(renderer::Coals {
                wide: WIDE,
                kelvin: self.coals.heat() + KELVIN,
            }),
            ..flame(line, line.map(Vec4::truncate))
        });
        // Only so many fit into one picture, and these two come first.
        let others = std::mem::take(&mut pose.flames);
        pose.flames = fire.into_iter().chain(steam).chain(others).collect();
        pose.flames.truncate(CARRIED);
        pose.sparks.extend(self.sparks.seen(LOOK));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_flames_go_with_the_bellows_and_are_gone_when_the_coals_are_dead() {
        for hz in [30., 60., 144.] {
            let mut glow = Glow::default();
            let mut coals = Coals::default();
            let mut go = |air: f32, kept: bool, seconds: f32| {
                for _ in 0..(seconds * hz) as usize {
                    coals.step(air, kept, 1. / hz);
                    glow.go((coals, air), Vec3::ZERO, 1. / hz);
                }
                glow.blown
            };
            let [kept, blown] = [go(0., true, 3.), go(0.8, true, 12.)];
            let after = go(0., true, 2.);
            println!("{hz}: {kept:.2} when it is kept, {blown:.2} blown, {after:.2} soon after");
            assert!(kept < 0.12 && blown > 0.45 && after < 0.5 * blown);
            go(0., false, 200.);
            let mut pose = Vec::from_iter(glow.sparks.seen(LOOK));
            assert!(!glow.is_lit() && pose.pop().is_none());
        }
    }

    #[test]
    fn scale_flies_only_from_hot_iron_and_falls() {
        let after = |heat: f32, long: bool, hz: f32, seconds: f32| {
            let mut glow = Glow::default();
            glow.falls(Vec3::Z * 0.72, heat, long);
            for _ in 0..(seconds * hz).round() as usize {
                glow.go((Coals::default(), 0.), Vec3::X * 90., 1. / hz);
            }
            let near = |s: &renderer::Spark| s.ends[1].x < 40.;
            glow.sparks.seen(LOOK).filter(near).collect::<Vec<_>>()
        };
        assert!(after(700., true, 60., 0.05).is_empty());
        let [long, small] = [true, false].map(|long| after(1150., long, 60., 0.05).len());
        assert!((6..=14).contains(&long) && small < long && small > 1);
        // They go out to all sides, not up into his face.
        for hz in [30., 60., 144.] {
            for spark in after(1200., true, hz, 0.2) {
                let [out, up] = [spark.ends[1].truncate().length(), spark.ends[1].z];
                assert!(out < 1. && (0.3..1.25).contains(&up), "{spark:?}");
            }
            assert!(after(1200., true, hz, 1.2).is_empty());
        }
    }
}
