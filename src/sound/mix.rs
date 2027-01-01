//! Sample-rate independent mix shared by the device and route recorder.
//! Changes in the world slew on the sample clock, including abrupt weather
//! switches and doorways. No tap, clip or delay allocates during playback.
use super::{
    Footfall, Layer, Place, Update, bank::*, blow, flame, music, place, room::Room, voice,
};
use anyhow::{Result, ensure};
use glam::Vec2;
use std::sync::Arc;

pub(super) const SCALE: f32 = 1. / 32768.;
// Two overlapping steps at a run, including all mixed terrain layers.
const VOICES: usize = 24;
/// How much of the music is left while somebody speaks.
const UNDER: f32 = 0.55;

pub(super) fn smoothing(rate: u32, seconds: f32) -> f32 {
    -(-1. / (rate as f32 * seconds)).exp_m1()
}

pub(super) fn pan(side: f32) -> Vec2 {
    let x = side.clamp(-1., 1.);
    Vec2::new((1. - x).sqrt(), (1. + x).sqrt())
}

fn range(x: f32, a: f32, b: f32) -> f32 {
    ((x - a) / (b - a)).clamp(0., 1.)
}

#[derive(Clone, Copy, Default)]
struct Scene {
    beds: [Vec2; BEDS],
    cover: f32,
    room: f32,
    stone: f32,
    steps: f32,
    master: f32,
}

impl Scene {
    fn target(update: Update) -> Self {
        let Update {
            field: f, levels, ..
        } = update;
        let rain = f.rain.sqrt() * levels.rain as f32 * 0.01;
        let steady = range(f.rain, 0.10, 0.50);
        let storm = range(f.rain, 0.53, 0.98);
        let outside = rain * (1. - f.cover * 0.68 - f.room * 0.19);
        let doorway = pan(f.opening * f.cover * 0.82) * outside;
        // Nearby impacts replace a share of the diffuse bed. A move to
        // open water should change the timbre without doubling the volume.
        let local = (f.pond + f.canopy * 0.72 + f.stone + f.timber + f.meadow * 0.62).min(1.);
        let diffuse = doorway * (1. - local * 0.25);
        let shelter = rain * f.cover;
        let stone = range(f.hard, 0.075, 0.34);
        // The roofs about him, and the water that comes down from them. That
        // drips on when the rain is over, and it is heard under the eaves too.
        let level = levels.rain as f32 * 0.01;
        let heard = 1. - f.cover * 0.45 - f.room * 0.42;
        let hard = pan(f.tiles_side * 0.55) * (outside * f.tiles);
        let falls = pan(f.eaves_side * 0.8) * (level * f.eaves * heard);
        let runs = f.threads * range(f.rain, 0.02, 0.45);
        let roof = shelter * (1. - 0.78 * stone);
        Self {
            beds: [
                diffuse * (0.91 - 0.72 * steady),
                diffuse * (0.94 * steady * (1. - 0.65 * storm)),
                diffuse * (1.08 * storm),
                Vec2::splat((outside * 0.38 + shelter * 0.16) * (1. + 0.2 * storm)),
                pan(f.canopy_side * 0.7) * outside * (0.14 + 0.56 * f.canopy),
                pan(f.pond_side * 0.87) * (outside * f.pond * 0.82),
                doorway * (f.stone * 0.71),
                doorway * (f.timber * 0.68),
                doorway * (f.meadow * 0.42),
                hard * 0.62,
                Vec2::splat(outside * f.thatch * 0.50),
                falls * (0.86 * runs),
                falls * (0.74 * (1. - 0.75 * runs)),
                Vec2::splat(outside * (f.stone + f.tiles).min(1.) * steady * 0.30),
                Vec2::splat(roof * 0.53),
                pan(f.opening * 0.48) * (roof * (0.44 - f.room * 0.29)),
            ],
            cover: f.cover,
            room: f.room,
            stone,
            steps: levels.steps as f32 * 0.01,
            master: levels.master as f32 * 0.01,
        }
    }
}

#[inline]
pub(super) fn pcm(data: &[i16], t: f32) -> f32 {
    let i = t as usize;
    let a = data[i] as f32;
    a + (t - i as f32) * (data[i + 1] as f32 - a)
}

/// A place in something that goes on for ever.
pub(super) struct Head {
    at: f64,
    stride: f64,
}

