use super::*;
use crate::people::{Locomotion, tests};
use body::Kind;
use glam::Mat3;
use limits::Slack;

fn level(h: f32) -> Arc<Walk> {
    Arc::new(tests::level(h))
}

/// A hill as steep as the boots of the balance model can hold.
const STEEP: f32 = 0.75;

fn slope(x: f32, y: f32) -> impl Fn(Vec2) -> f32 {
    move |p| Vec2::new(x, y).dot(p)
}

/// The ready stance on this ground, with both hands before the belt.
fn ready(walk: &Walk, ground: &impl Fn(Vec2) -> f32) -> Frame {
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    gait.face(Vec2::NEG_Y);
    let mut frame = gait.step(walk, Vec3::ZERO, 0., ground).frame;
    let mut arm = crate::people::WeaponArm::default();
    let guard = crate::people::Guard::READY;
    let command = walk.prepare_weapon(&mut frame, guard, &mut arm, STEP, [1.; 5]);
    walk.finish_weapon(&mut frame, &command, command.angle);
    frame
}

/// One whole fall under watch.
struct Watch {
    /// Greatest depth of any part in the ground, its segment and time.
    depth: (f32, usize, f32),
    /// Greatest angle past a joint's end, its segment and time.
    past: (f32, usize, f32),
    /// Mean push of the ground and walls over the quiet time before he
    /// came to rest, in body weights.
    load: f32,
    still: f32,
    end: Frame,
    fall: Fall,
}

/// Height of every contact ball over the ground, measured on the drawn
/// pose and square to the slope.
fn heights<'a>(
    fall: &'a Fall,
    frame: &Frame,
    ground: &'a impl Ground,
) -> impl Iterator<Item = (usize, f32)> + 'a {
    let place = fall.skin.solids(frame);
    let root = fall.skin.root();
    let body = &fall.motion.body;
    let balls = body.balls.iter().filter(|b| body.live[b.part]);
    balls.map(move |b| {
        let p = place[b.part].point(b.centre) + root;
        let at = |x: f32, y: f32| ground.height(p.truncate() + Vec2::new(x, y));
        let level = at(0., 0.);
        let tilt = Vec2::new(at(0.01, 0.) - level, at(0., 0.01) - level) * 100.;
        let gap = (p.z - level) / (1. + tilt.length_squared()).sqrt();
        (b.part, gap - b.radius)
    })
}

fn watch(mut fall: Fall, ground: &impl Ground, limit: f32) -> Watch {
    let (mut depth, mut past) = ((0f32, 0, 0f32), (0f32, 0, 0f32));
    let (mut still, mut push) = (f32::INFINITY, Vec::new());
    let mut end = fall.advance(0., ground);
    for i in 1..=(limit / STEP) as u32 {
        end = fall.advance(STEP, ground);
        let t = i as f32 * STEP;
        assert!(end.joints.iter().all(|j| j.matrix().is_finite()));
        // The first pose may start past a joint's end. That allowance is
        // gone after SETTLE. The last moment of a man getting up belongs
        // to the gait, whose boots stand 11 mm deep on the steepest bank.
        let led = fall.plan.finish(t).is_some_and(|(share, _)| share > 0.);
        let spare = if led { 0.006 } else { 0. };
        for (part, gap) in heights(&fall, &end, ground) {
            if -gap - spare > depth.0 {
                depth = (-gap - spare, part, t);
            }
        }
        if t > SETTLE + 1.5 * STEP && !led {
            let (over, part) = limits::excess(&fall.motion.body, &fall.motion.state);
            if over > past.0 {
                past = (over, part, t);
            }
        }
        push.push(carried(&fall));
        if fall.resting() {
            still = t;
            break;
        }
    }
    let quiet = &push[push.len().saturating_sub((STILL / STEP) as usize)..];
    let load = quiet.iter().sum::<f32>() / quiet.len() as f32;
    Watch {
        depth,
        past,
        load,
        still,
        end,
        fall,
    }
}

/// Height of the head over the ground at the end.
fn head_up(seen: &Watch, ground: &impl Ground) -> f32 {
    heights(&seen.fall, &seen.end, ground)
        .filter(|(part, _)| *part == HEAD)
        .map(|(_, gap)| gap)
        .fold(f32::INFINITY, f32::min)
}

/// Upward push of the ground and walls, in body weights.
fn carried(fall: &Fall) -> f32 {
    let body = &fall.motion.body;
    let weight: f32 = (0..PARTS)
        .filter(|&i| body.live[i])
        .map(|i| body.mass[i])
        .sum();
    fall.presses().map(|p| p.force.z).sum::<f32>() / (weight * dynamics::GRAVITY)
}

fn way(turn: usize, of: usize) -> Vec3 {
    let a = turn as f32 * std::f32::consts::TAU / of as f32;
    Vec3::new(a.sin(), -a.cos(), 0.)
}

