//! Mouse intent is continuous. No nearest compass point, scripted target
//! contact, or minimum damage on a click. While the button is held the sword
//! follows the mouse, and it cuts back the other way once he lets go. A
//! longer pull winds up his whole body. Angles use screen right and up.
use crate::people::Guard;
use glam::{Quat, Vec2, Vec3};

fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// Counts of the mouse that draw the arm back for a quick cut. Between the
/// other two he winds up for a swing with all he has.
const DRAWN: f32 = 133.;
const WOUND: [f32; 2] = [180., 420.];
/// What he spends in a full swing beyond the effort of a quick cut.
const ALL: f32 = 0.25;
/// How much of that he winds up each second.
const WINDING: f32 = 3.2;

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
    held: f32,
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

fn arc(dir: Vec2) -> Arc {
    let (i, t) = row(dir);
    let v = between(CUTS[i], CUTS[(i + 1) % 16], t);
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
}

const FULL: usize = 24;
/// Full swings in the same directions, in the order of the fields above: the
/// arm wound up behind him, the reach, the end, the turn past straight ahead
/// and the lay, then the rest. The same search found them, and it kept the
/// point off the ground where a swing meets nobody.
const SWINGS: [[f32; FULL]; 16] = [
    [
        1.295, 0.31, 1.28, 1.328, -0.753, -0.253, 0.185, -0.139, -0.519, 1.283, -0.464, -0.382,
        1.118, 1.446, 0.087, 0.482, 0.972, -0.696, 0.057, 0.208, 0.783, 1.421, 0.178, 1.537,
    ],
    [
        1.203, 0.295, 1.202, 1.054, -0.619, -0.308, 0.12, -0.091, -0.457, 1.414, -0.55, -0.389,
        1.234, 1.301, 0.262, 0.53, 0.989, -0.695, 0.146, 0.23, 0.761, 1.613, 0.261, 1.,
    ],
    [
        0.861, 0.446, 0.823, 0.815, -1.011, -0.356, -0.031, -0.067, -0.461, 1.384, -0.538, -0.346,
        1.219, 1.679, 0.137, 0.462, 1., -0.488, 0.091, 0.18, 0.785, 1.373, 0.229, 1.303,
    ],
    [
        0.419, 0.438, 1.27, 0.777, -0.586, -0.248, -0.066, 0.003, -0.591, 1.448, -0.55, -0.56,
        1.513, 2.006, -0.009, 0.424, 0.707, 0.238, 0.143, 0.169, 0.762, 0.854, 0.08, 1.651,
    ],
    [
        0.275, 0.298, 1.28, 0.544, -0.545, -0.18, -0.052, 0.038, -0.575, 1.43, -0.521, -0.507,
        1.622, 2.192, -0.051, 0.433, 0.71, 0.308, 0.107, 0.011, 0.811, 0.827, 0.058, 1.872,
    ],
    [
        0.159, 0.288, -0.616, 0.281, 0.993, -0.36, 0.046, -0.248, -0.465, 1.267, 0.33, -0.472,
        1.592, 1.337, -0.392, 0.566, -0.984, 0.683, -0.006, -0.039, 0.819, 1.243, 0.17, 1.17,
    ],
    [
        0.684, 0.206, -1.083, 0.809, 0.707, -0.319, 0.032, 0.1, -0.692, 1.294, 0.373, -0.445,
        1.472, 1.915, -0.062, 0.463, -0.639, 0.966, 0.028, -0.018, 0.863, 0.833, 0.081, 1.956,
    ],
    [
        0.845, 0.604, -0.542, 0.787, 1.149, -0.339, 0.146, -0.098, -0.557, 1.307, 0.366, -0.398,
        0.947, 1.942, 0.194, 0.42, -0.777, 0.691, 0.163, 0.242, 0.809, 0.944, 0.05, 1.473,
    ],
    [
        1.158, 0.481, -0.542, 1.15, 1.081, -0.414, -0.062, -0.048, -0.574, 1.308, 0.342, -0.403,
        0.893, 2.007, -0.024, 0.451, -0.517, 0.583, 0.072, 0.157, 0.815, 1.189, 0.081, 1.243,
    ],
    [
        1.049, 0.597, -0.444, 1.045, 0.837, -0.362, 0.048, -0.091, -0.537, 1.306, 0.254, -0.386,
        0.968, 2.051, -0.044, 0.421, -0.567, 0.589, 0.158, 0.253, 0.842, 1.032, 0.05, 1.093,
    ],
    [
        1.343, 0.512, -0.447, 1.277, 0.552, -0.358, -0.024, -0.087, -0.655, 1.274, 0.275, -0.296,
        1.006, 2.038, -0.015, 0.456, -0.521, 0.605, 0.208, 0.238, 0.839, 1.132, 0.069, 1.,
    ],
    [
        1.421, 0.549, -0.338, 1.276, 0.446, -0.428, 0.133, -0.132, -0.625, 1.293, 0.334, -0.339,
        0.968, 1.76, -0.272, 0.42, -0.279, 0.634, 0.019, 0.168, 0.882, 1.112, 0.05, 1.614,
    ],
    [
        1.84, 0.485, 0.632, 1.099, -0.548, -0.46, 0.151, -0.086, -0.658, 1.144, -0.432, -0.392,
        0.72, 0.984, -0.5, 0.433, 0.236, 0.35, -0.077, 0.289, 0.886, 1.189, 0.05, 1.853,
    ],
    [
        1.488, 0.454, 0.494, 1.575, -0.541, -0.45, 0.165, -0.178, -0.582, 1.112, -0.358, -0.172,
        0.805, 1.084, -0.15, 0.501, 0.296, -0.087, -0.07, 0.151, 0.821, 1.437, 0.05, 1.761,
    ],
    [
        1.093, 0.628, 0.695, 1.573, -0.697, -0.379, -0.058, -0.067, -0.462, 1.214, -0.501, -0.117,
        1.018, 1.078, 0.145, 0.447, 0.896, -0.268, -0.22, 0.226, 0.893, 1.522, 0.133, 1.912,
    ],
    [
        1.182, 0.36, 0.578, 1.263, -1.163, -0.332, -0.088, -0.187, -0.49, 1.219, -0.332, -0.149,
        0.876, 1.29, 0.129, 0.42, 0.94, -0.656, 0.047, 0.212, 0.697, 1.514, 0.078, 1.675,
    ],
];

