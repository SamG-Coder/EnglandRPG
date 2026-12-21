//! Pose-dependent ease for an already sewn armhole. The contact surface is
//! shared by the linen and outer wool. Store the spatial falloff in the cut,
//! then evaluate the joint motion once per arm per integration tick.

use super::{Frame, Vec3};
use crate::people::{
    ramp,
    skeleton::{ARM, CHEST, FOREARM, HAND, limb},
    stride::side,
};

/// All distances in the same metric fitting pose as the skeleton.
#[derive(Clone, Copy)]
pub(super) enum Sleeve {
    Cuff(f32),
    Elbow(f32),
    Upper {
        elbow: f32,
        chest: f32,
        gather: f32,
        gusset: f32,
        back: f32,
        cap: f32,
        rear: f32,
        fold: f32,
        inside: f32,
    },
}

impl Sleeve {
    pub(super) fn fit(p: Vec3, stature: f32, sewn: bool, room: f32) -> Option<Self> {
        let x = p.x.abs();
        let z = p.z - 0.674 * stature;
        if sewn && z < 0.95 {
            let wrist = p.z - 0.478 * stature;
            return Some(Self::Cuff(
                (0.022 - 0.005 * room) * ramp(0.95, 0.859, wrist),
            ));
        }
        // Give the point of the elbow more radial ease. The inner sleeve
        // gathers up the arm as it closes, avoiding inflation in the crook.
        let elbow = (0.013 + 0.012 * ramp(0.249, 0.273, x))
            * ramp(0.172, 0.206, x)
            * ramp(0.93, 1.09, z)
            * ramp(1.245, 1.087, z);
        let broad = 0.020 * ramp(0.183, 0.233, x) * ramp(0.93, 1.09, z) * ramp(1.29, 1.112, z);
        let elbow = elbow + (broad - elbow) * room;
        if z <= 1.055 || x <= 0.09 {
            return (elbow > 0.).then_some(Self::Elbow(elbow));
        }
        let gather = (1. - room)
            * ramp(0.187, 0.223, x)
            * ramp(-0.016, -0.067, p.y)
            * ramp(1.085, 1.156, z)
            * ramp(1.307, 1.202, z);
        let shoulder = p.z - 0.956 * stature;
        let chest = ramp(0.108, 0.168, x)
            * ramp(0.286, 0.223, x)
            * ramp(0.005, -0.072, p.y)
            * ramp(1.065, 1.170, z)
            * ramp(1.487, 1.405, shoulder);
        // When the elbow crosses the front of the chest, take up the
        // sleeve side of the fold while releasing its other side at the ribs.
        let sleeve_side = ramp(0.056, -0.010, p.y) * ramp(0.158, 0.184, x);
        let gusset = ramp(0.128, 0.157, x)
            * ramp(0.248, 0.194, x)
            * ramp(1.053, 1.098, z)
            * ramp(1.210, 1.132, z)
            * (1. - 1.47 * sleeve_side);
        // The back panel below the shoulder blade is drawn out by
        // extension. The top of the sleeve follows the shoulder's roll.
        let back = ramp(0.112, 0.178, x)
            * ramp(0.262, 0.212, x)
            * ramp(0.016, 0.105, p.y)
            * ramp(1.067, 1.170, z)
            * ramp(1.388, 1.26, z);
        let rear = ramp(0.096, 0.179, x)
            * ramp(0.271, 0.226, x)
            * ramp(0.033, 0.111, p.y)
            * ramp(1.137, 1.295, z)
            * ramp(1.497, 1.418, shoulder);
        // The gusset has two free creases in a close cut. Take out the
        // lower one as the elbow opens and release the front one on a
        // high reach. A second sleeve uses the eased, wider armhole.
        let inside = (1. - room)
            * ramp(0.170, 0.187, x)
            * ramp(0.241, 0.196, x)
            * ramp(0.089, 0.033, p.y)
            * ramp(-0.101, -0.045, p.y)
            * ramp(1.017, 1.086, z)
            * ramp(1.177, 1.110, z);
        let fold = (1. - room)
            * ramp(0.125, 0.162, x)
            * ramp(0.229, 0.188, x)
            * ramp(-0.057, -0.113, p.y)
            * ramp(1.093, 1.145, z)
            * ramp(1.293, 1.173, z);
        let cap = ramp(0.116, 0.182, x)
            * ramp(0.280, 0.237, x)
            * ramp(0.047, -0.020, p.y)
            * ramp(1.345, 1.400, shoulder)
            * ramp(1.512, 1.453, shoulder);
        Some(Self::Upper {
            elbow,
            gather,
            chest,
            gusset,
            back,
            cap,
            rear,
            fold,
            inside,
        })
    }

