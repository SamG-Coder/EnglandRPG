//! One recorded line becomes the voice of somebody else: higher or lower, with
//! a longer or a shorter throat, slower, hoarse or trembling. The words and the
//! way in which they are said stay those of the recording.
//!
//! A voice is a row of beats of its cords, and each of them rings in throat and
//! mouth. So each beat is taken out with a soft window. Read slower it rings
//! deeper, as in a longer throat, and set closer to the next one the voice is
//! higher. How the resonances move apart from the pitch, and how time is laid
//! out anew, comes from the owner's own sound studio (MIT). Nothing here needs
//! more than the standard library, so tools/audio/turn.rs can use it as well.
use std::f32::consts::{PI, TAU};

/// Samples in a second of a recording, and of what comes out.
pub const FROM: usize = 24_000;
pub const TO: usize = 48_000;
/// Rows in a second of the pitch, and of what the mouth does.
const ROWS: usize = 200;
pub const LOOKS: usize = 50;
/// How loud everybody is on the whole. The mixer makes it softer.
const LOUD: f32 = 0.11;
/// So much softer than the loudest is quiet, and so many seconds of that are a
/// pause and no longer a stop within a word.
const QUIET: f32 = 0.022;
const PAUSE: f32 = 0.13;
/// Seconds of a pause that stay as they are. Of what is longer only a part is
/// left.
const RESTS: f32 = 0.45;

/// How somebody's voice differs from the one that was recorded.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Manner {
    /// Semitones up or down, and how much of the melody there is.
    pub pitch: f32,
    pub range: f32,
    /// How long throat and mouth are, against those of the recording.
    pub tract: f32,
    /// How long the words take, and the silence between them.
    pub pace: f32,
    pub pauses: f32,
    /// By how many semitones he begins a phrase higher and ends it lower than
    /// the recording, and how much slower he is at its end than at its beginning.
    pub lilt: f32,
    pub drag: f32,
    /// Air that goes through beside the voice, hoarseness, and the trembling of
    /// old age, from nothing to one.
    pub breath: f32,
    pub rough: f32,
    pub tremor: f32,
    /// Decibels above 2.5 kHz, and those of the chest around 230 Hz.
    pub bright: f32,
    pub chest: f32,
    /// He speaks through his nose, from nothing to one.
    pub nose: f32,
    /// Where in Hz his own throat rings, and by how many decibels.
    pub rings: [f32; 2],
    pub seed: u32,
}

impl Manner {
    /// The voice of the recording.
    #[allow(dead_code, reason = "for tools/audio/turn.rs and the tests")]
    pub const SAME: Self = Self {
        pitch: 0.,
        range: 1.,
        tract: 1.,
        pace: 1.,
        pauses: 1.,
        lilt: 0.,
        drag: 0.,
        breath: 0.,
        rough: 0.,
        tremor: 0.,
        bright: 0.,
        chest: 0.,
        nose: 0.,
        rings: [2800., 0.],
        seed: 1,
    };
}

/// A line in somebody's voice.
#[derive(Clone, Debug, Default)]
pub struct Turned {
    pub pcm: Vec<i16>,
    /// How far his mouth is open, `LOOKS` times in a second, up to one.
    pub open: Vec<f32>,
    /// The seconds at which he stresses a word.
    pub beats: Vec<f32>,
}

impl Turned {
    pub fn seconds(&self) -> f32 {
        self.pcm.len() as f32 / TO as f32
    }
}

struct Dice(u32);

impl Dice {
    /// Between minus one and one.
    fn next(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        self.0 as f32 * (2. / u32::MAX as f32) - 1.
    }
}

/// A filter of two poles, after R. Bristow-Johnson's well known formulas.
struct Biquad {
    b: [f32; 3],
    a: [f32; 2],
    z: [f32; 2],
}

enum Shape {
    Low,
    High,
    Bell(f32),
    Shelf(f32),
}

impl Biquad {
    fn new(shape: Shape, hz: f32, q: f32, rate: usize) -> Self {
        let w = TAU * hz / rate as f32;
        let (cos, alpha) = (w.cos(), w.sin() / (2. * q));
        let gain = |db: f32| 10f32.powf(db / 40.);
        let ([b0, b1, b2], [a0, a1, a2]) = match shape {
            Shape::Low => {
                let k = 1. - cos;
                ([0.5 * k, k, 0.5 * k], [1. + alpha, -2. * cos, 1. - alpha])
            }
            Shape::High => {
                let k = 1. + cos;
                ([0.5 * k, -k, 0.5 * k], [1. + alpha, -2. * cos, 1. - alpha])
            }
            Shape::Bell(db) => {
                let g = gain(db);
                (
                    [1. + alpha * g, -2. * cos, 1. - alpha * g],
                    [1. + alpha / g, -2. * cos, 1. - alpha / g],
                )
            }
            Shape::Shelf(db) => {
                let g = gain(db);
                let (p, m, r) = (g + 1., g - 1., 2. * g.sqrt() * alpha);
                (
                    [
                        g * (p + m * cos + r),
                        -2. * g * (m + p * cos),
                        g * (p + m * cos - r),
                    ],
                    [p - m * cos + r, 2. * (m - p * cos), p - m * cos - r],
                )
            }
        };
        Self {
            b: [b0 / a0, b1 / a0, b2 / a0],
            a: [a1 / a0, a2 / a0],
            z: [0.; 2],
        }
    }