impl Head {
    /// It begins after such a share of it, and runs so much faster or slower.
    pub fn new(len: usize, rate: u32, share: f64, pace: f64) -> Self {
        Self {
            at: share * len as f64,
            stride: pace * RATE as f64 / rate as f64,
        }
    }

    #[inline]
    pub fn read(&mut self, data: &[i16]) -> f32 {
        let t = self.at;
        self.at += self.stride;
        if self.at >= data.len() as f64 {
            self.at -= data.len() as f64;
        }
        let j = t as usize;
        let a = data[j] as f32;
        let b = data[if j + 1 == data.len() { 0 } else { j + 1 }] as f32;
        a + (t - j as f64) as f32 * (b - a)
    }
}

// Separate positions in a take for the central and diffuse sound. No
// inverted channels, so the same mix also folds down cleanly to mono.
pub(super) struct Bed([Head; 3]);

impl Bed {
    pub fn new(len: usize, rate: u32) -> Self {
        let heads = [(0., 1.), (0.31, 0.983), (0.78, 1.013)];
        Self(heads.map(|(share, pace)| Head::new(len, rate, share, pace)))
    }

    #[inline]
    pub fn sample(&mut self, data: &[i16]) -> Vec2 {
        let [middle, left, right] = self.0.each_mut().map(|head| head.read(data));
        (Vec2::splat(middle * 0.70) + Vec2::new(left, right) * 0.71) * SCALE
    }
}

#[derive(Clone, Copy, Default)]
struct Voice {
    pack: Pack,
    base: usize,
    position: f32,
    rate: f32,
    gain: Vec2,
}

struct Picker {
    seed: u32,
    remaining: [u8; PACKS],
    last: [usize; PACKS],
}

impl Picker {
    fn new() -> Self {
        Self {
            seed: 0xf25cbc83,
            remaining: [0; PACKS],
            last: [VARIANTS; PACKS],
        }
    }

    fn random(&mut self) -> u32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        self.seed
    }

    fn signed(&mut self) -> f32 {
        self.random() as f32 * (2. / u32::MAX as f32) - 1.
    }

    // Exhaust a shuffled bag per texture. Even across a refill the first
    // choice cannot be the previous foot's contact.
    fn pick(&mut self, pack: Pack) -> usize {
        let i = pack as usize;
        let refill = self.remaining[i] == 0;
        if refill {
            self.remaining[i] = u8::MAX;
        }
        // Rank the unused bits so the callback has bounded work even
        // with just one variant left in the bag.
        let mut available = self.remaining[i];
        if refill && self.last[i] < VARIANTS {
            available &= !(1 << self.last[i]);
        }
        for _ in 0..(self.random() % available.count_ones()) {
            available &= available - 1;
        }
        let choice = available.trailing_zeros() as usize;
        self.remaining[i] ^= 1 << choice;
        self.last[i] = choice;
        choice
    }
}

pub(super) struct Mixer {
    bank: &'static Bank,
    bed: [Bed; BEDS],
    voices: [Voice; VOICES],
    count: usize,
    picker: Picker,
    reflections: Room,
    flame: flame::Voice,
    blow: blow::Voice,
    /// Where there are sounds that belong to the place.
    place: Option<place::Voice>,
    /// The sounds of the place that he has left, until they have faded.
    left: Option<place::Voice>,
    pub music: music::Voice,
    /// Whoever speaks.
    pub speech: voice::Voice,
    /// How loud it is now, shall be, and how fast it gets there.
    tune: [f32; 3],
    /// How much of the world is heard beside the music, and shall be.
    world: [f32; 2],
    current: Scene,
    target: Scene,
    dull: Vec2,
    response: f32,
    volume: f32,
    lowpass: f32,
    rate: f32,
}

impl Mixer {
    pub fn new(rate: u32, place: Option<Arc<Place>>) -> Result<Self> {
        ensure!(
            (16_000..=384_000).contains(&rate),
            "unsupported audio device rate {rate}"
        );
        let bank = Bank::shared()?;
        Ok(Self {
            bed: std::array::from_fn(|i| Bed::new(bank.beds[i].len(), rate)),
            bank,
            voices: [Voice::default(); VOICES],
            count: 0,
            picker: Picker::new(),
            reflections: Room::new(rate),
            flame: flame::Voice::new(rate, bank),
            blow: blow::Voice::new(rate, bank),
            place: place.map(|place| place::Voice::new(rate, place)),
            left: None,
            music: music::Voice::new(rate),
            speech: voice::Voice::new(rate),
            tune: [0., 0., music::slews(rate)],
            world: [1.; 2],
            current: Scene::default(),
            target: Scene::default(),
            dull: Vec2::ZERO,
            response: smoothing(rate, 0.115),
            volume: smoothing(rate, 0.012),
            lowpass: smoothing(rate, 1. / (std::f32::consts::TAU * 1750.)),
            rate: RATE as f32 / rate as f32,
        })
    }

