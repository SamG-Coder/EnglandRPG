//! Start a collapse from the actual contact pose. Integrate a small set
//! of mass points instead of running constraints on the render vertices.
//! Reconstruct the same live palette for skin, hair and cloth, then sleep.
mod limits;
#[cfg(test)]
mod tests;
use super::{Frame, Rigid, Walk, skeleton::*, stride::side};
use glam::{Mat3, Quat, Vec2, Vec3};

const BASE: usize = 5;
const LIMB: usize = 8;
const COUNT: usize = BASE + 2 * LIMB;
// The chain per side is socket, elbow, wrist, palm, hip, knee, ankle, toe.
const RADII: [f32; LIMB] = [0.096, 0.059, 0.046, 0.049, 0.111, 0.069, 0.064, 0.044];
const TORSO: [f32; BASE] = [0.146, 0.144, 0.147, 0.085, 0.115];

// Broad sections use their clothed dimensions for contact with the
// floor. Bone separation still uses the inner body radii.
fn ground_radius(i: usize) -> f32 {
    if i < BASE {
        [0.195, 0.191, 0.18, 0.1, 0.126][i]
    } else {
        [0.113, 0.081, 0.065, 0.069, 0.149, 0.089, 0.089, 0.066][(i - BASE) % LIMB]
    }
}

fn radius(i: usize) -> f32 {
    if i < BASE {
        TORSO[i]
    } else {
        RADII[(i - BASE) % LIMB]
    }
}

struct Link {
    a: usize,
    b: usize,
    length: f32,
    minimum: bool,
}

pub(crate) struct Fall {
    start: Frame,
    initial: [Vec3; COUNT],
    points: [Vec3; COUNT],
    old: [Vec3; COUNT],
    links: Vec<Link>,
    elapsed: f32,
    remainder: f32,
    quiet: f32,
}

impl Fall {
    pub(crate) fn new(walk: &Walk, start: &Frame, impulse: Vec3) -> Self {
        let h = walk.stature;
        let j = &start.joints;
        let m = start.placement(false);
        let mut points = [Vec3::ZERO; COUNT];
        for (i, z) in [
            0.876 + 0.696 * h,
            1.015 + 0.74 * h,
            1.274 + 0.86 * h,
            1.447 + 0.956 * h,
            1.605 + h,
        ]
        .into_iter()
        .enumerate()
        {
            points[i] = m.transform_point3(j[i].point(Vec3::Z * z));
        }
        let mut links = Vec::with_capacity(56);
        let mut link = |a: usize, b: usize, length: f32, minimum: bool| {
            links.push(Link {
                a,
                b,
                length,
                minimum,
            })
        };
        for i in 0..2 {
            let s = side(i);
            let k = limb(i);
            let id = BASE + LIMB * i;
            let undo = walk.arm_bind(i).matrix().inverse();
            let hand = |p| m.transform_point3(j[k + HAND].point(undo.transform_point3(p)));
            let shin = |p| m.transform_point3(j[k + SHIN].point(p));
            points[id] = m.transform_point3(j[k + CLAVICLE].point(walk.shoulder(i)));
            points[id + 1] =
                m.transform_point3(j[k + ARM].point(undo.transform_point3(Vec3::new(
                    0.220 * s,
                    0.016,
                    1.111 + 0.674 * h,
                ))));
            points[id + 2] = hand(Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h));
            points[id + 3] = hand(Vec3::new(0.235 * s, -0.04, 0.758 + 0.478 * h));
            points[id + 4] =
                m.transform_point3(j[PELVIS].point(Vec3::new(0.087 * s, 0.004, 0.876 + 0.696 * h)));
            points[id + 5] = shin(Vec3::new(0.086 * s, -0.015, 0.482 + 0.414 * h));
            points[id + 6] = shin(Vec3::new(0.087 * s, 0.006, 0.069));
            points[id + 7] =
                m.transform_point3(j[k + FOOT].point(Vec3::new(0.087 * s, -0.14, 0.044)));
        }
        let mut bar = |a: usize, b: usize, ratio: f32| {
            link(a, b, points[a].distance(points[b]) * ratio, ratio < 1.)
        };
        for i in 0..4 {
            bar(i, i + 1, 1.);
        }
        bar(0, 2, 0.971);
        bar(1, 3, 0.945);
        bar(2, 4, 0.952);
        for p in [BASE, BASE + LIMB] {
            for (a, b) in [(0, 1), (1, 2), (2, 3), (4, 5), (5, 6), (6, 7)] {
                bar(p + a, p + b, 1.);
            }
            for (a, b) in [(0, 2), (0, 3), (0, 1), (4, 0), (4, 1), (4, 2)] {
                bar(p + a, b, 1.);
            }
            bar(p, p + 2, 0.50);
            bar(p + 1, p + 3, 0.90);
            bar(p + 4, p + 6, 0.63);
            bar(p + 5, p + 7, 0.89);
            bar(p + 1, 2, 0.67);
            bar(p + 2, 1, 0.52);
            bar(p + 5, 1, 0.73);
        }
        // Cross braces keep the rib cage aligned with the pelvis and
        // prevent the head from folding through the shoulder line.
        for (a, b) in [(0, 0), (4, 4), (0, 4), (4, 0)] {
            bar(BASE + a, BASE + LIMB + b, 1.);
        }
        bar(BASE + 5, BASE + LIMB + 5, 0.78);
        bar(BASE + 6, BASE + LIMB + 6, 0.66);