    pub(super) fn offset(self, arm: &Arm, outward: Vec3) -> Vec3 {
        match self {
            Self::Cuff(slack) => outward * (slack * arm.cuff),
            Self::Elbow(ease) => outward * (ease * arm.flex),
            Self::Upper {
                elbow,
                gather,
                chest,
                gusset,
                back,
                cap,
                rear,
                fold,
                inside,
            } => {
                outward * (elbow * arm.flex + back * arm.returning)
                    + arm.gather * gather
                    + arm.gusset * gusset
                    + arm.turn * chest
                    + arm.lift * cap
                    + arm.draw * rear
                    + arm.fold * fold
                    + arm.crease * inside
            }
        }
    }
}

pub(super) struct Arm {
    flex: f32,
    cuff: f32,
    returning: f32,
    gather: Vec3,
    gusset: Vec3,
    turn: Vec3,
    lift: Vec3,
    draw: Vec3,
    fold: Vec3,
    crease: Vec3,
}

impl Arm {
    pub(super) fn pose(frame: &Frame, i: usize) -> Self {
        let k = limb(i);
        let chest = frame.joints[CHEST].rotation;
        let upper = frame.joints[k + ARM].rotation;
        let fore = frame.joints[k + FOREARM].rotation;
        let wrist = fore.dot(frame.joints[k + HAND].rotation);
        let elbow = upper.dot(fore);
        // Work in the chest frame. Turning the actor or leaning the whole
        // torso must not move a sleeve if all relative joint angles are fixed.
        let arm = chest.conjugate() * upper;
        let down = arm * Vec3::NEG_Z;
        let sign = side(i);
        let crossing = ramp(0.410, 0.705, -down.y) * ramp(0.50, 0.11, sign * down.x);
        // Quaternions q and -q describe the same arm. Use one sign for
        // the twist so interpolation through a sign change stays smooth.
        let twist = sign * arm.z * arm.w.signum();
        let turn = ramp(0.18, 0.53, -twist);
        let release = 0.025 * ramp(0.05, 0.19, -twist) * ramp(0.81, 0.98, -down.z);
        let reach = 0.017 * ramp(0.72, 0.90, -down.y);
        Self {
            flex: (1. - elbow * elbow).max(0.),
            cuff: ramp(0.04, 0.20, 1. - wrist * wrist),
            gather: upper * Vec3::Z * (0.027 * ramp(0.46, 0.205, elbow * elbow)),
            returning: 0.050 * ramp(0.025, 0.28, down.y),
            gusset: chest * Vec3::new(sign * 0.0195, 0.025, -0.014) * (0.72 * crossing),
            turn: chest * Vec3::new(sign * 0.033, -0.073, 0.) * turn,
            // Draw the front fold over the ribs when the upper arm rotates
            // at the side. A raised arm instead pulls it towards the shoulder.
            fold: chest * Vec3::X * (sign * (release - reach)),
            draw: chest * Vec3::new(sign * 0.027, 0.006, 0.) * ramp(0.12, 0.27, twist),
            crease: chest
                * Vec3::new(-sign * 0.004, -0.016, -0.004)
                * ramp(0.10, 0.54, -down.y)
                * ramp(0.02, 0.10, sign * down.x),
            lift: chest * Vec3::Z * (0.020 * ramp(0.41, 0.9, (-down.y).max(down.x.abs() * 0.8))),
        }
    }
}