    fn strike(&mut self, hit: Footfall) {
        use Layer::*;
        let ground = hit.surface;
        let wet = ground.wet.clamp(0., 1.);
        let turf = ground.turf.clamp(0., 1.);
        let run = range(hit.speed, 1.85, 4.);
        let mass = if hit.loaded { 1.12 } else { 1. };
        let strength = mass * (0.93 + 0.22 * run + self.picker.signed() * 0.075);
        let pitch = 0.99 + run * 0.09 + self.picker.signed() * 0.054;
        let stereo = pan(if hit.right { 0.14 } else { -0.14 }) * strength * SCALE;
        if let Some(place) = &mut self.place
            && place.tread(ground.material, stereo, pitch)
        {
            return;
        }
        let mut add = |pack: Pack, level: f32| {
            if level < 0.035 || self.count == VOICES {
                return;
            }
            self.voices[self.count] = Voice {
                pack,
                base: self.picker.pick(pack) * SLOT,
                position: 0.,
                rate: self.rate * (pitch + self.picker.signed() * 0.018),
                gain: stereo * level,
            };
            self.count += 1;
        };
        match ground.material {
            Water => {
                add(Pack::Wade, 0.37 + 0.48 * ground.pool);
                add(Pack::Wet, 0.51 * (1. - ground.pool));
                add(Pack::Mud, 0.31 - 0.14 * ground.pool);
            }
            Wood | Bark => {
                add(Pack::Sole, 0.47);
                add(Pack::Boards, 0.81);
                add(Pack::Wet, 0.26 * wet);
            }
            Stone | Ceramic | Metal | Glass | Plaster => {
                add(Pack::Sole, 0.39);
                add(Pack::Stone, 0.73);
                add(Pack::Wet, 0.46 * wet);
            }
            Straw | Cloth => {
                add(Pack::Sole, 0.45);
                add(Pack::Straw, 0.69);
            }
            _ => {
                let grass = if matches!(ground.material, Grass | Leaves) {
                    1.
                } else {
                    turf
                };
                let earth = 1. - grass;
                let sheltered = self.target.cover * earth;
                let loose = earth - sheltered;
                let brush = if matches!(ground.material, Grass | Leaves) {
                    0.34
                } else {
                    0.16
                };
                add(Pack::Sole, 0.48 - grass * 0.27);
                add(Pack::Floor, sheltered * 0.59 + loose * 0.24);
                add(Pack::Earth, loose * (0.50 - 0.29 * wet) + sheltered * 0.16);
                add(Pack::Grit, loose * (0.31 - 0.26 * wet));
                add(Pack::Turf, grass * 0.56);
                add(Pack::Brush, grass * brush);
                add(Pack::Grass, grass * (0.24 + wet * 0.14));
                add(Pack::Mud, wet * (0.64 - grass * 0.39));
                add(Pack::Wet, 0.73 * ground.pool);
            }
        }
    }

    pub fn update(&mut self, update: Update) {
        self.target = Scene::target(update);
        self.speech.update(update.mouth);
        // Whoever speaks is heard over the music.
        let share = if self.speech.is_heard() { UNDER } else { 1. };
        self.tune[1] = music::loudness(update.levels.music) * share;
        self.world[1] = f32::from(!update.page);
        if update.page {
            self.speech.holds();
            return;
        }
        self.flame.update(update.flame);
        self.blow.update(update.swish, update.blow);
        if let Some(place) = &mut self.place {
            let air = place::Air {
                hour: update.hour,
                rain: update.field.rain,
            };
            place.update(update.ear, air);
        }
        if let Some(hit) = update.step {
            self.strike(hit);
        }
    }

    pub fn quiet(&mut self) {
        self.target.master = 0.;
        self.speech.holds();
    }

