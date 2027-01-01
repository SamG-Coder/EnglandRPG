//! What a place sounds like that has recordings of its own, beside the rain and
//! the steps that all places share: steady ones, such as wind in bare crowns or
//! a river far below, single ones that come now and then, and its floor. They
//! lie beside the scene. A place without them sounds as it always has.
use super::{
    Ear, Layer, Noise, bank,
    mix::{Bed, SCALE, pan, pcm, smoothing},
};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use serde::Deserialize;
use std::{ops::Range, path::Path, sync::Arc};

/// Single sounds and steps that may be heard over each other.
const CLIPS: usize = 12;
/// Samples from one look at the wind and the clock to the next.
const BEAT: u32 = 256;
/// Seconds in which the wind changes its mind, slowly and quickly.
const WIND: [f32; 2] = [6.8, 2.3];
/// Scenes that share one plan.
const NORTH: [&str; 7] = ["vale", "wear", "tweed", "tay", "mounth", "ness", "urquhart"];
/// Nothing is heard from one side alone out of doors.
const WIDE: f32 = 0.72;

/// `wood.sounds.json` beside `wood.json`. The recordings are 48 kHz mono Ogg
/// Vorbis in the folder `sounds` next to it.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    #[serde(default)]
    beds: Vec<Steady>,
    #[serde(default)]
    calls: Vec<Single>,
    floor: Option<Floor>,
}

/// It goes on for ever.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Steady {
    file: String,
    level: f32,
    /// How much it swells and falls with the wind, up to one.
    #[serde(default)]
    gusts: f32,
    /// A line that it comes from. Without one it is all around.
    #[serde(default)]
    from: Vec<[f32; 3]>,
    /// So near to that line it is as loud as it gets, and has no direction.
    #[serde(default)]
    near: f32,
    /// It is heard from one hour to the other, and so much of it in the rain.
    hours: Option<[f32; 2]>,
    #[serde(default = "all")]
    rain: f32,
}

fn all() -> f32 {
    1.
}

/// The hours in which something is heard, over midnight too, and how much of it
/// is left in heavy rain.
#[derive(Clone, Copy)]
struct When(Option<[f32; 2]>, f32);

impl When {
    fn fits(self) -> bool {
        let day = |ends: [f32; 2]| ends.iter().all(|h| (0.0..=24.).contains(h));
        self.0.is_none_or(day) && (0.0..=1.).contains(&self.1)
    }

    /// It comes and goes within half an hour.
    fn share(self, air: Air) -> f32 {
        let wet = 1. - (1. - self.1) * (air.rain * 2.).min(1.);
        let Some([from, to]) = self.0 else {
            return wet;
        };
        let since = (air.hour - from).rem_euclid(24.);
        let left = (to - from).rem_euclid(24.) - since;
        wet * (since.min(left) * 2.).clamp(0., 1.)
    }
}

/// What time it is and how hard it rains.
#[derive(Clone, Copy, Default)]
pub struct Air {
    pub hour: f32,
    pub rain: f32,
}

/// It comes now and then, each time another take.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Single {
    file: String,
    /// The first sample of each take and the one after its last.
    takes: Vec<[usize; 2]>,
    /// How loud it is at the nearest of `metres`.
    level: f32,
    #[serde(default)]
    gusts: f32,
    /// The shortest and the longest silence in seconds.
    every: [f32; 2],
    /// It comes from no nearer and from no farther away.
    metres: [f32; 2],
    /// Where it may come from. Without these it may come from anywhere.
    #[serde(default)]
    from: Vec<[f32; 3]>,
    /// It is heard from one hour to the other, and so much of it in the rain.
    hours: Option<[f32; 2]>,
    #[serde(default = "all")]
    rain: f32,
    /// A bell. It strikes at these hours, so many times each, with the shorter
    /// silence between two strokes, and never in between.
    #[serde(default)]
    tolls: Vec<[f32; 2]>,
}

