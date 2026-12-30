//! The player owns the heading. Only the lens follows with inertia, so
//! rounding a corner or brushing a wall can never steer the next step.
use super::input::elevation;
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
/// So far a hard blow throws the lens round, in radians, and how fast it comes
/// to rest, in 1/s.
const THROWS: f32 = 0.017;
const SETTLES: f32 = 17.;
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

/// How the view turns with the man he is locked on to. It has a weight of its
/// own, so that it neither starts nor stops at once.
#[derive(Default)]
pub(super) struct Gaze {
    /// Radians a second to the left and up.
    turn: f32,
    tilt: f32,
    /// Seconds for which he has had this man, and where that one was last.
    held: f32,
    last: Option<Vec3>,
    /// The way to him in the last step.
    way: Option<Vec2>,
}

/// So fast the view comes round to him as he takes him and once he has had
/// him for this long, and to his height, in 1/s and seconds.
const COMES: [f32; 2] = [5., 14.];
const TAKES: f32 = 0.6;
/// Whoever is suddenly farther than this from where he was is another man, in
/// metres.
const LEAPS: f32 = 0.5;
const RISES: f32 = 7.;
/// So fast the lens goes round the shoulder as two men come together, in 1/s.
const FRAMES: f32 = 8.;
/// Farther than this off him, in radians, it turns no faster.
const FAR: f32 = 0.45;
/// The share of his height above or below that the view follows, and how far.
const SLOPE: f32 = 0.6;
const STEEP: f32 = 0.3;

/// So fast the view takes up the way in which the man before him moves, in 1/s.
/// It goes all the way with one in the middle and lets go of one so far beside
/// it, in radians.
const GOES: f32 = 16.;
const SIDES: [f32; 2] = [0.45, 0.95];

/// One step of a weight on a spring that does not swing past its goal.
fn springs(speed: &mut f32, left: f32, stiff: f32, dt: f32) -> f32 {
    *speed += (stiff * left - 2. * *speed) * stiff * dt;
    *speed * dt
}

impl Gaze {
    /// Nobody holds it.
    pub fn rest(&mut self) {
        *self = Self::default();
    }

    /// The view stays the player's, wherever he turns it. It only goes round
    /// with a man as that one or he himself moves to the side, so that he has
    /// him in the same place of the picture.
    pub fn goes_with(&mut self, camera: &mut Camera, other: Vec3, dt: f32) {
        let way = (other - camera.eye).truncate();
        let last = self.last.replace(other).zip(self.way.replace(way));
        let near = |last: Vec3| last.distance(other) < LEAPS;
        let by = last
            .filter(|(last, _)| near(*last) && dt > 0.)
            .map_or(0., |(_, last)| last.angle_to(way) / dt);
        let ahead = heading(camera.forward).truncate();
        let share = 1. - ramp(SIDES[0], SIDES[1], ahead.angle_to(way).abs());
        let share = if way.length() < 0.5 { 0. } else { share };
        self.turn += (share * by - self.turn) * -(-GOES * dt).exp_m1();
        let turn = glam::Quat::from_rotation_z(self.turn * dt);
        camera.forward = turn * camera.forward;
        (self.tilt, self.held) = (0., 0.);
    }

    /// Keep the front to another man, or this far to the right of him and up,
    /// in radians. The view comes back to its usual height.
    pub fn keep_to(&mut self, camera: &mut Camera, other: Vec3, lean: Vec2, dt: f32) {
        let away = other - camera.eye;
        let far = away.truncate().length();
        if far < 0.1 {
            return;
        }
        let ahead = heading(camera.forward).truncate();
        let left = ahead.angle_to(Vec2::from_angle(-lean.x).rotate(away.truncate()));
        // Nobody moves so far in one step. It is another man, and the view goes
        // over to him as gently as it came to the first one.
        self.way = None;
        let another = |last: Vec3| last.distance(other) > LEAPS;
        if self.last.replace(other).is_some_and(another) {
            self.held = 0.;
        }
        self.held += dt;
        let comes = COMES[0] + (COMES[1] - COMES[0]) * ramp(0., TAKES, self.held);
        let turn = springs(&mut self.turn, left.clamp(-FAR, FAR), comes, dt);
        let ahead = Vec2::from_angle(turn).rotate(ahead);
        let level = elevation(control(camera.eye, camera.forward).forward);
        let slope = (SLOPE * away.z.atan2(far)).clamp(-STEEP, STEEP);
        let now = elevation(camera.forward);
        let up = now + springs(&mut self.tilt, level + slope + lean.y - now, RISES, dt);
        camera.forward = ahead.extend(0.) * up.cos() + Vec3::Z * up.sin();
        limit_pitch(camera);
    }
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
    /// How fast that changes, in 1/s.
    shifts: f32,
    rate: f32,
    /// How far a blow has thrown the lens round, to the left and up in
    /// radians, and how fast it goes.
    thrown: [Vec2; 2],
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
            shifts: 0.,
            rate: 0.,
            thrown: [Vec2::ZERO; 2],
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
        if self.previous.is_none() {
            (self.framing, self.shifts) = (proximity, 0.);
            return;
        }
        // Another man may be the nearest from one step to the next.
        let left = proximity - self.framing;
        self.framing += springs(&mut self.shifts, left, FRAMES, dt.min(0.05));
    }

    pub(super) fn cut(&mut self) {
        self.previous = None;
    }

    /// A blow goes that way in the world. The lens gives a little with it and
    /// comes back. This moves no aim.
    pub(super) fn throw(&mut self, way: Vec3, looks: Vec3, force: f32) {
        let right = looks.cross(Vec3::Z).normalize_or(Vec3::X);
        let way = Vec2::new(-way.dot(right), way.z).clamp_length_max(1.);
        self.thrown[1] += way * force * THROWS * SETTLES * std::f32::consts::E;
    }

    /// How far the lens is thrown round now.
    fn settles(&mut self, dt: f32) -> Vec2 {
        let [at, speed] = &mut self.thrown;
        // The exact way of a weight that comes to rest without swinging.
        let run = *speed + SETTLES * *at;
        let decay = (-SETTLES * dt).exp();
        let next = (*at + run * dt) * decay;
        *speed = (*speed - SETTLES * run * dt) * decay;
        *at = next;
        next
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
        let forward = if frame > 0. {
            player
                .forward
                .lerp(desired, frame)
                .normalize_or(player.forward)
        } else {
            player.forward
        };
        let by = self.settles(dt);
        let thrown = glam::Quat::from_rotation_z(by.x) * glam::Quat::from_axis_angle(right, by.y);
        Camera {
            eye: pivot + lens,
            fov: (2. * tan_half.atan()).to_degrees().clamp(25., 115.),
            forward: (thrown * forward).normalize(),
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