    fn step(&mut self, x: f32) -> f32 {
        let y = self.b[0] * x + self.z[0];
        self.z[0] = self.b[1] * x - self.a[0] * y + self.z[1];
        self.z[1] = self.b[2] * x - self.a[1] * y;
        y
    }

    fn over(mut self, x: &mut [f32]) {
        x.iter_mut().for_each(|v| *v = self.step(*v));
    }
}

/// Both ways through a low-pass, so that nothing moves in time.
fn softened(x: &[f32], hz: f32, rate: usize) -> Vec<f32> {
    let mut y = x.to_vec();
    for _ in 0..2 {
        Biquad::new(Shape::Low, hz, 0.707, rate).over(&mut y);
        y.reverse();
    }
    y
}

fn level(x: &[f32]) -> f32 {
    (x.iter().map(|v| v * v).sum::<f32>() / x.len().max(1) as f32).sqrt()
}

/// The level around each row.
fn levels(x: &[f32], rate: usize, rows: usize, wide: f32) -> Vec<f32> {
    let half = (0.5 * wide * rate as f32) as usize;
    (0..=x.len() * rows / rate)
        .map(|i| {
            let at = i * rate / rows;
            level(&x[at.saturating_sub(half).min(x.len())..(at + half).min(x.len())])
        })
        .collect()
}

/// The value that such a share of them does not reach.
fn share(x: &[f32], part: f32) -> f32 {
    let mut all = x.to_vec();
    all.sort_by(f32::total_cmp);
    let k = (part * all.len() as f32) as usize;
    all.get(k.min(all.len().saturating_sub(1)))
        .copied()
        .unwrap_or(0.)
}

/// A value at any time of rows in a second, with a straight line between two.
fn between(rows: &[f32], at: f32) -> f32 {
    let at = at.clamp(0., rows.len().saturating_sub(1) as f32);
    let k = at as usize;
    let a = rows.get(k).copied().unwrap_or(0.);
    let b = rows.get(k + 1).copied().unwrap_or(a);
    a + (b - a) * at.fract()
}

