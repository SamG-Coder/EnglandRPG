//! The shoulder girdle. Of every three degrees that an arm goes up, the collar
//! bone and the shoulder blade give about one: the joint itself rises and goes
//! back with the arm at his side, and forwards with the arm before him. How far
//! was measured with pins in the bone: McClure and others 2001,
//! doi.org/10.1067/mse.2001.112954, and Ludewig and others 2009,
//! doi.org/10.2106/JBJS.G.01483.
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, seen},
    ramp,
    skeleton::*,
};
use glam::{Quat, Vec3};

/// Up at the highest, back with the arm at his side, and forwards with the arm
/// before him, in degrees. The shapes of the skin in shoulders.hgs belong to them.
const UP: f32 = 18.;
const BACK: f32 = 14.;
const AHEAD: f32 = 7.;
/// The raise of the arm over which it happens. Below that only the arm moves.
const RAISED: [f32; 2] = [20., 160.];
/// An arm that is as good as straight.
const STRAIGHT: f32 = 0.9995;

/// How the girdle of the right side turns when that upper arm goes this way from
/// his chest.
fn turns(way: Vec3) -> Quat {
    let high = (-way.z).clamp(-1., 1.).acos().to_degrees();
    let flat = way.truncate().length().max(1e-6);
    let side = (-way.x / flat).clamp(0., 1.);
    let ahead = if way.y < 0. {
        high.to_radians().sin()
    } else {
        0.
    };
    let share = ramp(RAISED[0], RAISED[1], high);
    let back = (BACK * side - AHEAD * (1. - side) * ahead) * share.sqrt();
    Quat::from_rotation_z(back.to_radians()) * Quat::from_rotation_y((UP * share).to_radians())
}

/// What a bone does that goes from one end to another place, by the shortest way.
fn led(bone: Rigid, [from, to]: [Vec3; 2], [new, end]: [Vec3; 2]) -> Rigid {
    let turn = Quat::from_rotation_arc((to - from).normalize(), (end - new).normalize());
    Rigid {
        rotation: turn * bone.rotation,
        offset: new + turn * (bone.offset - from),
    }
}

impl Walk {
    /// Lets both shoulders go with his arms, however these came to be where they
    /// are. His hands stay where they are, and what they hold with them.
    pub(crate) fn girds(&self, frame: &mut Frame) {
        let j = &mut frame.joints;
        let middle = Vec3::Z * (1.362 + 0.92 * self.stature);
        for i in [0, 1] {
            let k = limb(i);
            let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
            let own = self.right_arm().map(see);
            let chest = seen(i, j[CHEST]);
            let hangs = see(own[1] - own[0]);
            let collar = chest.undo().then(seen(i, j[k + CLAVICLE]));
            let old = [0, 1, 2].map(|n| j[k + ARM + n].point(own[n]));
            let bones = [0, 1, 2].map(|n| j[k + ARM + n]);
            // The way of the upper arm depends on where the joint has gone.
            let mut upper = bones[0];
            for _ in 0..3 {
                let way = chest.rotation.conjugate() * (seen(i, upper).rotation * hangs);
                let by = Rigid::about(middle, turns(way.normalize()));
                j[k + CLAVICLE] = seen(i, chest.then(by).then(collar));
                let joint = j[k + CLAVICLE].point(own[0]);
                let [elbow, wrist] = bent(joint, old);
                upper = led(bones[0], [old[0], old[1]], [joint, elbow]);
                j[k + ARM] = upper;
                j[k + FOREARM] = led(bones[1], [old[1], old[2]], [elbow, wrist]);
                j[k + HAND].offset = bones[2].offset + wrist - old[2];
            }
            // Only an arm that is too short takes its hand along.
            let by = j[k + HAND].offset - bones[2].offset;
            for finger in &mut j[finger(i, 0)..finger(i + 1, 0)] {
                finger.offset += by;
            }
        }
    }
}

/// Elbow and wrist of an arm whose shoulder is there now, while its hand stays and
/// its elbow looks where it did.
fn bent(joint: Vec3, [shoulder, elbow, wrist]: [Vec3; 3]) -> [Vec3; 2] {
    let [upper, fore] = [shoulder.distance(elbow), elbow.distance(wrist)];
    let way = wrist - joint;
    let far = way
        .length()
        .min(STRAIGHT * (upper + fore))
        .max((upper - fore).abs() + 1e-3);
    let ahead = way.normalize();
    let along = (upper * upper - fore * fore + far * far) / (2. * far);
    let out = (elbow - shoulder).reject_from_normalized(ahead);
    let out = out
        .try_normalize()
        .unwrap_or_else(|| ahead.any_orthonormal_vector());
    let off = (upper * upper - along * along).max(0.).sqrt();
    [joint + along * ahead + off * out, joint + far * ahead]
}

#[cfg(test)]
mod tests;
