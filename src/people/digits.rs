//! Small changes in tension through the stride. The source hand is already
//! relaxed. Apply only the additional rotation about each fitted knuckle.
use super::{Rigid, Weights, ramp, skeleton::*, stride::side};
use glam::{Mat3, Quat, Vec3};

// Joint centres in the pronated palm, mm, from tools/people/rig/digits.py.
// Order from little finger to thumb. Reflect the palm before binding.
pub(super) const PIVOTS: [[[f32; 3]; 3]; 5] = [
    [
        [239.2, 8.1, 736.8],
        [233., 3.9, 718.6],
        [223.4, -1.5, 704.7],
    ],
    [
        [251.5, -10.5, 743.4],
        [247.3, -15.5, 706.9],
        [235.2, -22.1, 683.8],
    ],
    [
        [262.6, -31.7, 750.2],
        [258.1, -36.4, 706.6],
        [247.3, -41.9, 678.7],
    ],
    [
        [267.4, -59.6, 750.3],
        [263.9, -62.5, 713.5],
        [254.5, -66.3, 686.9],
    ],
    [
        [260.1, -68.3, 804.],
        [252.7, -88.3, 766.2],
        [243.7, -100., 740.1],
    ],
];

/// Out of the right palm, and across it from the little finger to the thumb.
pub(super) const PALM: Vec3 = Vec3::new(0.951, -0.309, 0.);
pub(super) const ACROSS: Vec3 = Vec3::new(-0.3068, -0.9442, -0.1197);

pub(super) fn bind(i: usize, x: f32, y: f32, z: f32) -> Weights {
    // Project along the width of the hand. Do not assign a vertex to
    // a neighbouring digit just because it curls closer in 3D.
    let w = 246. + 0.309 * (x * 1000. - 246.) - 0.951 * (y * 1000. + 41.);
    let z = z * 1000.;
    let hand = limb(i) + HAND;
    let palm = ramp(747., 773., z);
    let thumb = 286. - 5. * palm;
    let borders = [211., 232.5, 257., thumb];
    let d = borders.partition_point(|&b| w > b);
    let k = finger(i, d);
    let [a, b, c] = PIVOTS[d].map(|v| v[2]);
    // Fade onto the web before the MCP. Maintain a continuous field
    // where the independent chains meet the shared palm.
    let web = ramp(716., 735., z);
    if web > 0. {
        for (l, &edge) in borders[..3].iter().enumerate() {
            let width = 0.4 + 6. * web;
            if (w - edge).abs() < width {
                let r = ramp(edge - width, edge + width, w);
                let bend = |n: usize| 1. - ramp(-14., 14., z - PIVOTS[n][0][2]);
                if l == 0 && z < 727.6 {
                    let tip = 1. - ramp(709.6, 727.6, z);
                    return Weights::blend(
                        finger(i, 0),
                        finger(i, 0) + 1,
                        finger(i, 1),
                        (1. - r) * tip,
                        r,
                    );
                }
                return Weights::blend(
                    hand,
                    finger(i, l),
                    finger(i, l + 1),
                    (1. - r) * bend(l),
                    r * bend(l + 1),
                );
            }
        }
    }
    if d == 4 {
        let width = 2.4 + 18. * palm;
        let grip = ramp(thumb, thumb + width, w) * (1. - ramp(767., 809., z));
        if z > c + 8. {
            let t = 1. - ramp(-10., 10., z - b);
            return Weights::blend(hand, k, k + 1, grip * (1. - t), grip * t);
        }
    }
    if z <= c + 8. {
        let distal = 1. - ramp(-8., 8., z - c);
        let middle = 1. - ramp(-9., 9., z - b);
        return Weights::blend(k, k + 1, k + 2, middle * (1. - distal), distal);
    }
    let tip = 1. - ramp(-9., 9., z - b);
    let root = 1. - ramp(-14., 14., z - a);
    Weights::blend(hand, k, k + 1, root * (1. - tip), root * tip)
}

/// The fist round the handle where that lies square across the palm, half
/// slanted and fully slanted. For each digit the flexion of its three
/// knuckles, then a turn in the plane of the palm and one out of it at the
/// first. Fitted to the skin of both residents and the oval grip, so that
/// every bone touches the leather and none sinks in. Angles are additional
/// bends from the already relaxed full mesh, little finger first.
const FIST: [[[f32; 5]; 5]; 3] = [
    [
        [0.314, 0.891, 0.619, 0.001, 0.],
        [0.379, 1.214, 0.546, 0.001, 0.],
        [0.447, 1.304, 0.861, -0.008, 0.],
        [0.064, 1.292, 0.596, 0.001, 0.],
        [0.765, 0.411, 0.534, -0.388, 0.164],
    ],
    [
        [0.98, 0.484, 0.64, -0.001, 0.],
        [0.592, 1.207, 0.513, -0.014, 0.],
        [0.422, 1.224, 1.009, -0.002, 0.],
        [0., 0.865, 0.989, 0.003, 0.],
        [0.708, 0.487, 0.576, -0.395, 0.049],
    ],
    [
        [1.208, 0.283, 0.583, 0.002, 0.],
        [0.556, 1.136, 0.631, -0.029, 0.],
        [0.265, 0.801, 1.404, 0.001, 0.],
        [0.001, 0.39, 1.042, 0.291, 0.],
        [0.644, 0.507, 0.37, -0.073, -0.037],
    ],
];