/// Two floors that go over into each other, eight steps on each, and what lies
/// about on the first to be trodden on.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Floor {
    files: [String; 2],
    levels: [f32; 2],
    lower: [f32; 2],
    pitch: f32,
    shape: [usize; 2],
    /// Row upon row, nought for the first floor and 255 for the second.
    second: Vec<u8>,
    twigs: Option<Twigs>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Twigs {
    file: String,
    takes: Vec<[usize; 2]>,
    level: f32,
    /// How many of a hundred steps find one.
    hundred: f32,
}

/// The plan of a place with everything that it names, decoded.
pub struct Place {
    plan: Plan,
    beds: Vec<Box<[i16]>>,
    calls: Vec<Box<[i16]>>,
    floors: Vec<Box<[i16]>>,
    twigs: Box<[i16]>,
}

fn sound(x: f32) -> bool {
    (0.0..=8.).contains(&x)
}

fn spans(takes: &[[usize; 2]], data: &[i16]) -> bool {
    !takes.is_empty() && takes.iter().all(|[a, b]| a + 1 < *b && *b <= data.len())
}

impl Place {
    pub fn beside(scene: &Path) -> Result<Option<Arc<Self>>> {
        let path = scene.with_extension("sounds.json");
        if !path.is_file() {
            let name = scene.file_stem().and_then(|name| name.to_str());
            return Self::known(name.unwrap_or_default());
        }
        let folder = path.with_file_name("sounds");
        let read = |name: &str| {
            let file = folder.join(format!("{name}.ogg"));
            std::fs::read(&file).with_context(|| format!("reading {}", file.display()))
        };
        let text = std::fs::read_to_string(&path)?;
        let place = Self::new(&text, |name| bank::read(&read(name)?));
        Ok(Some(
            place.with_context(|| path.display().to_string())?.into(),
        ))
    }

    /// The places of the game bring theirs along, see tools/audio/places.py.
    fn known(name: &str) -> Result<Option<Arc<Self>>> {
        macro_rules! table {
            ($end:literal: $($name:literal),+) => {
                [$(($name, include_bytes!(concat!("../../assets/audio/places/", $name, $end)) as &[u8])),+]
            };
        }
        let plans = table![".json": "york", "way", "village", "camp", "country"];
        let files = table![".ogg":
            "market", "street", "river", "night", "fields", "wood", "alehouse", "minster-bell",
            "parish-bell", "cock", "dog", "crows", "cart", "alehouse-dance", "minster"];
        // The land along the road to the north has its wind and its birds.
        let name = if NORTH.contains(&name) {
            "country"
        } else {
            name
        };
        let Some((_, plan)) = plans.iter().find(|it| it.0 == name) else {
            return Ok(None);
        };
        let place = Self::new(std::str::from_utf8(plan)?, |name| {
            let file = files.iter().find(|it| it.0 == name);
            bank::read(file.with_context(|| format!("no sound {name}"))?.1)
        });
        Ok(Some(place.with_context(|| name.to_string())?.into()))
    }

