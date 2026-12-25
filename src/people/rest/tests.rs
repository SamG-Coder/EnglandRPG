use super::{
    lying::{APART, LONG},
    *,
};
use crate::people::{Locomotion, tests::level};
use std::{
    f32::consts::{PI, TAU},
    ops::Range,
    path::PathBuf,
};

/// The floors of the houses are level, each at a height of its own.
fn floor(seat: &Seat) -> f32 {
    match seat.house.as_str() {
        "west-4" => -0.5,
        "west-5" => 0.,
        "west-6" => 0.65,
        house => panic!("nobody knows the floor of {house}"),
    }
}

/// He stands before the seat with his back to it.
fn before(walk: &Walk, seat: &Seat) -> Frame {
    let front = Vec2::from(seat.front);
    let feet = Vec2::from(seat.feet).extend(floor(seat));
    let mut gait = Locomotion::new(feet, front.x.atan2(-front.y));
    for _ in 0..30 {
        gait.step(walk, feet, 1. / 60., |_| feet.z);
    }
    gait.step(walk, feet, 1. / 60., |_| feet.z).frame
}

fn at(walk: &Walk, seat: &Seat, stood: &Frame, how: Posture) -> Frame {
    let mut frame = stood.clone();
    walk.rest(&mut frame, seat, how);
    frame
}

const STANDS: Posture = Posture {
    down: 0.,
    laid: 0.,
    rises: 0.,
    asleep: 0.,
};
const SEATS: Posture = Posture { down: 1., ..STANDS };
const ON_HIS_BACK: Posture = Posture { laid: 1., ..SEATS };

/// All that he does with a seat, from standing to sleep and up again.
fn way(seat: &Seat, steps: usize) -> impl Iterator<Item = Posture> {
    let parts = if seat.bed.is_some() { 3 } else { 1 };
    (0..=2 * parts * steps).map(move |k| {
        let rises = if k > parts * steps { 1. } else { 0. };
        let done = k.min(2 * parts * steps - k) as f32 / steps as f32;
        let part = |i: f32| (done - i).clamp(0., 1.);
        Posture {
            down: part(0.),
            laid: part(1.),
            rises,
            asleep: part(2.),
        }
    })
}

/// He turns back or lies down again, from anywhere on the way over the bed.
fn turns(steps: usize) -> impl Iterator<Item = Posture> {
    (1..8).flat_map(move |k| {
        (0..=steps).map(move |n| Posture {
            laid: k as f32 / 8.,
            rises: n as f32 / steps as f32,
            ..SEATS
        })
    })
}

fn everybody() -> impl Iterator<Item = (Walk, &'static Seat, Frame)> {
    let men = [-0.06, 0., 0.05];
    men.into_iter().flat_map(|stature| {
        seats().iter().map(move |seat| {
            let walk = level(stature);
            let stood = before(&walk, seat);
            (walk, seat, stood)
        })
    })
}

#[test]
fn the_list_of_seats_can_be_read() {
    assert!(seats().iter().any(|s| s.bed.is_none()));
    assert!(seats().iter().any(|s| s.bed.is_some()));
}

/// Its pommel reaches 19 cm behind the hand and its scabbard ends 99 before it.
#[test]
fn a_sword_for_two_hands_lies_clear_of_his_feet() {
    for seat in seats() {
        let [hilt, point] = seat.sword.map(Vec2::from);
        let along = (point - hilt).normalize();
        let far = |n: i32| (hilt + 0.01 * n as f32 * along).distance(seat.feet.into());
        let far = (-19..=99).map(far).fold(f32::MAX, f32::min);
        assert!(far > 0.3, "{far:.2} m at {}", seat.id);
    }
}

#[test]
fn his_limbs_hold_together_and_his_feet_stay_until_he_lies_back() {
    for (walk, seat, stood) in everybody() {
        let same = at(&walk, seat, &stood, STANDS);
        assert_eq!(same.joints, stood.joints);
        for how in way(seat, 60) {
            let j = at(&walk, seat, &stood, how).joints;
            for i in [0, 1] {
                let k = limb(i);
                let leg = Leg::new(side(i), walk.stature);
                let apart = |a: usize, b: usize, p: Vec3| j[a].point(p).distance(j[b].point(p));
                assert!(apart(PELVIS, k + THIGH, leg.hip) < 1e-4, "{how:?}");
                assert!(apart(k + THIGH, k + SHIN, leg.knee) < 1e-4, "{how:?}");
                assert!(apart(k + SHIN, k + FOOT, leg.ankle) < 1e-3, "{how:?}");
                if how.laid == 0. {
                    let feet = k + FOOT..=k + TOE;
                    assert_eq!(j[feet.clone()], stood.joints[feet]);
                }
            }
        }
    }
}

