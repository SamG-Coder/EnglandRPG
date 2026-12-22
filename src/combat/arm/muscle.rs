//! Reduced muscle paths for an adult game rig. Each actuator pulls along
//! one or two coordinates. The derivative of excursion gives its leverage.
//! These are aggregate envelopes, not subject-specific measurements.
use super::{Angles, dot};
use crate::people::sword::{MAX, MIN};

#[derive(Clone, Copy)]
struct Path {
    joint: usize,
    radius: f32,
    peak: f32,
    width: f32,
}

const fn path(joint: usize, mm: f32, peak: f32, width: f32) -> Path {
    Path {
        joint,
        radius: mm * 0.001,
        peak,
        width,
    }
}

const NONE: Path = path(0, 0., 0., 1.);

impl Path {
    /// Integrated cosine moment arm. Past the tangent point, the line
    /// can no longer shorten the joint in this direction.
    fn sample(self, q: f32) -> (f32, f32) {
        let phase = (q - self.peak) / self.width;
        if phase.abs() >= std::f32::consts::FRAC_PI_2 {
            return (self.radius * self.width * phase.signum(), 0.);
        }
        let (s, c) = phase.sin_cos();
        (self.radius * self.width * s, self.radius * c)
    }
}

struct Muscle {
    name: &'static str,
    peak_n: f32,
    optimal: f32,
    route: [Path; 2],
}

const fn muscle(name: &'static str, peak_n: f32, length_mm: f32, a: Path, b: Path) -> Muscle {
    Muscle {
        name,
        peak_n,
        optimal: length_mm * 0.001,
        route: [a, b],
    }
}

// Shoulder elevation, abduction, rotation, elbow, roll, deviation, flexion.
// Most paths are groups of fibres. The wrist paths share their effort
// budget between both rotations. No independent pair of maximum torques.
const N: usize = 25;
const LINES: [Muscle; N] = [
    muscle(
        "anterior deltoid",
        1250.,
        121.,
        path(0, 42., 0.84, 1.12),
        path(1, 10., 0.45, 1.1),
    ),
    muscle(
        "clavicular pectoral",
        575.,
        140.,
        path(0, 39., 0.29, 0.79),
        path(2, 17., 0.28, 1.1),
    ),
    muscle(
        "middle deltoid",
        1260.,
        130.,
        path(1, 41., 0.82, 0.88),
        NONE,
    ),
    muscle(
        "supraspinatus",
        535.,
        83.,
        path(1, 24., 0.20, 0.60),
        path(0, 6., 0.55, 0.95),
    ),
    muscle(
        "posterior deltoid",
        605.,
        141.,
        path(0, -46., 0.64, 1.15),
        path(1, 13., 0.47, 0.8),
    ),
    muscle(
        "latissimus",
        1240.,
        236.,
        path(0, -38., 1.06, 1.22),
        path(1, -32., 0.80, 0.89),
    ),
    muscle(
        "teres major",
        590.,
        162.,
        path(1, -35., 0.47, 1.12),
        path(0, -30., 0.64, 1.08),
    ),
    muscle(
        "sternal pectoral",
        1070.,
        147.,
        path(1, -42., 0.61, 0.98),
        path(2, 19., 0.19, 1.15),
    ),
    muscle("subscapularis", 1420., 98., path(2, 23., 0.07, 1.35), NONE),
    muscle("infraspinatus", 1320., 98., path(2, -24., 0.04, 1.38), NONE),
    muscle("teres minor", 460., 85., path(2, -25., -0.43, 1.10), NONE),
    muscle(
        "biceps",
        1120.,
        129.,
        path(3, 38., 1.50, 1.11),
        path(4, 9., -0.06, 0.94),
    ),
    muscle("brachialis", 1050., 102., path(3, 26., 1.43, 1.27), NONE),
    muscle(
        "brachioradialis",
        335.,
        175.,
        path(3, 54., 1.15, 1.16),
        NONE,
    ),
    muscle(
        "long triceps",
        835.,
        147.,
        path(3, -24., 0.94, 1.36),
        path(0, -12., 0.94, 1.3),
    ),
    muscle(
        "lateral and medial triceps",
        1580.,
        125.,
        path(3, -24., 1.12, 1.32),
        NONE,
    ),
    muscle("supinator", 630., 55., path(4, 16., 0.09, 1.33), NONE),
    muscle(
        "pronator teres",
        595.,
        61.,
        path(4, -15., -0.05, 1.28),
        path(3, 6., 1., 1.05),
    ),
    muscle(
        "pronator quadratus",
        285.,
        43.,
        path(4, -12., -0.18, 1.37),
        NONE,
    ),
    muscle(
        "radial wrist extensors",
        415.,
        81.,
        path(5, -19., -0.19, 0.84),
        path(6, -11., -0.22, 0.95),
    ),
    muscle(
        "ulnar wrist extensor",
        285.,
        68.,
        path(5, 21., -0.11, 0.86),
        path(6, -10., 0.04, 0.98),
    ),
    muscle(
        "radial wrist flexor",
        315.,
        72.,
        path(5, -12., -0.16, 0.90),
        path(6, 15., 0.13, 0.87),
    ),
    muscle(
        "ulnar wrist flexor",
        295.,
        67.,
        path(5, 17., 0.00, 0.88),
        path(6, 17., 0.16, 0.92),
    ),
    muscle("palmar flexors", 155., 73., path(6, 17., 0.16, 0.94), NONE),
    muscle(
        "digital extensors",
        110.,
        69.,
        path(6, -14., -0.08, 0.93),
        NONE,
    ),
];