    fn new(plan: &str, read: impl Fn(&str) -> Result<Vec<i16>>) -> Result<Self> {
        let plan: Plan = serde_json::from_str(plan)?;
        let mut place = Self {
            beds: vec![],
            calls: vec![],
            floors: vec![],
            twigs: Box::default(),
            plan,
        };
        let plan = &place.plan;
        for bed in &plan.beds {
            let fits = sound(bed.level)
                && When(bed.hours, bed.rain).fits()
                && (0.0..=1.).contains(&bed.gusts)
                && (bed.from.is_empty() || bed.near > 0.);
            ensure!(fits, "bad steady sound {}", bed.file);
            place.beds.push(bank::ring(read(&bed.file)?)?);
        }
        for call in &plan.calls {
            let data = read(&call.file)?.into_boxed_slice();
            let ([soon, late], [near, far]) = (call.every, call.metres);
            let fits = sound(call.level)
                && When(call.hours, call.rain).fits()
                && (0.0..=1.).contains(&call.gusts)
                && (1. ..=late).contains(&soon)
                && (0.5..=far).contains(&near)
                && spans(&call.takes, &data);
            ensure!(fits, "bad single sound {}", call.file);
            place.calls.push(data);
        }
        if let Some(floor) = &plan.floor {
            let [w, h] = floor.shape;
            let fits = floor.levels.into_iter().all(sound)
                && floor.pitch > 0.
                && w * h > 0
                && floor.second.len() == w * h;
            ensure!(fits, "bad floor");
            for file in &floor.files {
                place.floors.push(bank::pack(read(file)?)?);
            }
            if let Some(twigs) = &floor.twigs {
                place.twigs = read(&twigs.file)?.into_boxed_slice();
                let fits = sound(twigs.level) && spans(&twigs.takes, &place.twigs);
                ensure!(fits, "bad twigs");
            }
        }
        Ok(place)
    }
}

impl Floor {
    /// How much of the second one lies here.
    fn second(&self, at: Vec2) -> f32 {
        let cell = |x: f32, low: f32, n: usize| {
            (((x - low) / self.pitch).round().max(0.) as usize).min(n - 1)
        };
        let [w, h] = self.shape;
        let (i, j) = (cell(at.x, self.lower[0], w), cell(at.y, self.lower[1], h));
        f32::from(self.second[j * w + i]) / 255.
    }
}

/// How loud something is that is as loud as it gets at `near`, and on which
/// side of him it lies.
fn hears(ear: Ear, at: Vec3, near: f32) -> (f32, f32) {
    let way = at - ear.at;
    let far = way.length().max(near);
    let side = way.truncate().dot(ear.right) / way.truncate().length().max(0.4);
    (near / far, side)
}

/// The nearest point of a line.
fn nearest(line: &[[f32; 3]], to: Vec3) -> Vec3 {
    let ends = line.iter().zip(line.iter().skip(1).chain(line.last()));
    let on = ends.map(|(a, b)| {
        let (a, b) = (Vec3::from(*a), Vec3::from(*b));
        let t = (to - a).dot(b - a) / (b - a).length_squared().max(1e-6);
        a.lerp(b, t.clamp(0., 1.))
    });
    on.min_by(|a, b| a.distance(to).total_cmp(&b.distance(to)))
        .unwrap_or(to)
}

/// A random line that bends from one value to the next at its own pace.
#[derive(Default)]
struct Wander {
    ends: [f32; 2],
    at: f32,
}

impl Wander {
    fn next(&mut self, step: f32, noise: f32) -> f32 {
        self.at += step;
        if self.at >= 1. {
            self.at -= 1.;
            self.ends = [self.ends[1], noise.abs()];
        }
        let t = self.at * self.at * (3. - 2. * self.at);
        self.ends[0] + (self.ends[1] - self.ends[0]) * t
    }
}

#[derive(Clone, Copy)]
enum Shelf {
    Call(usize),
    Floor(usize),
    Twigs,
}

/// Something that is heard once.
#[derive(Clone, Copy)]
struct Clip {
    shelf: Shelf,
    base: usize,
    long: usize,
    position: f32,
    rate: f32,
    gain: Vec2,
    goal: Vec2,
    at: Vec3,
    /// No two takes are quite as loud.
    loud: f32,
}

pub(super) struct Voice {
    place: Arc<Place>,
    /// How loud each steady sound is on either side, and shall be.
    beds: Vec<(Bed, Vec2, Vec2)>,
    /// Seconds until each single sound comes again, and the take it had.
    waits: Vec<f32>,
    last: Vec<usize>,
    /// Strokes that each bell still has to do, and where it hangs.
    strokes: Vec<(u32, Vec3)>,
    air: Air,
    /// The hour at the last look.
    before: Option<f32>,
    /// How much of all this he hears, and shall hear.
    share: [f32; 2],
    foot: [usize; 3],
    clips: [Option<Clip>; CLIPS],
    noise: Noise,
    wind: [Wander; 2],
    blows: f32,
    beat: u32,
    ear: Ear,
    rate: f32,
    response: f32,
}

