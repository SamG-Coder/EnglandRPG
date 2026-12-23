//! Mouse intent is continuous. No nearest compass point, scripted target
//! contact, or minimum damage on a click. While the button is held the sword
//! follows the mouse, and it cuts back the other way once he lets go. A
//! longer pull or a longer wait winds up his whole body. A plain click is a
//! quick cut the way that comes easiest. Angles use screen right and up.
mod heavy;

use super::Make;
use crate::people::Guard;
use glam::{Quat, Vec2, Vec3};

pub(super) fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// Counts of the mouse that draw the arm back for a quick cut. Between the
/// other two he winds up for a swing with all he has.
const DRAWN: f32 = 133.;
const WOUND: [f32; 2] = [180., 420.];
/// A shorter pull than this does not say which way he means to strike. Then
/// he draws the sword over his right shoulder, to his left and over his head,
/// one stroke after the other, and begins again after a rest of some seconds.
const SLIGHT: f32 = 40.;
const EASY: [Vec2; 3] = [
    Vec2::new(0.77, 0.64),
    Vec2::new(-0.95, 0.31),
    Vec2::new(0.28, 0.96),
];
const REST: f32 = 1.6;
/// He also winds up without any pull, while he holds the button from the
/// first of these times to the second.
const HELD: [f32; 2] = [0.22, 0.80];
/// Seconds for which he keeps a stroke in mind that was asked for too early.
const MINDS: f32 = 0.55;
/// Seconds that he walks on with his arm drawn when the man he means stands
/// too far away for the blade.
const COMES: f32 = 0.85;
/// Seconds that he takes to bring the sword home after a cut that nothing
/// stopped, and how much more after one with all his strength.
const HOME: [f32; 2] = [0.68, 0.20];
/// What he spends in a full swing beyond the effort of a quick cut.
pub(super) const ALL: f32 = 0.25;
/// How much of that he winds up each second with the first sword.
const WINDING: f32 = 3.2;
/// Share of a full wind-up that he needs before his body goes along.
const EARLY: f32 = 0.3;

/// The sword shoulder of a man who stands upright, in the frame of a guard.
pub(super) const SHOULDER: Vec3 = Vec3::new(-0.204, 0.019, 1.409);
/// How far a cut may turn about it to meet what he aims at, in radians: to
/// either side, down and up.
const ASIDE: f32 = 0.30;
const DOWN: f32 = 0.62;
const UP: f32 = 0.36;

#[derive(Debug, Default)]
pub(super) struct Stroke {
    /// The button is down, and this is all that the mouse has pulled since.
    /// He may still have been busy, or something stopped him.
    asked: Option<Vec2>,
    /// Where the mouse has pulled the sword since he began to draw it.
    drag: Option<Vec2>,
    queued: Option<Vec2>,
    /// A stroke that he does as soon as he can, and how long he thinks of it.
    minds: Option<(Vec2, f32)>,
    held: f32,
    /// He has to come nearer first, and how long he has done so.
    far: bool,
    comes: f32,
    /// Which of the easy ways is next, and seconds since his last stroke.
    easy: usize,
    rested: f32,
    guard: bool,
    cover: f32,
    /// Where the other man's cut comes from, as an angle from his left
    /// through overhead, and how far the guard has turned to meet it.
    side: f32,
    sure: f32,
    /// How far the arm is drawn back, and how far it had to go for that.
    load: f32,
    draw: Option<f32>,
    /// How far he has wound up from a quick cut to a full swing.
    wind: f32,
    last_angle: f32,
    /// One when the other man stands within reach.
    close: f32,
    /// He only carries the sword, and how far it has sunk since.
    peace: bool,
    sunk: f32,
    /// How far he bends his elbow to keep the point off rising ground.
    climb: f32,
    /// What he means to hit, in the frame of a guard.
    aim: Option<Vec3>,
    action: Option<Cut>,
    recovery: Option<Recovery>,
    pub fatigue: f32,
}

/// Where his arm stands and how far it still is from what was asked.
#[derive(Clone, Copy)]
pub(super) struct Reached {
    pub pose: Guard,
    pub angle: [f32; 7],
    /// How fast its joints still move, as one figure in rad/s.
    pub speed: f32,
    pub left: f32,
}

impl Default for Reached {
    fn default() -> Self {
        Self {
            pose: Guard::READY,
            angle: [0.; 7],
            speed: 0.,
            left: 0.,
        }
    }
}

/// Back to the ready guard, first drawing the blade out of anything it is in.
#[derive(Debug)]
struct Recovery {
    from: Guard,
    out: Vec3,
    elapsed: f32,
    duration: f32,
    /// Nothing stopped him. He has only come to the end of his cut.
    own: bool,
}

impl Recovery {
    fn pose(&self, ready: Guard) -> Guard {
        let t = self.elapsed / self.duration;
        let draw = if self.out == Vec3::ZERO { 0. } else { 0.38 };
        let body = self.from.blend(ready, ease((t - draw) / (1. - draw)));
        if t >= draw {
            return ready.on(body);
        }
        Guard {
            grip: self.from.grip + self.out * ease(t / draw),
            ..self.from
        }
    }
}

#[derive(Debug)]
struct Cut {
    elapsed: f32,
    duration: f32,
    effort: f32,
    direction: Vec2,
    wind: f32,
    /// How much longer he takes over the way past the target.
    after: f32,
    /// How long he may still wait for the weight behind him to settle.
    pause: f32,
    /// Where the blade was when it set off, once the arm is drawn back.
    from: Option<Guard>,
    /// What he aimed at in that moment.
    aim: Option<Vec3>,
}

/// How much longer a weaker man takes over the same arc. A quarter of the
/// force sets the blade off and stops it in twice the time, but its weight
/// takes a fixed share first.
fn longer(able: f32) -> f32 {
    const WEIGHT: f32 = 0.18;
    let left = (able - WEIGHT) / (1. - WEIGHT);
    left.clamp(0.07, 1.5).sqrt().recip()
}

impl Cut {
    fn phase(&self) -> f32 {
        self.elapsed / self.duration
    }

    /// A heavy swing cannot stop behind the target. It runs out round him.
    fn go_on(&mut self, dt: f32) {
        let past = ease((self.phase() - 0.50) / 0.30);
        self.elapsed += dt / mix(1., self.after, past);
    }
}