/// How high the voice is, `ROWS` times in a second, and nought where there is
/// none. The usual pitch of whoever speaks says where to look for it.
///
/// Each row has a few guesses, from how alike the sound is to itself one beat
/// later, and the best way through all of them is taken (after P. Boersma, 1993).
pub fn follow(x: &[f32], usual: f32) -> Vec<f32> {
    const SLOW: usize = 3;
    let rate = FROM / SLOW;
    let soft = softened(x, 1100., FROM);
    let y: Vec<f32> = soft.iter().step_by(SLOW).copied().collect();
    let long = (0.034 * rate as f32) as usize;
    let near = (rate as f32 / (usual * 2.6)) as usize;
    let far = (rate as f32 / (usual * 0.45)).ceil() as usize;
    let loud = share(&levels(&y, rate, ROWS, 0.034), 0.95);
    let count = x.len() * ROWS / FROM + 1;
    // Guesses of each row: samples of a beat and how good it is. The first one
    // is that there is no voice.
    let mut guesses: Vec<Vec<(f32, f32)>> = Vec::with_capacity(count);
    let mut alike = vec![0f32; far + 2];
    for i in 0..count {
        let mut all = vec![(0., 0.45)];
        let middle = i * rate / ROWS;
        let Some(start) = middle.checked_sub((long + far) / 2) else {
            guesses.push(all);
            continue;
        };
        let Some(part) = y.get(start..start + long + far + 2) else {
            guesses.push(all);
            continue;
        };
        let here = level(part);
        all[0].1 += 1.2 * (1. - here / (0.06 * loud + 1e-9)).max(0.);
        let own: f32 = part[..long].iter().map(|v| v * v).sum();
        let mut later: f32 = part[near - 1..near - 1 + long].iter().map(|v| v * v).sum();
        for lag in near - 1..far + 2 {
            let sum: f32 = part[..long]
                .iter()
                .zip(&part[lag..])
                .map(|(a, b)| a * b)
                .sum();
            alike[lag] = sum / (own * later).sqrt().max(1e-9);
            if lag < far + 1 {
                later += part[lag + long].powi(2) - part[lag].powi(2);
            }
        }
        for lag in near..=far {
            let [a, b, c] = [alike[lag - 1], alike[lag], alike[lag + 1]];
            if b > 0.3 && b >= a && b > c {
                let off = 0.5 * (a - c) / (a - 2. * b + c).min(-1e-6);
                let top = b - 0.25 * (a - c) * off;
                // Two beats are as alike as one, so the shorter one wins, and
                // nobody is an octave away from himself for long.
                let away = (rate as f32 / lag as f32 / usual).log2();
                let cost = 0.02 * (lag as f32 / near as f32).log2() + 0.09 * away * away;
                all.push((lag as f32 + off, top - cost));
            }
        }
        all[1..].sort_by(|a, b| b.1.total_cmp(&a.1));
        all.truncate(6);
        guesses.push(all);
    }
    // The best way through all rows.
    let mut best: Vec<Vec<(f32, usize)>> = Vec::with_capacity(count);
    for (i, now) in guesses.iter().enumerate() {
        let row = now.iter().map(|(beat, good)| {
            let Some(last) = i.checked_sub(1) else {
                return (*good, 0);
            };
            let from = guesses[last].iter().zip(&best[last]).enumerate();
            let ways = from.map(|(k, ((before, _), (sum, _)))| {
                let cost = match (*beat > 0., *before > 0.) {
                    (true, true) => 0.9 * (beat / before).log2().abs(),
                    (false, false) => 0.,
                    _ => 0.16,
                };
                (sum - cost, k)
            });
            let (sum, k) = ways.max_by(|a, b| a.0.total_cmp(&b.0)).unwrap_or((0., 0));
            (sum + good, k)
        });
        let row = row.collect();
        best.push(row);
    }
    let mut out = vec![0f32; count];
    let last = best.last().into_iter().flatten().enumerate();
    let mut k = last
        .max_by(|a, b| a.1.0.total_cmp(&b.1.0))
        .map_or(0, |(k, _)| k);
    for i in (0..count).rev() {
        let beat = guesses[i][k].0;
        out[i] = if beat > 0. { rate as f32 / beat } else { 0. };
        k = best[i][k].1;
    }
    // A row or two without a voice between two that have one are a slip.
    for i in 1..count.saturating_sub(2) {
        if out[i - 1] > 0.
            && out[i] <= 0.
            && let Some(k) = (i + 1..i + 3).find(|k| out[*k] > 0.)
        {
            let after = out[k];
            out[i..k].fill(after);
        }
    }
    // A few beats at the edge of a voice that are an octave off are of the same.
    // Nobody leaps like that, though it may take him two rows.
    const LEAP: usize = 3;
    for i in 1..count {
        let [a, b] = [out[i - 1], out[i]];
        if a <= 0. || b <= 0. || (b / a).log2().abs() < 0.3 {
            continue;
        }
        let ends = |it: &f32| *it <= 0.;
        let before = out[..i].iter().rev().position(ends).unwrap_or(i);
        let after = out[i..].iter().position(ends).unwrap_or(count - i);
        let [from, to] = [i - before, i + after];
        let [a, b] = [
            out[i.saturating_sub(LEAP).max(from)],
            out[(i + LEAP).min(to - 1)],
        ];
        let by = 2f32.powf((b / a).log2().round());
        if by == 1. || before.min(after) > ROWS / 10 {
            continue;
        }
        if before <= after {
            out[from..i].iter_mut().for_each(|it| *it *= by);
            out[i..(i + LEAP).min(to)].fill(b);
        } else {
            out[i..to].iter_mut().for_each(|it| *it /= by);
            out[i..(i + LEAP).min(to)].fill(a);
        }
    }
    // What is shorter than three beats is no voice.
    let mut from = 0;
    while from < count {
        let to = (from..count).find(|i| out[*i] <= 0.).unwrap_or(count);
        if to > from && to - from < 5 {
            out[from..to].fill(0.);
        }
        from = to + 1;
    }
    out
}

/// The middle of all that is voiced, in Hz.
#[allow(dead_code, reason = "for tools/audio/turn.rs and the tests")]
pub fn usual(pitch: &[f32]) -> f32 {
    let voiced: Vec<f32> = pitch.iter().copied().filter(|v| *v > 0.).collect();
    share(&voiced, 0.5)
}

/// Where each beat of the cords is, in samples, one row for each stretch of
/// voice without a gap.
fn marks(x: &[f32], pitch: &[f32]) -> Vec<Vec<f32>> {
    let y = softened(x, 2600., FROM);
    let hop = (FROM / ROWS) as f32;
    let beat = |at: f32| {
        let k = (at / hop).round() as usize;
        let near = [0, 1, 2, 3]
            .into_iter()
            .flat_map(|d| [k + d, k.saturating_sub(d)]);
        let hz = near.filter_map(|k| pitch.get(k).copied()).find(|v| *v > 0.);
        hz.map(|hz| FROM as f32 / hz)
    };
    let mut runs = vec![];
    let mut from = 0;
    while from < pitch.len() {
        let to = (from..pitch.len())
            .find(|i| pitch[*i] <= 0.)
            .unwrap_or(pitch.len());
        if to > from {
            let ends = [from as f32 * hop, (to - 1) as f32 * hop];
            if let Some(run) = beats_within(&y, ends, &beat) {
                runs.push(run);
            }
        }
        from = to + 1;
    }
    runs
}