impl Voice {
    pub fn new(rate: u32, place: Arc<Place>) -> Self {
        let mut noise = Noise(0x1f83_d9ab);
        let calls = &place.plan.calls;
        // Nothing comes all at once in the first moment.
        let waits = calls.iter().map(|c| {
            let [soon, late] = c.every;
            2. + noise.next().abs() * (0.35 * soon + 0.15 * late)
        });
        Self {
            waits: waits.collect(),
            last: vec![usize::MAX; calls.len()],
            strokes: vec![(0, Vec3::ZERO); calls.len()],
            air: Air::default(),
            before: None,
            share: [1.; 2],
            beds: (place.beds.iter())
                .map(|data| (Bed::new(data.len(), rate), Vec2::ZERO, Vec2::ZERO))
                .collect(),
            foot: [usize::MAX; 3],
            clips: [None; CLIPS],
            wind: Default::default(),
            blows: 0.5,
            beat: 0,
            ear: Ear::default(),
            rate: rate as f32,
            response: smoothing(rate, 0.25),
            noise,
            place,
        }
    }

    pub fn update(&mut self, ear: Ear, air: Air) {
        self.ear = ear;
        self.air = air;
    }

    /// He comes from another place, and this one rises while that one fades.
    pub fn comes(&mut self) {
        self.share[0] = 0.;
    }

    pub fn goes(&mut self) {
        self.share[1] = 0.;
    }

    pub fn is_gone(&self) -> bool {
        self.share.iter().all(|x| *x < 1e-3)
    }

    /// He sets a foot down, so loud on either side and at such a pitch. It is
    /// not for this floor if he stands on boards or in water.
    pub fn tread(&mut self, on: Layer, gain: Vec2, pitch: f32) -> bool {
        let place = self.place.clone();
        let Some(floor) = &place.plan.floor else {
            return false;
        };
        if matches!(on, Layer::Water | Layer::Wood) {
            return false;
        }
        let second = floor.second(self.ear.at.truncate());
        for (k, share) in [1. - second, second].into_iter().enumerate() {
            if share > 0.04 {
                let take = self.noise.other(&mut self.foot[k], bank::VARIANTS);
                let base = take * bank::SLOT;
                let span = base..base + bank::SLOT;
                let level = floor.levels[k] * share.sqrt();
                self.begin(Shelf::Floor(k), span, pitch, gain * level);
            }
        }
        if let Some(twigs) = &floor.twigs {
            let finds = self.noise.next().abs() * 100. < twigs.hundred * (1. - second);
            if on == Layer::Bark || finds {
                let take = self.noise.other(&mut self.foot[2], twigs.takes.len());
                let [a, b] = twigs.takes[take];
                let gain = gain * twigs.level * (0.75 + 0.35 * self.noise.next());
                self.begin(Shelf::Twigs, a..b, pitch, gain);
            }
        }
        true
    }

    fn begin(&mut self, shelf: Shelf, span: Range<usize>, pitch: f32, gain: Vec2) {
        self.begin_at(shelf, span, pitch, gain, (Vec3::ZERO, 1.));
    }

    fn begin_at(
        &mut self,
        shelf: Shelf,
        span: Range<usize>,
        pitch: f32,
        gain: Vec2,
        (at, loud): (Vec3, f32),
    ) {
        if let Some(free) = self.clips.iter_mut().find(|c| c.is_none()) {
            *free = Some(Clip {
                shelf,
                base: span.start,
                long: span.len() - 1,
                position: 0.,
                rate: pitch * bank::RATE as f32 / self.rate,
                gain,
                goal: gain,
                at,
                loud,
            });
        }
    }

