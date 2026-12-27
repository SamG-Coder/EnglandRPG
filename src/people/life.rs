//! Quiet life above a finished gait. Breath, weight, hands and attention are
//! functions of the time passed in and of the wearer's own proportions. The
//! same moment always gives the same man, whatever was drawn before it.
use super::{Rigid, Walk, digits, gaze, ramp, skeleton::*, stride::side};
use glam::{Quat, Vec2, Vec3};

/// Something he does every `mean` seconds, give or take `spread` of that.
#[derive(Clone, Copy)]
pub(super) struct Habit {
    salt: u64,
    mean: f64,
    spread: f64,
}

pub(super) const fn habit(salt: u64, mean: f64, spread: f64) -> Habit {
    Habit { salt, mean, spread }
}

// Draws below 100 belong to the body, the next hundred to gaze.rs and those
// from 200 to poise.rs.
const WEIGHT: Habit = habit(1, 8.4, 0.55);
const FIDGET: Habit = habit(2, 9.5, 0.75);
const HOLD: u64 = 3;
const AIR: u64 = 4;
const SIGH: u64 = 5;
const SWAY: u64 = 40; // to 43
const STOOP: u64 = 8;
const TILT: u64 = 9;
const STRIDE: u64 = 10;
const SWING: u64 = 11;
const CARRY: u64 = 12; // to 16
const DRIFT: u64 = 20; // to 25
const GRASP: u64 = 30;
const FINGER: u64 = 31;
const SPLAY: u64 = 32;
const STANCE: u64 = 33; // to 35

/// A man's quirks, drawn from his height and his own number. Two men never
/// move alike and one man always moves like himself, also in other clothes.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Nature(u64);

impl Nature {
    /// The factor sets the two fitted men on opposite legs to begin with.
    pub fn of(walk: &Walk) -> Self {
        Self((13 * u64::from(walk.stature.to_bits())) ^ (u64::from(walk.manner) << 40))
    }

    /// Repeatable draw in [0, 1) for one question on one occasion.
    pub fn draw(self, salt: u64, k: i64) -> f32 {
        let mut x = self.0
            ^ salt.wrapping_mul(0x9e37_79b9_7f4a_7c15)
            ^ (k as u64).wrapping_mul(0xd1b5_4a32_d192_ed03);
        for m in [0xbf58_476d_1ce4_e5b9, 0x94d0_49bb_1331_11eb_u64] {
            x = (x ^ (x >> 30)).wrapping_mul(m);
        }
        ((x ^ (x >> 31)) >> 40) as f32 / 16_777_216.
    }

    /// The same draw spread over [-1, 1).
    pub fn bias(self, salt: u64, k: i64) -> f32 {
        2. * self.draw(salt, k) - 1.
    }

    /// Wander within [-1, 1] without a period. Continuous to the second
    /// derivative, so nothing hung from it can jerk.
    pub fn wander(self, salt: u64, t: f64) -> f32 {
        let k = t.floor();
        let u = (t - k) as f32;
        let v = 1. - u;
        let p = |i| self.bias(salt, k as i64 + i);
        (v * v * v * p(-1)
            + (3. * u * u * u - 6. * u * u + 4.) * p(0)
            + (3. * v * v * v - 6. * v * v + 4.) * p(1)
            + u * u * u * p(2))
            / 6.
    }

    /// The moment he does it for the `k`th time.
    pub fn when(self, habit: Habit, k: i64) -> f64 {
        let own = f64::from(self.bias(habit.salt, k));
        (k as f64 + 0.5 + 0.5 * habit.spread * own) * habit.mean
    }

    /// The latest occurrence of a habit and the seconds since it began.
    pub fn latest(self, habit: Habit, t: f64) -> (i64, f32) {
        // Each one falls within an interval of its own.
        let k = (t / habit.mean).floor() as i64;
        let k = if self.when(habit, k) <= t { k } else { k - 1 };
        (k, (t - self.when(habit, k)) as f32)
    }

