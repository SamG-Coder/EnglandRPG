//! The player owns the heading. Only the lens follows with inertia, so
//! rounding a corner or brushing a wall can never steer the next step.
use crate::{footing::EYE, scene::Camera};
use glam::{Vec2, Vec3};

#[cfg(test)]
mod tests;

const DISTANCE: f32 = 3.48;
const PIVOT: f32 = 1.09;
const RADIUS: f32 = 0.13;
// Even when tucked right in, keep the rendered near plane inside the sweep.
const TIGHT_RADIUS: f32 = 0.045;
/// So much farther back it is behind somebody on a horse.
const RIDES: f32 = 1.25;
/// Seconds in which the lens glides before leaves, and back when they are gone.
const GLIDE: [f32; 2] = [0.16, 0.4];

fn heading(v: Vec3) -> Vec3 {
    v.truncate().normalize_or(Vec2::Y).extend(0.)
}

/// The control eye follows the footing and looks in the orbit direction.
/// Its horizontal FOV is specified for a 16:9 display.
pub(super) fn control(eye: Vec3, facing_world: Vec3) -> Camera {
    let (sin, cos) = (-11.5_f32).to_radians().sin_cos();
    Camera {
        eye,
        forward: heading(facing_world) * cos + Vec3::Z * sin,
        fov: 72.,
    }
}

pub(super) fn limit_pitch(camera: &mut Camera) {
    // Keep the walk heading defined even when looking down a steep bank.
    let z = camera.forward.z.clamp(-0.90, 0.28);
    if z != camera.forward.z {
        camera.forward = heading(camera.forward) * (1. - z * z).sqrt() + Vec3::Z * z;
    }
}

/// Keep the front to another man, or this far to the right of him. The view
/// turns with him, quickly but not at once, and comes back to its usual
/// height.
pub(super) fn keep_to(camera: &mut Camera, other: Vec3, aside: f32, dt: f32) {
    let away = (other - camera.eye).truncate();
    if away.length_squared() < 0.01 {
        return;
    }
    let away = Vec2::from_angle(-aside).rotate(away);
    let ahead = heading(camera.forward).truncate();
    let turn = ahead.angle_to(away) * -(-11. * dt).exp_m1();
    let ahead = Vec2::from_angle(turn.clamp(-6.5 * dt, 6.5 * dt)).rotate(ahead);
    let level = control(camera.eye, camera.forward).forward.z;
    let z = camera.forward.z + (level - camera.forward.z) * -(-4. * dt).exp_m1();
    camera.forward = ahead.extend(0.) * (1. - z * z).sqrt() + Vec3::Z * z;
}

pub(super) struct Chase {
    previous: Option<Vec3>,
    lag: Vec3,
    zoom: f32,
    range: f32,
    compression: f32,
    /// The share of the arm that leaves keep free. None after a cut.
    leaves: Option<f32>,
    framing: f32,
    rate: f32,
    /// How far he is up on a horse, up to one.
    pub(super) rides: f32,
}

impl Default for Chase {
    fn default() -> Self {
        Self {
            previous: None,
            lag: Vec3::ZERO,
            zoom: DISTANCE,
            range: DISTANCE,
            compression: 0.,
            leaves: None,
            framing: 0.,
            rate: 0.,
            rides: 0.,
        }
    }
}