#[test]
fn he_comes_to_rest_on_the_seat_and_on_the_bed() {
    for (walk, seat, stood) in everybody() {
        let hips = |frame: &Frame| {
            let middle = Leg::new(1., walk.stature).hip.with_x(0.);
            frame.joint(PELVIS).point(middle)
        };
        let sat = hips(&at(&walk, seat, &stood, SEATS));
        assert!(sat.distance(Vec3::from(seat.at) + Vec3::Z * SEATED) < 0.004);
        if let Some(bed) = seat.bed {
            let lies = at(&walk, seat, &stood, ON_HIS_BACK);
            let place = Vec3::from(bed.hips) + Vec3::Z * 0.115;
            assert!(hips(&lies).distance(place) < 0.004);
            // His head lies on the pillow, and his feet point the other way.
            let head = lies.joint(HEAD).point(Vec3::Z * (1.62 + walk.stature));
            let along = (head - place).truncate().dot(bed.head.into());
            assert!((0.6..0.85).contains(&along), "{along}");
            let nape = lies
                .joint(HEAD)
                .point(Vec3::new(0., 0.088, 1.62 + walk.stature));
            assert!(
                (nape.z - bed.pillow).abs() < 0.02,
                "{} {}",
                nape.z,
                bed.pillow
            );
        }
    }
}

/// Mass of each part as a share of the whole, and its middle. As in
/// fall/body.rs.
fn weight(walk: &Walk, frame: &Frame) -> Vec3 {
    let h = walk.stature;
    let mut parts = vec![
        (PELVIS, 0.142, Vec3::new(0., 0.004, 0.92 + 0.7 * h)),
        (WAIST, 0.139, Vec3::new(0., 0., 1.06 + 0.74 * h)),
        (CHEST, 0.216, Vec3::new(0., 0., 1.29 + 0.87 * h)),
        (HEAD, 0.081, Vec3::new(0., -0.01, 1.62 + h)),
    ];
    for i in [0, 1] {
        let (k, leg) = (limb(i), Leg::new(side(i), h));
        let arm = Vec3::new(0.22 * side(i), 0., 1.1 + 0.67 * h);
        parts.extend([
            (k + ARM, 0.027, arm.with_z(1.26 + 0.81 * h)),
            (k + FOREARM, 0.023, arm.with_z(0.95 + 0.55 * h)),
            (k + THIGH, 0.1, leg.hip.lerp(leg.knee, 0.433)),
            (k + SHIN, 0.0465, leg.knee.lerp(leg.ankle, 0.433)),
            (k + FOOT, 0.0145, Vec3::new(leg.ankle.x, -0.04, 0.03)),
        ]);
    }
    let all: f32 = parts.iter().map(|p| p.1).sum();
    let sum = parts
        .iter()
        .map(|&(i, mass, p)| frame.joint(i).point(p) * mass);
    sum.sum::<Vec3>() / all
}

#[test]
fn his_weight_stays_over_his_feet_until_the_seat_is_near() {
    for (walk, seat, stood) in everybody() {
        let front = Vec2::from(seat.front);
        for k in 0..=100 {
            let down = k as f32 / 100.;
            let frame = at(&walk, seat, &stood, Posture { down, ..STANDS });
            let joints = Vec3::Z * (0.876 + 0.696 * walk.stature);
            let hips = frame.joint(PELVIS).point(joints).z;
            let over = weight(&walk, &frame).truncate() - Vec2::from(seat.feet);
            // From the edge of the heel to the ball of the foot.
            let over = over.dot(front);
            if hips - seat.at[2] > 0.20 {
                assert!((-0.07..0.12).contains(&over), "{} {k} {over}", seat.id);
            }
        }
    }
}

#[test]
fn no_posture_jumps_from_the_one_before() {
    for (walk, seat, stood) in everybody() {
        let same = |a: &Posture, b: &Posture| a.laid == b.laid || a.rises == b.rises;
        let turns = turns(108).filter(|_| seat.bed.is_some());
        let mut last: Option<(Posture, Frame)> = None;
        for how in way(seat, 240).chain(turns) {
            let frame = at(&walk, seat, &stood, how);
            let before = last.replace((how, frame.clone()));
            let Some((_, last)) = before.filter(|(last, _)| same(last, &how)) else {
                continue;
            };
            // Over the bed he turns, and his limbs go further in less time.
            let [reach, round] = if how.laid > 0. {
                [0.07, 0.10]
            } else {
                [0.03, 0.06]
            };
            for i in 0..JOINTS {
                let p = Vec3::new(0., 0., 1.);
                let far = frame.joints[i].point(p).distance(last.joints[i].point(p));
                let turn = frame.joints[i]
                    .rotation
                    .angle_between(last.joints[i].rotation);
                assert!(
                    far < reach && turn < round,
                    "{how:?} joint {i} {far} {turn}"
                );
            }
        }
    }
}

