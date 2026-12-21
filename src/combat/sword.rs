//! The animation is a moving grip, never the transform of the sword.
//! Momentum is integrated in world space. Only opposed hand contacts,
//! impacts and gravity can change it. Distances are metres, time seconds.
mod grip;
mod support;
#[cfg(test)]
mod tests;

use super::{Blade, STOWED, arm::Drive};
use crate::{footing::Footing, people::Rigid};
use glam::{Mat4, Quat, Vec3};

/// IX.13. Measured overall mass. The centre and principal moments come
/// from integrating the closed Blender shells in tools/combat/inertia.py.
/// Use the mean transverse moment for a symmetric top (0.45% difference).
pub(super) const MASS: f32 = 0.745;
pub(super) const CENTRE: f32 = 0.168052;
pub(super) const TRANSVERSE: f32 = 0.0288445;
pub(super) const AXIAL: f32 = 0.00026983;
const G: f32 = 9.80665;
const HZ: f32 = 360.;

#[derive(Default, Debug, Clone, Copy, serde::Serialize)]
pub(super) struct Gauge {
    pub support_n: f32,
    pub moment_nm: f32,
    pub load: f32,
    pub slip_mm: f32,
    pub angle_deg: f32,
    pub pads: u8,
    pub released: bool,
    pub resting: bool,
    pub speed: f32,
}

#[derive(Clone, Copy)]
struct Palm {
    centre: Vec3,
    orientation: Quat,
}

impl Palm {
    fn from(m: Mat4) -> Self {
        Self {
            centre: m.w_axis.truncate(),
            orientation: Quat::from_mat4(&m).normalize(),
        }
    }
    fn at(self, end: Self, t: f32) -> Self {
        Self {
            centre: self.centre.lerp(end.centre, t),
            orientation: self.orientation.slerp(end.orientation, t),
        }
    }
    fn point(self, p: Vec3) -> Vec3 {
        self.centre + self.orientation * p
    }
}

struct Body {
    position: Vec3,
    orientation: Quat,
    velocity: Vec3,
    momentum: Vec3,
}

impl Body {
    fn new(target: Palm) -> Self {
        Self {
            position: target.point(Vec3::Z * CENTRE),
            orientation: target.orientation,
            velocity: Vec3::ZERO,
            momentum: Vec3::ZERO,
        }
    }

    fn grip(&self) -> Vec3 {
        self.position - self.orientation * Vec3::Z * CENTRE
    }

    fn inverse_inertia(&self, torque: Vec3) -> Vec3 {
        let z = self.orientation * Vec3::Z;
        torque / TRANSVERSE + z * (z.dot(torque) * (1. / AXIAL - 1. / TRANSVERSE))
    }

    fn velocity_at(&self, arm: Vec3) -> Vec3 {
        self.velocity + self.inverse_inertia(self.momentum).cross(arm)
    }

    fn effective_mass(&self, arm: Vec3, axis: Vec3) -> f32 {
        let moment = arm.cross(axis);
        (1. / MASS + moment.dot(self.inverse_inertia(moment))).recip()
    }

    fn impulse(&mut self, arm: Vec3, impulse: Vec3) {
        self.velocity += impulse / MASS;
        self.momentum += arm.cross(impulse);
    }

    fn integrate(&mut self, dt: f32) {
        // Exact free symmetric top around angular momentum with residual
        // spin about the principal axis. No quaternion Euler drift.
        let z = self.orientation * Vec3::Z;
        let spin = z.dot(self.momentum) * (1. / AXIAL - 1. / TRANSVERSE);
        let precession = Quat::from_scaled_axis(self.momentum * (dt / TRANSVERSE));
        self.orientation =
            (precession * self.orientation * Quat::from_rotation_z(dt * spin)).normalize();
        self.position += self.velocity * dt;
    }
}

#[derive(Default)]
pub(super) struct Sword {
    body: Option<Body>,
    last: Option<Palm>,
    quiet: f32,
    pub gauge: Gauge,
}

impl Sword {
    pub fn placement(&self) -> Rigid {
        self.body.as_ref().map_or(STOWED, |b| Rigid {
            rotation: b.orientation,
            offset: b.grip(),
        })
    }

    pub fn transform(&self) -> Mat4 {
        self.placement().matrix()
    }

    pub fn held(&self) -> bool {
        !self.gauge.released
    }

    pub fn moving(&self) -> bool {
        self.body.is_some() && !self.gauge.resting
    }

    /// Opposite impulses on the same line of action preserve total
    /// linear and angular momentum across a blade-to-blade collision.
    pub fn meet(&mut self, other: &mut Self, point: Vec3, normal: Vec3) -> f32 {
        let (Some(a), Some(b)) = (&mut self.body, &mut other.body) else {
            return 0.;
        };
        let u = point - a.position;
        let v = point - b.position;
        let closing = (b.velocity_at(v) - a.velocity_at(u)).dot(normal);
        let inverse = a.effective_mass(u, normal).recip() + b.effective_mass(v, normal).recip();
        let impulse = 1.23 * closing.max(0.) / inverse;
        a.impulse(u, normal * impulse);
        b.impulse(v, -normal * impulse);
        impulse
    }