#[derive(Clone, Copy)]
pub(super) struct Sample {
    pub pose: Guard,
    pub effort: f32,
    pub started: bool,
    pub covering: bool,
}

/// One cut: the drawn arm by its joints, where the hand reaches furthest,
/// where it runs out, how far past straight ahead the blade turns and how
/// far it then leaves the plane of the cut.
#[derive(Clone, Copy, Debug)]
struct Arc {
    pub drawn: [f32; 7],
    pub reach: Vec3,
    pub end: Vec3,
    pub past: f32,
    pub lay: f32,
}

/// Cuts every 22.5 degrees, from his right over the head to the left and
/// back underneath: the drawn arm, the reach, the end, the turn past
/// straight ahead and the lay. A search over simulated strokes by both
/// fitted men found them, for speed, edge, direction, an easy wrist and a
/// blade that stays clear of its owner. They are not taken from a fight
/// book.
const CUTS: [[f32; 15]; 16] = [
    [
        0.692, 1.144, 0.959, 1.238, -0.383, -0.275, 0.01, -0.26, -0.62, 1.291, -0.192, -0.514,
        1.085, 1.121, 0.191,
    ],
    [
        0.557, 1.115, 0.752, 1.253, -0.362, -0.272, 0.221, -0.26, -0.499, 1.36, -0.397, -0.458,
        1.098, 1.478, 0.22,
    ],
    [
        0.681, 0.659, 0.823, 0.93, -0.692, -0.232, 0.343, -0.252, -0.536, 1.36, -0.479, -0.415,
        1.32, 1.046, -0.081,
    ],
    [
        0.624, 0.443, 1.277, 0.496, -0.951, -0.36, -0.023, -0.172, -0.537, 1.36, -0.467, -0.441,
        1.412, 0.7, 0.098,
    ],
    [
        0.603, 0.566, 1.28, 0.722, -1.19, -0.297, -0.143, -0.177, -0.579, 1.36, -0.432, -0.52,
        1.643, 0.7, 0.112,
    ],
    [
        -0.195, 0.359, -0.345, 0.484, -1.062, -0.093, -0.29, -0.173, -0.484, 1.355, -0.408, -0.189,
        1.587, 1.419, -0.011,
    ],
    [
        0.356, 0.243, 0.111, 0.846, 1.052, -0.46, 0.122, -0.17, -0.48, 1.16, 0.235, -0.508, 1.516,
        1.5, 0.193,
    ],
    [
        0.036, 0.43, 0.313, 1.222, 1.043, -0.28, 0.311, -0.029, -0.48, 1.195, 0.34, -0.353, 1.205,
        1.267, -0.385,
    ],
    [
        0.63, 0.31, 0.508, 0.699, 0.82, -0.433, 0.141, 0.017, -0.48, 1.135, 0.265, -0.518, 0.947,
        1.5, -0.392,
    ],
    [
        -0.21, 0.981, 0.08, 1.964, 0.838, 0.024, -0.204, -0.07, -0.48, 1.126, 0.34, -0.264, 1.061,
        1.241, -0.193,
    ],
    [
        0.736, 0.643, 0.981, 1.039, 1.056, -0.361, -0.165, -0.179, -0.505, 1.125, 0.096, -0.477,
        0.953, 1.076, -0.167,
    ],
    [
        0.901, 0.338, 0.341, 0.923, 0.552, -0.276, 0.004, -0.189, -0.492, 1.129, -0.217, -0.517,
        0.902, 1.334, 0.16,
    ],
    [
        1.099, 0.336, 0.607, 1.124, -0.043, -0.252, 0.156, -0.114, -0.508, 1.12, -0.17, -0.466,
        1.011, 0.729, 0.165,
    ],
    [
        0.848, 0.873, 0.785, 1.289, 0.038, -0.018, -0.098, -0.256, -0.48, 1.123, -0.349, -0.479,
        0.813, 1.327, 0.222,
    ],
    [
        0.6, 0.753, 0.782, 0.905, -0.441, -0.391, -0.205, -0.236, -0.538, 1.132, 0.231, -0.328,
        0.837, 1.306, -0.042,
    ],
    [
        0.186, 1.012, 0.398, 1.075, -0.181, -0.28, 0.137, -0.26, -0.48, 1.143, 0.34, -0.484, 1.198,
        1.5, 0.058,
    ],
];

/// One stroke on his own screen: where the blade goes, how far he has wound
/// up for it from a quick cut to a full swing, and how far his sword is from
/// the first one to the heavy one that strokes were found for.
#[derive(Clone, Copy)]
struct Line {
    dir: Vec2,
    wind: f32,
    heft: f32,
}

/// Something between two arms, each given by its seven joints and more.
/// Knuckles up and knuckles down are two ways to hold the same line, with
/// nothing useful between them. Then it is the nearer one.
fn between<const N: usize>(low: [f32; N], high: [f32; N], t: f32) -> [f32; N] {
    let apart = (0..7).map(|k| (low[k] - high[k]).powi(2)).sum::<f32>();
    let t = if apart > 1.6 * 1.6 { t.round() } else { t };
    std::array::from_fn(|k| low[k] + (high[k] - low[k]) * t)
}

/// The row before this direction and how far it is to the next one.
fn row(dir: Vec2) -> (usize, f32) {
    let turns = dir.to_angle().rem_euclid(std::f32::consts::TAU) / std::f32::consts::TAU * 16.;
    (turns as usize % 16, turns.fract())
}

/// The figures of one direction for a sword between the first and a heavy one.
fn figures<const N: usize>(tables: [&[[f32; N]; 16]; 2], i: usize, heft: f32) -> [f32; N] {
    let [light, heavy] = tables.map(|table| table[i % 16]);
    std::array::from_fn(|k| mix(light[k], heavy[k], heft))
}

fn arc(line: Line) -> Arc {
    let (i, t) = row(line.dir);
    let cut = |i| figures([&CUTS, &heavy::CUTS], i, line.heft);
    let v = between(cut(i), cut(i + 1), t);
    Arc {
        drawn: std::array::from_fn(|k| v[k]),
        reach: Vec3::new(v[7], v[8], v[9]),
        end: Vec3::new(v[10], v[11], v[12]),
        past: v[13],
        lay: v[14],
    }
}