#[test]
fn no_joint_bends_further_than_is_easy() {
    for (walk, seat, stood) in everybody() {
        let turns = turns(8).filter(|_| seat.bed.is_some());
        for how in way(seat, 60).chain(turns) {
            let j = at(&walk, seat, &stood, how).joints;
            let bend = |i: usize| {
                let own = j[carrier(i).unwrap()].undo().then(j[i]).rotation;
                own.angle_between(Quat::IDENTITY)
            };
            // On the bed he leans on an arm beside him, and his back bends as
            // far as that of people who sit up.
            let [arm, waist, chest] = if how.laid > 0. {
                [1.6, 0.56, 0.56]
            } else {
                [1.3, 0.45, 0.42]
            };
            let limbs = [0, 1].into_iter().flat_map(|i| {
                [
                    (ARM, arm),
                    (FOREARM, 2.3),
                    (HAND, 0.95),
                    (THIGH, 2.1),
                    (SHIN, 2.1),
                    (FOOT, 0.7),
                ]
                .map(|(part, most)| (limb(i) + part, most))
            });
            let trunk = [(WAIST, waist), (CHEST, chest), (NECK, 0.45), (HEAD, 0.45)];
            for (i, most) in trunk.into_iter().chain(limbs) {
                assert!(bend(i) < most, "{how:?} joint {i} bends {}", bend(i));
            }
        }
    }
}

/// A limb or a part of the trunk as a rounded link, as in fall/body.rs.
struct Link {
    part: usize,
    ends: [Vec3; 2],
    radii: [f32; 2],
}

fn links(walk: &Walk, frame: &Frame) -> Vec<Link> {
    let h = walk.stature;
    let link = |part: usize, ends: [[f32; 4]; 2], radii: [f32; 2]| Link {
        part,
        // The last number says how much higher a tall man has it.
        ends: ends.map(|[x, y, z, more]| frame.joint(part).point(Vec3::new(x, y, z + more * h))),
        radii,
    };
    let middle = |low: [f32; 2], high: [f32; 2]| [low, high].map(|[z, more]| [0., 0., z, more]);
    let mut all = vec![
        link(PELVIS, middle([0.900, 0.7], [0.900, 0.7]), [0.160; 2]),
        link(WAIST, middle([1.02, 0.7], [1.12, 0.77]), [0.164; 2]),
        link(CHEST, middle([1.23, 0.83], [1.34, 0.91]), [0.158, 0.146]),
        link(HEAD, middle([1.590, 1.], [1.635, 1.]), [0.080, 0.088]),
    ];
    for i in [0, 1] {
        let (k, s) = (limb(i), side(i));
        let undo = walk.arm_bind(i).undo();
        let arm = |part: usize, ends: [[f32; 4]; 2], radii: [f32; 2]| {
            let at = frame.joint(k + part).then(undo);
            let ends = ends.map(|[x, y, z, more]| at.point(Vec3::new(s * x, y, z + more * h)));
            let part = k + part;
            Link { part, ends, radii }
        };
        let shoulder = [0.204, 0.019, 1.409, 0.956];
        let elbow = [0.220, 0.016, 1.111, 0.674];
        let wrist = [0.246, -0.041, 0.854, 0.478];
        let palm = [0.240, -0.035, 0.770, 0.43];
        let leg = Leg::new(s, 0.);
        let hip = [leg.hip.x, leg.hip.y, leg.hip.z, 0.696];
        let knee = [leg.knee.x, leg.knee.y, leg.knee.z, 0.414];
        let ankle = [leg.ankle.x, leg.ankle.y, leg.ankle.z, 0.];
        let [heel, ball] = [[0.087 * s, 0.03, 0.022, 0.], [0.086 * s, -0.165, 0.008, 0.]];
        all.extend([
            arm(ARM, [shoulder, elbow], [0.054, 0.048]),
            arm(FOREARM, [elbow, wrist], [0.046, 0.030]),
            arm(HAND, [wrist, palm], [0.028, 0.030]),
            link(k + THIGH, [hip, knee], [0.080, 0.066]),
            link(k + SHIN, [knee, ankle], [0.062, 0.054]),
            link(k + FOOT, [heel, ball], [0.040, 0.032]),
        ]);
    }
    all
}

/// The top of a bed as it was measured in the village, over the height of the
/// seat: a steep edge, a pillow, and a little lower at his heels. Seen from the
/// seat.
fn top(seat: &Seat, at: Vec3) -> f32 {
    let edge = [[-0.12, -0.23], [-0.10, -0.13], [-0.08, -0.05], [-0.07, 0.]];
    if at.x < -0.58 && at.y > 0.05 {
        return 0.11;
    }
    let Some(n) = edge.iter().position(|e| at.y < e[0]) else {
        // The left heel lies further in.
        let heel = seat.bed.unwrap().heels[usize::from(at.y > 0.37)] - seat.at[2];
        return heel * ((at.x - 0.4) / 0.4).clamp(0., 1.);
    };
    let Some(n) = n.checked_sub(1) else {
        return -0.36;
    };
    let [[a, low], [b, high]] = [edge[n], edge[n + 1]];
    low + (high - low) * (at.y - a) / (b - a)
}

/// Every bed with everybody, and a way to see a place from its seat.
fn beds() -> impl Iterator<Item = (Walk, &'static Seat, Frame, Rigid)> {
    everybody()
        .filter(|(_, seat, _)| seat.bed.is_some())
        .map(|(walk, seat, stood)| {
            let front = Vec2::from(seat.front);
            let place = Rigid {
                rotation: Quat::from_rotation_z(front.x.atan2(-front.y)),
                offset: seat.at.into(),
            };
            (walk, seat, stood, place.undo())
        })
}

