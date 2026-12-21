//! Small changes in tension through the stride. The source hand is already
//! relaxed. Apply only the additional rotation about each fitted knuckle.
use super::{Rigid, Weights, ramp, skeleton::*, stride::side};
use glam::{Quat, Vec3};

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

pub(super) fn pose(j: &mut [Rigid; JOINTS], i: usize, h: f32, lag: f32, time: f32) {
    let s = side(i);
    let axis = Vec3::new(-0.309, 0.951 * s, 0.).normalize();
    let scale = Vec3::new(s, 1., 1.) * 0.001;
    let lift = Vec3::Z * (0.478 * h);
    let strength = 0.76 + 0.18 * lag + 0.05 * (time * 2.2 + s).sin();
    for (d, points) in PIVOTS.iter().enumerate() {
        let mut parent = j[limb(i) + HAND];
        let curl = [1.06, 1., 0.95, 0.77, 0.58][d] * strength;
        for (k, p) in points.iter().enumerate() {
            let position = Vec3::from_array(*p) * scale + lift;
            let rotation = if d == 4 {
                let opposition = Vec3::new(0.89, 0.45 * s, 0.).normalize();
                Quat::from_axis_angle(opposition, curl * [0.063, 0.142, 0.115][k])
            } else {
                Quat::from_axis_angle(axis, curl * [0.135, 0.232, 0.099][k])
            };
            parent = parent.child(position, rotation);
            j[finger(i, d) + k] = parent;
        }
    }
}