fn beats_within(y: &[f32], ends: [f32; 2], beat: &impl Fn(f32) -> Option<f32>) -> Option<Vec<f32>> {
    let middle = 0.5 * (ends[0] + ends[1]);
    let half = 0.5 * beat(middle)?;
    let around = (middle - half).max(0.) as usize..((middle + half) as usize + 1).min(y.len());
    let first = around.max_by(|a, b| y[*a].abs().total_cmp(&y[*b].abs()))?;
    // How alike the sound is around two points, half a beat to both sides.
    let alike = |a: usize, b: usize, half: usize| -> f32 {
        let (Some(from), Some(to)) = (a.checked_sub(half), b.checked_sub(half)) else {
            return -1.;
        };
        let (Some(p), Some(q)) = (y.get(from..a + half), y.get(to..b + half)) else {
            return -1.;
        };
        let mut sums = [1e-12f32; 3];
        for (p, q) in p.iter().zip(q) {
            sums[0] += p * q;
            sums[1] += p * p;
            sums[2] += q * q;
        }
        sums[0] / (sums[1] * sums[2]).sqrt()
    };
    let walk = |side: f32| {
        let mut all = vec![];
        let mut at = first as f32;
        while let Some(long) = beat(at + side * 0.5 * beat(at)?) {
            let here = at.round() as usize;
            let half = (0.5 * long) as usize;
            let mut best = (f32::MIN, 0);
            let (near, far) = ((0.82 * long) as usize, (1.2 * long) as usize);
            for by in near..=far {
                let there = here.checked_add_signed(side as isize * by as isize);
                let good = there.map_or(-1., |there| alike(here, there, half));
                // Of two that are as good the one that fits the pitch.
                let off = (by as f32 / long - 1.).abs();
                if good - 0.35 * off > best.0 {
                    best = (good - 0.35 * off, by);
                }
            }
            let good = |by: usize| {
                let there = here.checked_add_signed(side as isize * by as isize);
                there.map_or(-1., |there| alike(here, there, half))
            };
            let [a, b, c] = [good(best.1 - 1), good(best.1), good(best.1 + 1)];
            let bend = a - 2. * b + c;
            let off = if bend < -1e-6 && a > -1. && c > -1. {
                (0.5 * (a - c) / bend).clamp(-0.5, 0.5)
            } else {
                0.
            };
            let next = here as f32 + side * (best.1 as f32 + off);
            if next < ends[0] - 0.6 * long || next > ends[1] + 0.6 * long || best.0 < 0.05 {
                break;
            }
            all.push(next);
            at = next;
        }
        Some(all)
    };
    let mut run = walk(-1.)?;
    run.reverse();
    run.push(first as f32);
    run.extend(walk(1.)?);
    (run.len() > 2).then_some(run)
}

/// The sound between two samples. Sixteen of them make one, so that nothing is
/// heard above half of the rate of the recording.
struct Between<'a> {
    x: &'a [f32],
    table: Vec<[f32; TAPS]>,
}

const TAPS: usize = 16;

impl<'a> Between<'a> {
    const STEPS: usize = 256;

    fn new(x: &'a [f32]) -> Self {
        let half = TAPS as f32 * 0.5;
        let row = |k: usize| {
            let off = k as f32 / Self::STEPS as f32;
            let mut taps = std::array::from_fn(|i| {
                let t = i as f32 - (half - 1.) - off;
                let sinc = if t.abs() < 1e-5 {
                    0.96
                } else {
                    (0.96 * PI * t).sin() / (PI * t)
                };
                sinc * (0.5 + 0.5 * (PI * (t / half).clamp(-1., 1.)).cos())
            });
            let sum: f32 = taps.iter().sum();
            taps.iter_mut().for_each(|v| *v /= sum);
            taps
        };
        let table = (0..=Self::STEPS).map(row).collect();
        Self { x, table }
    }

    #[inline]
    fn at(&self, at: f32) -> f32 {
        let base = at.floor();
        let row = &self.table[((at - base) * Self::STEPS as f32).round() as usize];
        let first = base as isize - (TAPS as isize / 2 - 1);
        if let Ok(from) = usize::try_from(first)
            && let Some(part) = self.x.get(from..from + TAPS)
        {
            return part.iter().zip(row).map(|(a, b)| a * b).sum();
        }
        let value = |i: usize| {
            let k = usize::try_from(first + i as isize).ok()?;
            self.x.get(k).copied()
        };
        let near = row.iter().enumerate();
        near.filter_map(|(i, b)| Some(b * value(i)?)).sum()
    }
}

