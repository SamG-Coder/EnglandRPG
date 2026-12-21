//! Look ahead of the planted foot. The head follows a shift in attention,
//! while the eyes compensate for the residual yaw and footfall roll.
use super::{Rigid, Walk, ramp, skeleton::*, stride::side};
use glam::{Quat, Vec3};

fn attention(walk: &Walk, now: f32, amount: f32) -> (f32, f32) {
    let duration = walk.end();
    let centre = walk.travel(now).0;
    let ahead = walk.travel(now + 1.15).0 - centre;
    let distance = ahead.truncate().length().max(0.32);
    let bearing = ahead.x.atan2(distance);
    let slope = ahead.z.atan2(distance).clamp(-0.16, 0.16);
    // Check the next patch of ground before committing to the first step,
    // then lift focus before reaching the destination.
    let check = ramp(0.12, 0.24, now) * (1. - ramp(1.31, 1.43, now));
    let release = ramp(duration - 0.80, duration - 0.67, now);
    let horizontal = bearing * 0.68 + 0.048 * (now * 0.97).sin() - 0.066 * release;
    let down = 0.022 + 0.056 * amount + 0.102 * check - 0.49 * slope * amount;
    (horizontal, down)
}

pub(super) fn aim(walk: &Walk, j: &mut [Rigid; JOINTS], root: Vec3, time: f32, amount: f32) {
    let (yaw, pitch) = attention(walk, time, amount);
    // Filter delayed head pursuit over a fixed time window so a seek or
    // dropped frame cannot change where the actor is looking.
    let mut pursuit = Vec3::ZERO;
    for lag in [0.08, 0.15, 0.22, 0.29] {
        let (y, p) = attention(walk, time - lag, amount);
        pursuit += Vec3::new(p, 0., y) * 0.25;
    }
    let h = walk.stature;
    let neck = Vec3::Z * (1.443 + 0.956 * h);
    let pivot = Vec3::Z * (1.524 + h);
    let old = j[NECK];
    j[NECK] = old.child(
        neck,
        Quat::from_rotation_z(0.24 * pursuit.z) * Quat::from_rotation_x(0.30 * pursuit.x),
    );
    let relative = old.rotation.conjugate() * j[HEAD].rotation;
    j[HEAD] = j[NECK].child(
        pivot,
        relative
            * Quat::from_rotation_z(0.44 * pursuit.z)
            * Quat::from_rotation_x(0.39 * pursuit.x),
    );
    let head = j[HEAD];
    let forward = (Quat::from_rotation_z(yaw) * Quat::from_rotation_x(pitch)) * Vec3::NEG_Y;
    let bridge = Vec3::new(0., -0.095, 1.600 + h);
    let focus = root + head.point(bridge) + forward * (8. - pitch * 17.);
    for i in 0..2 {
        let centre = bridge + Vec3::X * (0.0317 * side(i));
        let ray = head.rotation.conjugate() * (focus - (root + head.point(centre))).normalize();
        let turn = Quat::from_rotation_arc(Vec3::NEG_Y, ray);
        // Stay within the visible corneal aperture of the fitted lids.
        let (axis, angle) = turn.to_axis_angle();
        j[EYE + i] = head.child(centre, Quat::from_axis_angle(axis, angle.min(0.122)));
    }
}