    /// The leg that carries him, -1 right to 1 left. He changes over now
    /// and then and stands square for a while on some of the changes.
    fn load(self, t: f64) -> f32 {
        let (k, since) = self.latest(WEIGHT, t);
        let hold = |k: i64| {
            let turn = k + i64::from(self.draw(HOLD, i64::MIN) < 0.5);
            let side = if turn & 1 == 0 { 1. } else { -1. };
            let x = self.draw(HOLD, k);
            side * if k > 0 && x < 0.14 {
                0.12
            } else {
                0.72 + 0.28 * x
            }
        };
        let span = 1.25 + 0.75 * self.draw(HOLD + 1000, k);
        let from = hold(k - 1);
        let load = from + (hold(k) - from) * ease(since / span);
        // Nobody holds still on a leg. The hip sinks and rises slowly.
        load * (1. + 0.16 * self.wander(HOLD, t * 0.31))
    }

    /// Air above the resting level. A calm breath peaks at about one. He
    /// pauses after breathing out while rested and gasps when blown.
    pub fn air(self, v: &Vital, t: f64) -> f32 {
        let pace = 0.22 * self.wander(AIR, t * 0.06) + self.draw(AIR, i64::MIN);
        let phase = v.breath + f64::from(pace);
        let k = phase.floor();
        let u = (phase - k) as f32;
        let k = k as i64;
        let tired = v.exertion;
        let sigh = if self.draw(SIGH, k) < 0.07 { 0.8 } else { 0. };
        let size = 0.95 + 0.17 * self.bias(AIR, k) + sigh * (1. - tired);
        let top = 0.38 + 0.08 * tired;
        let end = 0.85 + 0.15 * tired;
        size * (1. + 2.3 * tired) * ramp(0., top, u) * (1. - ramp(top, end, u))
    }

    /// Bend of each finger, from the little finger to the thumb, as a share
    /// of the relaxed curl. The two hands are never alike.
    pub fn curl(self, i: usize, t: f64, hold: f32) -> [f32; 5] {
        let hand = i as i64;
        // One hand always hangs more closed than the other.
        let apart = 0.18 + 0.08 * self.draw(GRASP, 1);
        let closed = (self.draw(GRASP, 0) < 0.5) == (i == 0);
        let own = hold + 0.08 * self.bias(GRASP, 2) + if closed { apart } else { -apart };
        let (k, since) = self.latest(FIDGET, t);
        let restless = self.draw(FIDGET.salt + 1000, k);
        let grip = if (restless < 0.5) == (i == 0) {
            0.2 + 0.5 * restless
        } else {
            0.
        };
        std::array::from_fn(|d| {
            let id = hand * 5 + d as i64;
            // A squeeze runs in from the little finger and lets go slowly.
            let dt = since - 0.045 * d as f32;
            let squeeze = grip * ramp(0., 0.42, dt) * (1. - ramp(0.7, 1.9, dt));
            let drift = self.wander(FINGER + 100 * (id as u64 + 1), t * 0.21);
            (own * (1. + 0.17 * self.bias(FINGER, id)) + 0.09 * drift + squeeze).max(0.1)
        })
    }

    /// Radians a foot turns out while he stands or walks. The two differ.
    pub fn splay(self, i: usize) -> f32 {
        0.115 + 0.045 * self.bias(SPLAY, i as i64)
    }

    /// How far his right foot rests in front of the middle and the left one
    /// behind it, or the other way round when negative.
    pub fn stagger(self) -> f32 {
        let far = 0.012 + 0.010 * self.draw(SPLAY, 2);
        if self.draw(SPLAY, 4) < 0.5 { -far } else { far }
    }
}

/// Part of a breath that takes the shoulders along. A calm one needs none.
pub(super) fn heave(air: f32) -> f32 {
    (air - 1.15).max(0.)
}

fn ease(x: f32) -> f32 {
    let x = x.clamp(0., 1.);
    x * x * x * (10. - 15. * x + 6. * x * x)
}

/// The little that has a past. Every update is the exact solution over its
/// interval, so any split of the same time ends in the same state.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Vital {
    /// Breaths drawn since the clock started.
    breath: f64,
    /// 0 rested, 1 blown.
    pub exertion: f32,
    /// 0 walking or on guard, 1 standing at ease.
    pub ease: f32,
    settled: f32,
}

impl Vital {
    const RATE: f64 = 0.225;
    const GASP: f64 = 0.41;
    const SETTLE: f32 = 1.7;

    pub fn recorded(time: f64, ease: f32) -> Self {
        Self {
            breath: time * Self::RATE,
            ease,
            ..Self::default()
        }
    }

    pub fn standing() -> Self {
        Self {
            ease: 1.,
            settled: Self::SETTLE,
            ..Self::default()
        }
    }