    /// The wind goes on, and what is due begins.
    fn look(&mut self) {
        let step = BEAT as f32 / self.rate;
        let [slow, quick] = std::array::from_fn(|i| {
            let noise = self.noise.next();
            self.wind[i].next(step / WIND[i], noise)
        });
        self.blows = 0.66 * slow + 0.34 * quick;
        let place = self.place.clone();
        for (bed, (_, _, goal)) in place.plan.beds.iter().zip(&mut self.beds) {
            let blows = 1. + bed.gusts * (2. * self.blows - 1.);
            *goal = Vec2::splat(bed.level * blows * When(bed.hours, bed.rain).share(self.air));
            if !bed.from.is_empty() {
                let (near, side) = hears(self.ear, nearest(&bed.from, self.ear.at), bed.near);
                // It is all around where it is nearest.
                *goal *= pan(side * WIDE * (1. - near)) * near;
            }
        }
        for clip in self.clips.iter_mut().flatten() {
            if let Shelf::Call(k) = clip.shelf {
                clip.goal = clip.loud * loud(&place.plan.calls[k], self.ear, clip.at);
            }
        }
        let now = self.air.hour;
        let before = self.before.replace(now).unwrap_or(now);
        for (k, call) in place.plan.calls.iter().enumerate() {
            if !call.tolls.is_empty() {
                self.tolls(k, call, before, now, step);
                continue;
            }
            // Twice the mean wind brings it far sooner than half of it.
            let brings = 1. - call.gusts + call.gusts * 5.2 * self.blows.powi(3);
            self.waits[k] -= step * brings;
            if self.waits[k] > 0. {
                continue;
            }
            let [soon, late] = call.every;
            self.waits[k] = soon + (late - soon) * self.noise.next().abs();
            let share = When(call.hours, call.rain).share(self.air);
            if self.noise.next().abs() >= share {
                continue;
            }
            if let Some(at) = self.somewhere(call) {
                let own = share.sqrt() * (0.8 + 0.25 * self.noise.next());
                self.calls(k, call, at, own, 0.04);
            } else {
                // None is within hearing here. He may walk nearer.
                self.waits[k] *= 0.4;
            }
        }
    }

    fn calls(&mut self, k: usize, call: &Single, at: Vec3, own: f32, bends: f32) {
        let take = self.noise.other(&mut self.last[k], call.takes.len());
        let [a, b] = call.takes[take];
        let pitch = 1. + bends * self.noise.next();
        let gain = own * loud(call, self.ear, at);
        self.begin_at(Shelf::Call(k), a..b, pitch, gain, (at, own));
    }

    /// A bell at its hours. The one that he hears best strikes.
    fn tolls(&mut self, k: usize, call: &Single, before: f32, now: f32, step: f32) {
        let gone = (now - before).rem_euclid(24.);
        let due = |[hour, _]: &&[f32; 2]| {
            let since = (now - hour).rem_euclid(24.);
            // Whoever sleeps through an hour does not hear it afterwards.
            gone < 0.5 && since < gone
        };
        if let Some([_, count]) = call.tolls.iter().find(due) {
            let far = |at: &Vec3| at.distance(self.ear.at);
            let bells = call.from.iter().map(|at| Vec3::from(*at));
            let best = bells.min_by(|a, b| far(a).total_cmp(&far(b)));
            let best = best.filter(|at| far(at) <= call.metres[1]);
            if let Some(at) = best {
                self.strokes[k] = (*count as u32, at);
                self.waits[k] = 0.;
            }
        }
        self.waits[k] -= step;
        let (left, at) = self.strokes[k];
        if left > 0 && self.waits[k] <= 0. {
            self.strokes[k].0 -= 1;
            self.waits[k] = call.every[0] * (1. + 0.03 * self.noise.next());
            self.calls(k, call, at, 0.94, 0.);
        }
    }

