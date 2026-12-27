//! Mass and sole geometry sampled from the same pose that skins the mesh.
use super::{Frame, Walk, skeleton::*, stride::side};
use glam::Vec3;

#[derive(Clone, Copy)]
pub(crate) struct Sole {
    pub heel: [Vec3; 2],
    pub toe: [Vec3; 2],
    pub ball: Vec3,
    pub reach: f32,
    pub knee: f32,
}
pub(crate) struct Stance {
    pub feet: [Sole; 2],
    pub mass_centre: Vec3,
    /// The middle of what hangs from his shoulders, and of what sits on his
    /// head.
    pub chest: Vec3,
    pub head: Vec3,
}

impl Walk {
    pub fn stance(&self, frame: &Frame) -> Stance {
        let base = frame.placement(false);
        let h = self.stature;
        let at = |joint: usize, x: Vec3| base.transform_point3(frame.joints[joint].point(x));
        let pelvis = at(PELVIS, Vec3::Z * (0.876 + 0.696 * h));
        let mut com = pelvis * 0.19
            + at(WAIST, Vec3::Z * (1.02 + 0.74 * h)) * 0.135
            + at(CHEST, Vec3::Z * (1.255 + 0.846 * h)) * 0.242
            + at(HEAD, Vec3::Z * (1.590 + h)) * 0.083;
        let feet = std::array::from_fn(|i| {
            let sign = side(i);
            let k = limb(i);
            let x = 0.087 * sign;
            let hip = at(PELVIS, Vec3::new(x, 0.004, 0.876 + 0.696 * h));
            let knee = at(k + SHIN, Vec3::new(sign * 0.086, -0.015, 0.482 + 0.414 * h));
            let ankle = at(k + FOOT, Vec3::new(x, 0.006, 0.069));
            let undo = self.arm_bind(i).matrix().inverse();
            let elbow = at(k + ARM, undo.transform_point3(self.elbow(i)));
            let wrist = at(
                k + HAND,
                undo.transform_point3(Vec3::new(0.246 * sign, -0.041, 0.854 + 0.478 * h)),
            );
            com += hip.lerp(knee, 0.46) * 0.093
                + knee.lerp(ankle, 0.48) * 0.045
                + ankle * 0.014
                + elbow * 0.015
                + wrist * 0.008;
            let lower = (ankle - knee).normalize_or(Vec3::NEG_Z);
            let upper = (knee - hip).normalize_or(Vec3::NEG_Z);
            let length = hip.distance(knee) + knee.distance(ankle);
            Sole {
                heel: [-0.04, 0.04]
                    .map(|offset| at(k + FOOT, Vec3::new(x + offset, 0.055, self.sole_z))),
                ball: at(k + FOOT, Vec3::new(x, -0.102, self.sole_z)),
                toe: [-0.037, 0.037]
                    .map(|offset| at(k + TOE, Vec3::new(x + offset, -0.183, self.sole_z))),
                reach: hip.distance(ankle) / length.max(0.2),
                knee: upper.dot(lower).clamp(-1., 1.).acos(),
            }
        });
        Stance {
            feet,
            mass_centre: com,
            chest: at(CHEST, Vec3::Z * (1.17 + 0.79 * h)),
            head: at(HEAD, Vec3::Z * (1.63 + h)),
        }
    }

    /// Vertical response to a stance load. Keep both soles on their
    /// assigned ground patches, or so much `lower`, and solve both link
    /// lengths again.
    pub fn compress(&self, frame: &mut Frame, amount: f32, lower: [f32; 2]) {
        if amount.abs() < 0.00001 {
            return;
        }
        let dz = Vec3::Z * amount;
        frame.root += dz;
        let pelvis = frame.joints[PELVIS];
        for (i, lower) in lower.into_iter().enumerate() {
            let leg = &mut frame.joints[limb(i)..];
            let back = dz + Vec3::Z * lower;
            leg[FOOT].offset -= back;
            leg[TOE].offset -= back;
            Leg::new(side(i), self.stature).solve(pelvis, leg);
        }
    }
}
