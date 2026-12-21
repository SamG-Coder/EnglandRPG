//! Positional constraints in the rotating pelvis and rib-cage frames.
use super::{BASE, COUNT, LIMB, radius, side};
use glam::Vec3;
type Points = [Vec3; COUNT];

pub(super) fn inverse_mass(i: usize) -> f32 {
    // Split the link masses over both nodes. Opposed corrections
    // preserve the centre of mass, including hand-to-body contact.
    let mass = if i < BASE {
        [9.7, 8.2, 12., 2.2, 4.6][i]
    } else {
        [1.45, 1.69, 0.76, 0.50, 4.3, 5.6, 2.7, 0.73][(i - BASE) % LIMB]
    };
    1. / mass
}

fn move_pair(p: &mut Points, a: usize, b: usize, change: Vec3) {
    let w = inverse_mass(a) / (inverse_mass(a) + inverse_mass(b));
    p[a] -= change * w;
    p[b] += change * (1. - w);
}

fn separate_nodes(p: &mut Points, a: usize, b: usize, dist: f32) {
    let v = p[b] - p[a];
    if v.length_squared() < dist * dist {
        move_pair(p, a, b, v.normalize_or(Vec3::X) * dist - v);
    }
}

/// A plane through the shank, pelvis and knee can flip as the leg goes
/// straight. Use the anatomical front transported by the pelvis instead.
fn leg(p: &mut Points, i: usize, x: Vec3, up: Vec3) {
    let right = side(i) * x;
    let front = x.cross(up);
    let hip = BASE + LIMB * i + 4;
    let knee = hip + 1;
    let ankle = knee + 1;
    let toe = ankle + 1;
    let thigh = p[knee] - p[hip];
    let dir = thigh.normalize_or(-up);
    let lift = dir.dot(front).atan2(-dir.dot(up)).clamp(-0.42, 1.43);
    let outward = dir.dot(right).clamp(0.015, 0.44);
    let target =
        (front * lift.sin() - up * lift.cos()) * (1. - outward * outward).sqrt() + right * outward;
    move_pair(p, hip, knee, (target - dir) * (0.47 * thigh.length()));
    let axis = front * lift.cos() + up * lift.sin();
    let calf = p[ankle] - p[knee];
    let d = calf.normalize_or(target);
    let fold = (-d.dot(axis)).atan2(d.dot(target)).clamp(0.018, 1.95);
    let lateral = right.reject_from_normalized(target).normalize_or(right);
    let s = d.dot(lateral).clamp(-0.19, 0.22);
    let shin = (target * fold.cos() - axis * fold.sin()) * (1. - s * s).sqrt() + lateral * s;
    move_pair(p, knee, ankle, (shin - d) * (0.31 * calf.length()));
    let boot = p[toe] - p[ankle];
    let dir = boot.normalize_or(front);
    let forward = (axis * fold.cos() + target * fold.sin()).normalize();
    let dorsum = dir.dot(shin).clamp(-0.27, 0.73);
    let turn = dir.dot(lateral).clamp(-0.20, 0.53);
    let foot =
        forward * (1. - turn * turn - dorsum * dorsum).sqrt() + lateral * turn + shin * dorsum;
    move_pair(p, ankle, toe, (foot - dir) * (0.45 * boot.length()));
}

pub(super) fn passive(p: &mut Points, dt: f32) {
    let up = (p[2] - p[0]).normalize_or(Vec3::Z);
    for id in [BASE, BASE + LIMB] {
        let h = id + 4;
        let thigh = (p[h + 1] - p[h]).normalize_or(-up);
        let link = (p[h + 2] - p[h + 1]).normalize_or(thigh);
        let hip_tension = (0.9 + up.dot(thigh)).max(0.);
        let knee_tension = (0.78 - thigh.dot(link)).max(0.);
        move_pair(
            p,
            h,
            h + 1,
            (-up).reject_from_normalized(thigh) * (15. * hip_tension * dt * dt),
        );
        move_pair(
            p,
            h + 1,
            h + 2,
            thigh.reject_from_normalized(link) * (9. * knee_tension * dt * dt),
        );
    }
}

