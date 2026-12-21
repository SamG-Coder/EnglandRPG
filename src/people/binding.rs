//! Bind the fitted exterior in metres. Use identical weights at shared
//! positions, including split normals and the roots of individual fibres.
use super::Rigid;
use super::{ramp, skeleton::*};
use glam::{Quat, Vec3, Vec4};

#[repr(C)]
#[derive(Default, Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub(crate) struct Weights {
    pub joint: [u8; 4],
    pub weight: [u16; 2],
}

impl Weights {
    // Same signed dual-quaternion blend as articulate.comp. The solver
    // uses the same joints and quantisation as the visible surface.
    pub(super) fn resolve(self, palette: &[[[f32; 4]; 2]; JOINTS]) -> Rigid {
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
}

pub(crate) fn weights(p: Vec3, h: f32, region: Region) -> Weights {
    let i = usize::from(p.x > 0.);
    if region == Region::Gaze {
        return Weights::pair(EYE + i, EYE + i, 0.);
    }
    let k = limb(i);
    let x = p.x.abs();
    let z = p.z;
    let hand = z - 0.478 * h;
    let elbow = z - 0.674 * h;
    let shoulder = z - 0.956 * h;
    let limit = 0.194 - 0.020 * ramp(0.86, 1.09, hand) + 0.007 * ramp(1.106, 1.165, elbow);
    let arm = if region == Region::Lower || hand < 0.610 || shoulder > 1.479 {
        0.
    } else {
        let gap = ramp(limit - 0.002, limit + 0.002, x);
        let attach = ramp(1.117, 1.174, elbow);
        let border =
            0.024 * ramp(0.044, 0.147, (p.y - 0.015).abs()) * (1. - ramp(1.204, 1.360, shoulder));
        let sleeve = ramp(0.139 + border, 0.224 + border, x) * (1. - ramp(1.38, 1.479, shoulder));
        gap * (1. - attach) + attach * sleeve
    };
    if arm > 0. {
        if hand < 0.828 {
            return super::digits::bind(i, x, p.y, hand);
        }
        if elbow < 1.055 {
            return Weights::pair(k + HAND, k + FOREARM, ramp(0.828, 0.893, hand));
        }
        let below = 1. - ramp(1.055, 1.171, elbow);
        let collar = ramp(1.279, 1.410, shoulder);
        if collar > 0. {
            return Weights::blend(
                CHEST,
                k + CLAVICLE,
                k + ARM,
                (1. - arm) * collar * ramp(0.046, 0.185, x),
                arm,
            );
        }
        return Weights::blend(CHEST, k + ARM, k + FOREARM, arm * (1. - below), arm * below);
    }

    if z < 0.189 {
        // The angled instep and laced quarters share a continuous field
        // from the toe break up to the shin, including the ankle folds.
        let toe = ramp(0.116, 0.154, -p.y);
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
        let inner = 1. - (1. - across) * ramp(0.484, 0.677, hip);
        let bend = inner * (1. - ramp(0.549, 0.934, hip));
        // Behind the joint a short blend arc folds over itself in deep
        // flexion. Spread the compression into both muscle bellies while
        // keeping the leading patella and the tibial edge defined.
        let hollow = 0.044 * ramp(0.002, 0.071, p.y);
        let calf = 1. - ramp(0.421 - hollow, 0.550 + hollow, knee);
        return Weights::blend(PELVIS, k + THIGH, k + SHIN, bend * (1. - calf), bend * calf);
    }
    if hip < 1.064 {
        return Weights::pair(PELVIS, WAIST, ramp(0.953, 1.064, hip));
    }
    if shoulder < 1.377 {
        return Weights::pair(WAIST, CHEST, ramp(1.064, 1.117, hip));
    }
    if shoulder < 1.480 {
        return Weights::pair(
            CHEST,
            NECK,
            ramp(1.377, 1.480, shoulder) * (1. - ramp(0.051, 0.142, x)),
        );
    }
    Weights::pair(NECK, HEAD, ramp(1.481, 1.545, z - h))
}
