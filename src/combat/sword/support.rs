//! Ground and solid contacts on the free weapon. Use the deck, terrain,
//! gate and wall queries shared with the character controller.
use super::{Body, CENTRE};
use crate::footing::Footing;
use glam::{Vec2, Vec3};

/// The broad pommel and oval grip, both quillons, forte and point.
const POINTS: [(Vec3, f32); 10] = [
    (Vec3::new(0., 0., -0.081), 0.0105),
    (Vec3::new(-0.011, 0., -0.071), 0.009),
    (Vec3::new(0.011, 0., -0.071), 0.009),
    (Vec3::new(0., 0., -0.017), 0.012),
    (Vec3::new(-0.088, 0., 0.061), 0.0047),
    (Vec3::new(0.088, 0., 0.061), 0.0047),
    (Vec3::new(-0.019, 0., 0.052), 0.0036),
    (Vec3::new(0.019, 0., 0.052), 0.0036),
    (Vec3::new(0., 0., 0.465), 0.0028),
    (Vec3::new(0., 0., 0.745), 0.0015),
];

fn resolve(body: &mut Body, arm: Vec3, normal: Vec3, overlap: f32, dt: f32) {
    let into = body.velocity_at(arm).dot(normal);
    let bounce = if into < -0.65 { -0.18 * into } else { 0. };
    let kick = bounce.max((0.24 * overlap / dt).clamp(0., 0.8));
    if into >= kick {
        return;
    }
    let impulse = (kick - into) * body.effective_mass(arm, normal);
    body.impulse(arm, normal * impulse);
    let lateral = body.velocity_at(arm).reject_from_normalized(normal);
    if let Some(axis) = lateral.try_normalize() {
        let drag = lateral.length() * body.effective_mass(arm, axis);
        body.impulse(arm, -axis * drag.min(0.64 * impulse));
    }
}

pub(super) fn contact(body: &mut Body, floor: &Footing, old: Vec3, held: bool, dt: f32) -> bool {
    let here = body.position.truncate();
    let mut ground = false;
    if body.position.z - floor.ground_height(here) < 0.94 {
        let mut overlap: f32 = 0.;
        for (local, radius) in POINTS {
            let arm = body.orientation * (local - Vec3::Z * CENTRE);
            let p = body.position + arm;
            let xy = p.truncate();
            let d = floor.ground_height(xy) + radius - p.z;
            if d < -0.0005 {
                continue;
            }
            let slope = |v| floor.ground_height(xy - v) - floor.ground_height(xy + v);
            let n = Vec3::new(slope(Vec2::X * 0.026), slope(Vec2::Y * 0.026), 0.052).normalize();
            resolve(body, arm, n, d, dt);
            overlap = overlap.max(d);
            ground = true;
        }
        // Split off the positional correction. It must not become bounce.
        body.position.z += overlap * 0.82;
    }
    // Posts and walls do not stop his hand. The sword must not stay behind
    // on them while he holds it.
    let delta = body.grip() - old;
    if delta.length_squared() > 1.0e-6 && !ground && !held {
        let distance = floor.solid_distance(old, body.grip(), 0.012);
        let depth = delta.length() - distance;
        if depth > 0.0001 {
            let n = -delta.normalize();
            let arm = body.grip() - body.position;
            resolve(body, arm, n, depth, dt);
            body.position += n * depth;
        }
    }
    ground
}