/// Smooth active length window and asymmetric concentric / eccentric
/// force-velocity envelope. Positive velocity denotes shortening.
pub(super) fn contractile(length: f32, velocity: f32) -> f32 {
    let distance = (length - 1.) / 0.57;
    let span = (1. - distance * distance).max(0.);
    let speed = if velocity >= 0. {
        (1. - velocity).max(0.) / (1. + 1.64 * velocity)
    } else {
        1. - 0.35 * velocity / (0.17 - velocity)
    };
    span * span * speed
}

impl Muscle {
    fn evaluate(&self, q: Angles, v: Angles) -> (Angles, f32) {
        let mut r = [0.; 7];
        let mut shortening = 0.;
        for segment in self.route {
            let (x, lever) = segment.sample(q[segment.joint]);
            shortening += x;
            r[segment.joint] += lever;
        }
        let length = 1. - shortening / self.optimal;
        let speed = dot(r, v) / (self.optimal * 11.);
        (r, self.peak_n * contractile(length, speed))
    }
}

#[derive(Default, Clone, serde::Serialize)]
pub(super) struct Muscles {
    activation: [f32; N],
    fatigue: [f32; N],
    force_n: [f32; N],
    primary_capacity_nm: [f32; N],
}

pub(super) fn names() -> [&'static str; N] {
    LINES.each_ref().map(|m| m.name)
}

fn scaled_dot(a: Angles, b: Angles) -> f32 {
    const S: [f32; 7] = [0.018, 0.019, 0.03, 0.018, 0.11, 0.105, 0.12];
    dot(std::array::from_fn(|i| a[i] * S[i] * S[i]), b)
}

impl Muscles {
    /// Mean share of their strength that the muscles have lost for now.
    pub(super) fn tired(&self) -> f32 {
        self.fatigue.iter().sum::<f32>() / self.fatigue.len() as f32
    }

    /// The most that each joint could be turned by, down and up, in N m.
    pub(super) fn reserve(&self, q: Angles, v: Angles, strength: Angles) -> [[f32; 2]; 7] {
        let mut most = [[0.; 2]; 7];
        for (line, tired) in LINES.iter().zip(self.fatigue) {
            let (lever, peak) = line.evaluate(q, v);
            let pull = peak * (1. - tired) * strength[line.route[0].joint];
            for (most, lever) in most.iter_mut().zip(lever) {
                most[usize::from(lever > 0.)] += lever.abs() * pull;
            }
        }
        most
    }

    pub(super) fn excite(
        &mut self,
        q: Angles,
        v: Angles,
        request: Angles,
        strength: Angles,
        dt: f32,
    ) -> Angles {
        let lines = LINES.each_ref().map(|m| m.evaluate(q, v));
        let mut max_force = [0.; N];
        let capacity: [Angles; N] = std::array::from_fn(|i| {
            let (r, peak) = lines[i];
            let group = LINES[i].route[0].joint;
            max_force[i] = peak * (1. - self.fatigue[i]) * strength[group];
            self.primary_capacity_nm[i] = r[group] * max_force[i];
            r.map(|arm| arm * max_force[i])
        });
        // Bounded least squares in normalised joint torques. Recruit
        // several synergists if a particular line is short or slack.
        let mut residual = request;
        let mut target = [0.; N];
        for i in (0..N).chain((0..N).rev()).chain(0..N) {
            let line = capacity[i];
            let step =
                (scaled_dot(residual, line) - 0.003 * target[i]) / (scaled_dot(line, line) + 0.003);
            let next = (target[i] + step).clamp(0., 1.);
            for j in 0..7 {
                residual[j] -= (next - target[i]) * line[j];
            }
            target[i] = next;
        }
        let mut torque = [0.; 7];
        for i in 0..N {
            let a = self.activation[i];
            let rate = if target[i] > a { 90. } else { 59. };
            let active = a + (target[i] - a) * (1. - (-dt * rate).exp());
            self.activation[i] = active;
            self.fatigue[i] = (self.fatigue[i]
                + dt * (0.053 * active * active - 0.032 * (1. - active)))
                .clamp(0., 0.57);
            self.force_n[i] = active * max_force[i];
            for (j, t) in torque.iter_mut().enumerate() {
                *t += capacity[i][j] * active;
            }
        }
        // Joint tissues resist further motion at the ends of the range.
        for i in 0..7 {
            let near = ((q[i] - MIN[i]).min(MAX[i] - q[i]) / 0.115).clamp(0., 1.);
            let sign = (MAX[i] + MIN[i] - 2. * q[i]).signum();
            let passive = (1. - near).powi(3) * [6., 6., 4., 3., 1., 1.3, 1.1][i];
            torque[i] += sign * passive;
        }
        torque
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn derivative_matches_moment_arm_and_slack_yields_no_work() {
        for m in &LINES {
            for p in m.route {
                for i in -32..=32 {
                    let x = i as f32 * 0.098;
                    let derivative = (p.sample(x + 0.001).0 - p.sample(x - 0.001).0) * 500.;
                    assert!((derivative - p.sample(x).1).abs() < 0.00001, "{}", m.name);
                }
            }
        }
        assert_eq!(contractile(0.35, 0.), 0.);
        assert_eq!(contractile(1., 1.1), 0.);
        assert!(contractile(1., 0.2) < contractile(1., 0.));
        assert!(contractile(1., -0.2) > contractile(1., 0.));
        assert_eq!(LINES[3].route[0].sample(MAX[1]).1, 0.);
    }
}