    /// `work` is the exertion he would reach if he kept this up. `pace` is
    /// how many seconds it takes to build up and to calm down again.
    pub fn advance(&mut self, work: f32, idle: bool, pace: [f32; 2], dt: f32) {
        let tau = pace[usize::from(work <= self.exertion)];
        let fade = (-dt / tau).exp();
        let excess = self.exertion - work;
        self.breath += f64::from(dt) * (Self::RATE + Self::GASP * f64::from(work))
            + Self::GASP * f64::from(excess * tau * (1. - fade));
        self.exertion = work + excess * fade;
        self.settled = if idle {
            (self.settled + dt).min(Self::SETTLE)
        } else {
            (self.settled - 4. * dt).max(0.)
        };
        self.ease = ease((self.settled - 0.25) / (Self::SETTLE - 0.25));
    }
}

/// What the legs are doing, for the rest of the body to answer.
#[derive(Clone, Copy)]
pub(super) struct Drive {
    pub time: f64,
    /// Support cycle in radians, two footfalls to a turn.
    pub beat: f32,
    pub amount: f32,
    pub run: f32,
    /// How far the arms are drawn up for a run.
    pub drawn: f32,
    pub swing: f32,
    pub shift: f32,
    /// Metres from one footfall to the next.
    pub step: f32,
    /// How hard he gathers speed, brakes or turns, as a share of his weight.
    /// To his left and to his back.
    pub thrust: Vec2,
    /// Metres that he climbs on a metre of his way, below zero downhill.
    pub climb: f32,
    /// How much higher the ground is on each metre to his left.
    pub aside: f32,
    pub steering: f32,
    pub vital: Vital,
    /// Up to one behind a weapon. The breath then comes with the fight.
    pub guard: f32,
}

impl Drive {
    /// How far his attention may wander from the way ahead.
    pub fn leisure(&self) -> f32 {
        (1. - self.guard) * (0.55 - 0.25 * self.run + 0.45 * self.vital.ease)
    }

    /// A wave that is highest so many radians after his right heel has come
    /// down. The left heel follows after half a turn.
    fn wave(&self, late: f32) -> f32 {
        self.swing * late.cos() - self.shift * late.sin()
    }

    /// The same for what happens with either heel, two times in a turn.
    pub fn twice(&self, late: f32) -> f32 {
        let (c, s) = (self.swing, -self.shift);
        ((c * c - s * s) * late.cos() + 2. * c * s * late.sin()) / self.amount.max(0.05)
    }

    /// Something that is not the same when he walks freely and on guard.
    fn either(&self, free: f32, guarded: f32) -> f32 {
        guarded * self.guard + free * (1. - self.guard)
    }

    /// How far a bank bends him forward from the hips up, or back downhill.
    fn braces(&self) -> f32 {
        self.either(0.6 * self.climb.max(0.) + 0.15 * self.climb.min(0.), 0.)
    }

    /// How far he turns his hips with each step, how far the free one drops,
    /// and how far he bends forward in them. On his way the hip goes ahead
    /// with its own leg, at a run before it.
    fn sways(&self) -> [f32; 3] {
        let run = self.run;
        let most = 0.118 * self.step.min(0.95) * (1. - run) + 0.11 * run;
        [
            most * self.wave(-0.75 * run),
            0.066 * self.wave(0.88) - 0.35 * self.aside,
            0.060 * run * self.amount + 0.012 * self.twice(0.9),
        ]
    }
}

impl Walk {
    /// Only a woman has her shoulders nearer to the middle.
    pub(super) fn is_woman(&self) -> bool {
        self.inset[0] > 0.
    }

    /// At the same pace women take shorter and so quicker steps than men.
    /// docs/engineering/people/women.md has the measurements.
    pub(super) fn quick(&self) -> f32 {
        if self.is_woman() { 0.049 } else { 0. }
    }

    /// Their hips also tip further to the side of the free leg.
    fn tips(&self) -> f32 {
        if self.is_woman() { 1.3 } else { 1. }
    }

