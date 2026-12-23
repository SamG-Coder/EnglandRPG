//! How a man carries himself behind a weapon. Breath, watching eyes and the
//! free arm go on top of the gait and around the solved sword arm. The legs,
//! the hips and the grip are left alone.
use super::{
    Frame, Guard, Rigid, Walk, gaze,
    life::{Habit, Nature, Vital, habit, heave},
    ramp,
    skeleton::*,
};
use glam::{Quat, Vec3};

// Draws from 200 belong to the fight.
const HEED: Habit = habit(200, 1.25, 0.7);
const WHICH: u64 = 201;
const WAVER: u64 = 202; // to 208
const FREE: u64 = 210; // to 216

/// What the fight has cost him.
#[derive(Clone, Copy, Default)]
pub(crate) struct Strain {
    /// Effort of the last few seconds, 0 to 1.
    pub effort: f32,
    /// Lost blood and shock, 0 to 1.
    pub hurt: f32,
    /// Seconds until he has shaken off the latest blow.
    pub stagger: f32,
    /// Use he has lost of his empty arm, 0 to 1.
    pub lame: f32,
}

/// A damped spring, solved exactly over each step.
#[derive(Clone, Copy)]
pub(super) struct Spring<const N: usize> {
    pub at: [f32; N],
    speed: [f32; N],
}

impl<const N: usize> Spring<N> {
    pub fn still(at: [f32; N]) -> Self {
        Self { at, speed: [0.; N] }
    }

    pub fn follow(from: Option<Self>, goal: [f32; N], pace: f32, damping: f32, dt: f32) -> Self {
        let Some(mut s) = from else {
            return Self::still(goal);
        };
        let slow = pace * damping;
        let ring = pace * (1. - damping * damping).sqrt();
        let fade = (-slow * dt).exp();
        let (sin, cos) = (ring * dt).sin_cos();
        for ((at, speed), goal) in s.at.iter_mut().zip(&mut s.speed).zip(goal) {
            let x = *at - goal;
            let b = (*speed + slow * x) / ring;
            *at = goal + fade * (x * cos + b * sin);
            *speed = fade * (*speed * cos - (slow * b + ring * x) * sin);
        }
        s
    }
}

#[derive(Default)]
pub(crate) struct Poise {
    pub strain: Strain,
    /// Points on the other man worth watching, in the world.
    pub watch: Option<[Vec3; 3]>,
    /// How closely he watches him while he is at peace, up to one.
    pub notice: f32,
    vital: Vital,
    head: Option<Spring<2>>,
    arm: Option<Spring<4>>,
    stagger: f32,
    /// Seconds since the latest blow.
    struck: f32,
    lame: f32,
}

/// The state of a man at one moment of a fight.
#[derive(Clone, Copy)]
pub(super) struct Mood {
    nature: Nature,
    t: f64,
    strain: Strain,
    /// Air above the resting level, a calm breath peaks at about one.
    pub air: f32,
    tired: f32,
    flinch: f32,
    brace: f32,
    lame: f32,
}

impl Poise {
    pub(super) fn feel(&mut self, rig: &Walk, time: f32, brace: f32, dt: f32) -> Mood {
        let strain = self.strain;
        // Standing on guard is work too.
        let work = 0.26 + 0.80 * strain.effort + 0.30 * strain.hurt;
        self.vital.advance(work.min(1.), false, [4.5, 21.], dt);
        if strain.stagger > self.stagger + 1e-4 {
            self.struck = 0.;
        } else {
            self.struck += dt;
        }
        self.stagger = strain.stagger;
        // An arm gives way fast, but not between two pictures.
        self.lame += (strain.lame.clamp(0., 1.) - self.lame) * (1. - (-9. * dt).exp());
        let nature = Nature::of(rig);
        let t = f64::from(time);
        let brace = brace.clamp(0., 1.);
        // He holds or drives out his breath behind a cut.
        let air = nature.air(&self.vital, t) * (1. - 0.75 * brace);
        let struck = if strain.stagger > 0. { self.struck } else { 9. };
        Mood {
            nature,
            t,
            strain,
            air,
            tired: self.vital.exertion,
            flinch: ramp(0., 0.06, struck) * (1. - ramp(0.16, 0.42, struck)),
            brace,
            lame: self.lame,
        }
    }
}

