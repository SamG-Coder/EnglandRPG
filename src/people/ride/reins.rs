//! What his hands and the reins do while he rides. The hands go half of the way
//! that the mouth of the horse goes, and the strap takes up the rest: it hangs
//! a little at a walk, is nearly straight at a trot, and tight when he stops
//! her. It swings with a clock of its own in even steps, so it does the same at
//! every frame rate.
use crate::beasts::Build;
use crate::people::Frame;
use crate::people::Rigid;
use glam::Vec3;
use std::f32::consts::TAU;

/// What he does with her: how fast she goes in metres a second, how fast she
/// turns to her left in radians a second, and how much he holds her back, up
/// to one.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Asks {
    pub speed: f32,
    pub turn: f32,
    pub pull: f32,
}

/// The middle between the fists in the saddle, against the place where the
/// strap was made, and half of the way from one to the other. In metres.
const HOLDS: Vec3 = Vec3::new(0.090, 0.014, 0.078);
/// How far they go along with her mouth, and at the most.
const GOES: f32 = 0.45;
const MOST: f32 = 0.06;
/// Where they go when he holds her back, and when she runs.
const BACK: Vec3 = Vec3::new(0.01, 0.075, 0.035);
const GIVES: Vec3 = Vec3::new(-0.015, -0.085, 0.015);
/// Both go to the side to which she is to turn, and the inner one comes back.
const ASIDE: f32 = 0.030;
const OPENS: f32 = 0.030;
/// Seconds in which he takes up something else.
const EASES: f32 = 0.22;
/// From where on she runs, and how fast she does when he lies forward for it.
const RUNS: [f32; 2] = [3.6, 6.8];

/// So much longer than the way from the bit to the fist the strap is when he
/// lets it hang, when she trots, when she runs, and when he holds her back.
const SLACK: [f32; 4] = [0.030, 0.007, 0.014, 0.0004];
/// Seconds after which he has given or taken as much strap as he needs.
const FEEDS: f32 = 0.7;
/// Swings a second, and how fast they die away.
const SWINGS: f32 = 2.1;
const DAMPS: f32 = 0.22;
const STEP: f32 = 1. / 120.;
/// The least and the most that it sags.
const SAGS: [f32; 2] = [0.002, 0.13];

#[derive(Clone, Copy, Debug, Default)]
struct Strap {
    /// How long the way is that he has given strap for.
    long: f32,
    sag: f32,
    speed: f32,
    /// Its middle at the last step, and how fast that rose.
    middle: f32,
    rises: f32,
}

#[derive(Default)]
pub(super) struct Reins {
    /// What he does now, which follows what is asked.
    now: Asks,
    known: bool,
    straps: [Strap; 2],
    left_over: f32,
}

impl Reins {
    pub fn shift(&mut self, by: Vec3) {
        for strap in &mut self.straps {
            strap.middle += by.z;
        }
    }

    pub fn follow(&mut self, asks: Asks, dt: f32) {
        let share = if self.known {
            1. - (-dt / EASES).exp()
        } else {
            1.
        };
        let ease = |now: &mut f32, to: f32| *now += (to - *now) * share;
        ease(&mut self.now.speed, asks.speed);
        ease(&mut self.now.turn, asks.turn);
        ease(&mut self.now.pull, asks.pull.clamp(0., 1.));
        self.known = true;
    }

    /// How far he lies forward because she runs, and leans back to stop her.
    pub fn runs(&self) -> [f32; 2] {
        let run = super::super::ramp(RUNS[0], RUNS[1], self.now.speed);
        [run * (1. - self.now.pull), self.now.pull]
    }

    /// Where the fists are, right and left, as the horse sees it who stands
    /// square. `mouth` is how far the bit is from its place there.
    pub fn fists(&self, middle: Vec3, mouth: Vec3) -> [Vec3; 2] {
        let [run, pull] = self.runs();
        let turn = (self.now.turn / 0.8).clamp(-1., 1.);
        let goes = (GOES * mouth * Vec3::new(0.6, 1., 1.)).clamp_length_max(MOST);
        [-1f32, 1.].map(|s| {
            let out = Vec3::new(s, 1., 1.);
            let own = HOLDS + pull * BACK + run * GIVES;
            let inner = (s * turn).max(0.);
            let steers = Vec3::new(ASIDE * turn, 0.6 * OPENS * inner, 0.)
                + Vec3::new(s * OPENS * inner, 0., 0.);
            middle + own * out + goes * (1. - 0.6 * pull) + steers
        })
    }

    /// How much each half sags now. `ways` are its ends in the world: the ring
    /// of the bit and the fist, right and left.
    pub fn sags(&mut self, ways: [[Vec3; 2]; 2], dt: f32) -> [f32; 2] {
        let [run, pull] = self.runs();
        let trot = super::super::ramp(1.6, 2.6, self.now.speed);
        let [hangs, trots, runs, tight] = SLACK;
        let extra = hangs + (trots - hangs) * trot;
        let extra = extra + (runs - extra) * run;
        let extra = extra + (tight - extra) * pull;
        let far = ways.map(|[a, b]| a.distance(b));
        let high = ways.map(|[a, b]| 0.5 * (a.z + b.z));
        let goal = |strap: &Strap, far: f32| {
            let more = (strap.long + extra - far).max(1e-5);
            (0.375 * far * more).sqrt().clamp(SAGS[0], SAGS[1])
        };
        for (k, strap) in self.straps.iter_mut().enumerate() {
            // At first, and after a leap, it hangs still.
            if strap.long == 0. || (high[k] - strap.middle).abs() > 0.5 || dt > 0.25 {
                *strap = Strap {
                    long: far[k],
                    middle: high[k],
                    ..Strap::default()
                };
                strap.sag = goal(strap, far[k]);
            }
        }
        self.left_over += dt.clamp(0., 0.25);
        let steps = (self.left_over / STEP).floor();
        self.left_over -= steps * STEP;
        let before = self.straps.map(|strap| strap.middle);
        for n in 1..=steps as u32 {
            for (k, strap) in self.straps.iter_mut().enumerate() {
                strap.long += (far[k] - strap.long) * (STEP / FEEDS);
                let middle = before[k] + (high[k] - before[k]) * n as f32 / steps;
                let rises = (middle - strap.middle) / STEP;
                // What its ends do suddenly it does later.
                let late = (rises - strap.rises).clamp(-0.12, 0.12);
                (strap.middle, strap.rises) = (middle, rises);
                let rate = SWINGS * TAU;
                let off = strap.sag - goal(strap, far[k]);
                strap.speed += 0.55 * late;
                strap.speed -= (rate * rate * off + 2. * DAMPS * rate * strap.speed) * STEP;
                strap.sag = (strap.sag + strap.speed * STEP).clamp(SAGS[0], SAGS[1]);
            }
        }
        self.straps.map(|strap| strap.sag)
    }
}

/// How far the bit is from where it is on a horse who stands square, as his
/// trunk sees it.
pub(super) fn mouth(build: &Build, horse: &Frame, saddle: Rigid, home: Rigid) -> Vec3 {
    let names = ["bit-right", "bit-left"];
    let is = names.map(|name| build.point(horse, name).unwrap_or_default());
    let was = names.map(|name| build.rest(name).unwrap_or_default());
    let see = home.then(saddle).undo();
    see.point(0.5 * (is[0] + is[1])) - 0.5 * (was[0] + was[1])
}