    pub fn stop_at(&mut self, point: Vec3, normal: Vec3, restitution: f32) {
        if let Some(body) = &mut self.body {
            let arm = point - body.position;
            let vel = body.velocity_at(arm).dot(normal);
            if vel < 0. {
                let j = -(1. + restitution) * vel * body.effective_mass(arm, normal);
                body.impulse(arm, normal * j);
            }
        }
    }

    pub fn advance(&mut self, drive: Option<Drive<'_>>, dt: f32, floor: &Footing) {
        self.simulate(drive, None, [0.; 4], dt, floor);
    }

    #[cfg(test)]
    fn fixed(&mut self, hand: Option<Mat4>, forces: [f32; 4], dt: f32, floor: &Footing) {
        self.simulate(None, hand, forces, dt, floor);
    }

    fn simulate(
        &mut self,
        mut drive: Option<Drive<'_>>,
        hand: Option<Mat4>,
        fixed: [f32; 4],
        dt: f32,
        floor: &Footing,
    ) {
        let start = drive
            .as_mut()
            .map(|d| (d.arm.mount(d.target), d.arm.goal()));
        let target = drive
            .as_ref()
            .map(|d| Palm::from(d.target.links(start.unwrap().0, d.arm.angle).hilt))
            .or_else(|| hand.map(Palm::from));
        if self.body.is_none()
            && let Some(palm) = target
        {
            self.body = Some(Body::new(palm));
            self.last = target;
        }
        let Some(body) = self.body.as_mut() else {
            return;
        };
        if dt <= 0. || (self.gauge.resting && drive.is_none()) {
            return;
        }
        if target.is_none() {
            self.gauge.released = true;
        }
        self.gauge.pads = 0;
        self.gauge.support_n = 0.;
        self.gauge.moment_nm = 0.;
        self.gauge.load = 0.;
        let steps = (dt * HZ - 0.0001).ceil().clamp(1., 64.) as usize;
        let h = dt / steps as f32;
        for i in 0..steps {
            let t = (i + 1) as f32 / steps as f32;
            if !self.gauge.resting {
                body.velocity.z -= G * h;
            }
            let old = body.grip();
            let mut mounted = None;
            let mut reference = None;
            let mut pads = fixed;
            let pair = if let (Some(d), Some((base, angles))) = (drive.as_mut(), start) {
                let next = base.interpolate(d.target.base, t);
                let requested =
                    std::array::from_fn(|j| angles[j] + (d.target.angle[j] - angles[j]) * t);
                let arm = d.arm.begin(
                    d.target,
                    next,
                    requested,
                    d.strength,
                    !self.gauge.released,
                    h,
                );
                let a = Palm::from(arm.links.hilt);
                let b = Palm::from(d.target.links(next, d.arm.angle).hilt);
                pads = d.arm.hand.pad_n;
                mounted = Some((arm, next));
                Some((a, b))
            } else {
                self.last
                    .zip(target)
                    .map(|(a, b)| (a.at(b, i as f32 / steps as f32), a.at(b, t)))
            };
            let count = pads.iter().filter(|p| **p > 0.01).count();
            let mut reaction = (Vec3::ZERO, Vec3::ZERO);
            if count == 0 {
                self.gauge.released = true;
            }
            if !self.gauge.released
                && let Some((a, b)) = pair
            {
                self.gauge.pads = count as u8;
                reference = Some(b);
                reaction = grip::constrain(
                    body,
                    a,
                    b,
                    pads,
                    h,
                    &mut self.gauge,
                    mounted.as_mut().map(|m| &mut m.0),
                );
            }
            if let (Some(d), Some((arm, next))) = (drive.as_mut(), mounted) {
                let weight = if self.gauge.released {
                    Vec3::ZERO
                } else {
                    (body.position - arm.links.pivot[5]).cross(Vec3::NEG_Z * (G * MASS))
                };
                d.arm.finish(arm, reaction.0, reaction.1, weight, h);
                if !self.gauge.released {
                    reference = Some(Palm::from(d.target.links(next, d.arm.angle).hilt));
                }
            }
            if self.gauge.resting {
                continue;
            }
            body.integrate(h);
            let support = support::contact(body, floor, old, h);
            if !self.gauge.released
                && let Some(ref_pose) = reference
            {
                let offset = ref_pose.orientation.conjugate() * (body.grip() - ref_pose.centre);
                let tilt = ref_pose.orientation.angle_between(body.orientation);
                self.gauge.slip_mm = offset.length() * 1000.;
                self.gauge.angle_deg = tilt.to_degrees();
                // A handle translated beyond the palm, or rolled out of the
                // finger arc, cannot be caught again without a new grasp.
                if offset.truncate().length() > 0.026 || offset.z.abs() > 0.063 || tilt > 0.81 {
                    self.gauge.released = true;
                    self.gauge.pads = 0;
                }
            }
            if self.gauge.released
                && support
                && body.velocity.length() < 0.08
                && body.inverse_inertia(body.momentum).length() < 0.85
            {
                self.quiet += h;
                if self.quiet >= 0.20 {
                    body.momentum = Vec3::ZERO;
                    body.velocity = Vec3::ZERO;
                    self.gauge.resting = true;
                    continue;
                }
            } else {
                self.quiet = 0.;
            }
        }
        self.last = target;
        let tip = body.orientation * Vec3::Z * (0.746 - CENTRE);
        self.gauge.speed = body.velocity_at(tip).length();
    }

    pub fn blade(&self) -> Blade {
        Blade::at(self.transform())
    }
}