/// Every direction of push, both ends of the range of height, on the level
/// and with the hill to the front, the back and the side.
fn settles(cause: Cause, push: f32, up: bool) {
    let mut deep = (0f32, String::new());
    let mut past = (0f32, String::new());
    let mut late = [(0f32, String::new()), (0f32, String::new())];
    let mut load = [(9f32, String::new()), (0f32, String::new())];
    let mut head = [(0f32, String::new()), (0f32, String::new())];
    let mut wait = [0f32; 2];
    for h in [-0.0354, 0.0146] {
        let walk = level(h);
        for (x, y) in [(0., 0.), (0., STEEP), (0., -STEEP), (STEEP, 0.)] {
            let ground = slope(x, y);
            let start = ready(&walk, &ground);
            for turn in 0..8 {
                let mut fall = Fall::by(&walk, &start, way(turn, 8) * push, cause);
                if up {
                    fall.rise(&walk);
                }
                let seen = watch(fall, &ground, 10.);
                let name = format!("height {h} hill {x} {y} way {turn}");
                if seen.depth.0 > deep.0 {
                    let (d, part, t) = seen.depth;
                    deep = (d, format!("{name}, segment {part} at {t:.2} s"));
                }
                if seen.past.0 > past.0 {
                    let (d, part, t) = seen.past;
                    past = (d, format!("{name}, segment {part} at {t:.2} s"));
                }
                let hill = usize::from(x != 0. || y != 0.);
                wait[hill] += seen.still.min(10.);
                if seen.still > late[hill].0 {
                    late[hill] = (seen.still, name.clone());
                }
                if up {
                    continue;
                }
                if seen.load < load[0].0 {
                    load[0] = (seen.load, name.clone());
                }
                if seen.load > load[1].0 {
                    load[1] = (seen.load, name.clone());
                }
                let over = head_up(&seen, &ground);
                if over > head[hill].0 {
                    head[hill] = (over, name.clone());
                }
                let mut fall = seen.fall;
                if seen.still < 10. {
                    let later = fall.advance(2.3, &ground);
                    assert_eq!(later.joints, seen.end.joints, "{name}: moved in rest");
                }
            }
        }
    }
    println!(
        "{cause:?} {up}:\n  deepest {:.1} mm, {}\n  joint past {:.4}, {}\n  \
         mean rest {:.2} s and {:.2} s, last {:.2} s, {} and {:.2} s, {}\n  \
         load {:.3}, {} to {:.3}, {}\n  head up {:.3} m, {} and {:.3} m, {}",
        deep.0 * 1000.,
        deep.1,
        past.0,
        past.1,
        wait[0] / 16.,
        wait[1] / 48.,
        late[0].0,
        late[0].1,
        late[1].0,
        late[1].1,
        load[0].0,
        load[0].1,
        load[1].0,
        load[1].1,
        head[0].0,
        head[0].1,
        head[1].0,
        head[1].1,
    );
    // His own boots stand that deep on the steepest bank before he falls.
    assert!(deep.0 < 0.011, "{:.4} m deep, {}", deep.0, deep.1);
    assert!(past.0 < 1e-3, "joint {:.4} past, {}", past.0, past.1);
    // Weakness alone takes more than two seconds to bring him down, and
    // getting up takes three.
    let slow = up || cause == Cause::Weakness;
    let limit = if slow { 6. } else { 5. };
    assert!(late[0].0 < limit, "{} s, {}", late[0].0, late[0].1);
    assert!(late[1].0 < 9., "{} s, {}", late[1].0, late[1].1);
    if !up {
        // Nothing holds him up but the ground, and his head lies on it or
        // on his arm. A man with his senses may lie on his elbow, and on a
        // hill he may sit against the slope.
        assert!(load[0].0 > 0.99 && load[1].0 < 1.01, "{load:?}");
        let lean = match cause {
            Cause::Leg(_) | Cause::Stumble => [0.20, 0.50],
            _ => [0.06, 0.32],
        };
        for ((up, name), most) in head.iter().zip(lean) {
            assert!(*up < most, "head {up:.3} m up, {name}");
        }
    }
}

#[test]
fn a_body_blow_settles_without_sinking() {
    settles(Cause::Blow, 0.9, false);
}

#[test]
fn a_blow_to_the_head_settles_without_sinking() {
    settles(Cause::Head, 0.9, false);
}

#[test]
fn a_failing_right_leg_settles_without_sinking() {
    settles(Cause::Leg(0), 0.4, false);
}

#[test]
fn a_failing_left_leg_settles_without_sinking() {
    settles(Cause::Leg(1), 0.4, false);
}

#[test]
fn weakness_settles_without_sinking() {
    settles(Cause::Weakness, 0.2, false);
}

