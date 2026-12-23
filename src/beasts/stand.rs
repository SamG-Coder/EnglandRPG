//! What a horse does who has nothing to do: he breathes, blinks, listens,
//! swishes his tail and rests one hind leg after the other. All of it follows
//! from the clock alone, so it is the same at every frame rate and nobody has
//! to keep anything.
use super::*;
#[cfg(test)]
use glam::Vec2;
use std::f32::consts::{PI, TAU};

/// Seconds from one breath to the next. A quiet horse takes 8 to 14 in a minute.
const BREATH: f64 = 5.2;
/// How long he stays on the same legs, and how long it takes him to change.
const REST: f64 = 27.;
const CHANGE: f32 = 1.5;

/// Where he stands, and where he looks from there.
#[cfg(test)]
#[derive(Clone, Copy, Debug)]
pub(crate) struct Spot {
    pub at: Vec2,
    pub to: Vec2,
}

/// The same number in 0 to 1 for the same question, every time.
fn chance(of: i64, who: u32) -> f32 {
    let mut x = (of as u64) ^ (u64::from(who) << 40) ^ 0x9e37_79b9_7f4a_7c15;
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    ((x ^ (x >> 31)) >> 40) as f32 / (1 << 24) as f32
}

fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// Which stretch of `every` seconds this is, and the seconds since it began.
fn stretch(now: f64, every: f64) -> (i64, f32) {
    let n = (now / every).floor();
    (n as i64, (now - n * every) as f32)
}

/// He holds something for a while, then moves it to where he wants it next. It
/// lies between -1 and 1, and the move takes `quick` seconds.
fn wander(now: f64, every: f64, quick: f32, who: u32) -> f32 {
    let (n, since) = stretch(now, every);
    let aim = |n| 2. * chance(n, who) - 1.;
    // He does not move with the stroke of a clock.
    let wait = 0.7 * (every as f32 - quick) * chance(n, who ^ 0x5a5a);
    let [from, to] = [n - 1, n].map(aim);
    from + (to - from) * ease((since - wait) / quick)
}

/// How far his lids are shut: quickly down, and up a little more slowly.
fn blink(now: f64, who: u32) -> f32 {
    let (n, since) = stretch(now, 4.3);
    if chance(n, who) > 0.8 {
        return 0.;
    }
    let t = since - 3.8 * chance(n, who + 1);
    if t < 0.12 {
        ease(t / 0.10)
    } else {
        1. - ease((t - 0.12) / 0.20)
    }
}

/// Which hind leg rests: 1 is the left one, -1 the right one, 0 neither.
fn rests(n: i64, who: u32) -> f32 {
    match chance(n, who) {
        c if c < 0.38 => 1.,
        c if c < 0.76 => -1.,
        _ => 0.,
    }
}

/// How much each hind leg rests, the right one first, and how high its hoof is
/// on the way there and back.
fn hips(now: f64, who: u32) -> [[f32; 2]; 2] {
    let (n, since) = stretch(now, REST);
    let [was, is] = [n - 1, n].map(|n| rests(n, who));
    [-1., 1.].map(|side| {
        let share = |who: f32| f32::from(who == side);
        let (from, to) = (share(was), share(is));
        // One leg takes the weight before the other one leaves the ground.
        let t = if to > from { since - CHANGE } else { since } / CHANGE;
        let up = if from == to {
            0.
        } else {
            (PI * t.clamp(0., 1.)).sin()
        };
        [from + (to - from) * ease(t), up]
    })
}