pub(super) fn project(p: &mut Points) {
    let horizontal = p[BASE + LIMB + 4] - p[BASE + 4];
    let up = (p[2] - p[0]).normalize_or(Vec3::Z);
    let x = horizontal
        .reject_from_normalized(up)
        .normalize_or(up.any_orthonormal_vector());
    for i in 0..2 {
        leg(p, i, x, up);
        let arm = BASE + i * LIMB;
        let other = BASE + (1 - i) * LIMB;
        for a in arm + 1..=arm + 3 {
            for b in [
                0,
                1,
                2,
                3,
                4,
                other + 1,
                other + 2,
                other + 3,
                arm + 4,
                other + 4,
                arm + 5,
                other + 5,
            ] {
                if b > arm && b < arm + 4 {
                    continue;
                }
                let clearance = if a == arm + 3 && (b == 0 || b == arm + 4 || b == other + 4) {
                    0.056
                } else {
                    0.021
                };
                separate_nodes(p, a, b, radius(a) + radius(b) + clearance);
            }
        }
        // Account for the clothed flank and the tips of the fingers,
        // which reach farther than the last palm node. The shoulders
        // can still fold in when the forearms are in front of the body.
        let lateral = x * side(i);
        let front = x.cross(up);
        for (n, width_mm) in [(1, 271.), (2, 318.), (3, 362.)] {
            let width = width_mm / 1000.;
            let centre = p[arm + n] - p[0];
            let z = centre.dot(up);
            let distance = centre.dot(front).abs();
            let reach = ((0.416 - distance) / 0.19).clamp(0., 1.);
            let span = ((0.68 - z) / 0.25).clamp(0., 1.) * ((z + 0.56) / 0.23).clamp(0., 1.);
            let gap = width * span * reach - centre.dot(lateral);
            if gap > 0. && reach > 0. && span > 0. {
                move_pair(p, 0, arm + n, lateral * gap.min(0.055) * 0.27);
            }
        }
        // A loaded wrist can go slack but cannot fold through the ulna.
        let parent = (p[arm + 2] - p[arm + 1]).normalize_or(-up);
        let hand = p[arm + 3] - p[arm + 2];
        let heading = hand.normalize_or(parent);
        if heading.dot(parent) < 0.7 {
            let tangent = heading.reject_from_normalized(parent).normalize_or(x);
            move_pair(
                p,
                arm + 2,
                arm + 3,
                (parent * 0.7 + tangent * 0.714 - heading) * hand.length() * 0.44,
            );
        }
    }
    // Opposed capsules on each pair of legs, including leather
    // boots that could otherwise pass between sparse knee centres.
    for a in 4..7 {
        for b in 4..7 {
            separate(p, BASE + a, BASE + LIMB + b);
        }
    }
}

fn separate(p: &mut Points, a: usize, b: usize) {
    let u = p[a + 1] - p[a];
    let v = p[b + 1] - p[b];
    let d = p[a] - p[b];
    let uu = u.dot(u).max(1e-9);
    let vv = v.dot(v).max(1e-9);
    let uv = u.dot(v);
    let du = d.dot(u);
    let dv = d.dot(v);
    let det = uu * vv - uv * uv;
    let s = if det > 1e-7 {
        ((uv * dv - du * vv) / det).clamp(0., 1.)
    } else {
        0.
    };
    let t = ((dv + uv * s) / vv).clamp(0., 1.);
    let s = ((uv * t - du) / uu).clamp(0., 1.);
    let gap = d + s * u - t * v;
    let size = |i: usize, v: f32| match (i - BASE) % LIMB {
        4 => 0.081 + 0.006 * v,
        5 => 0.068,
        _ => 0.075,
    };
    let min = size(a, s) + size(b, t);
    if gap.length_squared() >= min * min {
        return;
    }
    let ids = [a, a + 1, b, b + 1];
    let jac = [1. - s, s, t - 1., -t];
    let inverse: f32 = ids
        .iter()
        .zip(jac)
        .map(|(i, c)| inverse_mass(*i) * c * c)
        .sum();
    let correction = (gap.normalize_or(Vec3::NEG_X) * min - gap) * (0.6 / inverse);
    for (i, c) in ids.into_iter().zip(jac) {
        p[i] += inverse_mass(i) * c * correction;
    }
}
