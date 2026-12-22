//! Attention. The eyes jump and settle, the head follows a moment later and
//! the lids go with the eyes. On the walk he looks ahead of the planted foot.
use super::{
    Rigid, Walk, lids,
    life::{Habit, Nature, habit},
    poise::Spring,
    ramp,
    skeleton::*,
};
use glam::{Quat, Vec2, Vec3};

const INTEREST: Habit = habit(101, 5.3, 0.6);
const FIXATION: Habit = habit(102, 0.86, 0.74);
const BLINK: Habit = habit(103, 3.7, 0.62);
const WHERE: u64 = 104; // to 106
const DART: u64 = 107; // and 108
const TWICE: u64 = 109;
const ELSEWHERE: u64 = 110;

/// Stay within the visible corneal aperture of the fitted lids.
const REACH: f32 = 0.122;

/// Directions in the wearer's own upright frame, yaw then pitch in radians.
/// Down is positive.
#[derive(Clone, Copy, Default)]
pub(super) struct Look {
    pub eyes: Vec2,
    pub head: Vec2,
    /// 0 open, 1 shut.
    pub lids: f32,
    /// Metres to what he is looking at.
    pub distance: f32,
}

/// A jump of the eyes lasts longer the further they go.
fn jump(size: f32, since: f32) -> f32 {
    ramp(0., (0.021 + 0.126 * size).max(0.72 * size), since)
}

fn blink(since: f32) -> f32 {
    ramp(0., 0.085, since) * (1. - ramp(0.115, 0.30, since))
}

/// Lids at a moment. A man intent on something holds back a share of them.
pub(super) fn blinks(n: Nature, t: f64, intent: f32) -> f32 {
    let (k, since) = n.latest(BLINK, t);
    if n.draw(TWICE + 1, k) < intent {
        return 0.;
    }
    if n.draw(TWICE, k) < 0.14 {
        return blink(since).max(blink(since - 0.40));
    }
    blink(since)
}

/// What a man looks at when nothing calls him. `leisure` 1 lets his
/// attention wander, 0 keeps it ahead with only small movements.
pub(super) fn glance(n: Nature, t: f64, leisure: f32) -> Look {
    let place = |k: i64| {
        // He starts with what is in front of him.
        if k < 1 {
            return Vec2::ZERO;
        }
        let far = n.draw(WHERE, k);
        let yaw = n.bias(WHERE + 1, k).signum() * (0.04 + 0.40 * far * far);
        let ground = if n.draw(WHERE + 2, k) < 0.16 {
            0.19
        } else {
            0.
        };
        Vec2::new(
            yaw,
            ground + 0.045 * n.bias(WHERE + 2, k) - 0.05 * yaw.abs(),
        )
    };
    let (k, since) = n.latest(INTEREST, t);
    let (a, b) = (place(k - 1), place(k));
    let size = a.distance(b);
    let mut eyes = a.lerp(b, jump(size, since));
    // The head sets off later, takes its time and stops a little short.
    let head = 0.78 * a.lerp(b, ramp(0.055, 0.50 + 0.85 * size, since));
    // Many large shifts of the eyes take a blink along. One that falls due
    // around then makes way for it.
    let taken = |k: i64| place(k - 1).distance(place(k)) > 0.12 && n.draw(TWICE, -k) < 0.6;
    let due = n.when(BLINK, n.latest(BLINK, t).0);
    let (other, near) = n.latest(INTEREST, due + 1.1);
    let mut lids = if near < 2.2 && taken(other) {
        0.
    } else {
        blinks(n, t, 0.)
    };
    if taken(k) {
        lids = lids.max(blink(since));
    }

    let dart = |k: i64| {
        let r = 0.009 + 0.036 * n.draw(DART, k).powi(2);
        let a = std::f32::consts::TAU * n.draw(DART + 1, k);
        Vec2::new(a.cos(), 0.6 * a.sin()) * r
    };
    let (k, since) = n.latest(FIXATION, t);
    let (a, b) = (dart(k - 1), dart(k));
    let small = a.lerp(b, jump(a.distance(b), since));

    eyes *= leisure;
    Look {
        eyes: eyes + small * (0.6 + 0.4 * leisure),
        head: head * leisure + 0.12 * small,
        lids,
        distance: 7.,
    }
}

/// Somebody he has noticed. The eyes are there first and the head comes
/// after. Neither reaches behind his back, and he does not stare for ever.
#[derive(Clone, Default)]
pub(super) struct Heed {
    /// The eyes of the other one in the world.
    pub whom: Option<Vec3>,
    /// What his attention was on when he noticed that one.
    since: Option<i64>,
    eyes: Option<Spring<3>>,
    head: Option<Spring<2>>,
}