/// A swing with the whole body.
#[derive(Clone, Copy, Debug)]
struct Swing {
    pub arc: Arc,
    /// Seconds from the wound-up arm to where it has run out.
    pub time: f32,
    /// Turn and lean of the trunk, wound up and run out.
    pub turn: [f32; 2],
    pub lean: [f32; 2],
    /// Share of the time after which the trunk has turned.
    pub lead: f32,
    /// How late the hand is at its fastest, and when the wrist sets off.
    pub late: f32,
    pub wrist: f32,
    /// How much longer he takes over the way past the target.
    pub after: f32,
    /// How far his weight comes forward over his boots.
    pub step: f32,
}

const FULL: usize = 25;
/// Full swings in the same directions, in the order of the fields above: the
/// arm wound up behind him, the reach, the end, the turn past straight ahead
/// and the lay, then the rest. The same search found them, and it kept the
/// point off the ground where a swing meets nobody.
const SWINGS: [[f32; FULL]; 16] = [
    [
        1.373, 0.199, 1.066, 1.682, -0.814, -0.46, -0.015, -0.154, -0.569, 1.417, -0.55, -0.241,
        1.066, 1.364, 0.252, 0.408, 0.915, -1., 0.129, 0.213, 0.792, 1.893, 0.107, 1., 0.337,
    ],
    [
        1.365, 0.3, 1.168, 1.391, -0.496, -0.46, 0.167, -0.048, -0.642, 1.449, -0.412, -0.382,
        1.266, 1.459, 0.361, 0.349, 0.982, -0.978, 0.09, 0.187, 0.755, 1.586, 0.05, 1.34, 0.2,
    ],
    [
        1.155, 0.448, 1.168, 1.134, -0.687, -0.301, 0.088, -0.05, -0.594, 1.449, -0.344, -0.554,
        1.212, 0.921, 0.473, 0.261, 1., -0.86, 0.031, 0.059, 0.766, 1.963, 0.05, 1., 0.348,
    ],
    [
        0.349, 0.403, 1.019, 0.829, -0.608, -0.289, 0.173, 0.1, -0.465, 1.402, -0.55, -0.514,
        1.699, 1.136, 0.153, 0.419, 0.681, 0.255, 0.065, -0.001, 0.742, 0.8, 0.144, 1.394, 0.311,
    ],
    [
        0.403, 0.499, 1.172, 0.335, -0.229, -0.259, 0.07, 0.067, -0.579, 1.408, -0.43, -0.359,
        1.707, 1.963, 0.167, 0.391, 1., -0.049, 0.253, -0.07, 1.043, 0.859, 0.088, 2.57, 0.216,
    ],
    [
        0.093, 0.246, -0.374, 0.22, 0.964, -0.334, 0.086, -0.178, -0.539, 1.163, 0.406, -0.549,
        1.512, 1.521, -0.366, 0.538, -0.829, 0.635, 0.119, -0.065, 0.715, 1.247, 0.18, 1.309,
        0.204,
    ],
    [
        0.503, 0.293, -0.781, 0.608, 1.19, -0.449, -0.038, 0.049, -0.677, 1.278, 0.368, -0.538,
        1.625, 2.057, 0.022, 0.393, -0.911, 1., 0.073, -0.078, 0.655, 0.866, 0.109, 2.058, 0.33,
    ],
    [
        0.965, 0.199, -0.511, 0.949, 1.094, -0.4, 0.032, 0.002, -0.552, 1.199, 0.275, -0.387,
        1.128, 2.017, 0.211, 0.307, -0.535, 0.858, 0.099, 0.109, 0.844, 0.801, 0.141, 1.275, 0.241,
    ],
    [
        1.083, 0.199, -0.597, 0.816, 1.05, -0.436, -0.024, 0.094, -0.568, 1.226, 0.203, -0.443,
        1.082, 1.877, 0.155, 0.26, -0.622, 0.65, 0.18, 0.176, 0.936, 0.8, 0.273, 1.368, 0.218,
    ],
    [
        1.178, 0.298, -0.062, 1.095, 1.148, -0.381, 0.182, -0.06, -0.588, 1.181, 0.309, -0.347,
        0.912, 0.851, -0.256, 0.25, -0.902, 0.988, 0.001, 0.294, 1.05, 0.955, 0.073, 2.277, 0.276,
    ],
    [
        1.55, 0.581, -0.885, 0.758, 0.741, -0.247, 0.153, 0.023, -0.542, 1.093, 0.416, -0.07,
        0.845, 1.709, 0.156, 0.456, -0.385, 0.855, -0.042, 0.36, 0.857, 1.167, 0.2, 1.887, 0.276,
    ],
    [
        1.649, 0.199, -0.449, 0.878, 0.031, -0.459, 0.096, -0.219, -0.705, 1.312, 0.397, -0.475,
        0.989, 1.749, -0.395, 0.292, -0.465, 0.614, 0.027, 0.287, 0.947, 0.887, 0.062, 1.579,
        0.308,
    ],
    [
        1.848, 0.68, 0.232, 1.339, -0.354, -0.268, 0.226, -0.166, -0.613, 1.166, -0.213, -0.506,
        0.779, 0.7, -0.497, 0.308, 0.26, 0.317, -0.13, 0.235, 0.987, 1.074, 0.059, 3., 0.374,
    ],
    [
        1.384, 0.317, 0.491, 1.47, -1.144, -0.253, 0.07, -0.07, -0.536, 1.05, -0.16, -0.239, 0.891,
        0.856, -0.214, 0.491, 0.598, -0.01, -0.116, 0.133, 0.817, 1.727, 0.088, 2.301, 0.36,
    ],
    [
        1.458, 0.977, 0.914, 1.591, -0.648, -0.25, 0.297, 0.001, -0.492, 1.159, -0.501, -0.316,
        1.221, 1.69, 0.033, 0.24, 0.982, -0.016, -0.198, 0.027, 1.032, 1.173, 0.128, 2.361, 0.23,
    ],
    [
        1.619, 0.499, 1.186, 1.459, -0.717, -0.373, -0.153, -0.138, -0.445, 1.194, -0.393, -0.171,
        1.077, 1.314, 0.028, 0.458, 1., -0.997, 0.018, 0.187, 1.05, 1.732, 0.066, 1.822, 0.365,
    ],
];

