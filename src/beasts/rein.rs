//! The reins in the hands of a rider: one strap from ring to ring through both
//! of his fists. A man has more joints than a horse, and the card keeps places
//! for all of them, so nine that the horse has no use for carry the strap.
use super::{Build, COUNT, STORED};
use crate::people::{Frame, JOINTS, Rigid, Weights};
use glam::{Mat3, Quat, Vec3};

/// The lower jaw with the bit in it.
const JAW: usize = 6;
/// Four on the right half of the strap, four on the left one, and the one over
/// the neck between his hands.
const FIRST: usize = COUNT;
const EACH: usize = 4;
const MIDDLE: usize = FIRST + 2 * EACH;
const _: () = assert!(MIDDLE < JOINTS);

/// The middle line of its left half as tools/beasts/tack.py has made it, at even
/// steps from the ring to the middle, and which way its flat side looks there.
const LINE: [[f32; 6]; 14] = [
    [0.0435, -1.2088, 0.9684, 0.93, 0.10, -0.33],
    [0.0598, -1.1553, 0.9996, 0.93, -0.16, -0.33],
    [0.0828, -1.0887, 1.0410, 0.83, 0.06, -0.56],
    [0.1007, -1.0222, 1.0833, 0.97, -0.07, -0.24],
    [0.1104, -0.9541, 1.1267, 0.99, -0.14, 0.06],
    [0.1133, -0.8850, 1.1687, 0.98, -0.11, 0.14],
    [0.1120, -0.8140, 1.2080, 0.98, -0.08, 0.19],
    [0.1079, -0.7408, 1.2432, 0.95, -0.08, 0.29],
    [0.0998, -0.6684, 1.2779, 0.92, -0.08, 0.39],
    [0.0864, -0.5993, 1.3183, 0.90, -0.10, 0.43],
    [0.0689, -0.5357, 1.3649, 0.87, -0.12, 0.47],
    [0.0494, -0.4737, 1.4124, 0.78, -0.19, 0.60],
    [0.0326, -0.4012, 1.4396, 0.36, 0.15, 0.92],
    [0.0000, -0.3574, 1.4021, 0.00, 0.36, 0.93],
];
/// Where along that half its joints sit, and the last one is his fist.
const NODES: [f32; EACH] = [0.22, 0.44, 0.66, 0.88];
/// Up to here the strap goes with the ring alone.
const RING: f32 = 0.03;
/// Half of a fist, from the little finger to the thumb.
const FIST: f32 = 0.045;
/// So far from the skin of the neck the strap lies, in metres.
const OFF: f32 = 0.014;

/// What a hand holds: where the strap goes through the middle of the fist, and
/// the way to the thumb there.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Fist {
    pub at: Vec3,
    pub up: Vec3,
}

/// Its middle line and its flat side at this share of the left half.
fn made(u: f32) -> [Vec3; 2] {
    let x = u.clamp(0., 1.) * (LINE.len() - 1) as f32;
    let i = (x as usize).min(LINE.len() - 2);
    let row = |k: usize| {
        let [x, y, z, a, b, c] = LINE[k];
        [Vec3::new(x, y, z), Vec3::new(a, b, c)]
    };
    let ([a, n], [b, m]) = (row(i), row(i + 1));
    let t = x - i as f32;
    [a.lerp(b, t), n.lerp(m, t)]
}

/// Lies at a place, with Z along the strap and X out of its flat side.
fn lies(at: Vec3, along: Vec3, flat: Vec3) -> Rigid {
    let z = along.normalize_or(Vec3::Z);
    let x = flat
        .reject_from_normalized(z)
        .normalize_or(z.any_orthonormal_vector());
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(x, z.cross(x), z)),
        offset: at,
    }
}

/// How it was made at this share of one half, `s` is one for the left one.
fn rest(u: f32, s: f32) -> Rigid {
    let out = Vec3::new(s, 1., 1.);
    let [at, flat] = made(u);
    let along = if u >= 1. {
        // Both halves meet there, and the joint belongs to both.
        return lies(at, Vec3::NEG_X, flat);
    } else {
        made(u + 0.02)[0] - made(u - 0.02)[0]
    };
    lies(at * out, along * out, flat * out)
}

/// What carries a corner of the strap, by its place in the square stance of a
/// horse of the size that was shaped.
pub(crate) fn carries(p: Vec3) -> Weights {
    let s = if p.x < 0. { -1. } else { 1. };
    let near = Vec3::new(p.x.abs(), p.y, p.z);
    let share = |i: usize| i as f32 / 400.;
    let far = |i: &usize| made(share(*i))[0].distance_squared(near);
    let u = (0..=400).min_by(|a, b| far(a).total_cmp(&far(b)));
    let u = share(u.unwrap_or(0));
    let first = FIRST + if s < 0. { 0 } else { EACH };
    let k = NODES.iter().take_while(|node| u > **node).count();
    let joint = |k: usize| match k {
        0 => JAW,
        k if k > EACH => MIDDLE,
        k => first + k - 1,
    };
    let place = |k: usize| match k {
        0 => RING,
        k if k > EACH => 1.,
        k => NODES[k - 1],
    };
    let (from, to) = (place(k), place(k + 1));
    let t = ((u - from) / (to - from)).clamp(0., 1.);
    let more = (65535. * t * t * (3. - 2. * t)).round() as u16;
    Weights {
        joint: [joint(k) as u8, joint(k + 1) as u8, 0, 0],
        weight: [65535 - more, more],
    }
}

impl Build {
    /// Where the rings of the bit are in the world, the right one first.
    pub(crate) fn rings(&self, frame: &Frame) -> [Vec3; 2] {
        let size = self.withers / WITHERS;
        [-1., 1.].map(|s| {
            let ring = size * made(0.)[0] * Vec3::new(s, 1., 1.);
            Self::carries(frame, JAW).point(ring)
        })
    }