impl Mood {
    fn waver(&self, k: u64, rate: f64) -> f32 {
        self.nature.wander(WAVER + k, self.t * rate)
    }

    /// Nobody holds a kilogram of steel quite still, least of all when he
    /// is out of breath. A cut in progress keeps its exact path.
    pub(super) fn unsettle(&self, mut guard: Guard) -> Guard {
        let loose = (1. - self.brace) * (0.8 + 0.9 * self.tired);
        let w = |k, rate| self.waver(k, rate);
        guard.grip += loose
            * Vec3::new(
                0.008 * w(0, 0.71),
                0.007 * w(1, 0.63),
                0.009 * w(2, 0.83) + 0.0018 * self.air,
            );
        let turn = Quat::from_rotation_z(0.024 * loose * w(3, 0.77))
            * Quat::from_rotation_x(0.022 * loose * w(4, 0.91));
        guard.blade = (turn * guard.blade).normalize();
        guard.edge = (turn * guard.edge).normalize();
        // A hold that is given by its joints wavers in each of them.
        for (k, angle) in (0..).zip(guard.joints.iter_mut().flatten()) {
            *angle += 0.015 * loose * w(k, 0.61 + 0.07 * k as f64);
        }
        guard.turn += 0.030 * loose * w(5, 0.47);
        guard.lean += 0.014 * loose * w(6, 0.53) + 0.045 * self.tired * (1. - self.brace);
        guard
    }

    /// Raise a shoulder with the breath, in radians.
    pub(super) fn shoulder(&self) -> f32 {
        0.0075 * self.air + 0.012 * heave(self.air)
    }
}

impl Walk {
    /// Keep the head on the other man while the trunk turns below it. The
    /// eyes are there first and the head comes after.
    pub(super) fn heed(&self, frame: &mut Frame, state: &mut Poise, mood: &Mood, dt: f32) {
        let h = self.stature;
        let n = mood.nature;
        let undo = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let root = frame.root;
        let j = &mut frame.joints;
        let eye = j[HEAD].point(self.bridge());
        let (k, since) = n.latest(HEED, mood.t);
        // With nobody there he looks ahead.
        let d = state.watch.map_or(Vec3::NEG_Y * 3., |watch| {
            let pick = |k: i64| match n.draw(WHICH, k) {
                x if x < 0.52 => watch[0],
                x if x < 0.70 => watch[1],
                _ => watch[2],
            };
            let at = pick(k - 1).lerp(pick(k), ramp(0., 0.05, since));
            undo * (at - root) - eye
        });
        let bearing = d.x.atan2(-d.y);
        // Somebody behind his back is out of sight.
        let seen = 1. - ramp(1.3, 1.8, bearing.abs());
        let focus = eye + (Vec3::NEG_Y * d.length()).lerp(d, seen);
        let dip = (-d.z).atan2(d.truncate().length());
        let chest = j[CHEST].rotation;
        let front = chest * Vec3::NEG_Y;
        let front = front.x.atan2(-front.y);
        let goal = [
            (0.92 * bearing * seen).clamp(front - 0.92, front + 0.92),
            (0.76 * dip).clamp(-0.32, 0.62) * seen + 0.055 + 0.13 * mood.flinch,
        ];
        let head = Spring::follow(state.head, goal, 14., 0.86, dt);
        state.head = Some(head);
        let [yaw, pitch] = head.at;
        let side = chest * Vec3::X;
        let tilt = 0.22 * -side.z + 0.026 * mood.waver(8, 0.23);
        let level = Quat::from_rotation_z(yaw)
            * Quat::from_rotation_y(tilt)
            * Quat::from_rotation_x(pitch + 0.005 * mood.air);
        let neck = chest.slerp(level, 0.47) * Quat::from_rotation_x(0.05 + 0.05 * mood.tired);
        j[NECK] = j[CHEST].child(Vec3::Z * (1.443 + 0.956 * h), chest.conjugate() * neck);
        j[HEAD] = j[NECK].child(Vec3::Z * (1.524 + h), neck.conjugate() * level);
        // He blinks less than at ease and narrows his eyes with effort.
        let lids = gaze::blinks(n, mood.t, 0.5)
            .max(mood.flinch)
            .max(0.07 + 0.13 * mood.brace + 0.08 * mood.tired);
        gaze::fix(self, j, focus, lids);
    }