    fn somewhere(&mut self, call: &Single) -> Option<Vec3> {
        let [near, far] = call.metres;
        if call.from.is_empty() {
            let way = Vec2::from_angle(std::f32::consts::PI * self.noise.next());
            let far = near + (far - near) * self.noise.next().abs();
            return Some(self.ear.at + (way * far).extend(0.));
        }
        (0..12).find_map(|_| {
            let i = (self.noise.next().abs() * call.from.len() as f32) as usize;
            let at = Vec3::from(call.from[i.min(call.from.len() - 1)]);
            (near..=far)
                .contains(&at.distance(self.ear.at))
                .then_some(at)
        })
    }

    /// What comes from around him, and what his feet do.
    #[inline]
    pub fn sample(&mut self) -> [Vec2; 2] {
        if self.beat == 0 {
            self.beat = BEAT;
            self.look();
        }
        self.beat -= 1;
        self.share[0] += (self.share[1] - self.share[0]) * self.response * 0.25;
        let place = &*self.place;
        let mut sums = [Vec2::ZERO; 2];
        for ((bed, gain, goal), data) in self.beds.iter_mut().zip(&place.beds) {
            *gain += (*goal - *gain) * self.response;
            sums[0] += bed.sample(data) * *gain;
        }
        for slot in &mut self.clips {
            let Some(clip) = slot else {
                continue;
            };
            let (data, whose) = match clip.shelf {
                Shelf::Call(k) => (&place.calls[k], 0),
                Shelf::Floor(k) => (&place.floors[k], 1),
                Shelf::Twigs => (&place.twigs, 1),
            };
            clip.gain += (clip.goal - clip.gain) * self.response;
            sums[whose] += clip.gain * pcm(&data[clip.base..], clip.position);
            clip.position += clip.rate;
            if clip.position >= clip.long as f32 {
                *slot = None;
            }
        }
        sums.map(|sum| sum * self.share[0])
    }
}

fn loud(call: &Single, ear: Ear, at: Vec3) -> Vec2 {
    let (near, side) = hears(ear, at, call.metres[0]);
    pan(side * WIDE) * near * call.level * SCALE
}

#[cfg(test)]
mod tests {
    use super::*;