#[test]
fn he_goes_through_neither_the_bed_nor_himself() {
    let mut worst = std::collections::BTreeMap::new();
    let mut note = |what: [Option<usize>; 2], deep: f32, how: Posture| {
        let most = worst.entry(what).or_insert((deep, how));
        if deep > most.0 {
            *most = (deep, how);
        }
    };
    for (walk, seat, stood, see) in beds() {
        for how in way(seat, 40).chain(turns(6)).filter(|how| how.laid > 0.) {
            let links = links(&walk, &at(&walk, seat, &stood, how));
            for (n, a) in links.iter().enumerate() {
                for k in 0..=8 {
                    let t = k as f32 / 8.;
                    let p = see.point(a.ends[0].lerp(a.ends[1], t));
                    let radius = a.radii[0] + (a.radii[1] - a.radii[0]) * t;
                    note([Some(a.part), None], top(seat, p) + radius - p.z, how);
                }
                for b in &links[n + 1..] {
                    let limbs = [a.part, b.part].map(|k| k.checked_sub(5).map(|k| (k / 8, k % 8)));
                    let checked = match limbs {
                        [Some((i, _)), Some((j, _))] => i != j,
                        [None, Some((_, part))] => part == FOREARM || part == HAND,
                        _ => false,
                    };
                    if checked {
                        let [p, q] = crate::people::sword::nearest(a.ends, b.ends);
                        let radius = |l: &Link, p: Vec3| {
                            let long = l.ends[0].distance(l.ends[1]).max(1e-6);
                            l.radii[0] + (l.radii[1] - l.radii[0]) * p.distance(l.ends[0]) / long
                        };
                        let deep = radius(a, p) + radius(b, q) - p.distance(q);
                        note([Some(a.part), Some(b.part)], deep, how);
                    }
                }
            }
        }
    }
    // Flesh and straw give way, most of all below his trunk.
    worst.retain(|what, (deep, _)| {
        *deep
            > match what {
                [Some(PELVIS | WAIST | CHEST), None] => 0.06,
                [_, None] => 0.03,
                _ => 0.045,
            }
    });
    let worst: Vec<_> = worst.iter().map(|at| format!("{at:?}")).collect();
    assert!(worst.is_empty(), "{}", worst.join("\n"));
}

#[test]
fn something_carries_his_weight_at_every_moment() {
    for (walk, seat, stood, see) in beds() {
        for how in way(seat, 60).filter(|how| how.laid > 0.) {
            let frame = at(&walk, seat, &stood, how);
            // His buttocks, and whatever else lies on the bed or stands.
            let mut under = vec![];
            for i in [0, 1] {
                let hip = Leg::new(side(i), walk.stature).hip;
                let hip = see.point(frame.joint(PELVIS).point(hip));
                under.extend([-0.09, 0.09].map(|x| hip + Vec3::X * x));
                under.extend([-0.09, 0.09].map(|y| hip + Vec3::Y * y));
                let foot = limb(i) + FOOT;
                if frame.joints[foot] == stood.joints[foot] {
                    let sole = [
                        Vec3::new(0.087 * side(i), 0.05, 0.),
                        Vec3::new(0.09 * side(i), -0.17, 0.),
                    ];
                    under.extend(sole.map(|p| see.point(frame.joint(foot).point(p))));
                }
            }
            for link in links(&walk, &frame) {
                for (p, radius) in link.ends.into_iter().zip(link.radii) {
                    let p = see.point(p);
                    if p.z - radius < top(seat, p) + 0.03 && p.y > -0.08 {
                        under.push(p);
                    }
                }
            }
            let over = see.point(weight(&walk, &frame));
            for n in 0..24 {
                let way = Vec2::from_angle(n as f32 / 24. * TAU).extend(0.);
                let most = under.iter().map(|p| p.dot(way)).fold(f32::MIN, f32::max);
                assert!(
                    over.dot(way) < most + 0.03,
                    "{how:?}: {over} over {under:?}"
                );
            }
        }
    }
}

#[test]
fn whatever_carries_him_stays_where_it_is() {
    for (walk, seat, stood, see) in beds() {
        let mut held = [None::<Vec3>; 2];
        let mut carried = [0; 2];
        for how in way(seat, 240).filter(|how| how.laid > 0.) {
            let frame = at(&walk, seat, &stood, how);
            // A foot stands until it leaves the floor, and then rises.
            for i in [0, 1] {
                let foot = limb(i) + FOOT;
                let ankle = Leg::new(side(i), walk.stature).ankle;
                let [now, then] = [&frame, &stood].map(|f| f.joint(foot).point(ankle));
                assert!(
                    now.z > then.z - 1e-4,
                    "{how:?}: foot {i} goes through the floor"
                );
                let (slid, rose) = ((now - then).truncate().length(), now.z - then.z);
                assert!(
                    rose > 0.03 || slid < 2. * rose + 0.001,
                    "{how:?}: foot {i} {slid}"
                );
            }
            // So does his right hand, once it has come to the bed.
            let way = how.rises as usize;
            let hand = frame.joint(limb(0) + HAND).then(walk.arm_bind(0).undo());
            let wrist = see.point(hand.point(walk.right_arm()[2]));
            if wrist.z < 0.0405 && wrist.y < 0. {
                carried[way] += 1;
                let first = *held[way].get_or_insert(wrist);
                assert!(first.distance(wrist) < 0.002, "{how:?}: his hand");
            }
        }
        // It is there for a good part of either way.
        assert!(carried.iter().all(|&steps| steps > 50), "{carried:?}");
    }
}