fn ramp(low: f32, high: f32, x: f32) -> f32 {
    let t = ((x - low) / (high - low)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Chase {
    /// Ease round the sword shoulder as the two actors come together.
    /// The control bearing remains independent of the camera correction.
    pub(super) fn frame_pair(&mut self, proximity: f32, dt: f32) {
        let weight = if self.previous.is_none() {
            1.
        } else {
            -(-dt * 5.3).exp_m1()
        };
        self.framing += (proximity - self.framing) * weight;
    }

    pub(super) fn cut(&mut self) {
        self.previous = None;
    }

    pub(super) fn shift(&mut self, by: Vec3) {
        self.previous = self.previous.map(|at| at + by);
    }

    /// Positive wheel travel moves closer, keeping perspective unchanged.
    pub(super) fn zoom(&mut self, steps: f32) {
        if steps.is_finite() {
            self.zoom = (self.zoom * 0.87f32.powf(steps)).clamp(1.65, 5.2);
        }
    }

    fn track(&mut self, eye: Vec3, dt: f32) {
        let delta = self.previous.replace(eye).map(|p| eye - p);
        let Some(travel) = delta.filter(|d| d.length_squared() < 1.5 * 1.5) else {
            // A new viewpoint has no velocity or obstacle in common with
            // the previous one. Keep the player's chosen zoom.
            self.range = self.zoom + RIDES * self.rides;
            self.lag = Vec3::ZERO;
            self.compression = 0.;
            self.leaves = None;
            self.rate = 0.;
            return;
        };
        if dt <= 0. {
            return;
        }

        // Exact exponential response to linear travel over this time step.
        // Damp the terrain more than lateral foot travel. Do not sample the
        // animated head or pelvis, which would feed each stride into the lens.
        let velocity = travel / dt;
        let smooth = |lag: Vec3, tau: f32| lag.lerp(velocity * tau, -(-dt / tau).exp_m1());
        let z = smooth(self.lag, 0.105).z.clamp(-0.14, 0.14);
        self.lag = smooth(self.lag, 0.045)
            .truncate()
            .clamp_length_max(0.18)
            .extend(z);
        // Ease back only with actual running speed, never Shift against a wall.
        let run = ramp(1.9, 4., velocity.truncate().length());
        let target = self.zoom + 0.24 * run + RIDES * self.rides;
        self.range += (target - self.range) * -(-dt / 0.20).exp_m1();
    }

    // Keep release velocity continuous if a doorway briefly reveals the
    // space behind. Critical damping gives a smooth stop at full range.
    fn retract(&mut self, blocked: f32, dt: f32) {
        let gap = self.compression - blocked;
        let run = (self.rate + 11. * gap) * dt;
        let decay = (-11. * dt).exp();
        if gap <= 0. || gap + run <= 0. {
            self.compression = blocked;
            self.rate = 0.;
        } else {
            self.compression = blocked + (gap + run) * decay;
            self.rate = (self.rate - 11. * run) * decay;
        }
    }

    /// Leaves are no wall. The lens may pass through some on its way.
    fn glide(&mut self, goal: f32, dt: f32) -> f32 {
        let from = self.leaves.unwrap_or(goal);
        let seconds = GLIDE[usize::from(goal < from)];
        let now = goal + (from - goal) * (-dt / seconds).exp();
        *self.leaves.insert(now)
    }

    /// `clear` returns unobstructed distance in metres along a sphere sweep,
    /// and `view` how far away he can be seen on the arm in spite of leaves.
    pub(super) fn follow(
        &mut self,
        mut player: Camera,
        dt: f32,
        aspect: f32,
        mut clear: impl FnMut(Vec3, Vec3, f32) -> f32,
        mut view: impl FnMut(Vec3, Vec3) -> f32,
    ) -> Camera {
        limit_pitch(&mut player);
        self.track(player.eye, dt);
        let right = player.forward.cross(Vec3::Z).normalize();
        let pivot = player.eye + Vec3::Z * (PIVOT - EYE);
        // Always start from the actual player, never from a smoothed point
        // that might have slipped through a wall during a tight turn.
        let arm = right * (0.31 - self.lag.dot(right))
            - player.forward * self.range
            - Vec3::Z * self.lag.z;
        let pair_arm = (0.723 * right - 0.437 * player.forward + Vec3::Z * 0.121) * self.range;
        let arm = arm.lerp(pair_arm, self.framing);
        let reach = clear(pivot, pivot + arm, RADIUS);
        let leaves = 1. - view(pivot, pivot + arm) / arm.length();
        let leaves = self.glide(leaves.clamp(0., 1.), dt);
        // Pull in on the same frame. Release more slowly through doorways.
        self.retract((1. - reach / arm.length()).clamp(leaves, 1.), dt);
        let offset = arm * (1. - self.compression);
        let lens = close_view(offset, right, self.range, |candidate, radius| {
            let safe = clear(pivot, pivot + candidate, radius);
            candidate * (safe / candidate.length()).clamp(0., 1.)
        });

        // The renderer expects horizontal FOV. Preserve vertical framing on
        // wider windows so the boots remain visible without a longer orbit.
        let tan_half = (0.5 * player.fov.to_radians()).tan() * aspect * (9. / 16.);
        let mid = heading(player.forward) * 0.59 - Vec3::Z * 0.059;
        let desired = (mid - lens).normalize_or(player.forward);
        let frame = self.framing * ramp(0.53, 1.42, lens.length());
        Camera {
            eye: pivot + lens,
            fov: (2. * tan_half.atan()).to_degrees().clamp(25., 115.),
            forward: if frame > 0. {
                player
                    .forward
                    .lerp(desired, frame)
                    .normalize_or(player.forward)
            } else {
                player.forward
            },
        }
    }
}

/// Move up towards a shoulder view as distance runs out. Recheck the
/// adjusted ray because a lintel may block a lift that fits in open air.
fn close_view(
    offset: Vec3,
    right: Vec3,
    range: f32,
    mut sweep: impl FnMut(Vec3, f32) -> Vec3,
) -> Vec3 {
    let distance = offset.length();
    if distance >= DISTANCE {
        return offset;
    }
    let near = 1. - ramp(1.45, DISTANCE, distance);
    let tight = 1. - ramp(0.34, 1.4, distance);
    // A post or fence can shorten the arm without crowding the player.
    // Centre the whole body until a shoulder shot is necessary. Preserve
    // the higher framing when the player deliberately zooms in.
    let blocked = ramp(0., 0.7, range - distance) * ramp(1.45, 2.5, distance);
    let lift = (0.37 - 0.55 * blocked) * near + 0.49 * tight;
    // Part of the spare clearance becomes an over-the-shoulder offset.
    let radius = RADIUS - (RADIUS - TIGHT_RADIUS) * near;
    let raised = sweep(offset + Vec3::Z * lift + right * (RADIUS - radius), radius);
    let width = 0.252 + 0.12 * (1. - ramp(0.28, 0.63, raised.z));
    let lateral = raised.truncate().length();
    if raised.z >= 0.71 || lateral >= width {
        return raised;
    }
    // Cornered under a low beam. Prefer overhead, then shift only as far
    // as needed to clear the head on either shoulder.
    let high = sweep(Vec3::Z * 0.87, TIGHT_RADIUS);
    if high.z >= 0.73 {
        return high;
    }
    let shift = right * width;
    let mut best = raised;
    for side in [shift, -shift] {
        let safe = sweep(high + side, TIGHT_RADIUS);
        if safe.truncate().length() >= width - 0.012 {
            return safe;
        }
        if safe.truncate().length_squared() > best.truncate().length_squared() {
            best = safe;
        }
    }
    best
}