fn swings(i: usize, heft: f32) -> [f32; FULL] {
    figures([&SWINGS, &heavy::SWINGS], i, heft)
}

/// Two arms that lie on either side of him, or fold different ways, have
/// nothing useful between them.
fn apart(i: usize, heft: f32) -> bool {
    let (a, b) = (swings(i, heft), swings(i + 1, heft));
    (0..7).map(|k| (b[k] - a[k]).powi(2)).sum::<f32>() > 0.9 * 0.9
}

/// Where he has to choose between two such arms, he also cuts more along
/// the line that suits the one he takes.
fn settle(line: Line) -> Vec2 {
    let (i, t) = row(line.dir);
    if line.wind <= 0. || !apart(i, line.heft) {
        return line.dir;
    }
    let near = t.round();
    let t = near + (t - near) * (1. - 0.6 * line.wind);
    Vec2::from_angle((i as f32 + t) * std::f32::consts::TAU / 16.)
}

fn swing(line: Line) -> Swing {
    let (i, t) = row(line.dir);
    let t = if apart(i, line.heft) { t.round() } else { t };
    let v = between(swings(i, line.heft), swings(i + 1, line.heft), t);
    Swing {
        arc: Arc {
            drawn: std::array::from_fn(|k| v[k]),
            reach: Vec3::new(v[7], v[8], v[9]),
            end: Vec3::new(v[10], v[11], v[12]),
            past: v[13],
            lay: v[14],
        },
        time: v[15],
        turn: [v[16], v[17]],
        lean: [v[18], v[19]],
        lead: v[20],
        late: v[21],
        wrist: v[22],
        after: v[23],
        step: v[24],
    }
}

/// Something between a quick cut and a full swing.
fn mix(a: f32, b: f32, wind: f32) -> f32 {
    a + (b - a) * wind
}

fn drawn(line: Line) -> [f32; 7] {
    let quick = arc(line).drawn;
    if line.wind <= 0. {
        return quick;
    }
    let full = swing(line).arc.drawn;
    std::array::from_fn(|k| mix(quick[k], full[k], line.wind))
}

/// How far he can wind up. For a cut from his left the arm lies across his
/// own chest and comes little more than half as far.
fn room(dir: Vec2) -> f32 {
    1. - 0.45 * ease((dir.x - 0.5) / 0.45)
}

/// How far this arm has come from a quick cut to a full swing.
fn wound(line: Line, arm: [f32; 7]) -> f32 {
    let (quick, full) = (arc(line).drawn, swing(line).arc.drawn);
    let (mut along, mut whole) = (0., 0.);
    for k in 0..7 {
        let way = full[k] - quick[k];
        along += (arm[k] - quick[k]) * way;
        whole += way * way;
    }
    (along / whole.max(1e-4)).clamp(0., 1.)
}

/// How far the whole cut turns about the shoulder, to his left and up, so
/// that the blade meets what he aims at where it points straight ahead.
fn toward(line: Line, aim: Option<Vec3>) -> Vec2 {
    let Some(aim) = aim else {
        return Vec2::ZERO;
    };
    let mut hand = arc(line).reach;
    if line.wind > 0. {
        hand = hand.lerp(swing(line).arc.reach, line.wind);
    }
    let (at, own) = (aim - SHOULDER, hand - SHOULDER);
    let far = at.truncate().length().max(0.5);
    let aside = at.x.atan2(-at.y) - own.x.atan2(far);
    let up = at.z.atan2(far) - own.z.atan2(far);
    Vec2::new(aside.clamp(-ASIDE, ASIDE), up.clamp(-DOWN, UP))
}

/// How much of that turn he has made. The drawn arm knows nothing of it,
/// and he comes out of a low cut the usual way.
fn turned(t: f32) -> f32 {
    ease(t / 0.36) * (1. - 0.7 * ease((t - 0.62) / 0.34))
}

/// How the body goes along with a cut. The hips lead.
fn body(line: Line, t: f32) -> Guard {
    let Line { dir, wind, .. } = line;
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let swing = 2. * ease((t + 0.045) / 0.94) - 1.;
    let arm = ease(t / 0.96);
    let vertical = axis.z.abs();
    let weight = ease(t / 0.66);
    let quick = Guard {
        turn: 0.16 + 0.58 * axis.x * swing + 0.17 * vertical * swing,
        lean: 0.035 + 0.12 * ease(t / 0.70) - 0.10 * axis.z * swing,
        bank: axis.x * swing * 0.106 - vertical * 0.035,
        brace: 0.76 + 0.96 * arm * (1. - arm),
        hips: Vec3::new(
            0.025 * axis.x * swing,
            0.04 - 0.14 * weight,
            -0.012 - 0.022 * weight,
        ),
        ..Guard::READY
    };
    if wind <= 0. {
        return quick;
    }
    let full = self::swing(line);
    let turned = ease((t + 0.03) / full.lead);
    let leant = ease(t / 0.70);
    let whole = Guard {
        turn: mix(full.turn[0], full.turn[1], turned),
        lean: mix(full.lean[0], full.lean[1], leant),
        bank: 1.6 * quick.bank,
        brace: 1.,
        drive: 1.,
        hips: Vec3::new(
            0.05 * axis.x * (2. * turned - 1.),
            full.step * (0.3 - weight),
            -0.02 - 0.035 * weight,
        ),
        ..quick
    };
    quick.blend(whole, wind)
}

