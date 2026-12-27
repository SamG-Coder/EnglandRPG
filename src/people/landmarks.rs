//! Places on the body by which a movement is measured, as those are who wear
//! balls on their joints in the motion studio.
use super::{Rigid, Walk, skeleton::*, stride::side};
use glam::Vec3;

/// A place on somebody as he was fitted, and the joint that carries it.
pub(crate) struct Landmark {
    pub name: &'static str,
    pub joint: usize,
    pub at: Vec3,
}

const LIMBS: [[&str; 10]; 2] = [
    [
        "right shoulder",
        "right elbow",
        "right wrist",
        "right knuckles",
        "right hip",
        "right knee",
        "right ankle",
        "right heel",
        "right ball",
        "right toe",
    ],
    [
        "left shoulder",
        "left elbow",
        "left wrist",
        "left knuckles",
        "left hip",
        "left knee",
        "left ankle",
        "left heel",
        "left ball",
        "left toe",
    ],
];

impl Walk {
    pub(crate) fn landmarks(&self) -> Vec<Landmark> {
        let h = self.stature;
        let mut all = vec![];
        let mut add = |name, joint, at| all.push(Landmark { name, joint, at });
        let middle = |z: f32| Vec3::new(0., 0.01, z);
        add("pelvis", PELVIS, middle(0.90 + 0.7 * h));
        add("waist", WAIST, middle(1.06 + 0.78 * h));
        add("chest", CHEST, middle(1.28 + 0.88 * h));
        add("neck", CHEST, middle(1.44 + 0.96 * h));
        add("head", HEAD, middle(1.56 + h));
        add("crown", HEAD, middle(1.74 + h));
        for (i, names) in LIMBS.iter().enumerate() {
            let (k, s) = (limb(i), side(i));
            let leg = Leg::new(s, h);
            let ankle = leg.ankle;
            // The arms were farther out when he was fitted.
            let fitted = self.arm_bind(i).undo();
            let wrist = Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h);
            let sole = |y: f32| Vec3::new(ankle.x, y, self.sole_z);
            let places = [
                (k + ARM, fitted.point(self.shoulder(i))),
                (k + FOREARM, fitted.point(self.elbow(i))),
                (k + HAND, fitted.point(wrist)),
                (k + HAND, fitted.point(wrist - 0.085 * Vec3::Z)),
                (k + THIGH, leg.hip),
                (k + SHIN, leg.knee),
                (k + FOOT, ankle),
                (k + FOOT, sole(0.065)),
                (k + FOOT, sole(-0.095)),
                (k + TOE, sole(-0.185)),
            ];
            for (name, (joint, at)) in names.iter().zip(places) {
                add(name, joint, at);
            }
        }
        all
    }
}

/// Where somebody's landmarks are in the world.
pub(crate) fn seen(marks: &[Landmark], frame: &Frame) -> Vec<Vec3> {
    let at = |mark: &Landmark| -> Vec3 {
        let joint: Rigid = frame.joint(mark.joint);
        joint.point(mark.at)
    };
    marks.iter().map(at).collect()
}