/// One of the two ways over the bed, at even steps of time.
struct Film {
    walk: Walk,
    see: Rigid,
    frames: Vec<Frame>,
}

impl Film {
    fn new(rises: f32) -> Self {
        let (walk, seat, stood, see) = beds().find(|b| b.0.stature == 0.).unwrap();
        let frames = (0..=STEPS).map(|k| {
            let laid = k as f32 / STEPS as f32;
            let laid = if rises == 0. { laid } else { 1. - laid };
            let how = Posture {
                laid,
                rises,
                ..SEATS
            };
            at(&walk, seat, &stood, how)
        });
        let frames = frames.collect();
        Self { walk, see, frames }
    }

    /// How fast a part turns, in radians for the whole time.
    fn turns(&self, part: usize) -> Vec<f32> {
        let turn = |f: &[Frame]| {
            let [a, b] = [0, 1].map(|n| f[n].joint(part).rotation);
            2. * (a.conjugate() * b).xyz().length() * STEPS as f32
        };
        self.frames.windows(2).map(turn).collect()
    }

    /// The first and the last step at which his trunk moves faster than at a
    /// twentieth of its highest speed.
    fn moves(&self) -> [f32; 2] {
        let mut ends = [f32::MAX, 0f32];
        for part in [PELVIS, CHEST, HEAD] {
            let speed = self.turns(part);
            let most = speed.iter().fold(0f32, |a, &b| a.max(b));
            let on = |v: &f32| *v > 0.05 * most;
            ends[0] = ends[0].min(speed.iter().position(on).unwrap() as f32);
            ends[1] = ends[1].max(speed.iter().rposition(on).unwrap() as f32);
        }
        ends
    }

    /// The share of that time at which something is so for the first time.
    fn first(&self, so: impl Fn(&Frame) -> bool) -> f32 {
        let [from, to] = self.moves();
        (self.frames.iter().position(so).unwrap() as f32 - from) / (to - from)
    }

    /// How far a part is turned against another one: forward, to the left and
    /// round to the left, in degrees.
    fn bends(frame: &Frame, [from, to]: [usize; 2]) -> Vec3 {
        let [a, b] = [from, to].map(|part| frame.joint(part).rotation);
        let turn = a.conjugate() * b;
        let turn = if turn.w < 0. { -turn } else { turn };
        turn.to_scaled_axis() * 180. / PI
    }

    /// Shoulder, elbow and wrist, seen from the seat.
    fn arm(&self, frame: &Frame, i: usize) -> [Vec3; 3] {
        let undo = self.walk.arm_bind(i).undo();
        let own = self.walk.right_arm();
        [(ARM, own[0]), (ARM, own[1]), (HAND, own[2])].map(|(part, p)| {
            let p = p * Vec3::new(-side(i), 1., 1.);
            self.see
                .point(frame.joint(limb(i) + part).then(undo).point(p))
        })
    }

    fn ankle(&self, frame: &Frame, i: usize) -> Vec3 {
        let ankle = Leg::new(side(i), 0.).ankle;
        self.see.point(frame.joint(limb(i) + FOOT).point(ankle))
    }
}

const STEPS: usize = 400;