/// From where the arm was drawn back to, the shoulder brings the hand
/// through and the wrist brings the blade round last. Sweep the actual
/// blade returned by the arm, never this arc.
fn path(line: Line, from: Guard, aim: Option<Vec3>, t: f32) -> Guard {
    let Line { dir, wind, .. } = line;
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let side = axis.cross(Vec3::Y);
    let mut cut = arc(line);
    let (mut late, mut set) = (1., 0.10);
    if wind > 0. {
        let full = swing(line);
        cut.reach = cut.reach.lerp(full.arc.reach, wind);
        cut.end = cut.end.lerp(full.arc.end, wind);
        cut.past = mix(cut.past, full.arc.past, wind);
        cut.lay = mix(cut.lay, full.arc.lay, wind);
        late = mix(late, full.late, wind);
        set = mix(set, full.wrist, wind);
    }
    let arm = ease((t / 0.96).max(0.).powf(late));
    let wrist = ease((t - set) / (0.96 - set));
    // How far the blade is turned back and out of the plane of the cut. It
    // may hang down behind him.
    let back = (-axis.dot(from.blade)).atan2(-from.blade.y);
    let back = if back < -std::f32::consts::FRAC_PI_2 {
        back + std::f32::consts::TAU
    } else {
        back
    };
    let out = side.dot(from.blade).clamp(-0.96, 0.96);
    let out = out / (1. - out * out).sqrt();
    let (sin, cos) = (wrist * (back + cut.past) - back).sin_cos();
    let lay = out + (cut.lay - out) * wrist;
    let bend = cut.reach * 2. - (from.grip + cut.end) * 0.5;
    let left = 1. - arm;
    let grip = from.grip * (left * left) + bend * (2. * arm * left) + cut.end * (arm * arm);
    let by = toward(line, aim) * turned(t);
    let turn = Quat::from_rotation_z(by.x) * Quat::from_rotation_x(-by.y);
    Guard {
        grip: SHOULDER + turn * (grip - SHOULDER),
        blade: turn * (Vec3::NEG_Y * cos + axis * sin + side * lay).normalize(),
        edge: turn * (axis * cos + Vec3::Y * sin),
        cut: true,
        ..body(line, t)
    }
}

/// Upright before the shoulder. At arm's length a level point would foul
/// the other blade or rest on his chest, and every cut starts from here.
const CLOSE: Guard = Guard {
    grip: Vec3::new(-0.345, -0.262, 1.292),
    blade: Vec3::new(0.045, -0.262, 0.964),
    edge: Vec3::new(0.09, -0.961, -0.265),
    turn: 0.160,
    lean: 0.050,
    bank: 0.,
    brace: 0.22,
    drive: 0.,
    hips: Vec3::ZERO,
    ease: 0.,
    joints: None,
    cut: false,
};

const COVER: Guard = Guard {
    grip: Vec3::new(-0.30, -0.442, 1.142),
    blade: Vec3::new(0.733, -0.193, 0.652),
    edge: Vec3::NEG_Y,
    turn: 0.235,
    lean: -0.059,
    bank: -0.065,
    brace: 1.,
    drive: 0.,
    hips: Vec3::ZERO,
    ease: 0.,
    joints: None,
    cut: false,
};

/// The sword of a man who does not fight. His arm hangs, and the blade
/// points ahead of him and down on a straight wrist, clear of his leg and of
/// the ground.
pub(super) const CARRY: Guard = Guard {
    grip: Vec3::new(-0.300, -0.026, 0.758),
    blade: Vec3::new(-0.150, -0.860, -0.487),
    edge: Vec3::new(-0.098, -0.477, 0.873),
    turn: 0.,
    lean: 0.,
    bank: 0.,
    brace: 0.,
    drive: 0.,
    hips: Vec3::ZERO,
    ease: 1.,
    joints: Some([-0.12, 0.17, 0.06, 0.13, -0.02, -0.05, 0.13]),
    cut: false,
};
/// How fast it sinks to that and comes up again, each second.
const SINK: f32 = 1.9;
const RAISE: f32 = 4.5;

/// Guards against a cut from the left, then every 45 degrees over the head
/// to the right and back underneath, as the arm by its joints and how far
/// the body turns. A search over simulated blows between the fitted men
/// found where each one stops the cut on an easy wrist. They are not taken
/// from a fight book.
const WARDS: [[f32; 8]; 8] = [
    [0.546, 0.179, 1.083, 0.898, 0.953, -0.444, 0.198, 0.254],
    [0.217, 0.807, -0.417, 1.788, -1.167, -0.265, -0.027, 0.532],
    [1.188, 0.236, 0.864, 0.896, -1.192, -0.382, 0.034, -0.099],
    [0.071, 0.973, 0.802, 0.562, 0.993, -0.099, 0.145, 0.448],
    [0.051, 0.46, 1.014, 0.998, 0.847, -0.115, -0.005, 0.122],
    [0.047, 0.212, 1.26, 0.344, 0.961, -0.276, 0.306, 0.302],
    [0.497, 0.444, 1.199, 0.511, 1.132, -0.116, 0.157, 0.461],
    [0.171, 0.179, 1.238, 0.127, -0.013, -0.457, 0.201, 0.594],
];

fn ward(side: f32) -> Guard {
    let turns = side.rem_euclid(std::f32::consts::TAU) / std::f32::consts::FRAC_PI_4;
    let i = turns as usize;
    let v = between(WARDS[i % 8], WARDS[(i + 1) % 8], turns.fract());
    Guard {
        joints: Some(std::array::from_fn(|k| v[k])),
        turn: v[7],
        ..COVER
    }
}

impl Stroke {
    /// He lets his sword hang, and is as tired as he was.
    pub fn lowered(fatigue: f32) -> Self {
        Self {
            peace: true,
            sunk: 1.,
            fatigue,
            ..Self::default()
        }
    }

    pub fn ready(&self) -> bool {
        !self.busy() && !self.guard && self.fatigue <= 0.92
    }

    pub fn begin(&mut self) -> bool {
        if !self.ready() {
            return false;
        }
        self.drag = Some(Vec2::ZERO);
        self.held = 0.;
        true
    }

    /// The button goes down or up. While it is down he draws as soon as he
    /// can, and again after something has stopped him. If he could not even
    /// begin before it went up he does it a little later.
    pub fn press(&mut self, down: bool) {
        if down {
            self.asked = Some(Vec2::ZERO);
            self.begin();
        } else if let Some(pull) = self.asked.take() {
            if self.drag.is_some() {
                self.release();
            } else {
                self.minds = Some((pull, MINDS));
            }
        }
    }

    /// Where he draws the sword to for this pull of the mouse.
    fn meant(&self, pull: Vec2) -> Vec2 {
        if pull.length() < SLIGHT {
            EASY[self.easy % EASY.len()] * DRAWN
        } else {
            pull
        }
    }

    pub fn pressed(&self) -> bool {
        self.asked.is_some()
    }