/// The same words whispered: noise that rings in throat and mouth as the voice
/// does. A little of it under a voice is breath.
///
/// What rings is found from how each sample follows from those before it, by
/// N. Levinson's way through the correlations.
fn whispers(x: &[f32], seed: u32) -> Vec<f32> {
    const ORDER: usize = 22;
    let long = FROM / 40;
    let hop = long / 2;
    let mut dice = Dice(seed | 1);
    let window: Vec<f32> = (0..long)
        .map(|i| 0.5 - 0.5 * (TAU * (i as f32 + 0.5) / long as f32).cos())
        .collect();
    let mut out = vec![0f32; x.len()];
    for start in (0..x.len().saturating_sub(long + 1)).step_by(hop) {
        // The highest tones are lifted, or only the low ones would count.
        let part: Vec<f32> = (0..long)
            .map(|i| window[i] * (x[start + i + 1] - 0.9 * x[start + i]))
            .collect();
        let like = |lag: usize| -> f32 {
            let pairs = part.iter().zip(&part[lag..]);
            pairs.map(|(a, b)| a * b).sum()
        };
        let mut all: [f32; ORDER + 1] = std::array::from_fn(like);
        if all[0] < 1e-7 {
            continue;
        }
        all[0] *= 1.0005;
        let (mut from, mut left) = ([0f32; ORDER], all[0]);
        for i in 0..ORDER {
            let known: f32 = (0..i).map(|k| from[k] * all[i - k]).sum();
            let next = (all[i + 1] - known) / left;
            let before = from;
            from[i] = next;
            (0..i).for_each(|k| from[k] = before[k] - next * before[i - 1 - k]);
            left *= 1. - next * next;
        }
        let loud = (left / window.iter().map(|w| w * w).sum::<f32>()).sqrt();
        let (mut last, mut low) = ([0f32; ORDER], 0f32);
        // It rings in before the window opens.
        for i in 0..2 * long {
            let ring: f32 = from.iter().zip(&last).map(|(a, b)| a * b).sum();
            let now = 1.7 * loud * dice.next() + ring;
            last.copy_within(..ORDER - 1, 1);
            last[0] = now;
            low = now + 0.9 * low;
            if let Some(k) = i.checked_sub(long) {
                out[start + k] += window[k] * low;
            }
        }
    }
    Biquad::new(Shape::High, 900., 0.7, FROM).over(&mut out);
    out
}

/// Which moment of the recording belongs to which of the line, in samples of
/// each. Words and silence have a pace of their own.
struct Course {
    knots: Vec<[f32; 2]>,
    /// Where each phrase begins and ends in the line.
    phrases: Vec<[f32; 2]>,
}

impl Course {
    fn new(x: &[f32], how: &Manner) -> Self {
        let rows = levels(x, FROM, ROWS, 0.02);
        let low = QUIET * share(&rows, 0.97);
        // A stop within a word is no pause.
        let least = (PAUSE * ROWS as f32) as usize;
        let mut parts: Vec<(bool, usize)> = vec![];
        for quiet in rows[..rows.len() - 1].chunk_by(|a, b| (*a < low) == (*b < low)) {
            let pause = quiet[0] < low && quiet.len() > least;
            match parts.last_mut() {
                Some((before, long)) if *before == pause => *long += quiet.len(),
                _ => parts.push((pause, quiet.len())),
            }
        }
        let mut it = Self {
            knots: vec![[0.; 2]],
            phrases: vec![],
        };
        for (pause, long) in parts {
            let seconds = long as f32 / ROWS as f32;
            if pause {
                let rests = seconds.min(RESTS) + 0.3 * (seconds - RESTS).max(0.);
                it.goes_on(seconds, rests * how.pace * how.pauses);
                continue;
            }
            let from = it.long();
            const STEPS: usize = 8;
            for k in 0..STEPS {
                let at = (k as f32 + 0.5) / STEPS as f32;
                let pace = how.pace * (1. + how.drag * (2. * at - 1.));
                let part = seconds / STEPS as f32;
                it.goes_on(part, part * pace);
            }
            it.phrases.push([from, it.long()]);
        }
        it
    }

    fn goes_on(&mut self, seconds: f32, out: f32) {
        let [at, to] = self.knots[self.knots.len() - 1];
        self.knots
            .push([at + seconds * FROM as f32, to + out * TO as f32]);
    }

    /// How far a phrase has come there, from minus one to one.
    fn phrase(&self, out: f32) -> f32 {
        let k = self.phrases.partition_point(|it| it[1] < out);
        let Some([from, to]) = self.phrases.get(k) else {
            return 1.;
        };
        (2. * (out - from) / (to - from).max(1.) - 1.).clamp(-1., 1.)
    }

    fn long(&self) -> f32 {
        self.knots[self.knots.len() - 1][1]
    }

    /// From the recording to the line, or back.
    fn goes(&self, at: f32, [from, to]: [usize; 2]) -> f32 {
        let k = self.knots.partition_point(|it| it[from] <= at);
        let k = k.clamp(1, self.knots.len() - 1);
        let [a, b] = [self.knots[k - 1], self.knots[k]];
        a[to] + (at - a[from]) * (b[to] - a[to]) / (b[from] - a[from]).max(1e-6)
    }

    fn forth(&self, at: f32) -> f32 {
        self.goes(at, [0, 1])
    }

    fn back(&self, out: f32) -> f32 {
        self.goes(out, [1, 0])
    }
}

/// One piece of the recording and where it goes.
struct Piece {
    /// Its middle, in samples of the line and of the recording.
    out: f32,
    from: f32,
    /// How far one beat of the recording reaches in the line. Nothing where
    /// there is no voice.
    beat: Option<f32>,
    loud: f32,
}