/// Two arms that lie on either side of him, or fold different ways, have
/// nothing useful between them.
fn apart(i: usize) -> bool {
    let (a, b) = (SWINGS[i], SWINGS[(i + 1) % 16]);
    (0..7).map(|k| (b[k] - a[k]).powi(2)).sum::<f32>() > 0.9 * 0.9
}

/// Where he has to choose between two such arms, he also cuts more along
/// the line that suits the one he takes.
fn settle(dir: Vec2, wind: f32) -> Vec2 {
    let (i, t) = row(dir);
    if wind <= 0. || !apart(i) {
        return dir;
    }
    let near = t.round();
    let t = near + (t - near) * (1. - 0.6 * wind);
    Vec2::from_angle((i as f32 + t) * std::f32::consts::TAU / 16.)
}

fn swing(dir: Vec2) -> Swing {
    let (i, t) = row(dir);
    let t = if apart(i) { t.round() } else { t };
    let v = between(SWINGS[i], SWINGS[(i + 1) % 16], t);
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
    }
}

/// Something between a quick cut and a full swing.
fn mix(a: f32, b: f32, wind: f32) -> f32 {
    a + (b - a) * wind
}

fn drawn(dir: Vec2, wind: f32) -> [f32; 7] {
    let quick = arc(dir).drawn;
    if wind <= 0. {
        return quick;
    }
    let full = swing(dir).arc.drawn;
    std::array::from_fn(|k| mix(quick[k], full[k], wind))
}

/// How far he can wind up. For a cut from his left the arm lies across his
/// own chest and comes little more than half as far.
fn room(dir: Vec2) -> f32 {
    1. - 0.45 * ease((dir.x - 0.5) / 0.45)
}