    const HALL: u32 = 48_000;
    const NOON: Air = Air {
        hour: 12.,
        rain: 0.,
    };
    const PLAN: &str = r#"{
        "beds": [
            {"file": "air", "level": 0.5, "gusts": 0.6},
            {"file": "river", "level": 0.5, "from": [[-50, 40, -29], [50, 40, -29]], "near": 3}
        ],
        "calls": [{"file": "bird", "takes": [[0, 900], [1000, 1900]], "level": 0.4,
                   "every": [2, 3], "metres": [4, 20], "from": [[0, 10, 0], [0, 300, 0]]}],
        "floor": {"files": ["leaves", "gravel"], "levels": [1, 0.8], "lower": [-1, -1], "pitch": 1,
                  "shape": [3, 2], "second": [0, 0, 255, 0, 128, 255]}
    }"#;

    /// A tone of its own for every recording.
    fn tone(name: &str) -> Vec<i16> {
        let (samples, turns) = match name {
            "leaves" | "gravel" => (bank::VARIANTS * bank::SLOT, 0.021),
            "bird" => (2400, 0.11),
            _ => (11 * 48_000, 0.0125),
        };
        let at = |i: usize| (std::f32::consts::TAU * turns * i as f32).sin();
        (0..samples).map(|i| (3000. * at(i)) as i16).collect()
    }

    fn place(plan: &str) -> Result<Place> {
        Place::new(plan, |name| Ok(tone(name)))
    }

    fn ear(at: Vec3) -> Ear {
        Ear { at, right: Vec2::X }
    }

    /// How loud it is on both sides around him and at his feet.
    fn listens(voice: &mut Voice, seconds: f32) -> [Vec2; 2] {
        let count = (seconds * HALL as f32) as usize;
        let mut sums = [Vec2::ZERO; 2];
        for _ in 0..count {
            let heard = voice.sample();
            assert!(
                heard
                    .iter()
                    .all(|v| v.is_finite() && v.abs().max_element() < 1.)
            );
            (0..2).for_each(|k| sums[k] += heard[k] * heard[k]);
        }
        sums.map(|v| (v / count as f32).map(f32::sqrt))
    }

    #[test]
    fn a_river_is_louder_at_its_shore_and_on_the_side_where_it_lies() {
        let only = r#"{"beds": [{"file": "river", "level": 0.5,
            "from": [[-50, 40, -29], [50, 40, -29]], "near": 3}]}"#;
        let mut voice = Voice::new(HALL, Arc::new(place(only).unwrap()));
        let mut at = |p| {
            voice.update(ear(p), NOON);
            listens(&mut voice, 1.5);
            listens(&mut voice, 0.5)[0]
        };
        let shore = at(Vec3::new(0., 40., -27.4));
        let edge = at(Vec3::new(0., 6., 1.6));
        assert!(shore.length() > 8. * edge.length() && edge.length() > 0.);
        let west = at(Vec3::new(-80., 40., -27.));
        assert!(west.y > 1.2 * west.x, "{west}");
    }

    #[test]
    fn his_feet_hear_what_they_stand_on() {
        let place = Arc::new(place(PLAN).unwrap());
        let floor = place.plan.floor.as_ref().unwrap();
        let on = |x, y| floor.second(Vec2::new(x, y));
        assert_eq!([on(-1., -1.), on(1., -1.), on(1., 0.)], [0., 1., 1.]);
        assert!((on(0.2, 0.3) - 128. / 255.).abs() < 1e-6);
        // Outside of the chart it goes on as it was at its edge.
        assert_eq!([on(-90., -90.), on(90., 90.)], [0., 1.]);
        let shelves = |x, y, layer| {
            let mut voice = Voice::new(HALL, place.clone());
            voice.update(ear(Vec3::new(x, y, 1.6)), NOON);
            let his = voice.tread(layer, Vec2::ONE, 1.);
            let mut all = vec![];
            for clip in voice.clips.iter().flatten() {
                if let Shelf::Floor(k) = clip.shelf {
                    all.push(k);
                }
            }
            (his, all)
        };
        assert_eq!(shelves(-1., -1., Layer::Leaves), (true, vec![0]));
        assert_eq!(shelves(1., 0., Layer::Soil), (true, vec![1]));
        assert_eq!(shelves(0., 0., Layer::Soil), (true, vec![0, 1]));
        // Boards and water have steps of their own.
        assert_eq!(shelves(0., 0., Layer::Water), (false, vec![]));
        assert_eq!(shelves(0., 0., Layer::Wood), (false, vec![]));
    }

    #[test]
    fn single_sounds_come_again_and_only_from_within_hearing() {
        let place = Arc::new(place(PLAN).unwrap());
        let calls = |at: Vec3| {
            let mut voice = Voice::new(HALL, place.clone());
            voice.update(ear(at), NOON);
            let (mut count, mut had) = (0, false);
            for _ in 0..40 * HALL {
                voice.sample();
                let one = |c: &Clip| matches!(c.shelf, Shelf::Call(_));
                let has = voice.clips.iter().flatten().any(one);
                count += usize::from(has && !had);
                had = has;
            }
            count
        };
        let near = calls(Vec3::new(0., 0., 1.6));
        assert!((8..=20).contains(&near), "{near}");
        assert_eq!(calls(Vec3::new(0., 150., 1.6)), 0);
    }

    #[test]
    fn a_plan_that_does_not_fit_its_recordings_is_refused() {
        assert!(place(PLAN).is_ok() && place("{}").is_ok());
        for (from, to) in [
            ("[1000, 1900]", "[1000, 2500]"),
            ("\"shape\": [3, 2]", "\"shape\": [3, 3]"),
            ("\"near\": 3", "\"near\": 0"),
            ("\"level\": 0.5", "\"level\": 90"),
            ("\"beds\"", "\"beads\""),
        ] {
            assert!(PLAN.contains(from) && place(&PLAN.replace(from, to)).is_err());
        }
        let nowhere = Path::new("fixtures/room/room.json");
        assert!(Place::beside(nowhere).unwrap().is_none());
    }

    #[test]
    fn village_road_and_york_have_sounds_by_day_and_by_night() {
        for name in ["village", "way", "york", "camp", "tweed"] {
            let place = Place::known(name).unwrap().unwrap();
            let mut voice = Voice::new(HALL, place);
            for hour in [12., 23.] {
                let at = Ear {
                    at: Vec3::new(-88., -160., 1.6),
                    right: Vec2::X,
                };
                voice.update(at, Air { hour, rain: 0. });
                listens(&mut voice, 3.);
                let heard = listens(&mut voice, 2.)[0].max_element();
                assert!((0.002..0.2).contains(&heard), "{name} at {hour}: {heard}");
            }
        }
    }

    #[test]
    fn a_bell_strikes_at_its_hours_and_crickets_are_heard_at_night() {
        let plan = r#"{
            "beds": [{"file": "crickets", "level": 0.5, "hours": [21, 5], "rain": 0}],
            "calls": [{"file": "bird", "takes": [[0, 900]], "level": 0.4, "every": [2, 2],
                       "metres": [4, 300], "from": [[0, 40, 20], [0, 900, 20]],
                       "tolls": [[6, 3], [12, 1]]}]
        }"#;
        let mut voice = Voice::new(HALL, Arc::new(place(plan).unwrap()));
        let mut at = |hour, rain, seconds| {
            voice.update(ear(Vec3::Z), Air { hour, rain });
            listens(&mut voice, seconds)[0].max_element()
        };
        at(5.9, 0., 3.);
        assert!(at(5.95, 0., 3.) < 1e-5, "nothing before the hour");
        // Three strokes with two seconds between them, and then no more.
        for stroke in 0..3 {
            assert!(at(6.0 + 0.01 * stroke as f32, 0., 2.) > 1e-4, "{stroke}");
        }
        at(6.03, 0., 2.);
        assert!(at(6.04, 0., 3.) < 1e-5);
        // Whoever sleeps over an hour hears no bell when he wakes.
        assert!(at(13., 0., 3.) < 1e-5);
        at(23., 0., 4.);
        let night = at(23., 0., 1.);
        assert!(night > 0.01);
        at(23., 1., 4.);
        assert!(at(23., 1., 1.) < 0.02 * night, "they are still in the rain");
        assert!(place(&plan.replace("[21, 5]", "[21, 25]")).is_err());
    }

    #[test]
    fn one_place_rises_while_the_other_fades() {
        let only = r#"{"beds": [{"file": "river", "level": 0.5}]}"#;
        let new = || Voice::new(HALL, Arc::new(place(only).unwrap()));
        let (mut left, mut comes) = (new(), new());
        for it in [&mut left, &mut comes] {
            it.update(ear(Vec3::ZERO), NOON);
        }
        let full = listens(&mut left, 4.)[0].x;
        comes.comes();
        left.goes();
        let first = [&mut left, &mut comes].map(|it| listens(it, 0.1)[0].x);
        assert!(first[0] > 0.7 * full && first[1] < 0.3 * full, "{first:?}");
        for it in [&mut left, &mut comes] {
            listens(it, 9.);
        }
        assert!(left.is_gone() && !comes.is_gone());
        assert!(listens(&mut comes, 1.)[0].x > 0.9 * full);
    }
}
