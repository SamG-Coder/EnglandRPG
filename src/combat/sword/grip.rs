//! Opposed pads around the oval leather handle. Each contact can push,
//! never pull. Tangential impulse is bounded by the available compression.
//! A weak finger therefore removes both support and resistance to slip.
//! Where the blade leads the hand, the pommel bears on the heel of it, and
//! where it falls back, the handle bears on the root of the thumb.
use super::super::arm::{Coupling, JointLoad};
use super::{Body, Gauge, Make, Palm};
use crate::people::sword::Lay;
use glam::{Vec2, Vec3};

const FRICTION: f32 = 0.71;
const PAD_COUNT: usize = 16;
/// The wheel pommel and the handle just below the cross, from its middle.
/// How far either sinks into a closed hand, and what that hand bears there.
const POMMEL: f32 = -0.0709;
const THROAT: f32 = 0.036;
const SINK: f32 = 0.004;
const PALM_N: f32 = 260.;
/// Pressure of all four fingers together in a whole grip.
const WHOLE_N: f32 = 474.;

#[derive(Clone, Copy, Default)]
struct Pad {
    arm: Vec3,
    normal: Vec3,
    side: Vec3,
    drive: Vec3,
    effective: Vec3,
    limit: f32,
    response: [Coupling; 3],
    pressure: f32,
    friction: Vec2,
}

pub(super) fn constrain(
    body: &mut Body,
    a: Palm,
    b: Palm,
    forces: [f32; 4],
    dt: f32,
    gauge: &mut Gauge,
    joint: Option<&mut JointLoad>,
) -> (Vec3, Vec3) {
    let Make { mass, centre, .. } = *body.make;
    let mut rate = joint.as_deref().map_or([0.; 7], |j| j.rate);
    // Each knuckle has a different reach along the changing handle radius.
    // Opposed pairs start equally loaded. The two preloads cancel exactly.
    let mut pads = [Pad::default(); PAD_COUNT + 2];
    let spine = body.orientation * Vec3::Z;
    // The same give each second, however finely the step is divided.
    let give = 1. - 0.78_f32.powf(dt * 360.);
    for (i, (&force, pair)) in forces.iter().zip(pads.chunks_exact_mut(4)).enumerate() {
        if force <= 0. {
            continue;
        }
        let z = [-0.043, -0.023, 0., 0.024][i];
        let radius = [0.0104, 0.0115, 0.0116, 0.0118][i];
        for (axis, pad) in pair.iter_mut().enumerate() {
            let major = axis < 2;
            let contact =
                if major { Vec3::X } else { Vec3::Y } * if axis % 2 == 0 { 1. } else { -1. };
            let offset = contact * radius * if major { 1.22 } else { 1. } + Vec3::Z * z;
            pad.arm = body.orientation * (offset - Vec3::Z * centre);
            pad.normal = body.orientation * -contact;
            pad.side = spine.cross(pad.normal);
            // Velocity matching plus a compliant pad, never a position snap.
            let start = a.point(offset);
            let gap = start - (body.position + pad.arm);
            pad.drive = (b.point(offset) - start + gap * give) / dt;
            for (k, axis) in [pad.normal, pad.side, spine].into_iter().enumerate() {
                if let Some(limb) = joint.as_deref() {
                    pad.response[k] = limb.coupling(body.position + pad.arm, axis);
                }
                let inverse = body.effective_mass(pad.arm, axis).recip() + pad.response[k].inverse;
                pad.effective[k] = inverse.recip();
            }
            pad.limit = force * dt * if major { 0.72 } else { 1.28 };
            pad.pressure = pad.limit * 0.5;
        }
    }
    if let Some(limb) = joint.as_deref() {
        let normal = a.orientation * Vec3::X;
        let lay = limb.links.lay.angle;
        // A hand that barely closes gives no hold here.
        let closed = (forces.iter().sum::<f32>() / WHOLE_N - 0.1) / 0.9;
        let limit = PALM_N * closed.clamp(0., 1.) * dt;
        // As the handle comes to lie slantwise it lets the pommel up to the
        // heel and leaves the thumb.
        let rooms = [(POMMEL, Lay::MOST - lay), (THROAT, lay)];
        for ((z, turn), pad) in rooms.into_iter().zip(&mut pads[PAD_COUNT..]) {
            let offset = Vec3::Z * z;
            let arm = body.orientation * (offset - Vec3::Z * centre);
            let start = a.point(offset);
            let deep = (start - body.position - arm).dot(normal) - z.abs() * turn - SINK;
            if deep <= 0. {
                continue;
            }
            let side = spine.cross(normal).normalize();
            *pad = Pad {
                arm,
                normal,
                side,
                drive: (b.point(offset) - start + normal * (deep * give)) / dt,
                limit,
                ..Pad::default()
            };
            for (k, axis) in [normal, side, spine].into_iter().enumerate() {
                pad.response[k] = limb.coupling(body.position + arm, axis);
                let inverse = body.effective_mass(arm, axis).recip() + pad.response[k].inverse;
                pad.effective[k] = inverse.recip();
            }
        }
    }
    let velocity = body.velocity;
    let momentum = body.momentum;
    // A short symmetric projected Gauss-Seidel solve in impulse units.
    // Sweep both ways to avoid always favouring the index finger.
    for pass in 0..8 {
        for k in 0..pads.len() {
            let i = if pass % 2 == 0 { k } else { pads.len() - 1 - k };
            let pad = &mut pads[i];
            if pad.limit <= 0. {
                continue;
            }
            let e = pad.drive - body.velocity_at(pad.arm);
            let relative = e.dot(pad.normal) + pad.response[0].speed(rate);
            let load = (pad.pressure + relative * pad.effective.x).clamp(0., pad.limit);
            pad.response[0].apply(&mut rate, load - pad.pressure);
            body.impulse(pad.arm, pad.normal * (load - pad.pressure));
            pad.pressure = load;
            let slip = pad.drive - body.velocity_at(pad.arm);
            let delta = Vec2::new(
                (slip.dot(pad.side) + pad.response[1].speed(rate)) * pad.effective.y,
                (slip.dot(spine) + pad.response[2].speed(rate)) * pad.effective.z,
            );
            let tangent = (pad.friction + delta).clamp_length_max(FRICTION * load);
            let correction = tangent - pad.friction;
            body.impulse(pad.arm, pad.side * correction.x + spine * correction.y);
            pad.response[1].apply(&mut rate, correction.x);
            pad.response[2].apply(&mut rate, correction.y);
            pad.friction = tangent;
        }
    }
    let impulse = (body.velocity - velocity) * mass;
    let wrist = (body.momentum - momentum) + (spine * centre).cross(impulse);
    gauge.support_n = gauge.support_n.max(impulse.length() / dt);
    gauge.moment_nm = gauge.moment_nm.max(wrist.length() / dt);
    let mut active = 0.;
    let mut use_sum = 0.;
    for pad in &pads[..PAD_COUNT] {
        if pad.limit > 0. {
            use_sum += (pad.pressure * 2. / pad.limit - 1.)
                .abs()
                .max(pad.friction.length() / (FRICTION * pad.limit * 0.5))
                .min(1.);
            active += 1.;
        }
    }
    if active > 0. {
        gauge.load = gauge.load.max(use_sum / active);
    }
    if let Some(load) = joint {
        load.rate = rate;
    }
    (-impulse / dt, -wrist / dt)
}
