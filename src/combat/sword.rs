//! The animation is a moving grip, never the transform of the sword.
//! Momentum is integrated in world space. Only opposed hand contacts,
//! impacts and gravity can change it. Distances are metres, time seconds.
mod grip;
mod support;
#[cfg(test)]
mod tests;

use super::{
    Blade, STOWED,
    arm::{Drive, JointLoad},
};
use crate::{
    footing::Footing,
    people::{Rigid, sword::Base},
};
use glam::{Mat4, Quat, Vec3};

/// IX.13. Measured overall mass. The centre and principal moments come
/// from integrating the closed Blender shells in tools/combat/inertia.py.
/// Use the mean transverse moment for a symmetric top (0.45% difference).
pub(super) const MASS: f32 = 0.745;
pub(super) const CENTRE: f32 = 0.168052;
pub(super) const TRANSVERSE: f32 = 0.0288445;
pub(super) const AXIAL: f32 = 0.00026983;
const G: f32 = 9.80665;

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

pub(super) struct Body {
    pub position: Vec3,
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

    /// A sword in flight, turning with `spin` as its handle moves at `hand`.
    #[cfg(test)]
    pub fn thrown(place: Rigid, hand: Vec3, spin: Vec3) -> Self {
        let arm = place.rotation * Vec3::Z * CENTRE;
        let axis = place.rotation * Vec3::Z;
        let along = axis * axis.dot(spin);
        Self {
            position: place.offset + arm,
            orientation: place.rotation,
            velocity: hand + spin.cross(arm),
            momentum: along * AXIAL + (spin - along) * TRANSVERSE,
        }
    }

    #[cfg(test)]
    pub fn joules(&self) -> f32 {
        let spin = self.inverse_inertia(self.momentum);
        0.5 * (MASS * self.velocity.length_squared() + self.momentum.dot(spin))
    }

    #[cfg(test)]
    pub fn fly(&mut self, dt: f32) {
        self.integrate(dt);
    }

    fn grip(&self) -> Vec3 {
        self.position - self.orientation * Vec3::Z * CENTRE
    }

    fn inverse_inertia(&self, torque: Vec3) -> Vec3 {
        let z = self.orientation * Vec3::Z;
        torque / TRANSVERSE + z * (z.dot(torque) * (1. / AXIAL - 1. / TRANSVERSE))
    }

    pub fn matrix(&self) -> Mat4 {
        self.placement().matrix()
    }

    fn placement(&self) -> Rigid {
        Rigid {
            rotation: self.orientation,
            offset: self.grip(),
        }
    }

    pub fn velocity_at(&self, arm: Vec3) -> Vec3 {
        self.velocity + self.inverse_inertia(self.momentum).cross(arm)
    }

    pub fn effective_mass(&self, arm: Vec3, axis: Vec3) -> f32 {
        let moment = arm.cross(axis);
        (1. / MASS + moment.dot(self.inverse_inertia(moment))).recip()
    }

