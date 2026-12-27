//! A small axial chain, paired arms, and analytic two-link leg solves.
//! All poses transform from the same relaxed bind, including the feet.
//! Local forward is -Y. Move the root instance outside of skinning.
use super::{
    Press, Rigid, Walk, gaze,
    life::{Drive, Vital},
    ramp,
    stride::side,
};
use glam::{Mat4, Quat, Vec2, Vec3};

pub(crate) const PELVIS: usize = 0;
pub(crate) const WAIST: usize = 1;
pub(crate) const CHEST: usize = 2;
pub(crate) const NECK: usize = 3;
pub(crate) const HEAD: usize = 4;
pub(crate) const CLAVICLE: usize = 0;
pub(crate) const ARM: usize = 1;
pub(crate) const FOREARM: usize = 2;
pub(crate) const HAND: usize = 3;
pub(crate) const THIGH: usize = 4;
pub(crate) const SHIN: usize = 5;
pub(crate) const FOOT: usize = 6;
pub(crate) const TOE: usize = 7;
pub(crate) const fn limb(leg: usize) -> usize {
    5 + 8 * leg
}
pub(crate) const fn finger(hand: usize, digit: usize) -> usize {
    limb(2) + (hand * 5 + digit) * 3
}
pub(super) const EYE: usize = finger(2, 0);
/// Upper then lower lid of each eye. They turn about the eye's own centre.
pub(super) const LID: usize = EYE + 2;
/// Front of the lower ribs and the belly. It rides on the chest.
pub(super) const BREATH: usize = LID + 4;
/// The jaw, then the upper and the lower lip.
pub(super) const JAW: usize = BREATH + 1;
pub(super) const LIP: usize = JAW + 1;
pub(crate) const JOINTS: usize = LIP + 2;
/// Joints that ride on the skull.
pub(crate) const FACE: [usize; 10] = [
    HEAD,
    EYE,
    EYE + 1,
    LID,
    LID + 1,
    LID + 2,
    LID + 3,
    JAW,
    LIP,
    LIP + 1,
];

/// The joint that carries another one.
pub(super) fn carrier(joint: usize) -> Option<usize> {
    let (body, hands, bones) = (limb(0), finger(0, 0), limb(1) - limb(0));
    if joint < body {
        return joint.checked_sub(1);
    }
    if joint < hands {
        return Some(match (joint - body) % bones {
            CLAVICLE => CHEST,
            THIGH => PELVIS,
            _ => joint - 1,
        });
    }
    if joint < EYE {
        let (hand, digit) = (finger(1, 0) - hands, finger(0, 1) - hands);
        let first = (joint - hands).is_multiple_of(digit);
        let palm = limb((joint - hands) / hand) + HAND;
        return Some(if first { palm } else { joint - 1 });
    }
    Some(if joint == BREATH { CHEST } else { HEAD })
}

#[derive(Debug, Clone)]
pub(crate) struct Frame {
    pub time: f32,
    pub root: Vec3,
    /// Live poses own their world transform. Recorded walks are local to
    /// the placement stored with the fitted actor.
    pub facing: Option<Quat>,
    pub joints: [Rigid; JOINTS],
    /// The seat below him, while there is one.
    pub press: Option<Press>,
    /// The height of the water that he is in, over his root.
    pub bath: Option<f32>,
    /// Nobody has seen him for a while, or he was put here unseen. His clothes
    /// come along with him.
    pub again: bool,
}

impl Frame {
    /// The same pose in a place whose measures lie so far from these.
    pub(crate) fn shift(&mut self, by: Vec3) {
        self.root += by;
    }

    /// What a display shows between two successive poses.
    pub(crate) fn between(&self, end: &Self, t: f32) -> Self {
        Self {
            time: self.time + (end.time - self.time) * t,
            root: self.root + (end.root - self.root) * t,
            facing: self
                .facing
                .zip(end.facing)
                .map(|(a, b)| if a == b { a } else { a.slerp(b, t) })
                .or(end.facing),
            joints: std::array::from_fn(|i| self.joints[i].between(end.joints[i], t)),
            press: end.press,
            bath: end.bath,
            again: false,
        }
    }