/// The pose of a horse who has stood there for `now` seconds, before his hooves
/// are put on the ground, and where the hind ones want to be. `who` sets one
/// horse apart from another. One who is not `calm` does less of it.
pub(super) fn idle(build: &Build, now: f64, who: u32, calm: f32) -> (Pose, [Rigid; 2]) {
    let mut pose = Pose::default();
    let size = build.withers / 1.28;
    let (_, since) = stretch(now + 3.1 * f64::from(who), BREATH);
    let breath = ease(since / 1.9) - ease((since - 2.1) / 2.2);
    pose.shift[BELLY] = Vec3::new(0., 0.002, -0.007) * breath * size;
    pose.shift[TRUNK].z += 0.0015 * breath;

    // Weight on one side lets the other side of the croup sink.
    // On his way to put a resting leg down he lifts it once more.
    let puts = 4. * calm * (1. - calm);
    let hips = hips(now, who + 10).map(|[rest, up]| [calm * rest, calm * up + puts * rest]);
    let lean = hips[1][0] - hips[0][0];
    pose.bend(CROUP, [0., 4.2 * lean, 0.]);
    pose.bend(TRUNK, [0., 0.5 * lean, 0.]);
    let sway = 0.006 * calm * wander(now, 9., 4., who + 11);
    pose.shift[TRUNK].x += (sway - 0.018 * lean) * size;
    let mut hooves = [Rigid::ID; 2];
    for (left, [rest, up]) in hips.into_iter().enumerate() {
        let toe = build
            .rest(["hind-toe-right", "hind-toe-left"][left])
            .unwrap_or_default();
        let tip = Quat::from_rotation_x((38_f32).to_radians() * rest);
        let ahead = Vec3::new(0., -0.045 * rest, 0.035 * up) * size;
        hooves[left] = about(toe, tip, ahead);
        // The pastern gives while nothing stands on it.
        let coffin = fetlock(left == 1, true) + 1;
        pose.bend(coffin, [14. * rest, 0., 0.]);
    }

    let nod = calm * wander(now, 11., 3.2, who + 1);
    let look = calm * wander(now, 13., 2.4, who + 2);
    let slow = (now as f32 * 0.31 + who as f32).sin();
    pose.bend(NECK, [3. * nod + 0.4 * slow + 0.25 * breath, 0., 3. * look]);
    pose.bend(NECK + 1, [2. * nod, 0., 4. * look]);
    pose.bend(NECK + 2, [-1.5 * nod, 0., 4. * look]);
    pose.bend(HEAD, [-3. * nod, 1.5 * look, 5. * look]);
    pose.bend(MUZZLE, [-0.8 * breath, 0., 0.]);

    let shut = blink(now, who + 3);
    for lid in 0..4 {
        build.turn(&mut pose, LID + lid, shut);
    }
    // Both ears go where he listens, and each has a will of its own.
    let both = wander(now, 6., 0.35, who + 4);
    for ear in 0..2 {
        let own = wander(now, 3.7, 0.22, who + 5 + ear as u32);
        build.turn(
            &mut pose,
            EAR + ear,
            0.22 + 0.22 * both + 0.30 * own.max(0.),
        );
        pose.bend(EAR + ear, [4. * own, 0., 0.]);
    }

    // The hair of the tail runs after the dock.
    let (n, since) = stretch(now, 8.5);
    let swish = if chance(n, who + 7) < 0.7 { calm } else { 0. };
    let side = (chance(n, who + 8) - 0.5).signum();
    let begins = 5. * chance(n, who + 9);
    for i in 0..6 {
        let t = (since - begins - 0.09 * i as f32) / 1.5;
        let swing = if (0. ..1.).contains(&t) {
            (TAU * 1.5 * t).sin() * (PI * t).sin()
        } else {
            0.
        };
        let idle = 0.9 * (now as f32 * 0.9 - 0.55 * i as f32 + who as f32).sin();
        let far = [5., 8., 11., 12., 13., 13.][i];
        pose.bend(
            TAIL + i,
            [0.3 * idle, far * swish * side * swing + idle, 0.],
        );
    }
    for i in 0..4 {
        let stir = (now as f32 * 1.3 + 0.8 * i as f32 + who as f32).sin();
        pose.shift[MANE + i].x += 0.005 * stir * size;
    }
    const { assert!(MANE + 3 == FORELOCK) };
    (pose, hooves)
}

/// He stands there on whatever ground it is, `now` seconds after the first
/// picture.
#[cfg(test)]
pub(crate) fn stands(
    build: &Build,
    spot: Spot,
    ground: impl Fn(Vec2) -> f32,
    now: f64,
    who: u32,
) -> Frame {
    let ahead = (spot.to - spot.at).normalize_or(Vec2::NEG_Y);
    let facing = Quat::from_rotation_z(ahead.x.atan2(-ahead.y));
    let height = |p: Vec3| ground(spot.at + (facing * p).truncate());
    // For each hoof its middle on the ground, the height there, and how the
    // ground leans under it.
    let sole = |left: bool, hind: bool| {
        let side = if left { "left" } else { "right" };
        let end = if hind { "hind" } else { "fore" };
        let place = |part: &str| {
            build
                .rest(&format!("{end}-{part}-{side}"))
                .unwrap_or_default()
        };
        let (toe, heel) = (place("toe"), place("heel"));
        let middle = 0.5 * (toe + heel);
        let across = Vec3::X * 0.045;
        let ahead = (height(toe) - height(heel)) / (heel.y - toe.y);
        let aside = (height(middle + across) - height(middle - across)) / (2. * across.x);
        (
            middle,
            height(middle),
            Vec3::new(-aside, ahead, 1.).normalize(),
        )
    };
    let soles = [false, true].map(|hind| [false, true].map(|left| sole(left, hind)));
    let heights = soles.map(|pair| pair.map(|(_, z, _)| z));
    let [fore, hind] = heights.map(|[a, b]| 0.5 * (a + b));
    let all = heights.as_flattened();
    let [low, high] = [f32::min, f32::max].map(|f| all.iter().copied().fold(all[0], f));
    // On rough ground he stands a little lower, for no leg can grow longer.
    let root = spot.at.extend(0.5 * (fore + hind) - 0.3 * (high - low));

    let (mut pose, wants) = idle(build, now, who, 1.);
    let length = soles[1][0].0.y - soles[0][0].0.y;
    let pitch = ((hind - fore) / length).atan();
    pose.turn[TRUNK] = Quat::from_rotation_x(0.9 * pitch) * pose.turn[TRUNK];
    build.hang(&mut pose);
    for hind in [false, true] {
        for left in [false, true] {
            let (middle, z, up) = soles[hind as usize][left as usize];
            let lean = Quat::from_rotation_arc(Vec3::Z, up);
            let ground = about(middle, lean, Vec3::Z * (z - root.z));
            let hoof = if hind {
                wants[left as usize]
            } else {
                Rigid::ID
            };
            build.plant(&mut pose, left, hind, ground.then(hoof));
        }
    }
    build.frame(&pose, root, facing, now as f32)
}