    pub fn drag(&mut self, movement: Vec2) -> bool {
        let taken = self.asked.is_some() || self.drag.is_some();
        if movement.is_finite() {
            for pull in [&mut self.asked, &mut self.drag].into_iter().flatten() {
                *pull = (*pull + movement).clamp_length_max(900.);
            }
        }
        taken
    }

    /// Aim every later cut at this place, given in the frame of a guard.
    pub fn aim_at(&mut self, at: Option<Vec3>) {
        self.aim = at;
    }

    /// The way that the blade will go, on his own screen, and how far he has
    /// wound up. Nothing while he does not strike.
    pub fn drawn_for(&self) -> (Vec2, f32) {
        if let Some(cut) = &self.action {
            return (cut.direction, cut.wind);
        }
        if self.drag.is_some() {
            (Vec2::from_angle(self.last_angle), self.wind)
        } else {
            (Vec2::ZERO, 0.)
        }
    }

    pub fn release(&mut self) {
        self.queued = self.drag.take().map(|pull| self.meant(pull));
        self.comes = 0.;
    }

    /// He cannot reach the man he means from here.
    pub fn too_far(&mut self, far: bool) {
        self.far = far;
    }

    pub fn cover(&mut self, active: bool) {
        self.guard = active;
        if active {
            (self.drag, self.queued, self.minds) = (None, None, None);
            // The button that is still down means nothing any more.
            self.asked = None;
        }
    }

    /// The way his blade will travel, on his own screen, once the other man
    /// can read it from the drawn arm.
    pub fn line(&self) -> Option<Vec2> {
        if let Some(cut) = &self.action {
            return (cut.phase() < 0.85).then_some(cut.direction);
        }
        let drawn = self.meant(self.drag.or(self.queued)?);
        (self.load > 0.25).then(|| -drawn.normalize())
    }

    /// Turn the guard to meet a cut along `line`. A cut starts opposite to
    /// where it goes, and his right is this man's left.
    pub fn watch(&mut self, line: Option<Vec2>, dt: f32) {
        let Some(line) = line else {
            self.sure = (self.sure - 1.8 * dt).max(0.);
            return;
        };
        let goal = (-line.y).atan2(-line.x);
        if self.sure <= 0. || self.cover <= 0. {
            self.side = goal;
        }
        // A cut from elsewhere needs another guard, not all those between.
        let delta = Vec2::from_angle(self.side).angle_to(Vec2::from_angle(goal));
        self.side += if delta.abs() > 0.5 {
            delta
        } else {
            delta.clamp(-11. * dt, 11. * dt)
        };
        self.sure = (self.sure + 6. * dt).min(1.);
    }

    pub fn cancel_input(&mut self) {
        self.guard = false;
        self.asked = None;
        (self.drag, self.queued, self.minds) = (None, None, None);
    }

    /// Raise the point as the other man comes within `gap` metres.
    pub fn measure(&mut self, gap: f32, dt: f32) {
        let goal = 1. - ease((gap - 1.34) / 0.42);
        self.close += (goal - self.close).clamp(-2.6 * dt, 2.6 * dt);
    }

    /// At peace he lets the sword sink. He takes his guard up again before
    /// he does anything with it.
    pub fn lower(&mut self, peace: bool, dt: f32) {
        self.peace = peace && !self.in_use();
        let goal = f32::from(u8::from(self.peace));
        let step = if self.peace { SINK } else { RAISE } * dt;
        self.sunk = if dt == 0. {
            goal
        } else {
            self.sunk + (goal - self.sunk).clamp(-step, step)
        };
    }

    /// He neither strikes nor covers himself, and nobody threatens him.
    pub fn at_peace(&self) -> bool {
        self.peace
    }

    /// The sword hangs as at peace.
    pub fn sunk(&self) -> bool {
        self.sunk >= 1.
    }

    /// The ground under the point is so much higher than under his feet. He
    /// bends his elbow to carry it clear, and at `dt` zero has done so.
    pub fn climb(&mut self, rise: f32, dt: f32) {
        let goal = (1.3 * rise - 0.04).clamp(0., 0.6);
        let step = if dt == 0. { 1. } else { 2.4 * dt };
        self.climb += (goal - self.climb).clamp(-step, step);
    }

    fn rest(&self) -> Guard {
        let guard = Guard::READY.blend(CLOSE, ease(self.close));
        if self.sunk > 0. {
            guard.blend(CARRY, ease(self.sunk))
        } else {
            guard
        }
    }

    /// He strikes, covers himself or means to.
    pub fn in_use(&self) -> bool {
        self.guard || self.asked.is_some() || self.drag.is_some() || self.busy()
    }

    pub fn aiming(&self) -> bool {
        self.drag.is_some()
    }
    pub fn busy(&self) -> bool {
        self.action.is_some() || self.recovery.is_some() || self.queued.is_some()
    }
    /// He hurries to strike and to cover himself. Bringing the blade home
    /// as fast as he can would fling it round behind his head.
    pub fn haste(&self) -> f32 {
        let strikes = self.action.is_some() || self.drag.is_some() || self.queued.is_some();
        let all = self.action.as_ref().map_or(0., |cut| cut.wind);
        if strikes || self.guard {
            1. + ALL * all
        } else {
            0.65
        }
    }
    pub fn attacking(&self) -> bool {
        self.action.is_some()
    }
    /// He has let go, and the blade has not yet passed what it is meant for.
    pub fn goes_in(&self) -> bool {
        self.queued.is_some() || self.action.as_ref().is_some_and(|cut| cut.phase() < 0.5)
    }

    /// The arm is drawn back and the blade on its way.
    #[cfg(test)]
    pub fn swinging(&self) -> bool {
        (self.action.as_ref()).is_some_and(|cut| cut.from.is_some())
    }
    pub fn interrupt(&mut self, from: Guard, seconds: f32) {
        self.give_up(from, Vec3::ZERO, seconds);
    }

    /// Give up the stroke and move the grip along `out` before recovering.
    pub fn withdraw(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.give_up(from, out, seconds);
    }

    fn give_up(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.action = None;
        self.recovery = Some(Recovery {
            from,
            out,
            elapsed: 0.,
            duration: seconds,
            own: false,
        });
        self.load = 0.;
        self.wind = 0.;
        self.draw = None;
        self.cover = 0.;
        self.drag = None;
        self.queued = None;
        self.easy = 0;
    }

