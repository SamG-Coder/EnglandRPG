//! Bind the fitted exterior in metres. Use identical weights at shared
//! positions, including split normals and the roots of individual fibres.
use super::{Rigid, Walk};
use super::{ramp, skeleton::*};
use glam::{Quat, Vec3, Vec4};

#[repr(C)]
#[derive(Default, Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub(crate) struct Weights {
    pub joint: [u8; 4],
    pub weight: [u16; 2],
}

impl Weights {
    /// A rigid contact cell belongs to the strongest of its surface drivers.
    pub(crate) fn dominant(self) -> usize {
        let [a, b] = self.weight;
        let c = u16::MAX.saturating_sub(a.saturating_add(b));
        let joint = self.joint[if a >= b && a >= c {
            0
        } else if b >= c {
            1
        } else {
            2
        }] as usize;
        // To whoever strikes it the jaw is a part of the head.
        if (JAW..JOINTS).contains(&joint) {
            HEAD
        } else {
            joint
        }
    }

    // The garments blend eight nodes at once with it. The layer audit needs one.
    #[cfg_attr(not(test), allow(dead_code))]
    // Same signed dual-quaternion blend as articulate.comp. The solver
    // uses the same joints and quantisation as the visible surface.
    pub(crate) fn resolve(self, palette: &[[[f32; 4]; 2]]) -> Rigid {
        let [a, b] = self.weight.map(|x| x as f32 / 65535.);
        let mut q = Vec4::ZERO;
        let mut d = Vec4::ZERO;
        for (k, w) in self.joint.into_iter().zip([a, b, (1. - a - b).max(0.)]) {
            if w == 0. {
                continue;
            }
            let [r, t] = palette[k as usize].map(Vec4::from_array);
            let w = if q.dot(r) < 0. { -w } else { w };
            q += w * r;
            d += w * t;
        }
        let norm = q.length_recip();
        let rotation = Quat::from_vec4(q * norm);
        let t = Quat::from_vec4(d * norm) * rotation.conjugate();
        Rigid {
            rotation,
            offset: Vec3::new(t.x, t.y, t.z) * 2.,
        }
    }

    pub(super) fn pair(a: usize, b: usize, t: f32) -> Self {
        Self::blend(a, b, b, t, 0.)
    }