impl Heed {
    /// How far his neck turns without the shoulders, in radians.
    pub const NECK: f32 = 0.95;

    /// Go on by one tick from what he would look at on his own. His own eyes
    /// are at `from`, and he faces `yaw`.
    pub fn advance(&mut self, n: Nature, idle: Look, t: f64, from: Vec3, yaw: f32, dt: f32) {
        let k = n.latest(INTEREST, t).0;
        self.since = self.whom.and(self.since.or(Some(k)));
        let Look {
            mut eyes,
            mut head,
            mut distance,
            ..
        } = idle;
        if let Some(whom) = self.whom {
            let d = Quat::from_rotation_z(-yaw) * (whom - from);
            let way = Vec2::new(d.x.atan2(-d.y), (-d.z).atan2(d.truncate().length()));
            // Somebody who only passes keeps his attention all the way.
            let bored = self.since.is_some_and(|s| k > s + 2) && n.draw(ELSEWHERE, k) < 0.24;
            let seen = if bored {
                0.
            } else {
                1. - ramp(1.25, 1.75, way.x.abs())
            };
            eyes = eyes.lerp(way + 0.35 * (eyes - head), seen);
            let level = Vec2::new(0.94 * way.x, 0.78 * way.y + 0.018);
            head = head.lerp(level, seen);
            distance += (d.length() - distance) * seen;
        }
        head.x = head.x.clamp(-Self::NECK, Self::NECK);
        let eyes = Spring::follow(self.eyes, [eyes.x, eyes.y, distance], 55., 0.92, dt);
        self.eyes = Some(eyes);
        self.head = Some(Spring::follow(self.head, head.into(), 7.5, 0.94, dt));
    }

    /// The same look, with what he has noticed.
    pub fn over(&self, look: Look) -> Look {
        let (Some(eyes), Some(head)) = (&self.eyes, &self.head) else {
            return look;
        };
        let [yaw, pitch, distance] = eyes.at;
        Look {
            eyes: Vec2::new(yaw, pitch),
            head: head.at.into(),
            distance,
            ..look
        }
    }
}

fn attention(walk: &Walk, now: f32, amount: f32) -> Vec2 {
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
    let settled = 1. - ramp(duration + 0.5, duration + 2.0, now);
    let horizontal = bearing * 0.68 - 0.066 * release * settled;
    let down = 0.022 + 0.056 * amount + 0.102 * check - 0.49 * slope * amount;
    Vec2::new(horizontal, down)
}

/// Read the recorded route a little ahead of the feet.
pub(super) fn follow(walk: &Walk, time: f32, amount: f32, leisure: f32) -> Look {
    let look = glance(Nature::of(walk), f64::from(time), leisure);
    let ahead = attention(walk, time, amount);
    // Filter delayed head pursuit over a fixed time window so a seek or
    // dropped frame cannot change where the actor is looking.
    let mut pursuit = Vec2::ZERO;
    for lag in [0.08, 0.15, 0.22, 0.29] {
        pursuit += attention(walk, time - lag, amount) * 0.25;
    }
    Look {
        eyes: look.eyes + ahead,
        head: look.head + Vec2::new(0.68, 0.69) * pursuit,
        distance: 8. - 17. * ahead.y,
        ..look
    }
}

/// Send both eyes where he is looking.
pub(super) fn aim(rig: &Walk, j: &mut [Rigid; JOINTS], look: &Look) {
    let forward =
        Quat::from_rotation_z(look.eyes.x) * Quat::from_rotation_x(look.eyes.y) * Vec3::NEG_Y;
    let focus = j[HEAD].point(rig.bridge()) + forward * look.distance.max(0.3);
    fix(rig, j, focus, look.lids);
}

/// Turn both eyes to one point and bring the lids along.
pub(super) fn fix(rig: &Walk, j: &mut [Rigid; JOINTS], focus: Vec3, shut: f32) {
    let head = j[HEAD];
    let eyes = [0, 1].map(|i| rig.eye(i));
    for (i, centre) in eyes.into_iter().enumerate() {
        let ray = head.rotation.conjugate() * (focus - head.point(centre)).normalize();
        let (axis, angle) = Quat::from_rotation_arc(Vec3::NEG_Y, ray).to_axis_angle();
        j[EYE + i] = head.child(centre, Quat::from_axis_angle(axis, angle.min(REACH)));
    }
    lids::settle(j, eyes, shut);
}