    /// The pose to reach for next. It may jump. The arm follows as it can.
    /// `able` is the share of his strength that he has, and `make` the sword
    /// in his hand.
    pub fn advance(&mut self, dt: f32, able: f32, make: &Make, arm: Reached) -> Sample {
        let mut started = false;
        let heft = make.heft();
        let rest = self.rest();
        // One stroke ends where the next begins. Nobody brings the sword home
        // between them, or before he covers himself.
        let goes_on = self.asked.is_some() || self.minds.is_some() || self.guard;
        if goes_on && self.recovery.as_ref().is_some_and(|home| home.own) {
            self.recovery = None;
        }
        if self.drag.is_none()
            && let Some(pull) = self.asked
            && self.begin()
        {
            self.drag = Some(pull);
        }
        self.rested += dt;
        if self.rested > REST {
            self.easy = 0;
        }
        if let Some((pull, left)) = self.minds {
            self.minds = (left > dt).then_some((pull, left - dt));
            if self.asked.is_none() && self.begin() {
                (self.drag, self.minds) = (Some(pull), None);
                self.release();
            }
        }
        self.fatigue = (self.fatigue - dt * if self.busy() { 0.095 } else { 0.27 }).max(0.);
        if let Some(recovery) = &mut self.recovery {
            recovery.elapsed += dt;
            let pose = recovery.pose(rest);
            if recovery.elapsed >= recovery.duration {
                self.recovery = None;
            }
            return Sample {
                pose,
                started,
                effort: 0.,
                covering: false,
            };
        }
        let intent = self.drag.or(self.queued).map(|pull| self.meant(pull));
        if let Some(offset) = intent {
            self.held += dt;
            let way = -offset;
            let delta = Vec2::from_angle(self.last_angle).angle_to(way);
            self.last_angle = if self.load < 0.04 {
                way.to_angle()
            } else {
                self.last_angle + delta.clamp(-dt * 15., dt * 15.)
            };
        }
        if let Some(offset) = self.drag
            && self.load > 0.4
        {
            let share = |x: f32, [from, to]: [f32; 2]| (x - from) / (to - from);
            let mut far = share(offset.length(), WOUND);
            if self.asked.is_some() {
                far = far.max(share(self.held, HELD));
            }
            let goal = far.clamp(0., room(Vec2::from_angle(self.last_angle)));
            // The same force brings a heavier blade back more slowly.
            let step = WINDING / make.swing().sqrt() * dt;
            self.wind += (goal - self.wind).clamp(-step, step);
        }
        let comes = self.queued.is_some() && self.far && self.comes < COMES;
        if comes {
            self.comes += dt;
        } else if let Some(offset) = self.queued.take() {
            self.easy += 1;
            self.rested = 0.;
            // A wound-up arm swings along the line that it was drawn for.
            let direction = if self.wind > 0. {
                Vec2::from_angle(self.last_angle)
            } else {
                -offset.normalize()
            };
            // He swings from as far back as his arm has come. Hardly drawn
            // back at all, it is still a quick cut.
            let mut line = Line {
                dir: direction,
                wind: self.wind,
                heft,
            };
            let most = room(direction);
            let far = self.wind.min(wound(line, arm.angle)) / most;
            let wind = most * ((far - EARLY) / (1. - EARLY)).max(0.);
            self.wind = wind;
            line.wind = wind;
            line.dir = settle(line);
            let draw = (offset.length() / DRAWN).min(1.);
            let strength = 0.49 + 0.30 * draw + 0.21 * ease(self.held / 0.34);
            let able = able * (1. - 0.38 * self.fatigue);
            let (mut duration, mut after) = ((0.564 - 0.139 * strength) * make.slow(), 1.);
            if wind > 0. {
                let full = swing(line);
                duration = mix(duration, full.time, wind);
                after = mix(1., full.after, wind);
            }
            self.fatigue = (self.fatigue + strength * (0.24 + 0.20 * wind)).min(1.);
            self.action = Some(Cut {
                elapsed: 0.,
                duration: duration * longer(able),
                effort: strength * (1. + 0.6 * wind) * able,
                direction: line.dir,
                wind,
                after,
                // A heavier blade also takes longer to come to rest behind him.
                pause: (0.3 * wind).min(0.12) + 0.1 * (1. - make.swing().recip()).max(0.),
                from: None,
                aim: None,
            });
        }

        let preparing = intent.is_some() || self.action.is_some();
        if !preparing {
            self.draw = None;
            self.load = (self.load - dt * 4.2).max(0.);
            self.wind = 0.;
        } else if self.action.as_ref().is_some_and(|cut| cut.from.is_some()) {
            self.load = (self.load + dt * 4.).min(1.);
        } else if let Some(far) = &mut self.draw {
            // He is as far drawn back as his arm has come.
            *far = far.max(arm.left);
            let done = 1. - arm.left / far.max(0.05);
            self.load = self.load.max(done.min(self.load + dt * 6.));
        } else {
            self.draw = Some(0.);
        }
        self.cover =
            (self.cover + dt * if self.guard && !preparing { 4.6 } else { -4.6 }).clamp(0., 1.);
        let ward = if self.sure > 0. {
            let ward = ward(self.side);
            ward.on(COVER.blend(ward, ease(self.sure)))
        } else {
            COVER
        };
        let hands = if self.guard {
            ward
        } else if self.peace {
            let mut carry = Guard {
                joints: CARRY.joints,
                ..rest
            };
            if let Some(arm) = &mut carry.joints {
                arm[3] += self.climb;
            }
            carry
        } else {
            rest
        };
        let mut sample = Sample {
            pose: hands.on(rest.blend(ward, ease(self.cover))),
            effort: 0.,
            started,
            covering: self.cover >= 0.75,
        };
        let mut dir = Vec2::from_angle(self.last_angle);
        let mut wind = self.wind;
        let mut phase = 0.;
        let mut from = None;
        let mut aim = None;
        if let Some(cut) = self.action.as_mut() {
            dir = cut.direction;
            wind = cut.wind;
            if cut.from.is_none() && self.load > 0.90 {
                cut.pause -= dt;
                if cut.pause < 0. || arm.speed < 2. {
                    cut.from = Some(arm.pose);
                    cut.aim = self.aim;
                }
            }
            from = cut.from;
            aim = cut.aim;
            if from.is_some() {
                let old = cut.phase();
                cut.go_on(dt);
                phase = cut.phase().clamp(0., 1.);
                started = old < 0.10 && phase >= 0.10;
            }
            sample.started = started;
            if (0.15..0.98).contains(&phase) {
                sample.effort = cut.effort;
            }
        }
        if self.load > 0. || preparing {
            let line = Line { dir, wind, heft };
            let mut trunk = sample.pose.blend(body(line, phase), self.load);
            // He bends down to a low mark.
            let low = (-toward(line, aim).y).max(0.) * turned(phase);
            trunk.lean += 0.35 * low;
            trunk.hips.z -= 0.08 * low;
            if wind > 0. {
                // The shoulder rises with the hand.
                trunk.grip = trunk.grip.lerp(arm.pose.grip, wind);
            }
            sample.pose = match from {
                Some(from) => path(line, from, aim, phase),
                None if preparing => Guard {
                    joints: Some(drawn(line)),
                    ..trunk
                },
                None => sample.pose,
            }
            .on(trunk);
        }
        if phase >= 1. {
            let next = self.easy;
            self.interrupt(
                sample.pose,
                HOME[0] + HOME[1] * wind,
            );
            self.easy = next;
            if let Some(home) = &mut self.recovery {
                home.own = true;
            }
        }
        sample
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn still() -> Reached {
        Reached::default()
    }

    /// The button goes down and up again within a few steps, and the hand
    /// hardly moves. Returns which way every cut of the next seconds goes.
    fn clicks(stroke: &mut Stroke, at: &[usize], steps: usize) -> Vec<Vec2> {
        let mut ways = vec![];
        for i in 0..steps {
            if at.contains(&i) {
                stroke.press(true);
                stroke.drag(Vec2::new(4., -6.));
            }
            if at.contains(&i.wrapping_sub(8)) {
                stroke.press(false);
            }
            let sample = stroke.advance(1. / 120., 1., Default::default(), still());
            if sample.started {
                ways.push(stroke.action.as_ref().unwrap().direction);
            }
        }
        ways
    }

    #[test]
    fn a_plain_click_is_a_quick_cut() {
        let mut stroke = Stroke::default();
        let ways = clicks(&mut stroke, &[0], 140);
        // From over his right shoulder down to the left.
        assert!(ways.len() == 1 && ways[0].x < -0.5 && ways[0].y < -0.5);
        assert!(!stroke.busy());
        // Not even a frame lies between the button's two ways.
        let mut stroke = Stroke::default();
        stroke.press(true);
        stroke.press(false);
        assert_eq!(clicks(&mut stroke, &[], 140).len(), 1);
        // The other button takes it back.
        let mut stroke = Stroke::default();
        stroke.press(true);
        stroke.cover(true);
        stroke.press(false);
        stroke.cover(false);
        assert!(clicks(&mut stroke, &[], 140).is_empty());
    }

    /// Whoever clicks on and on strikes from another side each time, and no
    /// click that came a little early is lost.
    #[test]
    fn click_after_click_strikes_from_all_sides() {
        let mut stroke = Stroke::default();
        let ways = clicks(&mut stroke, &[0, 84, 168, 252], 460);
        assert_eq!(ways.len(), 4, "{ways:?}");
        for two in ways.windows(2) {
            assert!(two[0].distance(two[1]) > 0.5, "{ways:?}");
        }
        // After a rest he begins again with the first.
        let again = clicks(&mut stroke, &[230], 420);
        assert!(again.len() == 1 && again[0].distance(ways[0]) < 0.01);
    }

    /// The mouse decides from where he strikes, and holding the button how
    /// hard.
    #[test]
    fn holding_winds_up_and_a_pull_gives_the_way() {
        let swing = |pull: Vec2, steps: usize| {
            let mut stroke = Stroke::default();
            stroke.press(true);
            for i in 0..steps + 60 {
                if i < 10 {
                    stroke.drag(pull / 10.);
                }
                if i == steps {
                    stroke.press(false);
                }
                // An arm that comes as far as it is meant to.
                let line = Line {
                    dir: Vec2::from_angle(stroke.last_angle),
                    wind: stroke.wind,
                    heft: 0.,
                };
                let arm = Reached {
                    angle: drawn(line),
                    ..still()
                };
                stroke.advance(1. / 120., 1., Default::default(), arm);
                if let Some(cut) = &stroke.action {
                    return (cut.direction, cut.wind);
                }
            }
            panic!("no cut")
        };
        assert!(swing(Vec2::ZERO, 12).1 <= 0.);
        assert!(swing(Vec2::ZERO, 110).1 > 0.9);
        let (way, wind) = swing(Vec2::new(120., 0.), 14);
        assert!(way.x < -0.9 && wind <= 0.);
        let (way, wind) = swing(Vec2::new(0., 120.), 110);
        assert!(way.y < -0.9 && wind > 0.9);
    }

    #[test]
    fn short_gestures_survive_one_refresh() {
        let mut stroke = Stroke::default();
        assert!(stroke.begin());
        stroke.drag(Vec2::new(28., -48.));
        stroke.release();
        assert!(stroke.busy());
        let samples: Vec<_> = (0..140)
            .map(|_| stroke.advance(1. / 120., 1., Default::default(), still()))
            .collect();
        assert_eq!(samples.iter().filter(|p| p.started).count(), 1);
        assert!(samples.iter().any(|s| s.effort > 0.4));
        assert!(!stroke.busy());
    }

    #[test]
    fn angle_is_continuous_both_sides_of_a_diagonal() {
        for i in 0..360 {
            let a = (i as f32).to_radians();
            let b = a + 0.001;
            for heft in [0., 0.5, 1.] {
                let [x, y] = [a, b].map(|angle| {
                    let line = Line {
                        dir: Vec2::from_angle(angle),
                        wind: 0.,
                        heft,
                    };
                    path(line, Guard::READY, None, 0.20)
                });
                assert!(x.grip.distance(y.grip) < 0.002);
                assert!(x.blade.distance(y.blade) < 0.002);
            }
        }
    }
}