    pub(super) fn blend(a: usize, b: usize, c: usize, v: f32, w: f32) -> Self {
        let total = (65535. * (v + w)).round() as u16;
        let b_weight = ((65535. * v).round() as u16).min(total);
        Self {
            joint: [a as u8, b as u8, c as u8, 0],
            weight: [65535 - total, b_weight],
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, serde::Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum Region {
    Body,
    Lower,
    Gaze,
    /// Stiff and worn on the head, like a helmet.
    Head,
    /// A garment without a pattern. Every corner says itself how much of it
    /// belongs to a sleeve.
    Sewn,
}

pub(crate) fn weights(p: Vec3, walk: &Walk, region: Region, sleeve: Option<f32>) -> Weights {
    let h = walk.stature;
    let i = usize::from(p.x > 0.);
    if region == Region::Gaze {
        return Weights::pair(EYE + i, EYE + i, 0.);
    }
    if region == Region::Head {
        return Weights::pair(HEAD, HEAD, 0.);
    }
    let k = limb(i);
    let x = walk.aside(p);
    let z = p.z;
    let hand = z - 0.478 * h;
    let elbow = z - 0.674 * h;
    let shoulder = z - 0.956 * h;
    let limit = gap(p, h);
    // A sleeve can pass within millimetres of the shirt body. Carry its
    // support from the pattern until it merges into the shoulder cap.
    let cap = |height| {
        let border =
            0.024 * ramp(0.044, 0.147, (p.y - 0.015).abs()) * (1. - ramp(1.204, 1.360, shoulder));
        ramp(0.139 + border, 0.224 + border, x) * (1. - ramp(1.38, 1.479, height))
    };
    let arm = if let Some(sewn) = sleeve {
        // Retain the two sides of the underarm until the same height as
        // the wearer's axilla. Blending earlier drags the back panel off
        // the ribs when the arm reaches forward.
        let join = ramp(1.091, 1.147, elbow);
        let front = ramp(0.156, 0.205, x);
        let rear = ramp(0.033, 0.101, p.y);
        let top = ramp(1.207, 1.319, elbow);
        // The eased cloth sits above the deltoid on the front shoulder.
        let rise = 0.019 * ramp(0.130, 0.211, x) * ramp(0.090, 0.042, p.y);
        let armhole = cap(shoulder - rise);
        let lower = front * (1. - rear) + armhole * rear;
        let yoke = lower * (1. - top) + armhole * top;
        sewn * (1. - join) + yoke * join
    } else if region == Region::Lower || hand < 0.610 || shoulder > 1.479 {
        0.
    } else {
        let gap = ramp(limit - 0.002, limit + 0.002, x);
        let attach = ramp(1.091, 1.147, elbow);
        gap * (1. - attach) + attach * cap(shoulder)
    };
    if shoulder > 1.279 {
        if arm > 0. {
            return beside(p, walk, arm);
        }
        let neck = ramp(1.377, 1.480, shoulder);
        let mouth = walk.mouth.as_ref();
        if let Some(own) = mouth.and_then(|it| it.weights(p - Vec3::Z * h, 1. - neck)) {
            return own;
        }
        return throat(p, walk);
    }
    if arm > 0. {
        if hand < 0.828 && sleeve.is_none() {
            if walk.spread > 0. {
                let original = walk.arm_bind(i).point(p);
                return super::digits::bind(
                    i,
                    original.x.abs(),
                    original.y,
                    original.z - 0.478 * h,
                );
            }
            return super::digits::bind(i, x, p.y, hand);
        }
        if elbow < 0.924 {
            return Weights::pair(k + HAND, k + FOREARM, ramp(0.828, 0.893, hand));
        }
        return beside(p, walk, arm);
    }

    let x = p.x.abs();
    // The hem of a long gown hangs from the hips and the shins. With the foot
    // it would tear off from the cloth above it.
    if z < 0.189 && sleeve.is_none() {
        // The angled instep and laced quarters share a continuous field
        // from the toe break up to the shin, including the ankle folds.
        // Spread the bend over 50 mm around the ball of the foot so that
        // the upper leather can compress through a full running push-off.
        let toe = ramp(0.110, 0.160, -p.y);
        let ankle = ramp(0.031, 0.163, z) * (1. - ramp(0.074, 0.138, -p.y));
        return Weights::blend(k + FOOT, k + TOE, k + SHIN, toe, ankle * (1. - toe));
    }
    let knee = z - 0.414 * h;
    let hip = z - 0.696 * h;
    if hip < 0.951 {
        // Share the bend over the full adductor, tapering to the centre
        // seam of the gusset. Short ramps here tear fine linen stitches.
        let u = (x / 0.191).min(1.);
        let across = u * (1.5 - 0.5 * u * u);
        // A single skirt spans both thighs below the crotch. Do not
        // inherit the independent inside-leg split of the close hose.
        let inner = if sleeve.is_some() {
            across
        } else {
            1. - (1. - across) * ramp(0.484, 0.677, hip)
        };
        let bend = inner * (1. - ramp(0.549, 0.934, hip));
        // Keep a short arc on the kneecap. Deep flexion compresses the
        // sides as well as the back, so let both spread into calf and thigh.
        let central = 1. - ramp(0.033, 0.068, (x - 0.087).abs());
        let front = 1. - ramp(-0.081, 0.005, p.y);
        let hollow = 0.150 * (1. - central * front);
        let calf = 1. - ramp(0.421 - hollow, 0.550 + hollow, knee);
        return Weights::blend(PELVIS, k + THIGH, k + SHIN, bend * (1. - calf), bend * calf);
    }
    if hip < 1.004 {
        return Weights::pair(PELVIS, WAIST, ramp(0.953, 1.004, hip));
    }
    trunk(p, walk)
}

/// How much of a place goes with the chin of a man whose mouth stays shut.
/// Bone reaches lower in front than at the nape. If the neck carried the chin,
/// it would stay behind and lie askew whenever he looks aside.
fn chin(p: Vec3, walk: &Walk) -> f32 {
    if walk.mouth.is_some() || !(1.42..1.56).contains(&p.z) {
        return 0.;
    }
    let under = 1. - ramp(0.004, 0.036, super::mouth::below_jaw(p));
    let front = 1. - ramp(-0.060, -0.015, p.y);
    // Below the bone it ends before the collar begins.
    let side = ramp(0.028, 0.046, p.x.abs()) * (1. - ramp(1.481, 1.500, p.z));
    // Farther out than her jaw reaches, a veil falls past it to the shoulder.
    let past = if walk.is_woman() {
        ramp(0.055, 0.080, p.x.abs())
    } else {
        0.
    };
    under * front * (1. - side) * (1. - past)
}

/// Between chest and head, for whatever the jaw does not take along.
pub(super) fn throat(p: Vec3, walk: &Walk) -> Weights {
    // Along the clavicle, retain a continuously varying shoulder
    // contribution even where the deltoid influence reaches zero.
    let h = walk.stature;
    let k = limb(usize::from(p.x > 0.));
    let shoulder = p.z - 0.956 * h;
    let lateral = ramp(0.046, 0.139, p.x.abs());
    let chin = chin(p - Vec3::Z * h, walk);
    if shoulder < 1.480 {
        let collar = ramp(1.279, 1.410, shoulder);
        let neck = ramp(1.377, 1.480, shoulder);
        if chin > 0. {
            // Three bones at most. A veil would tear if the greater of two
            // shares ended where the chin begins.
            let clavicle = collar * lateral * (1. - chin);
            let chest = (1. - neck * (1. - lateral)) * (1. - chin) - clavicle;
            if walk.is_woman() && clavicle > chest {
                return Weights::blend(NECK, k + CLAVICLE, HEAD, clavicle, chin);
            }
            return Weights::blend(CHEST, NECK, HEAD, neck * (1. - chin), chin);
        }
        return Weights::blend(
            CHEST,
            k + CLAVICLE,
            NECK,
            collar * lateral,
            neck * (1. - lateral),
        );
    }
    let head = ramp(1.481, 1.545, p.z - h).max(chin);
    // It ends below a jaw that moves, where the weights are other ones.
    let above = (walk.mouth.as_ref()).map_or(0., |_| ramp(1.481, 1.491, p.z - h));
    let collar = lateral * (1. - above) * (1. - head);
    Weights::blend(NECK, k + CLAVICLE, HEAD, collar, head)
}

impl Walk {
    /// How far to the side a place would lie on a man. Arms and shoulders of
    /// a woman are nearer to the middle, and her hands are not.
    pub(super) fn aside(&self, p: Vec3) -> f32 {
        let x = p.x.abs();
        if !self.is_woman() {
            return x;
        }
        let [shoulder, elbow] = self.inset;
        let h = self.stature;
        let joint = [0.854 + 0.478 * h, 1.111 + 0.674 * h, 1.409 + 0.956 * h];
        let part = |a: usize| ((p.z - joint[a]) / (joint[a + 1] - joint[a])).clamp(0., 1.);
        let near = elbow * part(0) + (shoulder - elbow) * part(1);
        x + near * (x / 0.120).min(1.)
    }
}

/// How far from the middle of him his arm and his trunk part on a standing
/// man of this stature.
pub(super) fn gap(p: Vec3, h: f32) -> f32 {
    let [hand, elbow] = [p.z - 0.478 * h, p.z - 0.674 * h];
    0.194 - 0.020 * ramp(0.86, 1.09, hand) + 0.007 * ramp(1.106, 1.165, elbow)
}

/// What moves a place over his ribs or on his arm, of which the arm has this
/// share.
pub(super) fn beside(p: Vec3, walk: &Walk, arm: f32) -> Weights {
    let h = walk.stature;
    let k = limb(usize::from(p.x > 0.));
    let [elbow, shoulder] = [p.z - 0.674 * h, p.z - 0.956 * h];
    if shoulder > 1.279 {
        let collar = ramp(1.279, 1.410, shoulder);
        return Weights::blend(CHEST, k + CLAVICLE, k + ARM, (1. - arm) * collar, arm);
    }
    if arm == 0. {
        return trunk(p, walk);
    }
    // A flexed elbow compresses the inside of the arm. A short ramp
    // here folds both the forearm and its cuff through the upper arm.
    let below = 1. - ramp(0.993, 1.259, elbow);
    Weights::blend(CHEST, k + ARM, k + FOREARM, arm * (1. - below), arm * below)
}

/// Above the belt the front gives way to a breath. The share stays small enough
/// that a cell still belongs to the waist or the chest.
pub(super) fn trunk(p: Vec3, walk: &Walk) -> Weights {
    let h = walk.stature;
    let [x, hip, shoulder] = [p.x.abs(), p.z - 0.696 * h, p.z - 0.956 * h];
    let front = ramp(0.020, -0.070, p.y) * (1. - ramp(0.060, 0.135, x));
    let level = ramp(1.012, 1.105, hip) * (1. - ramp(1.165, 1.279, shoulder));
    let breath = 0.3 * front * level;
    let chest = ramp(1.004, 1.099, hip) * (1. - breath);
    Weights::blend(WAIST, CHEST, BREATH, chest, breath)
}

#[test]
fn a_skirt_beside_the_hand_hangs_from_the_hips() {
    let walk = super::tests::level(0.);
    let arm = |p: Vec3, share: f32| {
        let own = weights(p, &walk, Region::Sewn, Some(share));
        let left = 65535 - u32::from(own.weight[0]) - u32::from(own.weight[1]);
        let all = [u32::from(own.weight[0]), u32::from(own.weight[1]), left];
        let k = limb(usize::from(p.x > 0.));
        let on = [k + ARM, k + FOREARM, k + HAND];
        let own = own.joint.iter().zip(all);
        own.filter(|(j, _)| on.contains(&usize::from(**j)))
            .map(|(_, w)| w)
            .sum::<u32>()
    };
    // The same place, once on the skirt and once on the cuff.
    for x in [-0.24, 0.24] {
        let hem = Vec3::new(x, 0., 0.85);
        assert_eq!(arm(hem, 0.), 0);
        assert!(arm(hem, 1.) > 65000);
    }
    // At the armpit the two pass into each other.
    let pit = Vec3::new(0.18, 0., 1.10);
    let [none, half, all] = [0., 0.5, 1.].map(|share| arm(pit, share));
    assert!(none < half && half < all);
}

#[test]
fn the_hem_of_a_long_gown_does_not_go_with_the_foot() {
    let walk = super::tests::level(0.);
    let shares = |x: f32, y: f32, z: f32| {
        let own = weights(Vec3::new(x, y, z), &walk, Region::Sewn, Some(0.));
        let left = 65535 - u32::from(own.weight[0]) - u32::from(own.weight[1]);
        let all = [u32::from(own.weight[0]), u32::from(own.weight[1]), left];
        let mut each = [0u32; JOINTS];
        for (j, w) in own.joint.iter().zip(all) {
            each[usize::from(*j)] += w;
        }
        each
    };
    for x in [-0.25, -0.1, 0.02, 0.18] {
        for y in [-0.2, 0., 0.15] {
            // The cloth just above the ankle and all of it below move as one.
            let above = shares(x, y, 0.195);
            for z in [0.03, 0.1, 0.185] {
                let hem = shares(x, y, z);
                let k = limb(usize::from(x > 0.));
                assert_eq!(hem[k + FOOT] + hem[k + TOE], 0, "{x} {y} {z}");
                assert!(hem.iter().zip(above).all(|(a, b)| a.abs_diff(b) < 700));
            }
        }
    }
}

#[test]
fn a_veil_that_falls_past_her_jaw_does_not_tear() {
    let mut walk = super::tests::level(0.);
    walk.stature = -0.126;
    let shares = |p: Vec3, walk: &Walk| {
        let own = throat(p, walk);
        let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
        let mut each = [0f32; JOINTS];
        for (j, w) in own.joint.into_iter().zip([a, b, 1. - a - b]) {
            each[usize::from(j)] += w;
        }
        each
    };
    let worst = |walk: &Walk| {
        let mut most = 0f32;
        for i in 0..60 {
            for (j, y) in (0..80).flat_map(|j| [-0.09, -0.07, -0.05].map(|y| (j, y))) {
                let p = Vec3::new(0.060 + 0.002 * i as f32, y, 1.304 + 0.002 * j as f32);
                let here = shares(p, walk);
                for step in [Vec3::X, Vec3::Z] {
                    let there = shares(p + 0.002 * step, walk);
                    let apart = here.iter().zip(there).map(|(a, b)| (a - b).abs());
                    most = most.max(apart.sum());
                }
            }
        }
        most
    };
    // The coifs of the men are fitted to what they have always followed.
    assert!(worst(&walk) > 1.);
    walk.inset = [0.037, 0.029];
    let most = worst(&walk);
    assert!(most < 0.45, "{most}");
}