    /// Hips over two planted feet. At ease he stands on one leg, lets the
    /// other hip drop and bends that knee. Neither leg is asked to stretch.
    pub(super) fn hips(&self, d: &Drive) -> Rigid {
        let n = Nature::of(self);
        let h = self.stature;
        let easy = d.vital.ease;
        let load = easy * n.load(d.time);
        // The free hip drops a moment after the weight has left it.
        let slack = easy * n.load(d.time - 0.17);
        let [turn, drop, bow] = d.sways();
        let turn = d.either(turn, (0.094 + 0.023 * d.run) * d.swing) + 0.050 * slack;
        let tilt = d.either(drop * self.tips(), -0.040 * d.shift) - 0.095 * slack;
        let mut hips = Rigid::about(
            Vec3::Z * (0.876 + 0.696 * h),
            Quat::from_rotation_z(turn)
                * Quat::from_rotation_y(tilt)
                * Quat::from_rotation_x(d.either(bow, 0.) + 0.3 * d.braces() - 0.014 * easy),
        );
        let still = 1. - d.amount.clamp(0., 1.);
        let sway = Vec2::new(
            0.007 * n.wander(SWAY, d.time * 0.46) + 0.0024 * n.wander(SWAY + 2, d.time * 1.61),
            0.010 * n.wander(SWAY + 1, d.time * 0.37) + 0.0032 * n.wander(SWAY + 3, d.time * 1.43),
        ) * still;
        // On guard he keeps moving on bent knees, ready to go either way.
        let ready = d.guard * still;
        let play = |k: u64, rate: f64| ready * n.wander(STANCE + k, d.time * rate);
        let sway = sway + Vec2::new(0.013 * play(0, 0.62), 0.021 * play(1, 0.56));
        hips.offset += Vec3::new(0.047 * load + sway.x, sway.y - 0.016 * easy, 0.);
        let [a, b] = [0, 1].map(|i| {
            let leg = Leg::new(side(i), h);
            leg.limit(hips, Rigid::ID) - leg.limit(Rigid::ID, Rigid::ID)
        });
        // Round the changeover, where both legs would be straight at once.
        let width = 0.010 * easy + 1e-5;
        let gap = (width - (a - b).abs()).max(0.);
        hips.offset.z += (a.min(b) - gap * gap / (4. * width)).min(0.) * still;
        hips.offset.z += 0.012 * play(2, 0.87);
        hips
    }

    /// How far any point of the hand would lie from the middle of the skirts.
    /// They hang plumb below the hips however those tilt.
    fn held(&self, j: &[Rigid; JOINTS], i: usize, arm: &Arm) -> impl Fn(Vec3) -> f32 {
        let h = self.stature;
        let elbow = self.elbow(i);
        let wrist = Vec3::new(0.246 * side(i), -0.041, 0.854 + 0.478 * h);
        let collar = j[CHEST].child(Vec3::Z * (1.362 + 0.92 * h), arm.collar);
        let upper = collar.child(self.shoulder(i), arm.upper);
        let hand = upper.child(elbow, arm.elbow).child(wrist, arm.wrist);
        let middle = j[PELVIS].point(Vec3::Z * (0.876 + 0.696 * h));
        move |p| (hand.point(p) - middle).truncate().length()
    }

    /// How far a hanging hand has to move out to clear the skirts. They are
    /// nearly round and he was dressed with just enough room, least at the
    /// little finger.
    pub(super) fn crowded(&self, j: &[Rigid; JOINTS], i: usize, arm: &Arm, spare: f32) -> f32 {
        let dressed = Arm {
            collar: Quat::IDENTITY,
            upper: Quat::from_rotation_y(-side(i) * self.room()),
            elbow: Quat::IDENTITY,
            wrist: Quat::IDENTITY,
            curl: [0.; 5],
        };
        let h = self.stature;
        let tip = |d, curl| digits::tip(i, h, d, curl);
        let room = self.held(&[Rigid::ID; JOINTS], i, &dressed)(tip(0, 0.));
        let now = self.held(j, i, arm);
        // The palm is thicker than a finger.
        let palm = now(Vec3::new(0.232 * side(i), -0.037, 0.743 + 0.478 * h)) - 0.009;
        let nearest = (0..3)
            .map(|d| now(tip(d, arm.curl[d])))
            .fold(palm, f32::min);
        let lacking = room + spare - nearest;
        0.5 * (lacking + lacking.hypot(0.014))
    }