/// Samples from one piece without voice to the next.
const BIT: f32 = 0.005 * TO as f32;

fn pieces(x: &[f32], runs: &[Vec<f32>], base: f32, course: &Course, how: &Manner) -> Vec<Piece> {
    let mut dice = Dice(how.seed | 1);
    let step = FROM as f32 / TO as f32 / how.tract;
    let higher = 2f32.powf(how.pitch / 12.);
    let end = course.long();
    let mut all: Vec<Piece> = vec![];
    let (mut out, mut run, mut count) = (0f32, 0, 0u32);
    let (mut swing, mut slow, mut hoarse) = (0f32, 0f32, 0f32);
    while out < end {
        let want = course.back(out);
        while run < runs.len() && runs[run][runs[run].len() - 1] < want {
            run += 1;
        }
        let inside = runs.get(run).filter(|it| it[0] <= want);
        if let Some(beats) = inside {
            let k = beats.partition_point(|at| *at < want).max(1);
            let near = if want - beats[k - 1] < beats[k] - want {
                k - 1
            } else {
                k
            };
            // From this beat to the next one.
            let k = near.min(beats.len() - 2);
            let own = beats[k + 1] - beats[k];
            // Old cords tremble some five times in a second, never quite evenly.
            slow += 0.02 * (dice.next() - slow);
            swing += TAU * (4.9 + 9. * slow) * own / FROM as f32;
            hoarse += 0.06 * (dice.next().abs() - hoarse);
            let trembles = how.tremor * swing.sin();
            let hz = FROM as f32 / own;
            let hz = base * higher * (hz / base).max(0.1).powf(how.range);
            let lilt = -how.lilt * course.phrase(out);
            let mut long = TO as f32 / hz * 2f32.powf((0.45 * trembles + lilt) / 12.);
            // A hoarse voice misses its beat, and every other one is weaker.
            let odd = if count.is_multiple_of(2) { 1. } else { -1. };
            let rough = how.rough * (0.35 + 1.6 * hoarse);
            long *= 1. + rough * (0.022 * dice.next() + 0.030 * odd);
            let loud = 1. - rough * (0.10 * dice.next().abs() + 0.16 * (1. - odd));
            all.push(Piece {
                out,
                from: beats[near],
                beat: Some(own / step),
                loud: loud * (1. + 0.14 * trembles),
            });
            count += 1;
            out += long;
        } else {
            // It goes on as recorded for as long as it is not far from where
            // it should be. Then it leaps to what looks most like it.
            let last = all.last().filter(|it| it.beat.is_none());
            let goes = last.map_or(want, |it| it.from + (out - it.out) * step);
            let from = if (goes - want).abs() < 0.004 * FROM as f32 {
                goes
            } else {
                most_like(x, goes, want)
            };
            all.push(Piece {
                out,
                from,
                beat: None,
                loud: 1.,
            });
            // A voice sets in with its first beat, neither before nor after it.
            let next = runs.get(run).map(|it| course.forth(it[0]));
            let next = next.filter(|at| *at > out + 0.4 * BIT);
            out = next.map_or(out + BIT, |at| (out + BIT).min(at));
        }
    }
    all
}

fn most_like(x: &[f32], goes: f32, want: f32) -> f32 {
    const WIDE: isize = 60;
    let part = |at: f32| {
        let from = usize::try_from(at as isize - WIDE).ok()?;
        x.get(from..from + 2 * WIDE as usize)
    };
    let Some(own) = part(goes) else {
        return want;
    };
    let good = |by: isize| {
        let other = part(want + by as f32)?;
        let sum: f32 = own.iter().zip(other).map(|(a, b)| a * b).sum();
        Some(sum / level(other).max(1e-6))
    };
    let all = (-70..=70).step_by(2).filter_map(|by| Some((by, good(by)?)));
    let best = all.max_by(|a, b| a.1.total_cmp(&b.1));
    want + best.map_or(0., |(by, _)| by as f32)
}

/// Lays all pieces over each other.
fn lay(x: &[f32], pieces: &[Piece], step: f32, long: usize) -> Vec<f32> {
    let sound = Between::new(x);
    let mut out = vec![0f32; long];
    for (i, it) in pieces.iter().enumerate() {
        let gap = |other: Option<&Piece>| other.map_or(BIT, |o| (o.out - it.out).abs());
        let reach = |gap: f32| gap.min(it.beat.unwrap_or(f32::MAX)).max(2.);
        let left = reach(gap(i.checked_sub(1).map(|k| &pieces[k])));
        let right = reach(gap(pieces.get(i + 1)));
        let from = (it.out - left).ceil().max(0.) as usize;
        let to = ((it.out + right) as usize + 1).min(long);
        for (k, v) in out.iter_mut().enumerate().take(to).skip(from) {
            let off = k as f32 - it.out;
            let side = off / if off < 0. { left } else { right };
            if side.abs() < 1. {
                let soft = 0.5 + 0.5 * (PI * side).cos();
                *v += it.loud * soft * sound.at(it.from + off * step);
            }
        }
    }
    out
}