#[test]
fn a_stumble_settles_without_sinking() {
    settles(Cause::Stumble, 1.2, false);
}

#[test]
fn a_man_told_to_rise_ends_on_his_feet() {
    settles(Cause::Stumble, 1.2, true);
}

/// The yards of the village slope a little. A man lying square on his
/// shoulder there bends his neck as far as it goes.
#[test]
fn a_senseless_head_comes_down_on_a_gentle_slope() {
    let mut worst = (0f32, String::new());
    for h in [-0.0354, 0.0146] {
        let walk = level(h);
        for (x, y) in [(0.16, 0.), (-0.16, 0.), (0., 0.16), (0., -0.16)] {
            let ground = slope(x, y);
            let start = ready(&walk, &ground);
            for cause in [Cause::Head, Cause::Blow, Cause::Weakness] {
                for turn in 0..8 {
                    let push = way(turn, 8) * 0.9;
                    let fall = Fall::by(&walk, &start, push, cause);
                    let up = head_up(&watch(fall, &ground, 9.), &ground);
                    if up > worst.0 {
                        worst = (up, format!("{cause:?} height {h} hill {x} {y} way {turn}"));
                    }
                }
            }
        }
    }
    println!("head up {:.3} m on a gentle slope, {}", worst.0, worst.1);
    assert!(worst.0 < 0.065, "{worst:?}");
}

/// A limp man cannot balance on his knees and his forehead, with his hips
/// 48 cm up. Folded back over his own legs they rest at 33 cm.
#[test]
fn nobody_is_left_on_his_knees() {
    let ground = slope(0., 0.);
    let mut worst = (0f32, String::new());
    for h in [-0.0354, 0.0146] {
        let walk = level(h);
        let start = ready(&walk, &ground);
        for (cause, push) in [
            (Cause::Head, 0.9),
            (Cause::Head, 0.2),
            (Cause::Blow, 0.9),
            (Cause::Blow, 0.3),
            (Cause::Weakness, 0.2),
        ] {
            for turn in 0..8 {
                let fall = Fall::by(&walk, &start, way(turn, 8) * push, cause);
                let up = watch(fall, &ground, 9.).fall.motion.work.centre[PELVIS].z;
                if up > worst.0 {
                    worst = (up, format!("{cause:?} {push} height {h} way {turn}"));
                }
            }
        }
    }
    println!("hips up {:.3} m at most, {}", worst.0, worst.1);
    assert!(worst.0 < 0.38, "{worst:?}");
}