    /// Hang the strap between the bit and his fists, right and left. Each half
    /// sags by so many metres in its middle, and lies clear of the neck.
    pub(crate) fn rein(&self, frame: &mut Frame, fists: [Fist; 2], sags: [f32; 2]) {
        let size = self.withers / WITHERS;
        let home = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let own = home.undo();
        let rings = self.rings(frame).map(|p| own.point(p));
        let neck = ["neck-right", "neck-left"]
            .map(|name| own.point(self.point(frame, name).unwrap_or_default()));
        let across = (neck[1] - neck[0]).normalize_or(Vec3::X);
        let middle = 0.5 * (neck[0] + neck[1]);
        let broad = 0.5 * neck[0].distance(neck[1]) + OFF * size;
        let sized = |it: Rigid| Rigid {
            offset: size * it.offset,
            ..it
        };
        let mut put = |joint: usize, now: Rigid, was: Rigid| {
            frame.joints[joint] = now.then(sized(was).undo()).then(STORED.undo());
        };
        let fists = fists.map(|fist| Fist {
            at: own.point(fist.at),
            up: own.rotation * fist.up,
        });
        for (i, s) in [-1f32, 1.].into_iter().enumerate() {
            let (from, fist) = (rings[i], fists[i]);
            let to = fist.at - FIST * fist.up;
            let bow = |t: f32| 4. * t * (1. - t);
            let half = from.lerp(to, 0.5) - middle;
            let short = (broad - s * half.dot(across)).max(0.);
            let place =
                |t: f32| from.lerp(to, t) + bow(t) * (s * short * across - sags[i] * Vec3::Z);
            let flat = s * across;
            for (k, node) in NODES.iter().enumerate() {
                let now = if k + 1 == EACH {
                    lies(fist.at, fist.up, flat)
                } else {
                    let t = node / NODES[EACH - 1];
                    lies(place(t), place(t + 0.02) - place(t - 0.02), flat)
                };
                put(FIRST + i * EACH + k, now, rest(*node, s));
            }
        }
        // What is over between his hands lies on the neck before them.
        let [right, left] = fists;
        let between = 0.5 * (right.at + left.at) + size * Vec3::new(0., -0.030, -0.050);
        let up = right.up + left.up;
        let now = lies(between, right.at - left.at, up - Vec3::Y * 0.8);
        put(MIDDLE, now, rest(1., 1.));
    }
}

/// How high the horse is who was shaped, whom all these measures are from.
const WITHERS: f32 = 1.28;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::beasts::Pose;

    /// Where a corner that was made here is now, in the world.
    fn now(frame: &Frame, p: Vec3) -> Vec3 {
        let hold = carries(p);
        let share = f32::from(hold.weight[1]) / 65535.;
        let [a, b] = [0, 1].map(|k| Build::carries(frame, hold.joint[k] as usize).point(p));
        a.lerp(b, share)
    }

    #[test]
    fn the_strap_goes_from_the_bit_through_both_fists_and_clears_the_neck() {
        let build = Build::pony(1.).unwrap();
        for (turn, sag) in [(0., 0.06), (18., 0.02), (-18., 0.002)] {
            let mut pose = Pose::default();
            pose.bend(crate::beasts::NECK, [6., 0., turn]);
            let facing = Quat::from_rotation_z(0.7);
            let mut frame = build.frame(&pose, Vec3::new(3., -2., 0.4), facing, 0.);
            let home = frame.root;
            let fists = [-1f32, 1.].map(|s| Fist {
                at: home + facing * Vec3::new(0.08 * s, -0.35, 1.50),
                up: facing * Vec3::new(-0.2 * s, -0.4, 0.9).normalize(),
            });
            build.rein(&mut frame, fists, [sag; 2]);
            let neck = ["neck-right", "neck-left"].map(|n| build.point(&frame, n).unwrap());
            for (i, s) in [-1f32, 1.].into_iter().enumerate() {
                let out = Vec3::new(s, 1., 1.);
                let at = |u: f32| now(&frame, made(u)[0] * out);
                assert!(at(0.).distance(build.rings(&frame)[i]) < 1e-3);
                assert!(at(NODES[EACH - 1]).distance(fists[i].at) < 2e-3);
                // Nowhere is it torn or folded up.
                let points: Vec<_> = (0..=50).map(|n| at(n as f32 / 50.)).collect();
                let steps = points.windows(2).map(|p| p[0].distance(p[1]));
                let (least, most) = steps.fold((f32::MAX, 0f32), |(a, b), d| (a.min(d), b.max(d)));
                assert!(least > 0.006 && most < 0.07, "{turn} {s}: {least} {most}");
                let across = (neck[i] - neck[1 - i]).normalize();
                let near = points
                    .iter()
                    .min_by(|a, b| a.distance(neck[i]).total_cmp(&b.distance(neck[i])));
                let clear = (*near.unwrap() - neck[i]).dot(across);
                assert!(clear > -0.004, "{turn} {s}: {clear}");
            }
        }
    }

    #[test]
    fn every_corner_has_two_joints_that_the_strap_knows() {
        for i in 0..=60 {
            for s in [-1., 1.] {
                let hold = carries(made(i as f32 / 60.)[0] * Vec3::new(s, 1., 1.));
                assert_eq!(hold.weight[0].checked_add(hold.weight[1]), Some(65535));
                let known =
                    |j: u8| usize::from(j) == JAW || (FIRST..=MIDDLE).contains(&usize::from(j));
                assert!(known(hold.joint[0]) && known(hold.joint[1]));
            }
        }
    }
}