/// docs/engineering/lying-down.md names whoever measured this.
#[test]
fn he_does_one_thing_after_the_other_as_people_do() {
    let on_the_bed = |ankle: Vec3| ankle.z > 0. && ankle.y > -0.05;
    let raised = |f: &Frame| f.joint(CHEST).rotation * Vec3::Z;
    let down = Film::new(0.);
    let floor = down.ankle(&down.frames[0], 0).z;
    let order = [
        (
            "the hand comes to the bed",
            down.first(|f| down.arm(f, 0)[2].z < 0.08),
        ),
        (
            "the far foot leaves the floor",
            down.first(|f| down.ankle(f, 1).z > floor + 0.02),
        ),
        (
            "the other foot follows",
            down.first(|f| down.ankle(f, 0).z > floor + 0.02),
        ),
        (
            "the elbow carries him",
            down.first(|f| down.arm(f, 0)[1].z < 0.06),
        ),
        (
            "the far leg lies",
            down.first(|f| on_the_bed(down.ankle(f, 1))),
        ),
        (
            "the other leg lies",
            down.first(|f| on_the_bed(down.ankle(f, 0))),
        ),
        (
            "his back is down",
            down.first(|f| (down.see.rotation * raised(f)).z < 0.15),
        ),
    ];
    println!("down: {order:.2?}");
    for two in order.windows(2) {
        assert!(two[0].1 < two[1].1, "{two:?}");
    }

    let up = Film::new(1.);
    let elbow = |f: &Frame| up.arm(f, 0)[1].z;
    let head = |f: &Frame| (up.see.rotation * (f.joint(HEAD).rotation * Vec3::Z)).z;
    let left = |i: usize| up.first(|f| !on_the_bed(up.ankle(f, i)));
    let lands = |i: usize| up.first(|f| up.ankle(f, i).z < floor + 0.005);
    let order = [
        ("his head rises", up.first(|f| head(f) > 0.2), [0.05, 0.25]),
        (
            "the elbow carries him",
            up.first(|f| elbow(f) < 0.055),
            [0.15, 0.40],
        ),
        ("the near leg goes over the edge", left(0), [0.30, 0.55]),
        (
            "he is on his hand",
            up.first(|f| elbow(f) > 0.10 && head(f) > 0.5),
            [0.40, 0.61],
        ),
        ("the far leg follows", left(1), [0.45, 0.70]),
        ("the near foot stands", lands(0), [0.76, 0.92]),
        ("the far foot stands", lands(1), [0.80, 0.96]),
    ];
    println!("up: {order:.2?}");
    for two in order.windows(2) {
        assert!(two[0].1 < two[1].1, "{two:?}");
    }
    for (what, at, seen) in order {
        assert!((seen[0]..seen[1]).contains(&at), "{what} at {at}");
    }
}

/// The greatest bends of 14 men who sat up from their backs, in degrees and
/// shares of the time. He comes close to the middle half of them.
#[test]
fn he_rises_with_the_bends_that_were_measured() {
    let up = Film::new(1.);
    let [from, to] = up.moves();
    let neck = |f: &Frame| Film::bends(f, [CHEST, HEAD]);
    let elbow = |f: &Frame| {
        let [a, b, c] = up.arm(f, 0);
        let carries = b.z < 0.12 && c.z < 0.045;
        let bend = (b - a).angle_between(c - b) * 180. / PI;
        if carries { bend } else { 0. }
    };
    let out = |f: &Frame| {
        let way = f.joint(limb(0) + THIGH).rotation * Vec3::NEG_Z;
        -(f.joint(PELVIS).rotation.conjugate() * way).x.asin() * 180. / PI
    };
    type Bend<'a> = &'a dyn Fn(&Frame) -> f32;
    let seen: [(&str, Bend, [f32; 2], [f32; 2]); 6] = [
        ("neck forward", &|f| neck(f).x, [21.5, 43.2], [0.229, 0.332]),
        ("right elbow", &elbow, [71.7, 89.2], [0.314, 0.467]),
        (
            "neck to the right",
            &|f| -neck(f).z,
            [12.2, 25.2],
            [0.429, 0.581],
        ),
        ("right hip out", &out, [14.0, 28.2], [0.414, 0.578]),
        (
            "trunk forward",
            &|f| Film::bends(f, [PELVIS, CHEST]).x,
            [46.9, 68.6],
            [0.476, 0.600],
        ),
        ("neck back", &|f| -neck(f).x, [18.8, 36.2], [0.737, 0.942]),
    ];
    let mut fits = true;
    for (what, bend, degrees, share) in seen {
        let all = up.frames.iter().map(bend);
        let (k, most) = all.enumerate().max_by(|a, b| a.1.total_cmp(&b.1)).unwrap();
        let when = (k as f32 - from) / (to - from);
        println!("{what}: {most:.1} degrees at {when:.3}, seen {degrees:?} {share:?}");
        let near = |[low, high]: [f32; 2], off: f32| low - off..high + off;
        fits &= near(degrees, 3.).contains(&most) && near(share, 0.08).contains(&when);
    }
    assert!(fits);
}

/// Speed rises to one peak and falls again, and the peak is about 1.9 times
/// as high as the mean, for whatever goes from place to place at once.
#[test]
fn each_part_speeds_up_and_slows_down_once() {
    for rises in [0., 1.] {
        let film = Film::new(rises);
        let far = |p: Vec<Vec3>| -> Vec<f32> {
            p.windows(2)
                .map(|p| p[0].distance(p[1]) * STEPS as f32)
                .collect()
        };
        let mut all = vec![];
        for part in [PELVIS, CHEST, HEAD] {
            all.push((format!("turn of {part}"), film.turns(part)));
        }
        for i in [0, 1] {
            let ankles = film.frames.iter().map(|f| film.ankle(f, i)).collect();
            all.push((format!("ankle {i}"), far(ankles)));
        }
        let head = Vec3::new(0., -0.01, 1.62);
        let head = film
            .frames
            .iter()
            .map(|f| f.joint(HEAD).point(head))
            .collect();
        all.push(("way of his head".into(), far(head)));
        for (what, speed) in all {
            let most = speed.iter().fold(0f32, |a, &b| a.max(b));
            let on: Vec<_> = speed.iter().filter(|v| **v > 0.05 * most).collect();
            let mean = on.iter().copied().sum::<f32>() / on.len() as f32;
            assert!(
                (1.4..2.4).contains(&(most / mean)),
                "{what}: {}",
                most / mean
            );
            // Another peak would need a dip of a quarter before it.
            let (mut high, mut low, mut peaks) = (0f32, f32::MAX, 0);
            for &v in &speed {
                if low < f32::MAX {
                    low = low.min(v);
                    if v > low / 0.75 && v > 0.1 * most {
                        (high, low) = (v, f32::MAX);
                    }
                } else {
                    high = high.max(v);
                    if v < 0.75 * high && high > 0.1 * most {
                        (low, peaks) = (v, peaks + 1);
                    }
                }
            }
            assert_eq!(peaks, 1, "{what}, up {rises}");
        }
    }
}