fn colours(y: &mut [f32], how: &Manner) {
    if how.nose > 0. {
        // A nose rings low, takes away between the first two resonances, and
        // adds a little above that.
        for (hz, db, q) in [(270., 4., 1.), (640., -7., 1.1), (1050., 3.5, 1.6)] {
            Biquad::new(Shape::Bell(db * how.nose), hz, q, TO).over(y);
        }
    }
    if how.rings[1] != 0. {
        Biquad::new(Shape::Bell(how.rings[1]), how.rings[0], 1.5, TO).over(y);
        Biquad::new(
            Shape::Bell(-0.6 * how.rings[1]),
            0.52 * how.rings[0],
            1.3,
            TO,
        )
        .over(y);
    }
    if how.chest != 0. {
        Biquad::new(Shape::Bell(how.chest), 230., 0.7, TO).over(y);
    }
    if how.bright != 0. {
        Biquad::new(Shape::Shelf(how.bright), 2500., 0.7, TO).over(y);
    }
}

/// The recording `x` at 24 kHz, in the voice of somebody. The first number is how
/// high in Hz the recorded one was on the whole that day, and the second one how
/// high he is on others.
pub fn turn(x: &[f32], [base, always]: [f32; 2], how: &Manner) -> Turned {
    if x.len() < FROM / 20 || base <= 0. {
        return Turned::default();
    }
    let how = &Manner {
        pitch: how.pitch + 12. * (always / base).log2(),
        ..*how
    };
    let pitch = follow(x, base);
    let runs = marks(x, &pitch);
    let course = Course::new(x, how);
    let all = pieces(x, &runs, base, &course, how);
    let step = FROM as f32 / TO as f32 / how.tract;
    let mut breathes = x.to_vec();
    if how.breath > 0. {
        for (v, air) in breathes.iter_mut().zip(whispers(x, how.seed)) {
            *v += 0.5 * how.breath * air;
        }
    }
    let mut y = lay(&breathes, &all, step, course.long() as usize);
    Biquad::new(Shape::High, 55., 0.7, TO).over(&mut y);
    colours(&mut y, how);
    let rows = levels(&y, TO, LOOKS, 0.03);
    let top = share(&rows, 0.97);
    let loud: Vec<f32> = rows.iter().copied().filter(|v| *v > 0.1 * top).collect();
    let gain = LOUD / level(&loud).max(1e-6);
    let knee = |v: f32| {
        let a = v.abs();
        if a < 0.6 {
            v
        } else {
            v.signum() * (0.6 + 0.35 * ((a - 0.6) / 0.35).tanh())
        }
    };
    let (open, beats) = mouth(&y);
    let pcm = y.iter().map(|v| (knee(v * gain) * 32767.) as i16);
    Turned {
        pcm: pcm.collect(),
        open,
        beats,
    }
}

/// What the mouth does, and when he stresses something. What hisses does not
/// open it.
fn mouth(y: &[f32]) -> (Vec<f32>, Vec<f32>) {
    let rows = levels(&softened(y, 1500., TO), TO, LOOKS, 0.045);
    let top = share(&rows, 0.92).max(1e-6);
    let open: Vec<f32> = rows
        .iter()
        .map(|v| {
            let v = v / top;
            if v < 0.05 { 0. } else { v.powf(0.7).min(1.) }
        })
        .collect();
    let wide = |i: usize| {
        let part = &rows[i.saturating_sub(2)..(i + 3).min(rows.len())];
        part.iter().sum::<f32>() / part.len() as f32
    };
    let smooth: Vec<f32> = (0..rows.len()).map(wide).collect();
    let mut tops: Vec<usize> = (1..rows.len().saturating_sub(1))
        .filter(|i| smooth[*i] >= smooth[i - 1] && smooth[*i] > smooth[i + 1])
        .filter(|i| smooth[*i] > 0.62 * top)
        .collect();
    tops.sort_by(|a, b| smooth[*b].total_cmp(&smooth[*a]));
    let mut beats: Vec<f32> = vec![];
    for i in tops {
        let at = (i as f32 / LOOKS as f32 - 0.09).max(0.);
        if beats.iter().all(|other| (other - at).abs() > 1.1) {
            beats.push(at);
        }
    }
    beats.sort_by(f32::total_cmp);
    (open, beats)
}

/// How high he is on the whole after this, in Hz.
#[allow(dead_code, reason = "for tools/audio/turn.rs and the tests")]
pub fn heard_pitch(it: &Turned, near: f32) -> f32 {
    let x: Vec<f32> = it.pcm.iter().map(|v| *v as f32 / 32768.).collect();
    let x: Vec<f32> = softened(&x, 9000., TO).into_iter().step_by(2).collect();
    usual(&follow(&x, near))
}