    /// He goes over into another place. Gives back what is no longer heard, for
    /// nothing is freed here.
    pub fn enters(&mut self, mut place: Option<place::Voice>) -> Option<place::Voice> {
        if let Some(place) = &mut place {
            place.comes();
        }
        let mut old = std::mem::replace(&mut self.place, place);
        if let Some(old) = &mut old {
            old.goes();
        }
        std::mem::replace(&mut self.left, old)
    }

    pub fn faded(&mut self) -> Option<place::Voice> {
        self.left.take_if(|place| place.is_gone())
    }

    #[inline]
    fn steps(&mut self) -> Vec2 {
        let mut sample = Vec2::ZERO;
        let mut i = 0;
        while i < self.count {
            let voice = &mut self.voices[i];
            let data = &self.bank.steps[voice.pack as usize][voice.base..];
            sample += voice.gain * pcm(data, voice.position);
            voice.position += voice.rate;
            if voice.position >= (SLOT - 1) as f32 {
                self.count -= 1;
                self.voices[i] = self.voices[self.count];
            } else {
                i += 1;
            }
        }
        sample
    }

    #[inline]
    pub fn sample(&mut self) -> Vec2 {
        let c = &mut self.current;
        let target = &self.target;
        c.master += (target.master - c.master) * self.volume;
        c.steps += (target.steps - c.steps) * self.volume;
        c.cover += (target.cover - c.cover) * self.response;
        c.room += (target.room - c.room) * self.response;
        c.stone += (target.stone - c.stone) * self.response;
        let mut outside = Vec2::ZERO;
        let mut roof = Vec2::ZERO;
        for (i, gain) in c.beds.iter_mut().enumerate() {
            *gain += (target.beds[i] - *gain) * self.response;
            if gain.max_element() < 1e-6 {
                *gain = Vec2::ZERO;
                continue;
            }
            let layer = self.bed[i].sample(&self.bank.beds[i]) * *gain;
            if i < OUTSIDE {
                outside += layer;
            } else {
                roof += layer;
            }
        }
        let [around, floor] = (self.place.as_mut()).map_or([Vec2::ZERO; 2], place::Voice::sample);
        let behind = (self.left.as_mut()).map_or([Vec2::ZERO; 2], place::Voice::sample);
        outside += around + behind[0];
        self.dull += (outside - self.dull) * self.lowpass;
        if self.dull.abs().max_element() < 1e-10 {
            self.dull = Vec2::ZERO;
        }
        let rain = outside.lerp(self.dull, c.cover * 0.93) + roof;
        let steps = self.steps() + floor;
        let others = self.flame.sample() + self.blow.sample();
        let c = &self.current;
        let speech = self.speech.sample();
        let near = steps * c.steps + speech;
        let space = self.reflections.reflect(near, c.room, c.stone);
        self.tune[0] += (self.tune[1] - self.tune[0]) * self.tune[2];
        let music = self.music.sample() * self.tune[0];
        self.world[0] += (self.world[1] - self.world[0]) * self.volume;
        let world = (rain + near + space + others) * self.world[0];
        let mix = (world + music) * c.master;
        // Transparent below the knee, even for coincident contacts.
        let limit = |x: f32| {
            if x.abs() < 0.80 {
                x
            } else {
                x.signum() * (0.80 + 0.17 * ((x.abs() - 0.80) / 0.17).tanh())
            }
        };
        Vec2::new(limit(mix.x), limit(mix.y))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn vary_every_contact_including_across_a_refill() {
        let mut picker = Picker::new();
        let mut last = None;
        for _ in 0..500 {
            let mut seen = [false; VARIANTS];
            for _ in 0..VARIANTS {
                let i = picker.pick(Pack::Grass);
                assert!(!seen[i]);
                assert_ne!(Some(i), last);
                seen[i] = true;
                last = Some(i);
                picker.pick(Pack::Stone);
            }
        }
    }

    #[test]
    fn looping_interpolates_across_the_seam_at_device_rates() {
        let pcm = [100, -100, 20, 40];
        for rate in [16_000, 44_100, 48_000, 96_000] {
            let mut bed = Bed::new(4, rate);
            bed.0.iter_mut().for_each(|head| head.at = 3.5);
            let sample = bed.sample(&pcm);
            assert!((sample.x - 70. * 1.41 * SCALE).abs() < 1e-6);
            assert_eq!(sample.x, sample.y);
            for _ in 0..10000 {
                assert!(bed.sample(&pcm).is_finite());
                assert!(bed.0.iter().all(|head| (0.0..4.0).contains(&head.at)));
            }
        }
    }
}