/// How far this arm has come from a quick cut to a full swing.
fn wound(dir: Vec2, arm: [f32; 7]) -> f32 {
    let (quick, full) = (arc(dir).drawn, swing(dir).arc.drawn);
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
fn toward(dir: Vec2, wind: f32, aim: Option<Vec3>) -> Vec2 {
    let Some(aim) = aim else {
        return Vec2::ZERO;
    };
    let mut hand = arc(dir).reach;
    if wind > 0. {
        hand = hand.lerp(swing(dir).arc.reach, wind);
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
fn body(dir: Vec2, wind: f32, t: f32) -> Guard {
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
    let full = self::swing(dir);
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
            0.08 - 0.27 * weight,
            -0.02 - 0.035 * weight,
        ),
        ..quick
    };
    quick.blend(whole, wind)
}

/// From where the arm was drawn back to, the shoulder brings the hand
/// through and the wrist brings the blade round last. Sweep the actual
/// blade returned by the arm, never this arc.
fn path(dir: Vec2, wind: f32, from: Guard, aim: Option<Vec3>, t: f32) -> Guard {
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let side = axis.cross(Vec3::Y);
    let mut cut = arc(dir);
    let (mut late, mut set) = (1., 0.10);
    if wind > 0. {
        let full = swing(dir);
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
    let by = toward(dir, wind, aim) * turned(t);
    let turn = Quat::from_rotation_z(by.x) * Quat::from_rotation_x(-by.y);
    Guard {
        grip: SHOULDER + turn * (grip - SHOULDER),
        blade: turn * (Vec3::NEG_Y * cos + axis * sin + side * lay).normalize(),
        edge: turn * (axis * cos + Vec3::Y * sin),
        cut: true,
        ..body(dir, wind, t)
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
    joints: None,
    cut: false,
};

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
    /// can, and again after something has stopped him.
    pub fn press(&mut self, down: bool) {
        if down {
            self.asked = Some(Vec2::ZERO);
            self.begin();
        } else {
            self.asked = None;
            self.release();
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
        let pulled = self.drag.is_some_and(|d| d.length_squared() > 400.);
        if pulled {
            (Vec2::from_angle(self.last_angle), self.wind)
        } else {
            (Vec2::ZERO, 0.)
        }
    }

    pub fn release(&mut self) {
        self.queued = self.drag.take().filter(|d| d.length_squared() >= 100.);
    }

    pub fn cover(&mut self, active: bool) {
        self.guard = active;
        if active {
            self.drag = None;
            self.queued = None;
        }
    }

    /// The way his blade will travel, on his own screen, once the other man
    /// can read it from the drawn arm.
    pub fn line(&self) -> Option<Vec2> {
        if let Some(cut) = &self.action {
            return (cut.phase() < 0.85).then_some(cut.direction);
        }
        let drawn = self.drag.or(self.queued)?;
        (drawn.length_squared() > 400. && self.load > 0.25).then(|| -drawn.normalize())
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
        self.drag = None;
        self.queued = None;
    }

    /// Raise the point as the other man comes within `gap` metres.
    pub fn measure(&mut self, gap: f32, dt: f32) {
        let goal = 1. - ease((gap - 1.34) / 0.42);
        self.close += (goal - self.close).clamp(-2.6 * dt, 2.6 * dt);
    }

    fn rest(&self) -> Guard {
        Guard::READY.blend(CLOSE, ease(self.close))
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
        });
        self.load = 0.;
        self.wind = 0.;
        self.draw = None;
        self.cover = 0.;
        self.drag = None;
        self.queued = None;
    }

    /// The pose to reach for next. It may jump. The arm follows as it can.
    /// `able` is the share of his strength that he has.
    pub fn advance(&mut self, dt: f32, able: f32, arm: Reached) -> Sample {
        let mut started = false;
        let rest = self.rest();
        if self.drag.is_none()
            && let Some(pull) = self.asked
            && self.begin()
        {
            self.drag = Some(pull);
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
        let intent = self.drag.or(self.queued);
        if let Some(offset) = intent {
            self.held += dt;
            if offset.length_squared() > 16. {
                let way = -offset;
                let goal = way.to_angle();
                let delta = Vec2::from_angle(self.last_angle).angle_to(way);
                self.last_angle = if self.load < 0.04 {
                    goal
                } else {
                    self.last_angle + delta.clamp(-dt * 15., dt * 15.)
                };
            }
        }
        if let Some(offset) = self.drag
            && self.load > 0.4
        {
            let far = (offset.length() - WOUND[0]) / (WOUND[1] - WOUND[0]);
            let goal = far.clamp(0., room(Vec2::from_angle(self.last_angle)));
            self.wind += (goal - self.wind).clamp(-WINDING * dt, WINDING * dt);
        }
        if let Some(offset) = self.queued.take() {
            // A wound-up arm swings along the line that it was drawn for.
            let direction = if self.wind > 0. {
                Vec2::from_angle(self.last_angle)
            } else {
                -offset.normalize()
            };
            // He swings from as far back as his arm has come.
            let wind = self.wind.min(wound(direction, arm.angle));
            self.wind = wind;
            let direction = settle(direction, wind);
            let draw = (offset.length() / DRAWN).min(1.);
            let strength = 0.49 + 0.30 * draw + 0.21 * ease(self.held / 0.34);
            let able = able * (1. - 0.38 * self.fatigue);
            let (mut duration, mut after) = (0.564 - 0.139 * strength, 1.);
            if wind > 0. {
                let full = swing(direction);
                duration = mix(duration, full.time, wind);
                after = mix(1., full.after, wind);
            }
            self.fatigue = (self.fatigue + strength * (0.24 + 0.20 * wind)).min(1.);
            self.action = Some(Cut {
                elapsed: 0.,
                duration: duration * longer(able),
                effort: strength * (1. + 0.6 * wind) * able,
                direction,
                wind,
                after,
                pause: (0.3 * wind).min(0.12),
                from: None,
                aim: None,
            });
        }

        let preparing = intent.is_some_and(|o| o.length_squared() > 16.) || self.action.is_some();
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
        let hands = if self.guard { ward } else { rest };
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
            let mut trunk = sample.pose.blend(body(dir, wind, phase), self.load);
            // He bends down to a low mark.
            let low = (-toward(dir, wind, aim).y).max(0.) * turned(phase);
            trunk.lean += 0.35 * low;
            trunk.hips.z -= 0.08 * low;
            if wind > 0. {
                // The shoulder rises with the hand.
                trunk.grip = trunk.grip.lerp(arm.pose.grip, wind);
            }
            sample.pose = match from {
                Some(from) => path(dir, wind, from, aim, phase),
                None if preparing => Guard {
                    joints: Some(drawn(dir, wind)),
                    ..trunk
                },
                None => sample.pose,
            }
            .on(trunk);
        }
        if phase >= 1. {
            self.interrupt(
                sample.pose,
                0.34 + 0.074 * self.action.as_ref().unwrap().effort + 0.16 * wind,
            );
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

    #[test]
    fn taps_cancel_and_short_gestures_survive_one_refresh() {
        let mut stroke = Stroke::default();
        assert!(stroke.begin());
        stroke.drag(Vec2::new(4., -6.));
        stroke.release();
        assert!(!stroke.busy());
        assert!(stroke.begin());
        stroke.drag(Vec2::new(28., -18.));
        stroke.release();
        assert!(stroke.busy());
        let samples: Vec<_> = (0..140)
            .map(|_| stroke.advance(1. / 120., 1., still()))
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
            let (x, y) = (
                path(Vec2::from_angle(a), 0., Guard::READY, None, 0.20),
                path(Vec2::from_angle(b), 0., Guard::READY, None, 0.20),
            );
            assert!(x.grip.distance(y.grip) < 0.002);
            assert!(x.blade.distance(y.blade) < 0.002);
        }
    }
}