    /// Where another man looks. Mostly at the face, and from there towards
    /// the breast or the sword hand without staring down at them.
    pub(crate) fn marks(&self, frame: &Frame) -> [Vec3; 3] {
        let at = |joint, p| self.spot(frame, joint, p);
        let h = self.stature;
        let palm = Vec3::new(-0.232, -0.037, 0.743 + 0.478 * h);
        let eyes = at(HEAD, self.bridge());
        let breast = at(CHEST, Vec3::new(0., -0.11, 1.30 + 0.86 * h));
        let hand = at(limb(0) + HAND, palm);
        [eyes, eyes.lerp(breast, 0.55), eyes.lerp(hand, 0.36)]
    }

    /// One place on his body in the world. It is given for a man who stands
    /// relaxed, with his arms hanging down.
    pub(crate) fn spot(&self, frame: &Frame, joint: usize, at: Vec3) -> Vec3 {
        let arm = (0..2).find(|&i| (limb(i) + ARM..=limb(i) + HAND).contains(&joint));
        let at = arm.map_or(at, |i| {
            let undo = self.arm_bind(i).matrix().inverse();
            undo.transform_point3(at)
        });
        let base = frame.placement(false);
        base.transform_point3(frame.joints[joint].point(at))
    }

    /// The empty hand guards the breast, balances the cut and flies out when
    /// he is hit. It lags behind the trunk and swings past a little. An arm
    /// he has lost the use of hangs and swings by its own weight.
    pub(super) fn free_arm(
        &self,
        j: &mut [Rigid; JOINTS],
        state: &mut Poise,
        mood: &Mood,
        [turn, stride]: [f32; 2],
        dt: f32,
    ) {
        let yaw = Quat::from_rotation_z;
        let pitch = Quat::from_rotation_x;
        let roll = Quat::from_rotation_y;
        let n = mood.nature;
        let own = |k: u64| n.bias(FREE + k, 0);
        let drift = |k: u64, rate: f64| n.wander(FREE + k, mood.t * rate);
        let Mood {
            brace,
            strain,
            lame,
            ..
        } = *mood;
        // Positive when the sword side comes forward.
        let across = turn - Guard::READY.turn;
        let thrown = (strain.stagger * 3.3).min(1.);
        let sag = strain.hurt + 0.3 * mood.tired;
        let fail = |sound: f32, slack: f32| sound + (slack - sound) * lame;
        let goal = [
            0.11 + 0.05 * own(0) + 0.15 * brace + 0.50 * across - 1.1 * stride - 0.22 * thrown
                + 0.045 * drift(3, 0.37),
            0.18 + 0.035 * own(1)
                + 0.13 * brace
                + 0.24 * across.abs()
                + 0.50 * thrown
                + 0.030 * drift(4, 0.31),
            1.10 + 0.10 * own(2) + 0.20 * brace + 0.42 * across - 0.45 * thrown - 0.24 * sag
                + 0.065 * drift(5, 0.43),
            0.41 - 0.20 * thrown - 0.12 * across.abs(),
        ];
        let slack = [0.03 - 0.5 * stride - 0.35 * thrown, -0.05, 0.30, 0.12];
        let goal = std::array::from_fn(|k| fail(goal[k], slack[k]));
        let s = Spring::follow(state.arm, goal, fail(11., 5.5), fail(0.58, 0.25), dt);
        state.arm = Some(s);
        let [back, out, bend, inward] = s.at;
        let out = out.clamp(fail(0.10, -0.10), 0.95);
        let collar = yaw(0.075 + 0.08 * across) * roll(-0.02 - mood.shoulder() + 0.07 * lame);
        let up = (j[CHEST].rotation * collar).conjugate() * Vec3::Z;
        let plumb = Quat::IDENTITY.slerp(Quat::from_rotation_arc(Vec3::Z, up), 0.9 * lame);
        let back = pitch(back.clamp(-0.55, 0.80));
        let upper = |aside: f32| plumb * roll(-out - self.spread - 0.53 * aside) * back;
        let bend = yaw(-inward) * pitch(-bend.clamp(0.25, 1.95));
        let elbow = |aside: f32| bend * roll(-1.76 * aside);
        // The hand closes with the effort and never lies quite still.
        let hold = 1.2 + 1.9 * brace + 0.7 * mood.tired - 0.8 * thrown;
        let mut arm = Arm {
            collar,
            upper: upper(0.),
            elbow: elbow(0.),
            wrist: pitch(-0.10 + 0.07 * drift(6, 0.41)),
            curl: n.curl(1, mood.t, fail(hold, 0.35)),
        };
        // It stays clear of the skirts, which swing further out in a fight
        // than in a walk.
        let aside = lame * self.crowded(j, 1, &arm, 0.024);
        arm.elbow = elbow(aside);
        arm.upper = upper(aside);
        self.pose_arm(j, 1, arm);
    }
}

