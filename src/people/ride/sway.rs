//! What gives in him while the horse moves under him. His chest is a weight
//! that the hips take along on a spring, and the hips lie a little soft in
//! the saddle.
use glam::{Quat, Vec3};
use std::f32::consts::TAU;

const STEP: f32 = 1. / 120.;
/// Swings a second of the chest over the hips, to the sides and up and down,
/// and how fast that dies away.
const SWINGS: Vec3 = Vec3::new(1.5, 1.35, 1.9);
const DAMPS: f32 = 0.55;
/// The same for the hips in the saddle.
const BOUNCES: f32 = 4.;
const SOFT: f32 = 0.5;
/// How far they go at the most, in metres.
const MOST: f32 = 0.010;
/// So many metres above the hips the weight is.
const HIGH: f32 = 0.5;
/// Seconds after which a pull to one side counts as a bend in the way, and
/// how much of the lean that would balance it he takes.
const BENDS: f32 = 0.45;
const LEANS: f32 = 0.8;
/// How far back and waist give for a metre that the weight is late in going up
/// or down, and at the most, in radians.
const GIVES: [f32; 2] = [5., 0.24];

/// How he sits at this moment.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Lean {
    /// Forward and to his left, in radians.
    pub ahead: f32,
    pub left: f32,
    /// His back is stretched, or hollow, when he is light and bent when the
    /// saddle comes up under him.
    pub light: f32,
    /// Hips over their place in the saddle, in metres.
    pub over: f32,
}

#[derive(Clone, Copy, Debug, Default)]
struct State {
    /// The weight against its place over the hips, in the world.
    off: Vec3,
    /// How fast it goes, in the world.
    speed: Vec3,
    /// The pull to his left that lasts.
    slow: f32,
    /// The hips against their place, and how fast they go in the world.
    over: f32,
    rises: f32,
}

#[derive(Default)]
pub(super) struct Sway {
    before: State,
    now: State,
    /// The place of his hips and the way he looks at the last picture.
    last: Option<(Vec3, Quat)>,
    /// Nothing has moved him yet.
    fresh: bool,
    left_over: f32,
}

impl Sway {
    pub fn shift(&mut self, by: Vec3) {
        self.last = self.last.map(|(at, turn)| (at + by, turn));
    }
}

impl State {
    /// One step, in which the saddle goes so far.
    fn step(&mut self, by: Vec3, turn: Quat) {
        let carried = by / STEP;
        let back = turn.conjugate();
        let rate = SWINGS * TAU;
        let (off, late) = (back * self.off, back * (self.speed - carried));
        let pull = -(rate * rate * off + 2. * DAMPS * rate * late);
        self.speed += turn * pull * STEP;
        self.off += (self.speed - carried) * STEP;
        self.slow += ((back * self.off).x - self.slow) * (STEP / BENDS);

        let rate = BOUNCES * TAU;
        let pull = -(rate * rate * self.over + 2. * SOFT * rate * (self.rises - carried.z));
        self.rises += pull * STEP;
        self.over += (self.rises - carried.z) * STEP;
    }

    fn lean(&self, turn: Quat) -> Lean {
        let off = turn.conjugate() * self.off;
        // What lasts pulls him outwards, and he leans against it.
        let balance = LEANS * (SWINGS.x * TAU).powi(2) / 9.81 * self.slow;
        let [much, most] = GIVES;
        Lean {
            ahead: -off.y / HIGH,
            left: (off.x - self.slow) / HIGH - balance,
            light: most * (much * off.z / most).tanh(),
            over: MOST * (self.over / MOST).tanh(),
        }
    }
}

impl Sway {
    /// His hips have a place there now. A jump leaves no trace in him.
    pub(super) fn follow(&mut self, hips: Vec3, turn: Quat, dt: f32) {
        let last = self.last.replace((hips, turn));
        let Some((from, _)) = last.filter(|it| dt <= 0.25 && it.0.distance(hips) < 1.) else {
            self.before = State::default();
            self.now = State::default();
            self.left_over = 0.;
            self.fresh = true;
            return;
        };
        if dt <= 0. {
            return;
        }
        let by = (hips - from) * (STEP / dt);
        if std::mem::take(&mut self.fresh) {
            self.now.speed = by / STEP;
            self.now.rises = by.z / STEP;
            self.before = self.now;
        }
        self.left_over += dt;
        while self.left_over >= STEP {
            self.left_over -= STEP;
            self.before = self.now;
            self.now.step(by, turn);
        }
    }

    pub(super) fn now(&self) -> Lean {
        let Some((_, turn)) = self.last else {
            return Lean::default();
        };
        let [a, b] = [self.before, self.now].map(|it| it.lean(turn));
        let t = self.left_over / STEP;
        let mix = |a: f32, b: f32| a + (b - a) * t;
        Lean {
            ahead: mix(a.ahead, b.ahead),
            left: mix(a.left, b.left),
            light: mix(a.light, b.light),
            over: mix(a.over, b.over),
        }
    }
}
