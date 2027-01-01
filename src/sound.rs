//! Listener state from the same geometry and surface palette as the path tracer.
use crate::{nvidia::layers::Layer, weather::Sample};
use glam::{Vec2, Vec3, Vec4};
use serde::{Deserialize, Serialize};

mod bank;
mod blow;
mod flame;
mod mix;
mod music;
mod output;
mod place;
mod record;
mod room;
#[cfg(test)]
mod tests;
pub mod voice;
pub use blow::{Blow, Strike, Swish};
pub use flame::Flame;
pub use music::Mood;
pub use output::Output;
pub use place::Place;
pub use record::{Recorder, Tape};

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Levels {
    pub master: u8,
    pub rain: u8,
    pub steps: u8,
    /// Settings from before there was any have none of it.
    #[serde(default = "full")]
    pub music: u8,
}

const fn full() -> u8 {
    100
}

impl Levels {
    pub const FULL: Self = Self {
        master: 100,
        rain: 100,
        steps: 100,
        music: 100,
    };
}

impl Default for Levels {
    fn default() -> Self {
        Self::FULL
    }
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Sole {
    pub material: Layer,
    pub turf: f32,
    pub wet: f32,
    pub pool: f32,
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Field {
    pub feet: [Sole; 2],
    pub rain: f32,
    pub cover: f32,
    pub canopy: f32,
    pub canopy_side: f32,
    pub timber: f32,
    pub meadow: f32,
    pub pond: f32,
    pub pond_side: f32,
    pub stone: f32,
    pub room: f32,
    pub hard: f32,
    pub opening: f32,
    /// Hard roofs and straw ones near him, and on which side they are.
    pub tiles: f32,
    pub tiles_side: f32,
    pub thatch: f32,
    /// What drips from the eaves about him, and how much of it in threads. This
    /// goes on when the rain is over.
    pub eaves: f32,
    pub eaves_side: f32,
    pub threads: f32,
}

/// What listen.comp writes: the feet, what the rain strikes about him, how far
/// it is to the walls, and the eaves.
pub const SAMPLES: usize = 66;

fn material(id: f32) -> Layer {
    Layer::ALL.get(id as usize).copied().unwrap_or(Layer::Other)
}

impl Field {
    // Layout matches listen.comp. All directions are sampled in world
    // coordinates. Turning only changes the stereo projection and feet.
    pub fn measure(hits: &[Vec4; SAMPLES], weather: Sample) -> Self {
        use Layer::*;
        let feet = std::array::from_fn(|i| {
            let p = hits[i];
            Sole {
                material: material(p.x),
                turf: p.y,
                wet: p.z,
                pool: p.w,
            }
        });
        let mut roof = 0.;
        let mut foliage = 0.;
        let mut canopy_pan = 0.;
        let mut timber = 0.;
        let mut meadow = 0.;
        let mut pond = 0.;
        let mut pond_pan = 0.;
        let mut stone = 0.;
        let mut near = 0.;
        let mut far = 0.;
        let [mut tiles, mut tiles_pan, mut thatch] = [0.; 3];
        for p in &hits[2..40] {
            let (m, height, distance, pan) = (material(p.x), p.y, p.z, p.w);
            let local = (1. - distance / 1.8).max(0.);
            let spread = 1. / (1. + distance * 0.5);
            near += local;
            far += spread;
            if height > 0.5 {
                match m {
                    Stone | Ceramic | Wood => {
                        tiles += spread;
                        tiles_pan += spread * pan;
                    }
                    Straw => thatch += spread,
                    _ => {}
                }
            }
            match m {
                Water => {
                    pond += spread;
                    pond_pan += spread * pan;
                }
                Leaves | Bark if height > 0. => {
                    foliage += spread;
                    canopy_pan += spread * pan;
                }
                _ if height > 0. => roof += local,
                Stone | Ceramic => stone += spread,
                Wood => timber += spread,
                Grass | Straw | Leaves => meadow += spread,
                _ => {}
            }
        }
        let mut walls = 0.;
        let mut hard = 0.;
        let mut opening = 0.;
        for p in &hits[40..64] {
            let m = material(p.x);
            let distance = p.y;
            let occlusion = if matches!(m, Grass | Leaves | Water) {
                0.
            } else {
                (1. - (distance - 4.) / 16.).clamp(0., 1.)
            };
            if matches!(m, Stone | Ceramic | Glass) {
                hard += occlusion;
            }
            walls += occlusion;
            opening += p.z * (1. - occlusion);
        }
        let cover = (roof / near).min(1.);
        let drips = hits[64];
        Self {
            feet,
            rain: weather.rate,
            cover,
            canopy: (foliage * 2. / far).min(1.),
            canopy_side: canopy_pan / foliage.max(0.001),
            meadow: (meadow * 1.27 / far).min(1.),
            timber: (timber * 2.4 / far).min(1.),
            pond: (pond * 3. / far).min(1.),
            pond_side: pond_pan / pond.max(0.001),
            stone: (stone * 1.4 / far).min(1.),
            room: cover * (walls / 21.).min(1.),
            hard: hard / walls.max(1.),
            opening: (opening / 5.).clamp(-1., 1.),
            tiles: (tiles * 2.2 / far).min(1.),
            tiles_side: tiles_pan / tiles.max(0.001),
            thatch: (thatch * 2.2 / far).min(1.),
            eaves: 1. - (-1.1 * drips.x).exp(),
            eaves_side: (drips.y / drips.x.max(1e-4)).clamp(-1., 1.),
            threads: (drips.z / drips.x.max(1e-4)).clamp(0., 1.),
        }
    }
}

// Motion is measured after collision and floor projection. An eye-height
// change or turning in place cannot propel the feet.
#[derive(Clone, Copy, Default)]
pub struct Travel {
    pub eye: Vec3,
    /// Which way he looks.
    pub ahead: Vec3,
    pub seconds: f32,
    pub grounded: bool,
    pub loaded: bool,
    pub timing: Timing,
}

impl Travel {
    fn ear(self) -> Ear {
        Ear {
            at: self.eye,
            right: Vec2::new(self.ahead.y, -self.ahead.x).normalize_or_zero(),
        }
    }
}

/// Where he listens, and what lies to his right.
#[derive(Clone, Copy, Default)]
struct Ear {
    at: Vec3,
    right: Vec2,
}

/// Animated players use the actual landing. The camera-only walkthrough
/// still estimates stride length from distance travelled.
#[derive(Clone, Copy, Default)]
pub enum Timing {
    #[default]
    Distance,
    Contact(Option<usize>),
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Footfall {
    pub surface: Sole,
    pub right: bool,
    pub speed: f32,
    pub loaded: bool,
}

#[derive(Default)]
struct Gait {
    last: Option<Vec3>,
    progress: f32,
    idle: f32,
    right: bool,
}

impl Gait {
    fn advance(&mut self, motion: Travel, field: Field) -> Option<Footfall> {
        let Travel {
            eye,
            seconds,
            grounded,
            loaded,
            timing,
            ..
        } = motion;
        let last = self.last.replace(eye);
        let distance = eye.truncate().distance(last.unwrap_or(eye).truncate());
        if !grounded || seconds <= 0. || last.is_none() || distance > 5.5 * seconds + 0.015 {
            // Starting a walk brings the first foot down sooner than a full stride.
            self.progress = 0.7;
            self.idle = 0.;
            return None;
        }
        let speed = distance / seconds;
        if let Timing::Contact(landing) = timing {
            let side = landing?;
            return Self::impact(field, side == 1, speed.clamp(0.6, 4.0), loaded);
        }
        if distance < 0.0001 {
            self.idle += seconds;
            if self.idle > 0.32 {
                self.progress = 0.7;
            }
            return None;
        }
        self.idle = 0.;
        let stride = if loaded {
            0.68
        } else {
            (0.41 + speed * 0.21).clamp(0.57, 1.25)
        };
        self.progress += distance / stride;
        if self.progress < 1. {
            return None;
        }
        self.progress -= 1.;
        let right = self.right;
        self.right = !right;
        Self::impact(field, right, speed, loaded)
    }

    fn impact(field: Field, right: bool, speed: f32, loaded: bool) -> Option<Footfall> {
        let surface = field.feet[right as usize];
        if matches!(surface.material, Layer::Other | Layer::Sky) {
            return None;
        }
        Some(Footfall {
            surface,
            right,
            speed,
            loaded,
        })
    }
}

#[derive(Clone, Copy)]
struct Update {
    field: Field,
    ear: Ear,
    step: Option<Footfall>,
    levels: Levels,
    flame: Flame,
    swish: Swish,
    blow: Option<Strike>,
    hour: f32,
    /// Who speaks now.
    mouth: Option<voice::Mouth>,
    /// He looks at a page. The world stands still, and only the music goes on.
    page: bool,
}

/// Numbers between minus one and one, without any order.
struct Noise(u32);

impl Noise {
    #[inline]
    fn next(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        self.0 as f32 * (2. / u32::MAX as f32) - 1.
    }

    /// Any of so many, but not the last one again.
    fn other(&mut self, last: &mut usize, of: usize) -> usize {
        let mut by = |n: usize| ((self.next().abs() * n as f32) as usize).min(n - 1);
        *last = if *last >= of || of < 2 {
            by(of)
        } else {
            (*last + 1 + by(of - 1)) % of
        };
        *last
    }
}