/// The eight falls shown in the review strips.
fn eight() -> [(&'static str, Cause, Vec3, Vec2); 8] {
    [
        ("head back", Cause::Head, Vec3::Y * 0.9, Vec2::ZERO),
        ("head forward", Cause::Head, Vec3::NEG_Y * 0.9, Vec2::ZERO),
        ("blow to the side", Cause::Blow, Vec3::X * 0.9, Vec2::ZERO),
        ("right leg", Cause::Leg(0), Vec3::X * 0.4, Vec2::ZERO),
        ("left leg", Cause::Leg(1), Vec3::Y * 0.5, Vec2::ZERO),
        ("weakness", Cause::Weakness, Vec3::X * 0.3, Vec2::ZERO),
        (
            "head on the hill",
            Cause::Head,
            Vec3::NEG_Y * 0.8,
            Vec2::Y * STEEP,
        ),
        (
            "stumble back",
            Cause::Stumble,
            Vec3::Y * 1.2,
            Vec2::Y * STEEP,
        ),
    ]
}

/// Mean difference of two poses in radians, heading left out.
fn unlike(a: &State, b: &State, body: &Body) -> f32 {
    let up = |s: &State| s.turn[PELVIS].conjugate() * Vec3::Z;
    let mut sum = up(a).angle_between(up(b));
    for i in 1..PARTS {
        sum += a.local(body, i).angle_between(b.local(body, i));
    }
    sum / PARTS as f32
}

#[test]
fn falls_from_different_causes_look_different() {
    let walk = level(-0.0354);
    let mut films = Vec::new();
    for (name, cause, push, hill) in eight() {
        let ground = slope(hill.x, hill.y);
        let mut fall = Fall::by(&walk, &ready(&walk, &ground), push, cause);
        let mut film = Vec::new();
        for _ in 0..8 {
            fall.advance(0.25, &ground);
            film.push(fall.motion.state.clone());
        }
        films.push((name, film, fall.motion.body));
    }
    for (i, (a, x, body)) in films.iter().enumerate() {
        for (b, y, _) in &films[..i] {
            let gap: f32 = x
                .iter()
                .zip(y)
                .map(|(x, y)| unlike(x, y, body))
                .sum::<f32>()
                / 8.;
            assert!(gap > 0.12, "{a} and {b} differ by only {gap:.3}");
        }
    }
}

#[test]
fn every_frame_rate_shows_the_same_fall() {
    let walk = level(0.0146);
    for (name, cause, push, hill) in eight() {
        let ground = slope(hill.x, hill.y);
        let start = ready(&walk, &ground);
        // All five rates draw a frame every sixth of a second.
        let film = |rate: usize| -> Vec<Frame> {
            let mut fall = Fall::by(&walk, &start, push, cause);
            fall.rise(&walk);
            let mut out = Vec::new();
            for i in 1..=rate * 5 {
                let frame = fall.advance(1. / rate as f32, &ground);
                if i % (rate / 6) == 0 {
                    out.push(frame);
                }
            }
            out
        };
        let whole = film(120);
        for rate in [30, 60, 90, 144] {
            for (i, (a, b)) in film(rate).iter().zip(&whole).enumerate() {
                for (k, (a, b)) in a.joints.iter().zip(&b.joints).enumerate() {
                    let gap = a.offset.distance(b.offset);
                    let turn = a.rotation.dot(b.rotation).abs();
                    assert!(
                        gap < 2e-4 && turn > 1. - 1e-6,
                        "{name} at {rate} Hz, joint {k}, sixth {i}: {gap} {turn}"
                    );
                }
            }
        }
        let again = film(120);
        assert!(whole.iter().zip(&again).all(|(a, b)| a.joints == b.joints));
    }
}

#[test]
fn uneven_frames_and_long_stalls_change_nothing() {
    let walk = level(0.);
    let ground = slope(0.1, -0.2);
    let start = ready(&walk, &ground);
    let fall = || Fall::by(&walk, &start, Vec3::new(0.3, 0.7, 0.), Cause::Blow);
    let mut whole = fall();
    let mut parts = fall();
    for dt in [0.4, 0.001, 0.0333, 0.25, 0.009, 0.0002, 0.31, 1.7, 0.6] {
        let a = whole.advance(dt, &ground);
        let mut b = parts.advance(0.37 * dt, &ground);
        for _ in 0..3 {
            b = parts.advance(0.21 * dt, &ground);
        }
        for (a, b) in a.joints.iter().zip(&b.joints) {
            assert!(a.offset.distance(b.offset) < 5e-5);
        }
    }
}

#[test]
fn the_ready_stance_follows_getting_up_without_a_jump() {
    for (h, hill) in [
        (-0.0354, Vec2::ZERO),
        (0.0146, Vec2::ZERO),
        (0.0146, Vec2::new(0., 0.35)),
        (-0.0354, Vec2::new(-0.3, -0.2)),
    ] {
        let walk = level(h);
        let ground = slope(hill.x, hill.y);
        let start = ready(&walk, &ground);
        for turn in 0..12 {
            let name = format!("height {h} hill {hill} way {turn}");
            let mut fall = Fall::by(&walk, &start, way(turn, 12) * 1.2, Cause::Stumble);
            fall.rise(&walk);
            let mut last = fall.advance(0., &ground);
            assert!(fall.standing().is_none());
            let (mut leap, mut spin, mut end) = (0f32, 0f32, 0);
            let head = |f: &Frame| {
                let crown = Vec3::new(0., 0., 1.7);
                f.root + f.facing.unwrap() * f.joints[HEAD].point(crown)
            };
            // Its speed once he pushes himself up from hands and knees.
            let mut fast = (0f32, 0.);
            for i in 0..700 {
                let frame = fall.advance(1. / 100., &ground);
                // The cloth and the camera follow the actor's own origin.
                leap = leap.max(frame.root.distance(last.root));
                spin = spin.max(last.facing.unwrap().angle_between(frame.facing.unwrap()));
                let crown = head(&frame);
                let pace = crown.distance(head(&last)) * 100.;
                let high = crown.z - ground(crown.truncate()) > 0.9;
                if fall.plan.untangle && high && pace > fast.0 {
                    fast = (pace, i as f32 / 100.);
                }
                last = frame;
                if fall.standing().is_some() {
                    end = i;
                    break;
                }
            }
            let (centre, yaw) = fall.standing().expect("back on his feet");
            assert!(end < 600, "{name}: up after {} s", end as f32 / 100.);
            assert!(
                leap < 0.03 && spin < 0.06,
                "{name}: origin leapt {leap:.3} {spin:.3}"
            );
            assert!(fast.0 < 2.5, "{name}: the head moves at {fast:.2?} m/s");
            let mut gait = Locomotion::new(centre, yaw);
            gait.face(Vec2::from_angle(yaw).rotate(Vec2::NEG_Y));
            let next = gait.step(&walk, centre, 0., &ground).frame;
            let (a, b) = (last.facing.unwrap(), next.facing.unwrap());
            for i in 0..PARTS {
                let gap = (last.root + a * last.joints[i].offset)
                    .distance(next.root + b * next.joints[i].offset);
                let turn = (a * last.joints[i].rotation).angle_between(b * next.joints[i].rotation);
                assert!(
                    gap < 0.004 && turn < 0.02,
                    "{name} joint {i}: {gap} m, {turn}"
                );
            }
            let later = fall.advance(0.123, &ground);
            assert_eq!(later.root, last.root, "{name}");
            assert_eq!(later.joints, last.joints, "{name}");
            assert_eq!(fall.advance(3., &ground).joints, last.joints, "{name}");
        }
    }
}

struct Room(Vec<Wall>);

impl Ground for Room {
    fn height(&self, _: Vec2) -> f32 {
        0.
    }

    fn walls(&self, low: Vec2, high: Vec2, found: &mut Vec<Wall>) {
        found.extend(
            self.0.iter().filter(|w| {
                w.low.truncate().cmple(high).all() && w.high.truncate().cmpge(low).all()
            }),
        );
    }
}

/// A wall square to one axis, half a metre from him on this side.
fn beside(away: Vec3) -> (Room, usize, f32) {
    let axis = usize::from(away.y.abs() > away.x.abs());
    let near = away[axis].signum() * 0.50;
    let mut wall = Wall {
        low: Vec3::new(-4., -4., -1.),
        high: Vec3::new(4., 4., 2.),
    };
    if near > 0. {
        wall.low[axis] = near;
    } else {
        wall.high[axis] = near;
    }
    (Room(vec![wall]), axis, near)
}

#[test]
fn walls_hold_a_falling_man_on_his_own_side() {
    let walk = level(0.0146);
    let start = ready(&walk, &|_| 0.);
    let mut leant = 0;
    for turn in 0..8 {
        let away = way(turn, 8);
        let (room, axis, near) = beside(away);
        for cause in [Cause::Head, Cause::Blow, Cause::Weakness] {
            let mut fall = Fall::by(&walk, &start, away * 0.9, cause);
            let mut touched = false;
            for _ in 0..840 {
                fall.advance(STEP, &room);
                let place = fall.motion.state.place(&fall.motion.body, None);
                for b in &fall.motion.body.balls {
                    let p = place[b.part].point(b.centre);
                    let deep = (p[axis] - near) * near.signum() + b.radius;
                    assert!(deep < 0.012, "{cause:?} way {turn}: {deep} into the wall");
                }
                touched |= fall.presses().any(|p| p.normal[axis].abs() > 0.99);
            }
            assert!(fall.resting(), "{cause:?} way {turn} beside a wall");
            leant += usize::from(touched);
        }
    }
    assert!(leant > 12, "only {leant} of 24 met the wall");
}

#[test]
fn a_man_gets_up_clear_of_the_wall_beside_him() {
    let walk = level(0.0146);
    let start = ready(&walk, &|_| 0.);
    for turn in 0..16 {
        let (room, axis, near) = beside(way(turn, 16));
        let mut fall = Fall::by(&walk, &start, way(turn, 16) * 1.1, Cause::Stumble);
        fall.rise(&walk);
        let mut worst = (0f32, 0., 0);
        let mut deep = 0f32;
        for i in 0..720 {
            let frame = fall.advance(STEP, &room);
            let place = fall.skin.solids(&frame);
            deep = 0.;
            for b in &fall.motion.body.balls {
                let p = place[b.part].point(b.centre);
                let into = (p[axis] - near) * near.signum() + b.radius;
                deep = deep.max(into);
                if into > worst.0 {
                    worst = (into, i as f32 * STEP, b.part);
                }
            }
            if fall.standing().is_some() {
                break;
            }
        }
        let (centre, _) = fall.standing().expect("back on his feet");
        assert!((centre[axis] - near).abs() > 0.22, "way {turn}: {centre}");
        assert!(worst.0 < 0.030, "way {turn}: {worst:?} into the wall");
        assert!(deep < 0.006, "way {turn}: stands {deep} in the wall");
    }
}

#[test]
fn loose_timber_around_the_feet_lets_a_man_go() {
    // The walker steps through a low heap, so a fight can end in one.
    let beam = |x: f32, y: f32, long: f32, wide: f32, high: f32| Wall {
        low: Vec3::new(x - long, y - wide, -0.05),
        high: Vec3::new(x + long, y + wide, high),
    };
    let mut heap = Room(vec![
        beam(0.1, -0.16, 0.55, 0.06, 0.25),
        beam(-0.2, 0.06, 0.60, 0.10, 0.19),
        beam(0.3, 0.12, 0.06, 0.50, 0.16),
        beam(-0.5, -0.5, 0.50, 0.03, 0.22),
    ]);
    let walk = level(-0.0354);
    let start = ready(&walk, &|_| 0.);
    let causes = [
        Cause::Head,
        Cause::Blow,
        Cause::Leg(0),
        Cause::Leg(1),
        Cause::Weakness,
        Cause::Stumble,
    ];
    for post in [false, true] {
        if post {
            // Through the hem of his cote. He may hang over it.
            heap.0.push(beam(0.2, 0.05, 0.03, 0.03, 0.80));
        }
        for (n, cause) in causes.into_iter().cycle().take(24).enumerate() {
            let push = way(n * 5, 24) * (0.3 + 0.05 * n as f32);
            let w = watch(Fall::by(&walk, &start, push, cause), &heap, 9.);
            let name = format!("{cause:?} {push:.1} post {post}");
            assert!(w.still < 7., "{name}: still after {} s", w.still);
            assert!(w.depth.0 < 0.012, "{name}: {:?} in the ground", w.depth);
            let high = |i: usize| w.fall.motion.work.centre[i].z;
            let up = high(CHEST).max(high(HEAD));
            // He may lie across a beam that is 25 cm high. A man who sits
            // has his head at 80 cm.
            assert!(post || up < 0.60, "{name}: he stays up at {up} m");
        }
    }
}

#[test]
fn nobody_leans_on_a_limb_he_has_lost() {
    let walk = level(-0.0354);
    let start = ready(&walk, &|_| 0.);
    for (joint, along) in [
        (limb(0) + FOREARM, 0.4),
        (limb(1) + THIGH, 0.7),
        (limb(1) + SHIN, 0.2),
    ] {
        let mut man = Fall::by(&walk, &start, Vec3::new(0.3, 0.6, 0.), Cause::Blow);
        let whole = &man.motion.body;
        let place = whole.pivot[joint].lerp(whole.end(joint), along) + Vec3::Y * 0.04;
        assert!((whole.share(joint, place) - along).abs() < 0.05);
        man.lose(joint, place);
        for _ in 0..360 {
            man.advance(1. / 120., &|_| 0.);
            let body = &man.motion.body;
            assert!(
                man.presses()
                    .all(|p| p.joint == joint || !body.beyond(joint, p.joint)),
                "he leans on what hung on {joint}"
            );
        }
    }
}

#[test]
fn a_severed_limb_parts_from_the_man_and_both_come_to_rest() {
    let walk = level(-0.0354);
    let start = ready(&walk, &|_| 0.);
    let weight = |b: &Body| -> f32 { (0..PARTS).filter(|&i| b.live[i]).map(|i| b.mass[i]).sum() };
    let momentum = |m: &Motion| -> Vec3 {
        (0..PARTS)
            .filter(|&i| m.body.live[i])
            .map(|i| m.work.drift[i] * m.body.mass[i])
            .sum()
    };
    for (joint, along) in [
        (NECK, 0.4),
        (limb(0) + ARM, 0.6),
        (limb(1) + FOREARM, 0.3),
        (limb(0) + HAND, 0.),
        (limb(1) + THIGH, 0.5),
        (limb(0) + SHIN, 0.4),
    ] {
        let mut man = Fall::by(&walk, &start, Vec3::new(0.3, 0.6, 0.), Cause::Blow);
        man.advance(0.5, &|_| 0.);
        man.motion.refresh(0.);
        let whole = man.motion.work.drift;
        let mass = weight(&man.motion.body);
        let old = momentum(&man.motion);
        let before = man.advance(0., &|_| 0.);
        let mut limb = man.sever(joint, along, Vec3::ZERO);
        let sum = weight(&man.motion.body) + weight(&limb.motion.body);
        assert!((sum - mass).abs() < 0.03 * mass, "{sum} kg of {mass}");
        limb.motion.refresh(1.);
        let now = momentum(&man.motion) + momentum(&limb.motion);
        assert!(old.distance(now) < 4., "momentum {old} became {now}");
        for i in (0..PARTS).filter(|&i| i != joint) {
            let m = if limb.motion.body.live[i] {
                &limb
            } else {
                &man
            };
            let gap = m.motion.work.drift[i].distance(whole[i]);
            assert!(gap < 0.35, "segment {i} jumped by {gap} m/s");
        }
        let after = [man.advance(0., &|_| 0.), limb.advance(0., &|_| 0.)];
        for f in &after {
            for (a, b) in f.joints[..PARTS].iter().zip(&before.joints) {
                assert!(a.offset.distance(b.offset) < 0.012);
            }
        }
        let man = watch(man, &|_: Vec2| 0., 6.);
        let limb = watch(limb, &|_: Vec2| 0., 6.);
        for (who, w) in [("man", &man), ("limb", &limb)] {
            assert!(w.still < 5., "{who} without {joint}: still {}", w.still);
            assert!(w.depth.0 < 0.010, "{who} {joint} {:?}", w.depth);
            assert!(w.past.0 < 1e-3, "{who} {joint} {:?}", w.past);
            assert!((w.load - 1.).abs() < 0.05, "{who} {joint} {}", w.load);
        }
        // Nothing of the man still reaches for the limb.
        let far = |f: &Frame| f.root + f.facing.unwrap() * f.joints[joint].offset;
        assert!(far(&man.end).is_finite() && far(&limb.end).is_finite());
    }
}

#[test]
fn a_running_man_keeps_his_speed() {
    let walk = level(0.);
    let mut start = ready(&walk, &|_| 0.);
    let mut before = start.clone();
    start.time = 1.;
    before.time = 1. - 1. / 60.;
    before.root -= Vec3::new(0., -2.4, 0.) / 60.;
    let mut fall = Fall::by(&walk, &start, Vec3::ZERO, Cause::Head).carry(&before);
    fall.advance(STEP, &|_| 0.);
    let m = &fall.motion;
    let speed = (0..PARTS)
        .map(|i| m.work.drift[i] * m.body.mass[i])
        .sum::<Vec3>()
        / m.body.mass.iter().sum::<f32>();
    assert!((speed.y + 2.4).abs() < 0.1, "{speed}");
    // A frame from long ago says nothing about his speed.
    before.time = 0.2;
    let fall = Fall::by(&walk, &start, Vec3::ZERO, Cause::Head).carry(&before);
    assert!(fall.motion.speed.iter().all(|v| *v == 0.));
}

#[test]
fn free_flight_obeys_gravity_and_keeps_its_spin() {
    let walk = level(0.0146);
    let start = ready(&walk, &|_| 0.);
    let mut fall = Fall::by(&walk, &start, Vec3::ZERO, Cause::Head);
    let place = fall.motion.work.place;
    let hand = limb(0) + HAND;
    for (part, push) in [(hand, Vec3::new(1.8, -0.8, 0.6)), (HEAD, Vec3::Y * 5.)] {
        let p = place[part].point(fall.motion.body.com[part]);
        fall.motion.strike(part, p, push);
    }
    let drive = {
        let ground = |_: Vec2| -50.;
        fall.plan.drive(9., &fall.motion, &fall.skin, &ground)
    };
    let mut old: Option<(Vec3, Vec3)> = None;
    for i in 0..60 {
        let m = &mut fall.motion;
        m.step(&|_: Vec2| -50., &drive, 0., 0.);
        m.refresh(0.);
        let (b, w) = (&m.body, &m.work);
        let total: f32 = b.mass.iter().sum();
        let middle = (0..PARTS).map(|i| w.centre[i] * b.mass[i]).sum::<Vec3>() / total;
        let go = (0..PARTS).map(|i| w.drift[i] * b.mass[i]).sum::<Vec3>() / total;
        let spin = (0..PARTS)
            .map(|i| {
                let r = Mat3::from_quat(w.place[i].rotation);
                let inner = r * (b.moment[i] * (r.transpose() * w.spin[i]));
                inner + (w.centre[i] - middle).cross((w.drift[i] - go) * b.mass[i])
            })
            .sum::<Vec3>();
        if let Some((go0, spin0)) = old {
            let fell = (go0 - go) / STEP - Vec3::Z * dynamics::GRAVITY;
            assert!(fell.length() < 0.6, "step {i}: {fell}");
            assert!(spin.distance(spin0) < 0.12, "step {i}: {spin0} {spin}");
        }
        old = Some((go, spin));
    }
}

#[test]
fn joint_ends_hold_at_every_angle() {
    let body = Body::new(0.);
    let none = Slack::none();
    let mut state = State::read(&body, &[Rigid::ID; PARTS]).0;
    let mut seed = 1u32;
    let mut random = || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / (1 << 24) as f32
    };
    for _ in 0..4000 {
        for i in 1..PARTS {
            let q = Quat::from_xyzw(
                random() - 0.5,
                random() - 0.5,
                random() - 0.5,
                random() - 0.5,
            );
            state.turn[i] = q.normalize();
            state.angle[i] = [6. * random() - 3., 6. * random() - 3.];
        }
        limits::clamp(&body, &mut state, &none, 0.);
        let (past, part) = limits::excess(&body, &state);
        assert!(past < 2e-3, "part {part} is {past} past its end");
    }
    // The rows used by the solver are the slopes of the measured angles.
    for i in (1..PARTS).filter(|&i| body.kind[i] == Kind::Ball) {
        for _ in 0..200 {
            let v = Vec3::new(random() - 0.5, random() - 0.5, random() - 0.5) * 2.2;
            let q = Quat::from_scaled_axis(v);
            let a = limits::swing(i, q);
            if a.angle < 0.15 || a.angle > 2.4 || a.twist.abs() > 2. {
                continue;
            }
            for axis in Vec3::AXES {
                let e = 1e-3;
                let b = limits::swing(i, Quat::from_scaled_axis(axis * e) * q);
                let c = limits::swing(i, Quat::from_scaled_axis(axis * -e) * q);
                let spare = ((b.reach - b.angle) - (c.reach - c.angle)) / (2. * e);
                let twist = (b.twist - c.twist) / (2. * e);
                assert!(
                    (spare - a.spare_row.dot(axis)).abs() < 0.03,
                    "{i} {spare} {a:?}"
                );
                assert!(
                    (twist - a.twist_row.dot(axis)).abs() < 0.03,
                    "{i} {twist} {a:?}"
                );
            }
        }
    }
}