    /// Above the chest he has gone this far from the pose that he had before.
    /// Trunk and legs keep theirs.
    pub(crate) fn leave(&mut self, before: &[Rigid; JOINTS], share: f32) {
        let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
        let after = self.joints;
        for i in NECK..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i))) {
                let [start, end] = [before, &after].map(|j| j[by].undo().then(j[i]));
                self.joints[i] = self.joints[by].then(start.between(end, share));
            }
        }
    }

    /// The fingers of the right hand lie as in that pose.
    pub(crate) fn close(&mut self, pose: &[Rigid; JOINTS]) {
        let hand = limb(0) + HAND;
        let [to, from] = [self.joints[hand], pose[hand].undo()];
        let fingers = finger(0, 0)..finger(1, 0);
        let held = &pose[fingers.clone()];
        for (joint, held) in self.joints[fingers].iter_mut().zip(held) {
            *joint = to.then(from.then(*held));
        }
    }

    /// Approximate ground probes at the left and right ankle. Live frames
    /// include their world placement, as for the rendered body.
    pub(crate) fn foot_centres(&self) -> [Vec3; 2] {
        let base = self.placement(false);
        [1, 0].map(|i| {
            let ankle = Vec3::new(0.087 * side(i), 0.006, 0.);
            base.transform_point3(self.joints[limb(i) + FOOT].point(ankle))
        })
    }

    /// Which way is up for his head. His eyelids go along with it.
    pub(crate) fn crown(&self) -> Vec3 {
        self.joint(HEAD).rotation * Vec3::Z
    }

    /// One joint in the world, from the bind pose.
    pub(crate) fn joint(&self, i: usize) -> Rigid {
        let base = Rigid {
            rotation: self.facing.unwrap_or(Quat::IDENTITY),
            offset: self.root,
        };
        base.then(self.joints[i])
    }

    pub fn placement(&self, head: bool) -> Mat4 {
        let base = match self.facing {
            Some(rotation) => Mat4::from_rotation_translation(rotation, self.root),
            None => Mat4::from_translation(self.root),
        };
        if head {
            base * self.joints[HEAD].matrix()
        } else {
            base
        }
    }
}

pub(super) struct Leg {
    pub(super) hip: Vec3,
    pub(super) knee: Vec3,
    pub(super) ankle: Vec3,
    /// Thigh and shin.
    pub(super) a: f32,
    pub(super) b: f32,
}

pub(super) fn bone(start: Vec3, end: Vec3, from: Vec3, to: Vec3) -> Rigid {
    // Retain tiny rotations when a shin crosses its bind direction. Snapping
    // that rotation to identity pulls the ankle off its planted pivot.
    let bind = (end - start).normalize();
    let posed = (to - from).normalize();
    let scalar = 1. + bind.dot(posed);
    let rotation = if scalar < 1e-5 {
        Quat::from_rotation_arc(bind, posed)
    } else {
        Quat::from_vec4(bind.cross(posed).extend(scalar)).normalize()
    };
    Rigid {
        rotation,
        offset: from - rotation * start,
    }
}

impl Leg {
    pub(super) fn new(sign: f32, h: f32) -> Self {
        let hip = Vec3::new(0.087 * sign, 0.004, 0.876 + 0.696 * h);
        let knee = Vec3::new(0.086 * sign, -0.015, 0.482 + 0.414 * h);
        let ankle = Vec3::new(0.087 * sign, 0.006, 0.069);
        Self {
            hip,
            knee,
            ankle,
            a: hip.distance(knee),
            b: ankle.distance(knee),
        }
    }
    // Lower the centre of mass on long steps, leaving the target foot locked.
    pub(super) fn limit(&self, pelvis: Rigid, foot: Rigid) -> f32 {
        let d = foot.point(self.ankle) - pelvis.point(self.hip);
        d.z + ((self.a + self.b - 0.00068).powi(2) - d.truncate().length_squared())
            .max(0.)
            .sqrt()
    }

    /// The move that would bring an ankle back within reach of the hip.
    pub(super) fn shortfall(&self, pelvis: Rigid, foot: Rigid) -> Vec3 {
        let d = pelvis.point(self.hip) - foot.point(self.ankle);
        let len = d.length();
        d * ((len - (self.a + self.b - 0.00068)).max(0.) / len)
    }

    /// The same along the ground, as long as that is enough. A boot that
    /// stands is not moved by a hair.
    pub(super) fn drag(&self, pelvis: Rigid, foot: Rigid) -> Vec3 {
        let d = pelvis.point(self.hip) - foot.point(self.ankle);
        let most = (self.a + self.b - 0.00038).powi(2) - d.z * d.z;
        if most <= 0. {
            return self.shortfall(pelvis, foot);
        }
        let (flat, most) = (d.truncate(), most.sqrt());
        let far = flat.length();
        if far <= most {
            return Vec3::ZERO;
        }
        (flat * ((far - most) / far)).extend(0.)
    }

    pub(super) fn solve(&self, pelvis: Rigid, leg: &mut [Rigid]) {
        self.bend(pelvis, leg, self.ahead(pelvis, leg[FOOT]));
    }