/// The flesh of a thigh and of his buttocks behind it, as spheres along the
/// line from the hip to the knee.
fn flesh(hip: Vec3, knee: Vec3, radius: f32) -> impl Iterator<Item = Vec3> {
    (0..=40).flat_map(move |k| {
        let middle = hip.lerp(knee, k as f32 / 40.);
        (0..24 * 12).map(move |n| {
            let around = Quat::from_rotation_z((n % 24) as f32 / 24. * TAU);
            let down = Quat::from_rotation_y((n / 24) as f32 / 12. * PI);
            middle + around * (down * Vec3::Z) * radius
        })
    })
}

#[test]
fn the_seat_presses_flesh_and_clothes_flat_and_keeps_their_order() {
    let hip = Vec3::new(0.02, 0.36, 0.46);
    let top = Top {
        height: 0.36,
        front: Vec2::NEG_Y,
        edge: -0.22,
    };
    // His knees at the height of the hips, lower, and drawn up.
    for knee in [[0.02, -0.03, 0.47], [0.02, -0.02, 0.38], [0.02, 0.08, 0.74]] {
        let knee = Vec3::from(knee);
        let press = Flat::new(hip, knee, top).unwrap();
        let pairs = flesh(hip, knee, 0.13).zip(flesh(hip, knee, 0.15));
        for (inner, outer) in pairs {
            let [a, b] = [inner, outer].map(|p| press.point(p));
            // Skin and cloth lie on the seat and not in it, up to its edge.
            if inner.y.min(outer.y) > 0.22 {
                assert!(a.z > top.height - 0.001, "{knee} {inner} {a}");
                assert!(b.z > top.height - 0.001, "{knee} {outer} {b}");
            } else if inner.y < 0.07 {
                assert_eq!(a, inner);
            }
            // Nobody moves to the side, and what is above stays above.
            assert_eq!(a.truncate(), inner.truncate());
            let above = press.point(inner + Vec3::Z * 0.002);
            assert!(above.z > a.z, "{inner} {a} {above}");
        }
    }
}

#[test]
fn a_man_who_stands_has_no_seat_below_his_thighs() {
    let hip = Vec3::new(0., 0., 0.9);
    let top = Top {
        height: 0.4,
        front: Vec2::NEG_Y,
        edge: 0.1,
    };
    for knee in [hip - Vec3::Z * 0.4, hip - Vec3::new(0., 0.2, 0.35)] {
        assert!(Flat::new(hip, knee, top).is_none());
    }
}

/// How high these triangles are above a place.
fn heights(all: impl Iterator<Item = [Vec3; 3]>, at: Vec2) -> impl Iterator<Item = f32> {
    all.filter_map(move |[a, b, c]| {
        let [u, v, w] = [b - a, c - a, at.extend(0.) - a].map(Vec3::truncate);
        let all = u.perp_dot(v);
        let [s, t] = [w.perp_dot(v) / all, u.perp_dot(w) / all];
        (all != 0. && s >= 0. && t >= 0. && s + t <= 1.)
            .then_some(a.z + s * (b.z - a.z) + t * (c.z - a.z))
    })
}

fn triangles(scene: &crate::scene::Scene, part: Range<usize>) -> impl Iterator<Item = [Vec3; 3]> {
    let corners = scene.indices[3 * part.start..3 * part.end].chunks_exact(3);
    corners.map(|t| [0, 1, 2].map(|k| scene.vertices[t[k] as usize].position.truncate()))
}

/// The highest point of a part of the scene above a place.
fn surface(scene: &crate::scene::Scene, name: &str, at: Vec2) -> Option<f32> {
    let part = scene.parts.iter().find(|p| p.name == name)?;
    let first = part.first as usize;
    let all = triangles(scene, first..first + part.count as usize);
    heights(all, at).max_by(f32::total_cmp)
}

/// Whether he can come to a seat from the front or from one side.
fn comes(ground: &crate::footing::Footing, seat: &Seat) -> bool {
    let [feet, front] = [seat.feet, seat.front].map(Vec2::from);
    [front, front.perp(), -front.perp()].into_iter().any(|way| {
        let from = feet + 0.56 * way;
        let end = ground.step(from.extend(0.), (feet - from).extend(0.));
        ground.clear(from) && end.truncate().distance(feet) < 0.01
    })
}