/// Printed, not judged: a loaded build machine says little about time.
#[test]
fn report_the_cost_of_a_fall() {
    let walk = level(0.0146);
    let ground = slope(0.05, 0.1);
    let start = ready(&walk, &ground);
    for (name, cause, push, _) in eight() {
        let mut fall = Fall::by(&walk, &start, push, cause);
        let mut slowest = 0f64;
        let began = std::time::Instant::now();
        for _ in 0..240 {
            let t = std::time::Instant::now();
            fall.advance(STEP, &ground);
            slowest = slowest.max(t.elapsed().as_secs_f64());
        }
        let mean = began.elapsed().as_secs_f64() / 240.;
        println!(
            "{name}: {:.1} us a tick, slowest {:.1} us",
            mean * 1e6,
            slowest * 1e6
        );
    }
}

/// Whoever was struck down comes to where he lies. From there he turns over
/// and gets up like a man who stumbled, and nothing of him jumps when he
/// begins.
#[test]
fn he_comes_to_and_gets_up_from_where_he_lies() {
    let causes = [
        (Cause::Head, 0.9),
        (Cause::Blow, 0.9),
        (Cause::Weakness, 0.2),
        (Cause::Stumble, 1.2),
        (Cause::Leg(0), 0.4),
        (Cause::Leg(1), 0.4),
    ];
    let hills = [(0., 0.), (0., 0.25), (0.25, 0.)];
    let rows: Vec<_> = std::thread::scope(|s| {
        let threads: Vec<_> = causes
            .into_iter()
            .map(|(cause, push)| {
                s.spawn(move || {
                    let mut rows = vec![];
                    for (h, (x, y)) in [-0.0354, 0.0146]
                        .into_iter()
                        .flat_map(|h| hills.map(|hill| (h, hill)))
                    {
                        let walk = level(h);
                        let ground = slope(x, y);
                        let start = ready(&walk, &ground);
                        for turn in 0..8 {
                            let name = format!("{cause:?} height {h} hill {x} {y} way {turn}");
                            let mut fall = Fall::by(&walk, &start, way(turn, 8) * push, cause);
                            let mut lay = 0.;
                            while !fall.settled() && lay < 8. {
                                fall.advance(STEP, &ground);
                                lay += STEP;
                            }
                            let before = fall.pose();
                            let mut up = fall.comes_to(&walk, 0.75);
                            let after = up.advance(0., &ground);
                            let middle = fall.motion.body.com;
                            let jumps = middle.iter().enumerate().map(|(i, &p)| {
                                let [a, b] = [&before, &after].map(|f| f.joint(i).point(p));
                                (a.distance(b), i)
                            });
                            let jump = jumps.max_by(|a, b| a.0.total_cmp(&b.0)).unwrap();
                            let mut seen = watch(up, &ground, 9.);
                            // The last pose is held for one more step.
                            seen.fall.advance(2. * STEP, &ground);
                            rows.push((format!("{name} joint {}", jump.1), lay, jump.0, seen));
                        }
                    }
                    rows
                })
            })
            .collect();
        threads
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    type Row = (String, f32, f32, Watch);
    let most = |f: fn(&Row) -> f32| {
        let row = rows.iter().max_by(|a, b| f(a).total_cmp(&f(b))).unwrap();
        (f(row), row.0.clone())
    };
    let (lay, jump) = (most(|r| r.1), most(|r| r.2));
    let (deep, past, long) = (
        most(|r| r.3.depth.0),
        most(|r| r.3.past.0),
        most(|r| r.3.still),
    );
    println!(
        "lies {lay:.2?} s, jumps {jump:.4?} m, deep {deep:.4?} m, past {past:.4?}, {long:.2?} s"
    );
    let up = rows
        .iter()
        .filter(|r| r.3.fall.standing().is_some())
        .count();
    assert_eq!(up, rows.len(), "some stay on the ground");
    assert!(lay.0 < 5. && jump.0 < 0.004, "{lay:?} {jump:?}");
    assert!(
        deep.0 < 0.012 && past.0 < 0.02 && long.0 < 6.,
        "{deep:?} {past:?} {long:?}"
    );
}