/// Where the middle of the handle sits for the same three slants, towards
/// the fingers, out of the palm and along itself, in metres.
const SEAT: [[f32; 3]; 3] = [[0., 0., 0.], [0.0013, 0., 0.0013], [0.009, 0.0012, 0.0009]];

/// Blend the three fitted slants. `lay` runs from square to fully slanted.
fn slanted<const N: usize>(rows: [[f32; N]; 3], lay: f32) -> [f32; N] {
    let t = lay.clamp(0., 1.) * 2.;
    let i = usize::from(t >= 1.);
    let f = t - i as f32;
    std::array::from_fn(|k| rows[i][k] + (rows[i + 1][k] - rows[i][k]) * f)
}

pub(super) fn seat(lay: f32) -> [f32; 3] {
    slanted(SEAT, lay)
}

/// Share of the fitted flexion that a firm or an easy hold takes.
fn firm(brace: f32) -> f32 {
    0.963 + 0.042 * brace
}

/// The tendon solver uses the flexion of the square fist.
pub(crate) fn grip_bends(brace: f32, closure: [f32; 5]) -> [[f32; 3]; 5] {
    std::array::from_fn(|d| std::array::from_fn(|k| FIST[0][d][k] * firm(brace) * closure[d]))
}

/// One digit of the right hand, bent beyond the relaxed fitting at each of
/// its knuckles, and turned at the first in the plane of the palm, out of it
/// and about its own length.
fn folded(d: usize, h: f32, bends: [f32; 3], [turn, out, roll]: [f32; 3]) -> [(Vec3, Quat); 3] {
    let axis = if d == 4 {
        Vec3::new(0.89, -0.45, 0.)
    } else {
        Vec3::new(-0.309, -0.951, 0.)
    }
    .normalize();
    let knuckle = |k: usize| Vec3::from_array(PIVOTS[d][k]) * Vec3::new(-0.001, 0.001, 0.001);
    std::array::from_fn(|k| {
        let at = knuckle(k);
        let bend = Quat::from_axis_angle(axis, bends[k]);
        let turn = if k == 0 {
            Quat::from_axis_angle(PALM.normalize(), turn)
                * Quat::from_axis_angle(ACROSS.normalize(), out)
                * bend
                * Quat::from_axis_angle((knuckle(1) - at).normalize(), roll)
        } else {
            bend
        };
        (at + Vec3::Z * (0.478 * h), turn)
    })
}

/// Four fingers side by side under a ledge 27 mm thick, straight and no
/// further, and the thumb round its edge and down on top of it. In the terms
/// of `FIST`, and last how far a digit rolls about its own length. Fitted so
/// that the ends of all five lie on the wood.
const LEDGE: [[f32; 6]; 5] = [
    [-0.10, -0.28, -0.05, -0.05, 0., 0.],
    [0.08, -0.37, -0.05, 0.05, 0., 0.],
    [0.09, -0.27, -0.05, 0.07, 0., 0.],
    [-0.01, -0.21, 0.01, 0.15, 0., 0.],
    [0.37, 0.55, 0.60, -0.27, -0.01, -0.15],
];

/// A fist round a shaft 25 mm thick that lies slanted across the palm. The
/// thumb goes over the index finger and the middle finger. In the terms of
/// `LEDGE`, and checked on the skin of four men: the palm lies on the wood
/// from its heel to the index finger, and the two outer bones of every
/// finger touch it.
const SHAFT: [[f32; 6]; 5] = [
    [1.228, 0.300, 0.439, 0.150, 0.050, 0.227],
    [0.704, 1.175, 0.496, -0.300, 0.050, 0.250],
    [0.380, 1.457, 0.662, -0.208, -0.002, 0.077],
    [-0.100, 1.417, 0.436, 0.133, -0.050, 0.048],
    [0.279, 0.020, 0.050, 0.180, 0.132, -0.813],
];
/// Where that shaft is in the right hand: its middle, the way to its upper
/// end, and the way its flat side looks.
const HELD: [Vec3; 3] = [
    Vec3::new(-0.2380, -0.0463, 0.7464),
    Vec3::new(-0.3341, -0.8589, -0.3882),
    Vec3::new(0.9273, -0.3733, 0.0279),
];