        let push =
            impulse.clamp_length_max(1.1) * 1.12 + m.transform_vector3(Vec3::new(0.36, 0.68, 0.));
        let old = std::array::from_fn(|i| {
            let leverage = (points[i].z - start.root.z).clamp(0., 1.5);
            points[i] - (push * leverage - Vec3::Z * 0.06) / 120.
        });
        Self {
            start: start.clone(),
            initial: points,
            points,
            old,
            links,
            elapsed: 0.,
            remainder: 0.,
            quiet: 0.,
        }
    }

    fn integrate(&mut self, ground: &impl Fn(Vec2) -> f32) {
        let dt = 1. / 120.;
        self.elapsed += dt;
        let p = &mut self.points;
        let mass = |i: usize| 1. / limits::inverse_mass(i);
        let mut budget = 0.;
        let mut transport = Vec3::ZERO;
        let mut total = 0.;
        let predicted: [Vec3; COUNT] = std::array::from_fn(|i| {
            let v = p[i] - self.old[i] - Vec3::Z * (9.80665 * dt * dt);
            total += mass(i);
            transport += v * mass(i);
            budget += v.length_squared() * mass(i);
            self.old[i] = p[i];
            p[i] += v;
            v
        });
        transport /= total;
        let support: [f32; COUNT] =
            std::array::from_fn(|i| ground(p[i].truncate()) + ground_radius(i));
        // Unloaded leg flexors no longer hold up a folded hip. Soft
        // passive resistance increases as the joint approaches its stops.
        limits::passive(p, dt);
        for iteration in 0..14 {
            if iteration < 12 {
                limits::project(p);
            }
            for link in &self.links {
                let a = link.a;
                let b = link.b;
                let diff = p[b] - p[a];
                let distance = diff.length().max(1e-6);
                if link.minimum && distance > link.length {
                    continue;
                }
                let d = diff * (1. - link.length / distance);
                let share =
                    limits::inverse_mass(a) / (limits::inverse_mass(a) + limits::inverse_mass(b));
                p[a] += d * share;
                p[b] -= d * (1. - share);
            }
            for (i, q) in p.iter_mut().enumerate() {
                q.z = q.z.max(support[i]);
            }
        }
        // Projection removes overlap, but a correction to invalid input
        // is not an impulse. Retain the constrained component of motion
        // and damp relative movement without braking free fall.
        let mut energy = 0.;
        let grounded = [0, 1, 2, 4]
            .into_iter()
            .filter(|i| p[*i].z < support[*i] + 0.014)
            .count()
            >= 2;
        let damping = if grounded { 0.83 } else { 0.962 };
        let v: [Vec3; COUNT] = std::array::from_fn(|i| {
            let corrected = p[i] - self.old[i];
            let change = (corrected - predicted[i]).clamp_length_max(0.034);
            let mut u = transport + (predicted[i] + change - transport) * damping;
            if p[i].z <= support[i] + 0.00016 {
                let horizontal = u.truncate();
                let load = (u.z.min(0.).abs() + change.z.max(0.)).max(9.80665 * dt * dt);
                let friction = horizontal.clamp_length_max(0.72 * load);
                u = (horizontal - friction).extend(0.);
            }
            energy += mass(i) * u.length_squared();
            u
        });
        // Unpowered joint limits and self contacts cannot do net work.
        let scale = (budget / energy.max(1e-12)).min(1.).sqrt();
        let slow = energy * scale * scale < total * (dt * 0.053).powi(2);
        let feet_supported = [BASE, BASE + LIMB]
            .into_iter()
            .all(|k| (k + 5..=k + 7).any(|i| p[i].z - support[i] < 0.045));
        self.quiet = if grounded && slow && feet_supported {
            self.quiet + dt
        } else {
            0.
        };
        for (i, u) in v.into_iter().enumerate() {
            self.old[i] = if self.quiet >= 0.19 {
                p[i]
            } else {
                p[i] - u * scale
            };
        }
    }

    pub(crate) fn advance(&mut self, dt: f32, ground: &impl Fn(Vec2) -> f32) -> Frame {
        if self.quiet >= 0.19 {
            return self.pose();
        }
        self.remainder += dt;
        while self.remainder + 1e-7 >= 1. / 120. && self.quiet < 0.19 {
            self.remainder -= 1. / 120.;
            self.integrate(ground);
        }
        self.pose()
    }

    fn pose(&self) -> Frame {
        let mut frame = self.start.clone();
        frame.time += self.elapsed;
        let inv = frame.placement(false).inverse();
        let a = self.initial.map(|x| inv.transform_point3(x));
        let b = self.points.map(|x| inv.transform_point3(x));
        let j = &mut frame.joints;
        // Segment rotations carry the source twist, including the fingers.
        let delta = |u: usize, v: usize, torso: Rigid| {
            // Transport the segment's rest twist with the body before
            // aligning the link. This remains continuous on a side fall.
            bone(torso.point(a[u]), torso.point(a[v]), b[u], b[v]).then(torso)
        };
        let basis = |p: &[Vec3; COUNT], k: usize, lo: usize, hi: usize| {
            let z = (p[hi] - p[lo]).normalize_or(Vec3::Z);
            let axis = p[k + LIMB] - p[k];
            let x = axis
                .reject_from_normalized(z)
                .normalize_or(z.any_orthonormal_vector());
            Quat::from_mat3(&Mat3::from_cols(x, z.cross(x), z)).normalize()
        };
        let body = |k, lo, hi, anchor: usize| {
            let rotation = basis(&b, k, lo, hi) * basis(&a, k, lo, hi).conjugate();
            Rigid {
                rotation,
                offset: b[anchor] - rotation * a[anchor],
            }
        };
        let hip = body(BASE + 4, 0, 2, 0);
        let chest = body(BASE, 1, 3, 2);
        let head = body(BASE, 3, 4, 4);
        j[PELVIS] = hip.then(j[PELVIS]);
        j[WAIST] = body(BASE + 4, 0, 2, 1).then(j[WAIST]);
        j[CHEST] = chest.then(j[CHEST]);
        j[BREATH] = chest.then(j[BREATH]);
        j[NECK] = body(BASE, 2, 4, 3).then(j[NECK]);
        for id in FACE {
            j[id] = head.then(j[id]);
        }
        for i in 0..2 {
            let p = BASE + i * LIMB;
            let k = limb(i);
            j[k + CLAVICLE] = chest.then(j[k + CLAVICLE]);
            for (idx, start) in [
                (ARM, 0),
                (FOREARM, 1),
                (HAND, 2),
                (THIGH, 4),
                (SHIN, 5),
                (FOOT, 6),
                (TOE, 6),
            ] {
                j[k + idx] = delta(
                    p + start,
                    p + start + 1,
                    if start < 4 { chest } else { hip },
                )
                .then(j[k + idx]);
            }
            let hand = delta(p + 2, p + 3, chest);
            for f in &mut j[finger(i, 0)..finger(i, 0) + 15] {
                *f = hand.then(*f);
            }
        }
        frame
    }
}
