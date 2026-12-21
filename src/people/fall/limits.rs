//! How far each joint can go. A ball joint has a reach that depends on the
//! direction of the swing, and a separate range of twist. The same tables
//! drive the soft tissue near the end, the hard stop and the final clamp.
use super::super::skeleton::*;
use super::body::{Body, Kind, NONE, PARTS, State, hand_side};
use glam::{Quat, Vec3};
use std::f32::consts::{FRAC_PI_4, PI, TAU};

/// Reach for a swing forward, forward and out, out, back and out, back,
/// back and in, in, forward and in. Then the two ends of the twist, where
/// positive turns the front of a left limb outwards.
type Cone = ([f32; 8], [f32; 2]);
const WAIST_CONE: Cone = (
    [0.60, 0.50, 0.32, 0.30, 0.28, 0.30, 0.32, 0.50],
    [-0.14, 0.14],
);
const CHEST_CONE: Cone = (
    [0.50, 0.42, 0.32, 0.26, 0.22, 0.26, 0.32, 0.42],
    [-0.45, 0.45],
);
const NECK_CONE: Cone = (
    [0.50, 0.42, 0.32, 0.36, 0.42, 0.36, 0.32, 0.42],
    [-0.55, 0.55],
);
const HEAD_CONE: Cone = (
    [0.40, 0.32, 0.26, 0.34, 0.42, 0.34, 0.26, 0.32],
    [-0.65, 0.65],
);
const SHOULDER: Cone = (
    [2.75, 2.75, 2.45, 1.35, 0.85, 0.55, 0.45, 1.45],
    [-1.35, 1.25],
);
const HIP: Cone = (
    [2.00, 1.85, 0.85, 0.45, 0.30, 0.25, 0.40, 1.05],
    [-0.60, 0.85],
);

/// Ranges about the two axes given in `Body`.
pub(super) fn angles(part: usize) -> [[f32; 2]; 2] {
    match (part - 5) % 8 {
        CLAVICLE => [[-0.30, 0.25], [-0.10, 0.35]],
        FOREARM => [[0.0, 2.45], [-1.40, 1.40]],
        HAND => [[-1.10, 1.20], [-0.80, 0.45]],
        SHIN => [[-0.09, 2.42], [0., 0.]],
        FOOT => [[-0.60, 0.85], [-0.35, 0.50]],
        _ => [[-1.10, 0.35], [0., 0.]],
    }
}

fn cone(part: usize) -> &'static Cone {
    match part {
        WAIST => &WAIST_CONE,
        CHEST => &CHEST_CONE,
        NECK => &NECK_CONE,
        HEAD => &HEAD_CONE,
        i if (i - 5) % 8 == ARM => &SHOULDER,
        _ => &HIP,
    }
}

/// A ball joint measured against its reach. The two rows give the change
/// of the spare swing and of the twist for a turn in the parent's axes.
#[derive(Clone, Copy, Debug)]
pub(super) struct Swing {
    pub angle: f32,
    pub reach: f32,
    pub twist: f32,
    pub range: [f32; 2],
    pub axis: Vec3,
    pub spare_row: Vec3,
    pub twist_row: Vec3,
}

pub(super) fn swing(part: usize, q: Quat) -> Swing {
    let (table, range) = cone(part);
    let s = hand_side(part);
    // The spine points up from its joint and the limbs hang down.
    let up = if part < 5 { 1. } else { -1. };
    let b = Vec3::Z * up;
    let d = q * b;
    let cross = b.cross(d);
    let sine = cross.length();
    let angle = sine.atan2(b.dot(d));
    let axis = if sine > 1e-6 { cross / sine } else { Vec3::X };
    let way = (up * axis.y * s).atan2(up * axis.x);
    let x = way.rem_euclid(TAU) / FRAC_PI_4;
    let k = x as usize % 8;
    let t = x - x.floor();
    let (l0, l1) = (table[k], table[(k + 1) % 8]);
    let reach = l0 + (l1 - l0) * t * t * (3. - 2. * t);
    let slope = (l1 - l0) * 6. * t * (1. - t) / FRAC_PI_4;
    let spare_row = if sine > 1e-3 {
        d.cross(axis) * (slope * s * up / sine) - axis
    } else {
        -axis
    };
    let twist = s * wrap(2. * q.z.atan2(q.w));
    let twist_row = (b + d) * (up * s / (1. + b.dot(d)).max(1e-3));
    Swing {
        angle,
        reach,
        twist,
        range: *range,
        axis,
        spare_row,
        twist_row,
    }
}

fn wrap(a: f32) -> f32 {
    if a > PI {
        a - TAU
    } else if a < -PI {
        a + TAU
    } else {
        a
    }
}

/// Allowance for a first pose that starts past an end. It runs out, and
/// the joint is led back inside instead of being thrown there.
#[derive(Clone, Debug)]
pub(super) struct Slack {
    pub low: [[f32; 2]; PARTS],
    pub high: [[f32; 2]; PARTS],
}

impl Slack {
    pub fn new(body: &Body, s: &State) -> Self {
        let mut low = [[0.; 2]; PARTS];
        let mut high = [[0.; 2]; PARTS];
        for i in 0..PARTS {
            match body.kind[i] {
                _ if body.parent[i] == NONE => {}
                Kind::Free => {}
                Kind::Ball => {
                    let m = swing(i, s.turn[i]);
                    high[i][0] = (m.angle - m.reach).max(0.);
                    low[i][1] = (m.range[0] - m.twist).max(0.);
                    high[i][1] = (m.twist - m.range[1]).max(0.);
                }
                Kind::Pair | Kind::Hinge => {
                    for (k, r) in angles(i).into_iter().enumerate() {
                        low[i][k] = (r[0] - s.angle[i][k]).max(0.);
                        high[i][k] = (s.angle[i][k] - r[1]).max(0.);
                    }
                }
            }
        }
        Self { low, high }
    }

    pub fn none() -> Self {
        Self {
            low: [[0.; 2]; PARTS],
            high: [[0.; 2]; PARTS],
        }
    }
}

/// The last word after every step. Contacts and muscles cannot take a
/// joint past its end, whatever the solver left over.
pub(super) fn clamp(body: &Body, s: &mut State, slack: &Slack, allow: f32) {
    for i in 0..PARTS {
        if body.parent[i] == NONE || !body.live[i] {
            continue;
        }
        let low = slack.low[i].map(|x| x * allow);
        let high = slack.high[i].map(|x| x * allow);
        match body.kind[i] {
            Kind::Free => {}
            Kind::Ball => {
                let m = swing(i, s.turn[i]);
                let twist = m.twist.clamp(m.range[0] - low[1], m.range[1] + high[1]);
                let angle = m.angle.min(m.reach + high[0]);
                if angle < m.angle || twist != m.twist {
                    let z = hand_side(i) * twist;
                    s.turn[i] = (Quat::from_axis_angle(m.axis, angle) * Quat::from_rotation_z(z))
                        .normalize();
                }
            }
            Kind::Pair | Kind::Hinge => {
                for (k, r) in angles(i).into_iter().enumerate() {
                    s.angle[i][k] = s.angle[i][k].clamp(r[0] - low[k], r[1] + high[k]);
                }
            }
        }
    }
}

/// Largest angle by which any joint is past its end.
#[cfg(test)]
pub(super) fn excess(body: &Body, s: &State) -> (f32, usize) {
    let mut worst = (0f32, 0);
    let slack = Slack::new(body, s);
    for i in 0..PARTS {
        for x in slack.low[i].into_iter().chain(slack.high[i]) {
            if x > worst.0 {
                worst = (x, i);
            }
        }
    }
    worst
}