/// Neck, face and empty arm as the walk alone would have them, each joint
/// as the one that carries it sees it.
pub(super) struct Loose([Rigid; ABOVE + 19]);

/// So many of them are above his chest, and the arm has the others.
const ABOVE: usize = 1 + FACE.len();

impl Loose {
    fn joints() -> impl Iterator<Item = [usize; 2]> {
        let arm = limb(1) + CLAVICLE..=limb(1) + HAND;
        let fingers = finger(1, 0)..finger(1, 0) + 15;
        let all = [NECK].into_iter().chain(FACE).chain(arm).chain(fingers);
        all.map(|i| [i, carrier(i).expect("all of them hang from the chest")])
    }

    pub fn of(j: &[Rigid; JOINTS]) -> Self {
        let mut own = [Rigid::ID; ABOVE + 19];
        for (own, [i, by]) in own.iter_mut().zip(Self::joints()) {
            *own = j[by].undo().then(j[i]);
        }
        Self(own)
    }

    /// Give this share of the arm and of the head back to the walk. The
    /// trunk below them stays where the fight has put it.
    pub fn keep(self, j: &mut [Rigid; JOINTS], arm: f32, head: f32) {
        let now = Self::of(j);
        for (k, [i, by]) in Self::joints().enumerate() {
            let share = if k < ABOVE { head } else { arm };
            j[i] = j[by].then(now.0[k].between(self.0[k], share));
        }
    }
}

impl Walk {
    /// How far the walk alone would lift the sword arm forward and bend it.
    pub(super) fn swinging(&self, j: &[Rigid; JOINTS]) -> [f32; 2] {
        let arm = &j[limb(0)..];
        let hang = self.arm_bind(0).rotation.conjugate() * Vec3::NEG_Z;
        let down = arm[CLAVICLE].rotation.conjugate() * (arm[ARM].rotation * hang);
        [
            (-down.y).atan2(-down.z),
            arm[ARM].rotation.angle_between(arm[FOREARM].rotation),
        ]
    }
}

#[cfg(test)]
mod tests;