/// The value of rows at a second, for whoever reads `open`.
pub fn at(rows: &[f32], seconds: f32) -> f32 {
    between(rows, seconds * LOOKS as f32)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Beats that ring at three places, as in a vowel, with a breath before
    /// them and a pause within.
    fn vowel(hz: f32) -> Vec<f32> {
        let mut dice = Dice(7);
        let mut x: Vec<f32> = (0..FROM * 13 / 10).map(|_| 0.0004 * dice.next()).collect();
        let mut at = 0.2 * FROM as f32;
        while at < 1.2 * FROM as f32 {
            if !(0.6..0.8).contains(&(at / FROM as f32)) {
                x[at as usize] += 1.;
            }
            at += FROM as f32 / hz;
        }
        let mut y = vec![0f32; x.len()];
        for (hz, loud) in [(600., 1.), (1500., 0.6), (2600., 0.4)] {
            let mut part = x.clone();
            Biquad::new(Shape::Bell(26.), hz, 4., FROM).over(&mut part);
            y.iter_mut().zip(part).for_each(|(y, v)| *y += loud * v);
        }
        y.iter_mut().for_each(|v| *v *= 0.04);
        y
    }

    /// How strong a tone is in the line.
    fn strong(it: &Turned, hz: f32) -> f32 {
        let part = &it.pcm[TO * 3 / 10..TO / 2];
        let turn = |i: usize| TAU * hz * i as f32 / TO as f32;
        let [a, b] = [f32::cos, f32::sin].map(|wave| {
            let each = part.iter().enumerate();
            each.map(|(i, v)| f32::from(*v) * wave(turn(i)))
                .sum::<f32>()
        });
        a.hypot(b)
    }

    /// Where it rings most between two tones, by overtones of its pitch.
    fn rings(it: &Turned, pitch: f32, [from, to]: [f32; 2]) -> f32 {
        let all = (1..40).map(|k| k as f32 * pitch);
        let near = all.filter(|hz| (from..to).contains(hz));
        let (sum, by) = near.fold((0., 0.), |(sum, by), hz| {
            let v = strong(it, hz).powi(2);
            (sum + v * hz, by + v)
        });
        sum / by
    }

    #[test]
    fn a_voice_is_higher_while_its_throat_stays_and_the_other_way_round() {
        let x = vowel(120.);
        let turned = |pitch, tract| {
            let how = Manner {
                pitch,
                tract,
                ..Manner::SAME
            };
            turn(&x, [120.; 2], &how)
        };
        let [same, high, long] = [turned(0., 1.), turned(4., 1.), turned(0., 1.1)];
        let up = 120. * 2f32.powf(4. / 12.);
        for (it, hz) in [(&same, 120.), (&high, up), (&long, 120.)] {
            let heard = heard_pitch(it, hz);
            assert!((heard / hz - 1.).abs() < 0.02, "{heard} instead of {hz} Hz");
            assert!((it.seconds() - 1.3).abs() < 0.02);
            assert!(it.pcm.iter().all(|v| v.unsigned_abs() < 32_000));
        }
        let second = |it, hz| rings(it, hz, [1100., 1950.]);
        let own = second(&same, 120.);
        assert!((second(&high, up) / own - 1.).abs() < 0.05);
        let less = second(&long, 120.) / own;
        assert!((0.86..0.96).contains(&less), "{less}");
    }

    #[test]
    fn a_line_takes_its_time_and_the_mouth_goes_with_it() {
        let x = vowel(180.);
        let how = Manner {
            pace: 1.1,
            pauses: 1.5,
            lilt: 1.,
            drag: 0.05,
            breath: 0.4,
            rough: 0.5,
            tremor: 0.6,
            nose: 0.5,
            ..Manner::SAME
        };
        let it = turn(&x, [180.; 2], &how);
        // Three silences of a fifth or a tenth of a second are longer still.
        assert!((1.5..1.8).contains(&it.seconds()), "{}", it.seconds());
        let first = 0.2 * 1.65 + 0.2;
        assert!(at(&it.open, first) > 0.5 && at(&it.open, 0.1) < 0.1);
        assert!(!it.beats.is_empty());
        assert_eq!(
            it.pcm,
            turn(&x, [180.; 2], &how).pcm,
            "it is the same each time"
        );
        assert!(turn(&[], [180.; 2], &how).pcm.is_empty());
    }

    #[test]
    fn what_has_no_voice_goes_through() {
        let mut dice = Dice(3);
        let x: Vec<f32> = (0..FROM).map(|_| 0.1 * dice.next()).collect();
        assert!(follow(&x, 120.).iter().filter(|v| **v > 0.).count() < 20);
        let it = turn(
            &x,
            [120.; 2],
            &Manner {
                tract: 0.9,
                ..Manner::SAME
            },
        );
        let loud: Vec<f32> = it.pcm.iter().map(|v| f32::from(*v) / 32768.).collect();
        // It neither swells nor breaks off where it leaps.
        let rows = levels(&loud, TO, 20, 0.05);
        let rows = &rows[1..rows.len() - 2];
        let ends = rows
            .iter()
            .fold([f32::MAX, 0.], |[a, b], v| [a.min(*v), b.max(*v)]);
        assert!(ends[0] > 0.6 * ends[1], "{ends:?}");
    }
}