#[test]
#[ignore = "requires a prepared York"]
fn he_can_get_to_every_seat_and_bed_in_york() {
    let name = std::env::var_os("ENGLANDRPG_YORK").expect("name the scene of York");
    gets_to_all(&crate::scene::Scene::load(&PathBuf::from(name)).unwrap());
}

#[test]
#[ignore = "requires the prepared village and its rooms"]
fn he_can_get_to_every_seat_and_bed_of_the_added_rooms() {
    gets_to_all(&crate::footing::yard_tests::scene());
}

fn gets_to_all(scene: &crate::scene::Scene) {
    let ground = crate::footing::Footing::new(scene).unwrap();
    let all = &scene.site.as_ref().unwrap().seats;
    for sort in [seats::Sort::Stool, seats::Sort::Bed] {
        assert!(all.iter().any(|seat| seat.sort == sort));
    }
    for seat in all {
        let feet = Vec2::from(seat.feet);
        assert!(ground.clear(feet), "{} has no room", seat.id);
        assert!(comes(&ground, seat), "nobody gets to {}", seat.id);
        let high = seat.at[2] - ground.ground_height(feet);
        assert!(
            (0.3..0.5).contains(&high),
            "{} is {high:.2} m high",
            seat.id
        );
    }
}

#[test]
#[ignore = "needs the prepared village"]
fn every_seat_of_the_list_is_where_its_furniture_stands() {
    let name = std::env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| PathBuf::from("out/holding/village.json"), PathBuf::from);
    let scene = crate::scene::Scene::load(&name).unwrap();
    let ground = crate::footing::Footing::new(&scene).unwrap();
    for seat in seats() {
        let mut places = vec![Vec3::from(seat.at)];
        places.extend(seat.bed.map(|bed| Vec3::from(bed.hips)));
        let front = Vec2::from(seat.front).extend(0.) * seat.edge;
        assert!(surface(&scene, &seat.part, (places[0] + 0.7 * front).truncate()).is_some());
        assert!(surface(&scene, &seat.part, (places[0] + 1.4 * front).truncate()).is_none());
        for at in places {
            // A cover has folds. He rests on them and not between them.
            let around = (0..81).map(|n| Vec2::new((n % 9) as f32 - 4., (n / 9) as f32 - 4.));
            let tops: Vec<_> = around
                .filter_map(|d| surface(&scene, &seat.part, at.truncate() + 0.025 * d))
                .collect();
            let mean = tops.iter().sum::<f32>() / tops.len() as f32;
            let most = tops.iter().fold(0f32, |a, &b| a.max(b));
            assert!(
                (mean - 0.005..most + 0.005).contains(&at.z),
                "{} {at} {mean} {most}",
                seat.id
            );
        }
        // Head and heels lie on the bed as well.
        if let Some(bed) = seat.bed {
            let (hips, head) = (Vec3::from(bed.hips).truncate(), Vec2::from(bed.head));
            let leg = Leg::new(1., 0.);
            let ankles = hips - LONG * (leg.a + leg.b) * head;
            let right = APART * head.perp();
            let [a, b] = bed.heels;
            for (at, z) in [
                (hips + 0.75 * head, bed.pillow),
                (ankles + right, a),
                (ankles - right, b),
            ] {
                let top = surface(&scene, &seat.part, at).unwrap();
                assert!((top - z).abs() < 0.02, "{} {at} {top} {z}", seat.id);
            }
        }
        let feet = Vec2::from(seat.feet);
        assert!(ground.clear(feet), "{} has no room", seat.id);
        assert!((ground.ground_height(feet) - floor(seat)).abs() < 0.01);
        assert!(comes(&ground, seat), "nobody gets to {}", seat.id);
        // His sword lies on the floor and not in a leg or a board: pommel,
        // both ends of the cross and the scabbard down to its end. One for two
        // hands needs the most room.
        let [hilt, point] = seat.sword.map(Vec2::from);
        let along = (point - hilt).normalize();
        let lies = (-19..=99).map(|n| 0.01 * n as f32 * along);
        let lies = lies.flat_map(|p| [-0.03, 0., 0.03].map(|across| p + across * along.perp()));
        let cross = [-0.11, 0.11].map(|across| 0.05 * along + across * along.perp());
        let close = |t: &[Vec3; 3]| t.iter().any(|p| p.truncate().distance(hilt) < 1.5);
        let near: Vec<_> = (triangles(&scene, 0..scene.indices.len() / 3))
            .filter(close)
            .collect();
        for at in lies.chain(cross).map(|d| hilt + d) {
            let low = ground.ground_height(at);
            let tops = heights(near.iter().copied(), at).filter(|z| *z < low + 0.5);
            let high = tops.fold(low, f32::max) - low;
            assert!(high < 0.03, "{} {at}: {high:.3}", seat.id);
        }
    }
}