    pub fn impulse(&mut self, arm: Vec3, impulse: Vec3) {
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

/// One step of a sword, divided into equal parts.
pub(super) struct Span {
    start: Option<(Base, [f32; 7])>,
    target: Option<Palm>,
    parts: usize,
    /// Seconds in each part.
    pub h: f32,
}

#[derive(Default)]
pub(super) struct Sword {
    body: Option<Body>,
    last: Option<Palm>,
    quiet: f32,
    /// It lies in a hand that is no longer on its arm.
    gone: bool,
    pub gauge: Gauge,
}

impl Sword {
    pub fn placement(&self) -> Rigid {
        self.body.as_ref().map_or(STOWED, Body::placement)
    }

    /// The rigid sword, unless it is stowed or has come to rest.
    pub fn body(&mut self) -> Option<&mut Body> {
        self.body.as_mut().filter(|_| !self.gauge.resting)
    }

    /// Where the blade would be after `dt` at its present velocity.
    pub fn ahead(&self, dt: f32) -> Blade {
        let blade = self.blade();
        let Some(body) = &self.body else { return blade };
        let next = |p: Vec3| p + body.velocity_at(p - body.position) * dt;
        Blade {
            base: next(blade.base),
            tip: next(blade.tip),
            ..blade
        }
    }

    pub fn transform(&self) -> Mat4 {
        self.placement().matrix()
    }

    pub fn held(&self) -> bool {
        !self.gauge.released
    }

    /// How far the handle has shifted in the hand, from nothing to lost.
    pub fn strain(&self) -> f32 {
        (self.gauge.slip_mm / 26.).max(self.gauge.angle_deg / 46.4)
    }

    pub fn drop(&mut self) {
        self.gauge.released = true;
        self.gauge.pads = 0;
    }

    /// Out of play, with the hand that holds it. What is left of the arm
    /// moves on without it.
    pub fn leave(&mut self) {
        self.drop();
        self.body = None;
        self.gone = true;
    }

    pub fn moving(&self) -> bool {
        self.body.is_some() && !self.gauge.resting
    }

    /// Opposite impulses on the same line of action preserve total
    /// linear and angular momentum across a blade-to-blade collision.
    /// Edges drag a little on each other while they stay pressed.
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
        let slide = (b.velocity_at(v) - a.velocity_at(u)).reject_from_normalized(normal);
        if let Some(along) = slide.try_normalize() {
            let inverse = a.effective_mass(u, along).recip() + b.effective_mass(v, along).recip();
            let drag = (slide.length() / inverse).min(0.17 * impulse);
            a.impulse(u, along * drag);
            b.impulse(v, -along * drag);
        }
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

    #[cfg(test)]
    pub fn advance(&mut self, mut drive: Option<Drive<'_>>, dt: f32, floor: &Footing) {
        if let Some(span) = self.open(drive.as_mut(), None, dt, 3) {
            for i in 0..span.parts {
                self.part(&span, drive.as_mut(), [0.; 4], i, floor);
            }
            self.close(span);
        }
    }

    #[cfg(test)]
    fn fixed(&mut self, hand: Option<Mat4>, forces: [f32; 4], dt: f32, floor: &Footing) {
        if let Some(span) = self.open(None, hand, dt, 3) {
            for i in 0..span.parts {
                self.part(&span, None, forces, i, floor);
            }
            self.close(span);
        }
    }

    /// Begin a step of `dt` seconds in this many parts. Nothing is returned
    /// while the sword has no place to be or nothing to do.
    pub fn open(
        &mut self,
        drive: Option<&mut Drive<'_>>,
        hand: Option<Mat4>,
        dt: f32,
        parts: usize,
    ) -> Option<Span> {
        let driven = drive.is_some();
        let (start, target) = match drive {
            Some(d) => {
                let base = d.arm.mount(d.target);
                let palm = Palm::from(d.target.links(base, d.arm.angle).hilt);
                (Some((base, d.arm.goal())), Some(palm))
            }
            None => (None, hand.map(Palm::from)),
        };
        if self.body.is_none()
            && !self.gone
            && let Some(palm) = target
        {
            self.body = Some(Body::new(palm));
            self.last = target;
        }
        let still = self.body.is_none() || self.gauge.resting;
        if dt <= 0. || still && !driven {
            return None;
        }
        if target.is_none() {
            self.gauge.released = true;
        }
        self.gauge.pads = 0;
        self.gauge.support_n = 0.;
        self.gauge.moment_nm = 0.;
        self.gauge.load = 0.;
        Some(Span {
            start,
            target,
            parts,
            h: dt / parts as f32,
        })
    }

    pub fn part(
        &mut self,
        span: &Span,
        mut drive: Option<&mut Drive<'_>>,
        fixed: [f32; 4],
        i: usize,
        floor: &Footing,
    ) {
        let h = span.h;
        let t = (i + 1) as f32 / span.parts as f32;
        let Some(body) = self.body.as_mut() else {
            // The hand has taken it along. The rest of the arm still moves.
            if let (Some(d), Some(start)) = (drive, span.start) {
                let (mut arm, _) = raise(d, start, t, false, h);
                if let Some(blow) = d.blow.take() {
                    arm.strike(blow);
                }
                d.arm.finish(arm, [Vec3::ZERO; 3], 0., h);
            }
            return;
        };
        if !self.gauge.resting {
            body.velocity.z -= G * h;
        }
        let old = body.grip();
        let mut mounted = None;
        let mut reference = None;
        let mut pads = fixed;
        let pair = if let (Some(d), Some(start)) = (drive.as_mut(), span.start) {
            let (arm, next) = raise(d, start, t, !self.gauge.released, h);
            let a = Palm::from(arm.links.hilt);
            // The wrist moves the pads through the joints below. The fingers
            // shift the handle in the palm themselves.
            let lay = arm.lay(h);
            let b = Palm::from(d.target.hold(next, d.arm.angle, lay).hilt);
            pads = d.arm.hand.pad_n;
            mounted = Some((arm, next));
            Some((a, b))
        } else {
            self.last
                .zip(span.target)
                .map(|(a, b)| (a.at(b, i as f32 / span.parts as f32), a.at(b, t)))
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
        if let (Some(d), Some((mut arm, next))) = (drive.as_mut(), mounted) {
            if let Some(blow) = d.blow.take() {
                arm.strike(blow);
            }
            let weight = if self.gauge.released {
                Vec3::ZERO
            } else {
                (body.position - arm.links.pivot[5]).cross(Vec3::NEG_Z * (G * MASS))
            };
            d.arm
                .finish(arm, [reaction.0, reaction.1, weight], d.target.drive, h);
            if !self.gauge.released {
                reference = Some(Palm::from(d.target.links(next, d.arm.angle).hilt));
            }
        }
        if self.gauge.resting {
            return;
        }
        body.integrate(h);
        let support = support::contact(body, floor, old, !self.gauge.released, h);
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
            }
        } else {
            self.quiet = 0.;
        }
    }

    pub fn close(&mut self, span: Span) {
        self.last = span.target;
        if let Some(body) = &self.body {
            let tip = body.orientation * Vec3::Z * (0.746 - CENTRE);
            self.gauge.speed = body.velocity_at(tip).length();
        }
    }

    pub fn blade(&self) -> Blade {
        Blade::at(self.transform())
    }
}

/// Begin one part of a step of the arm, which ends at `t` on the way from
/// where the step began to where the arm is told to be.
fn raise(
    d: &mut Drive<'_>,
    (base, angles): (Base, [f32; 7]),
    t: f32,
    holding: bool,
    h: f32,
) -> (JointLoad, Base) {
    let next = base.interpolate(d.target.base, t);
    let goal = std::array::from_fn(|j| angles[j] + (d.target.angle[j] - angles[j]) * t);
    let load = d.arm.begin(d.target, next, goal, d.strength, holding, h);
    (load, next)
}