    /// The knee opens half way between the hips and the toes.
    pub(super) fn ahead(&self, pelvis: Rigid, foot: Rigid) -> Vec3 {
        let bearing = Vec3::new(0.062 * self.hip.x.signum(), -1., 0.);
        let across = foot.rotation * Vec3::X;
        (pelvis.rotation + Quat::from_rotation_z(across.y.atan2(across.x))) * bearing
    }

    /// The same with the knee on a side of its own choice.
    pub(super) fn bend(&self, pelvis: Rigid, leg: &mut [Rigid], forward: Vec3) {
        let hip = pelvis.point(self.hip);
        let ankle = leg[FOOT].point(self.ankle);
        let axis = (ankle - hip).normalize();
        let len = hip.distance(ankle);
        let along = (len * len + self.a * self.a - self.b * self.b) / (2. * len);
        let lateral = (self.a * self.a - along * along).max(0.).sqrt();
        let knee = hip + along * axis + lateral * forward.reject_from_normalized(axis).normalize();
        leg[THIGH] = bone(self.hip, self.knee, hip, knee);
        leg[SHIN] = bone(self.knee, self.ankle, knee, ankle);
    }
}

fn lower(a: f32, b: f32) -> f32 {
    // Smooth the switch between support legs without exceeding either bound.
    let t = (0.00024 - (a - b).abs()).max(0.);
    a.min(b) - t * t / 0.00096
}

// A nearest-foot height clamp alone produces a jolt when support transfers.
// Filter the whole short support path, then anticipate any low points by
// lowering a smooth neighbourhood as a unit. Sample independent of frame rate.
#[derive(Debug)]
pub(super) struct Height(Vec<f32>);

impl Height {
    const RATE: f32 = 120.;
    fn build(walk: &Walk) -> Self {
        let n = ((walk.end() + 0.5) * Self::RATE).ceil() as usize;
        let bound: Vec<_> = (0..n)
            .map(|i| walk.support_frame(i as f32 / Self::RATE).root.z)
            .collect();
        let mut values = vec![0.; n];
        let kernel: [f32; 49] =
            std::array::from_fn(|i| (-0.5 * ((i as f32 - 24.) / 7.5).powi(2)).exp());
        let sum = kernel.iter().sum::<f32>();
        for (i, z) in values.iter_mut().enumerate() {
            *z = kernel
                .iter()
                .enumerate()
                .map(|(k, w)| bound[(i + k).saturating_sub(24).min(n - 1)] * w)
                .sum::<f32>()
                / sum;
        }
        let kernel: [f32; 83] =
            std::array::from_fn(|i| (-0.5 * ((i as f32 - 41.) / 11.5).powi(2)).exp());
        let mut excess: Vec<_> = (0..n).filter(|&i| values[i] > bound[i] + 0.00001).collect();
        excess.sort_unstable_by(|&a, &b| (values[b] - bound[b]).total_cmp(&(values[a] - bound[a])));
        for i in excess {
            let e = values[i] - bound[i];
            if e > 0.00001 {
                for j in i.saturating_sub(41)..(i + 42).min(n) {
                    values[j] -= e * kernel[j + 41 - i];
                }
            }
        }
        Self(values)
    }

    fn at(&self, t: f32) -> f32 {
        let x = (t * Self::RATE).clamp(0., (self.0.len() - 1) as f32);
        let i = x as usize;
        let u = x - i as f32;
        let b = self.0[i];
        let c = self.0[(i + 1).min(self.0.len() - 1)];
        let ma = 0.5 * (c - self.0[i.saturating_sub(1)]);
        let mb = 0.5 * (self.0[(i + 2).min(self.0.len() - 1)] - b);
        b + (c - b) * (3. - 2. * u) * u * u + u * (1. - u) * ((1. - u) * ma - u * mb)
    }
}

struct Support {
    root: Vec3,
    drive: Drive,
    pelvis: Rigid,
    legs: [Leg; 2],
    contacts: [super::stride::Sole; 2],
}

/// Relative rotations. Both replay and live motion must use the same
/// anatomical pivots and inverse fitting transform, right out to the nails.
pub(super) struct Arm {
    pub collar: Quat,
    pub upper: Quat,
    pub elbow: Quat,
    pub wrist: Quat,
    /// Share of the relaxed bend, little finger to thumb.
    pub curl: [f32; 5],
}

impl Walk {
    pub(super) fn shoulder(&self, i: usize) -> Vec3 {
        let x = (0.204 - self.inset[0]) * side(i);
        Vec3::new(x, 0.019, 1.409 + 0.956 * self.stature)
    }

    pub(super) fn elbow(&self, i: usize) -> Vec3 {
        let x = (0.220 - self.inset[1]) * side(i);
        Vec3::new(x, 0.016, 1.111 + 0.674 * self.stature)
    }