/// The digits of a right hand, each bent as its row says. The rows are in the
/// terms of `LEDGE`.
pub(super) fn all(table: [[f32; 6]; 5], hand: Rigid, h: f32) -> [Rigid; 15] {
    let mut all = [hand; 15];
    for (d, [a, b, c, turn, out, roll]) in table.into_iter().enumerate() {
        let mut parent = hand;
        let bones = folded(d, h, [a, b, c], [turn, out, roll]);
        for (k, (at, turn)) in bones.into_iter().enumerate() {
            parent = parent.child(at, turn);
            all[3 * d + k] = parent;
        }
    }
    all
}

/// The digits of a right hand that holds a ledge from below.
pub(super) fn under(hand: Rigid, h: f32) -> [Rigid; 15] {
    all(LEDGE, hand, h)
}

/// The digits of a right hand that holds a shaft.
pub(super) fn round(hand: Rigid, h: f32) -> [Rigid; 15] {
    all(SHAFT, hand, h)
}

/// Where the shaft is in this hand. It points along Z.
pub(super) fn shaft(h: f32) -> Rigid {
    let [at, up, flat] = HELD;
    let z = up.normalize();
    let y = flat.reject_from_normalized(z).normalize();
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(y.cross(z), y, z)),
        offset: at + Vec3::Z * (0.478 * h),
    }
}

/// Close every digit round the sword's oval grip as it lies in the palm.
/// Returns how well each finger opposes the thumb.
pub(super) fn grip(
    j: &mut [Rigid; JOINTS],
    h: f32,
    brace: f32,
    closure: [f32; 5],
    lay: f32,
    hilt: glam::Mat4,
) -> [f32; 4] {
    let mut contact = [0.; 5];
    let inverse = hilt.inverse();
    for (d, points) in PIVOTS.iter().enumerate() {
        let [a, b, c, turn, out] = slanted(FIST.map(|row| row[d]), lay).map(|x| x * closure[d]);
        let bends = [a, b, c].map(|x| x * firm(brace));
        let mut parent = j[limb(0) + HAND];
        let bones = folded(d, h, bends, [turn, out, 0.]);
        for (k, (at, turn)) in bones.into_iter().enumerate() {
            parent = parent.child(at, turn);
            j[finger(0, d) + k] = parent;
        }
        // Distal pad including its length beyond the final knuckle.
        // A fingertip on the near side of the handle cannot oppose its
        // palm, even when the controller requests maximum effort.
        let b = Vec3::from_array(points[1]);
        let c = Vec3::from_array(points[2]);
        let tip = (c + (c - b) * [0.83, 0.76, 0.68, 0.76, 0.77][d])
            * Vec3::new(-0.001, 0.001, 0.001)
            + Vec3::Z * (0.478 * h);
        let p = inverse.transform_point3(parent.point(tip));
        let across = ramp(0.003, 0.014, p.y);
        let length = 1. - ramp(0.048, 0.064, (p.z + 0.005).abs());
        let side = 1. - ramp(0.014, 0.031, p.x.abs());
        contact[d] = across * length * side;
    }
    std::array::from_fn(|i| contact[i] * contact[4])
}

/// One finger bent beyond the relaxed fitting, knuckle by knuckle.
fn bent(i: usize, h: f32, d: usize, strength: f32) -> [(Vec3, Quat); 3] {
    let s = side(i);
    let (axis, bends) = if d == 4 {
        (Vec3::new(0.89, 0.45 * s, 0.), [0.063, 0.142, 0.115])
    } else {
        (Vec3::new(-0.309, 0.951 * s, 0.), [0.135, 0.232, 0.099])
    };
    let axis = axis.normalize();
    let curl = [1.06, 1., 0.95, 0.77, 0.58][d] * strength;
    std::array::from_fn(|k| {
        let at = Vec3::from_array(PIVOTS[d][k]) * Vec3::new(s, 1., 1.) * 0.001;
        let turn = Quat::from_axis_angle(axis, curl * bends[k]);
        (at + Vec3::Z * (0.478 * h), turn)
    })
}

/// Bend each finger beyond the relaxed fitting, little finger first.
pub(super) fn close(j: &mut [Rigid; JOINTS], i: usize, h: f32, strength: [f32; 5]) {
    for (d, &strength) in strength.iter().enumerate() {
        let mut parent = j[limb(i) + HAND];
        for (k, (at, turn)) in bent(i, h, d, strength).into_iter().enumerate() {
            parent = parent.child(at, turn);
            j[finger(i, d) + k] = parent;
        }
    }
}

/// Where a fingertip lies beside the hand once `close` has bent the finger.
pub(super) fn tip(i: usize, h: f32, d: usize, strength: f32) -> Vec3 {
    let [_, b, c] = PIVOTS[d].map(Vec3::from_array);
    let end = (c + (c - b) * 0.75) * Vec3::new(side(i), 1., 1.) * 0.001;
    let last = bent(i, h, d, strength)
        .into_iter()
        .fold(Rigid::ID, |parent, (at, turn)| parent.child(at, turn));
    last.point(end + Vec3::Z * (0.478 * h))
}