    /// Lift and open the ribs, and let the belly out in front. This also
    /// brings the breath along when the chest has been moved.
    pub(super) fn inhale(&self, j: &mut [Rigid; JOINTS], air: f32) {
        let spine = Vec3::Z * (1.175 + 0.79 * self.stature);
        let open = Quat::from_rotation_x(-0.0090 * air - 0.0060 * heave(air));
        let mut chest = j[CHEST].child(spine, open);
        chest.offset += chest.rotation * Vec3::Z * (0.0012 * air);
        j[CHEST] = chest;
        chest.offset += chest.rotation * Vec3::new(0., -0.015, 0.003) * air;
        j[BREATH] = chest;
    }

    /// Everything above the hips, from the lumbar spine to the fingertips.
    pub(super) fn embody(&self, j: &mut [Rigid; JOINTS], d: &Drive, look: &gaze::Look) {
        let yaw = Quat::from_rotation_z;
        let pitch = Quat::from_rotation_x;
        let roll = Quat::from_rotation_y;
        let n = Nature::of(self);
        let h = self.stature;
        let t = d.time;
        let easy = d.vital.ease;
        let load = |late: f64| easy * n.load(t - late);
        let air = (1. - d.guard) * n.air(&d.vital, t);
        let heave = heave(air);
        // The chest answers the hips late, and the arms later still.
        let lag = |late: f32| d.wave(late);
        let twist = 1. + 0.29 * d.run;
        let nod = d.either(d.twice(0.7), d.amount * (2. * d.beat - 0.7).cos());
        // He leans to where his weight has to go.
        let lean = d.amount * d.either(0.042 + 0.088 * d.run, 0.042 + 0.109 * d.run)
            + d.either(-0.20 * d.thrust.y, 0.)
            + 0.7 * d.braces();
        let bank = d.either(
            0.32 * d.thrust.x,
            d.steering * (0.04 + 0.09 * d.run) * d.amount,
        );
        // Walking freely the chest keeps a way and a level of its own against
        // the hips: against their turn, and a little over the leg that
        // carries him.
        let [turn, drop, bow] = d.sways();
        let against = -(0.075 * d.step.min(0.95) * (1. - d.run) + 0.17 * d.run);
        let [turned, tilted] = [
            against * d.wave(0.2) - turn,
            0.028 * d.shift - drop * self.tips(),
        ];
        let stoop = n.bias(STOOP, 0);
        j[WAIST] = j[PELVIS].child(
            Vec3::Z * (0.965 + 0.69 * h),
            yaw(
                d.either(0.4 * turned, -0.061 * twist * lag(0.16)) + 0.046 * d.steering
                    - 0.020 * load(0.26),
            ) * roll(d.either(0.6 * tilted, 0.051 * d.shift) + 0.52 * bank + 0.079 * load(0.24))
                * pitch(0.62 * lean - d.either(0.6 * bow, 0.) - 0.034 * easy),
        );
        j[CHEST] = j[WAIST].child(
            Vec3::Z * (1.175 + 0.79 * h),
            yaw(
                d.either(0.6 * turned, -0.104 * twist * lag(0.36)) + 0.062 * d.steering
                    - 0.032 * load(0.32),
            ) * roll(d.either(0.4 * tilted, 0.004 * d.shift) + 0.48 * bank + 0.047 * load(0.34))
                * pitch(
                    0.38 * lean - d.either(0.4 * bow, 0.)
                        + d.either(0.016, 0.011) * nod
                        + easy * (0.056 + 0.026 * stoop),
                ),
        );
        self.inhale(j, air);

        // The head keeps its own level and lets only a little of the trunk
        // and of each stride through. The neck shares out the difference.
        let tilt = 0.33 * bank + 0.030 * n.bias(TILT, 0) - 0.020 * load(0.46)
            + 0.014 * n.wander(TILT, t * 0.17)
            + 0.008 * d.shift;
        let level = yaw(look.head.x - 0.020 * twist * lag(0.55))
            * roll(tilt)
            * pitch(look.head.y + 0.20 * lean - (0.014 + 0.006 * d.run) * nod + 0.004 * air);
        let chest = j[CHEST].rotation;
        // The neck leans into a relaxed stance and the skull stays level.
        let neck = chest.slerp(level, 0.47) * pitch((0.07 + 0.04 * stoop) * easy);
        j[NECK] = j[CHEST].child(Vec3::Z * (1.443 + 0.956 * h), chest.conjugate() * neck);
        j[HEAD] = j[NECK].child(Vec3::Z * (1.524 + h), neck.conjugate() * level);
        gaze::aim(self, j, look);

        for i in 0..2 {
            let s = side(i);
            let k = i as i64;
            let own = |salt| n.bias(salt, k);
            let drift = |salt: u64, rate: f64| n.wander(salt + 50 * i as u64, t * rate);
            // No two strides carry quite the same swing.
            let vigour = (1. + 0.09 * own(SWING)) * (1. + 0.10 * n.wander(STRIDE, t * 0.55));
            let cycle = -s * lag(0.12) * vigour;
            let trail = -s * lag(0.495) * vigour;
            let active = d.drawn;
            let still = 1. - d.amount.clamp(0., 1.);
            // Up to one with this arm in front of him.
            let ahead = d.amount * (0.5 - 0.5 * trail.clamp(-1., 1.));
            let collar = yaw(-d.either(0.060, 0.036) * twist * lag(0.30))
                * roll(-s * (0.0075 * air + 0.012 * heave - 0.011 * (1. + own(CARRY + 4)) * easy));
            // An arm at rest hangs from the shoulder, not from the chest.
            let up = (chest * collar).conjugate() * Vec3::Z;
            let plumb =
                Quat::IDENTITY.slerp(Quat::from_rotation_arc(Vec3::Z, up), 0.35 + 0.25 * still);
            let near = (0.060 + 0.014 * own(CARRY)) * (1. - 0.45 * d.amount) * (1. - active);
            let clearance = 0.024 + self.room() + 0.024 * d.amount + 0.057 * active - near;
            let free = 0.40 * d.step.min(0.95) * (1. - d.run) + 0.50 * d.run;
            let swing = d.either(free, 0.321 + 0.224 * d.run) * cycle;
            let lift = 0.066 * d.amount + 0.218 * active;
            // The arm over the standing leg bends more to pass the hip.
            let bend = still * (0.31 + 0.055 * own(CARRY + 1) + 0.035 * drift(DRIFT, 0.13))
                + 0.055 * s * load(0.40);
            // Little of the turn shows above the elbow. The forearm takes it,
            // though not before it has sunk after a run.
            let sunk = still * (1. - active) * (1. - active);
            let turned = 0.10 + sunk * (0.22 + 0.09 * own(CARRY + 2));
            let above = 0.2;
            let raised = plumb
                * pitch(
                    swing
                        + lift
                        + still
                            * (-0.010 + 0.030 * own(CARRY + 3) + 0.016 * drift(DRIFT + 1, 0.19)),
                );
            let upper = |out: f32| raised * roll(-s * out) * yaw(-s * above * turned);
            // The elbow gives as the arm comes forward, the more the longer
            // his steps are, and the hand comes in before him.
            let longer = (d.step.min(0.95) - 0.70) * (1. - d.run);
            let gives = d.either(
                (0.14 + 0.8 * longer).max(0.04) + 0.03 * active,
                0.134 + 0.045 * active,
            );
            let bent = d.either(
                (0.135 + 0.9 * longer).max(0.04) * d.amount + 1.05 * active,
                0.20 * d.amount + 0.95 * active,
            );
            let inward = d.either((0.05 + 0.17 * active) * ahead, 0.);
            let fore = |out: f32| {
                yaw(-s * (0.11 * active + inward + (1. - above) * turned))
                    * pitch(gives * trail - bent - bend)
                    * roll(-s * out)
            };
            let mut arm = Arm {
                collar,
                upper: upper(clearance),
                elbow: fore(0.),
                wrist: pitch(-0.081 * trail + 0.047 * s * d.shift + 0.5 * bend)
                    * roll(s * still * (0.06 + 0.03 * drift(DRIFT + 3, 0.11)))
                    * yaw(s * (0.034 * d.amount + 0.047 * active)),
                curl: n.curl(i, t, 0.76 + 0.18 * (trail + 0.82 * active)),
            };
            // The forearm angles out as the hip comes towards the hand, and
            // the shoulder makes up the rest. Skirts swing out as he moves.
            let out = self.crowded(j, i, &arm, 0.013 * (1. - easy));
            arm.elbow = fore(1.76 * out);
            arm.upper = upper(clearance + 0.53 * out);
            self.pose_arm(j, i, arm);
        }
    }
}

#[cfg(test)]
mod tests;