    /// Undo the fitter's extra arm abduction in the plane of the palm.
    pub(super) fn arm_bind(&self, i: usize) -> Rigid {
        self.arm_out(i, -self.spread)
    }

    /// A fitted arm so many radians farther out. The 1.8 degree resting pitch
    /// is applied after splay in Stance.
    pub(super) fn arm_out(&self, i: usize, angle: f32) -> Rigid {
        let pitch = Quat::from_rotation_x(1.8_f32.to_radians());
        Rigid::about(
            self.shoulder(i),
            pitch * Quat::from_rotation_y(-side(i) * angle) * pitch.conjugate(),
        )
    }

    /// A fitted man whose arms are so many radians farther out.
    pub(super) fn opened(&self, angle: f32) -> [Rigid; JOINTS] {
        let mut j = [Rigid::ID; JOINTS];
        for i in 0..2 {
            let arm = self.arm_out(i, angle);
            j[limb(i) + ARM..=limb(i) + HAND].fill(arm);
            j[finger(i, 0)..finger(i, 0) + 15].fill(arm);
        }
        j
    }

    pub(super) fn pose_arm(&self, j: &mut [Rigid; JOINTS], i: usize, arm: Arm) {
        let h = self.stature;
        let s = side(i);
        let k = limb(i);
        let elbow = self.elbow(i);
        let wrist = Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h);
        let clavicle = Vec3::new(0., 0., 1.362 + 0.92 * h);
        j[k + CLAVICLE] = j[CHEST].child(clavicle, arm.collar);
        j[k + ARM] = j[k + CLAVICLE].child(self.shoulder(i), arm.upper);
        j[k + FOREARM] = j[k + ARM].child(elbow, arm.elbow);
        j[k + HAND] = j[k + FOREARM].child(wrist, arm.wrist);
        super::digits::close(j, i, h, arm.curl);
        if self.spread > 0. {
            let bind = self.arm_bind(i);
            for joint in &mut j[k + ARM..=k + HAND] {
                *joint = joint.then(bind);
            }
            for joint in &mut j[finger(i, 0)..finger(i, 0) + 15] {
                *joint = joint.then(bind);
            }
        }
    }

    fn support_frame(&self, time: f32) -> Support {
        let h = self.stature;
        let (mut root, phase, amount) = self.travel(time);
        let drive = Drive {
            time: f64::from(time),
            beat: phase,
            amount,
            run: 0.,
            drawn: 0.,
            swing: -phase.cos() * amount,
            shift: phase.sin() * amount,
            step: 0.66 * amount,
            thrust: Vec2::ZERO,
            climb: 0.,
            aside: 0.,
            steering: 0.,
            vital: Vital::recorded(f64::from(time), self.at_ease(time)),
            guard: 0.,
        };
        let pelvis = self.hips(&drive);

        let legs = [Leg::new(-1., h), Leg::new(1., h)];
        let contacts = [self.contact(0, time), self.contact(1, time)];
        let mut drop = -amount * (0.005 + 0.026 * phase.cos().powi(2));
        for (leg, c) in legs.iter().zip(&contacts) {
            let mut relative = c.foot;
            relative.offset -= root;
            drop = lower(drop, leg.limit(pelvis, relative));
        }
        root.z += drop;
        Support {
            root,
            drive,
            pelvis,
            legs,
            contacts,
        }
    }

    /// He stands easy until the first step is due and again after the last.
    fn at_ease(&self, now: f32) -> f32 {
        let (start, end) = (self.departure(), self.end());
        (1. - ramp(start - 0.36, start + 0.08, now)).max(ramp(end + 0.2, end + 1.9, now))
    }

    pub fn sample(&self, time: f32) -> Frame {
        let Support {
            mut root,
            drive,
            pelvis,
            legs,
            contacts,
        } = self.support_frame(time);
        let path = self.support.get_or_init(|| Height::build(self));
        // Both feet are down for good after the last step. The hips then
        // decide the height on their own.
        let done = ramp(self.end() + 0.12, self.end() + 0.45, time);
        let height = root.z.min(path.at(time));
        root.z = height + (root.z - height) * done;
        let mut j = [Rigid::ID; JOINTS];
        j[PELVIS] = pelvis;
        for (i, (leg, c)) in legs.iter().zip(contacts).enumerate() {
            let chain = &mut j[limb(i)..];
            chain[FOOT] = c.foot;
            chain[TOE] = c.toe;
            chain[FOOT].offset -= root;
            chain[TOE].offset -= root;
            leg.solve(pelvis, chain);
        }

        let look = gaze::follow(self, time, drive.amount, drive.leisure());
        self.embody(&mut j, &drive, &look);
        Frame {
            time,
            root,
            facing: None,
            joints: j,
            press: None,
            bath: None,
            again: false,
        }
    }
}
