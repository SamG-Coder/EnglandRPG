//! He rides through every gait of the horse, and gets up and down beside one
//! who stands. All of it is measured against the saddle that was fitted.
use super::*;
use crate::{
    beasts::stride::{Strider, Want},
    people::{locomotion::Locomotion, tests::level},
};

/// Up to which second the horse is asked for which speed and which turn.
const ALL: [(f32, f32, f32); 5] = [
    (2., 0., 0.),
    (7., 1.4, 0.),
    (12., 2.9, 0.4),
    (18., 7.5, -0.3),
    (24., 0., 0.),
];
const STATURES: [f32; 3] = [-0.06, 0., 0.05];
/// Half of how thick he is at the top of the thigh, at the knee, at the ankle
/// and in the foot, with what he wears. Flesh gives by a part of it, and the
/// round of `Saddle` is up to 15 mm outside of the leather.
const THICK: [f32; 4] = [0.080, 0.056, 0.042, 0.040];
const GIVES: f32 = 0.036;
const FLESH: f32 = 0.035;

/// One picture of both.
struct Shot<'a> {
    t: f32,
    walk: &'a Walk,
    build: &'a Build,
    man: &'a Frame,
    horse: &'a Frame,
    fists: Option<[Fist; 2]>,
}

impl Shot<'_> {
    /// Takes a place on one of his joints in the rest pose to where the horse
    /// who stands square would have it.
    fn seen(&self, joint: usize) -> Rigid {
        Build::carries(self.horse, TRUNK)
            .undo()
            .then(self.man.joint(joint))
    }

    fn hips(&self) -> Vec3 {
        let leg = Leg::new(1., self.walk.stature);
        self.seen(PELVIS).point(leg.hip.with_x(0.))
    }

    /// Hip, knee and ankle, and the sole under the ball.
    fn leg(&self, i: usize) -> [Vec3; 4] {
        let (k, leg) = (limb(i), Leg::new(side(i), self.walk.stature));
        let ball = Vec3::new(leg.ankle.x, -0.102, self.walk.sole_z);
        [
            self.seen(PELVIS).point(leg.hip),
            self.seen(k + SHIN).point(leg.knee),
            self.seen(k + FOOT).point(leg.ankle),
            self.seen(k + FOOT).point(ball),
        ]
    }

    /// Shoulder, elbow and wrist, and the middle of what the hand holds.
    fn arm(&self, i: usize) -> [Vec3; 4] {
        let see = |v: Vec3| v * Vec3::new(-side(i), 1., 1.);
        let [shoulder, elbow, wrist] = self.walk.right_arm().map(see);
        let bind = self.walk.arm_bind(i).undo();
        let own = |joint: usize| self.seen(limb(i) + joint).then(bind);
        let holds = see(Grip::Rein.seat(self.walk.stature).offset);
        [
            self.seen(limb(i) + CLAVICLE).point(shoulder),
            own(FOREARM).point(elbow),
            own(HAND).point(wrist),
            own(HAND).point(holds),
        ]
    }

    /// How far thigh, knee with shin, and foot are from the saddle and the
    /// horse, less than nothing inside of them.
    fn room(&self, i: usize) -> [f32; 3] {
        let size = self.build.withers / MEASURED;
        let saddle = Saddle {
            place: Rigid::ID,
            size,
        };
        let [hip, knee, ankle, ball] = self.leg(i);
        let [top, middle, low, foot] = THICK;
        [
            // Next to the hip he sits on it.
            (hip.lerp(knee, 0.3), knee, 0.7 * top + 0.3 * middle, middle),
            (knee, ankle, middle, low),
            (ankle, ball + 0.6 * (ball - ankle).with_z(0.), low, foot),
        ]
        .map(|(a, b, from, to)| {
            let rooms = (0..=10).map(|n| {
                let t = n as f32 / 10.;
                saddle.clear(a.lerp(b, t)).1 - (from + (to - from) * t)
            });
            rooms.fold(f32::MAX, f32::min)
        })
    }
}

fn bend([a, b, c]: [Vec3; 3]) -> f32 {
    (b - a).angle_between(c - b).to_degrees()
}

/// He stands beside the horse, as walking leaves him.
fn stands(walk: &Walk, build: &Build, at: Vec2, bearing: f32) -> Frame {
    let [feet, looks] = Rider::place(build, at, bearing);
    let feet = feet.extend(0.);
    let mut gait = Locomotion::new(feet, looks.x.atan2(-looks.y));
    for _ in 0..30 {
        gait.step(walk, feet, 1. / 60., |_| 0.);
    }
    gait.step(walk, feet, 1. / 60., |_| 0.).frame
}

/// What the man does with a horse who goes like this.
fn asks(goes: &Strider) -> Asks {
    Asks {
        speed: goes.speed(),
        turn: goes.turns(),
        pull: 0.,
    }
}

/// The horse goes as he is asked, with the man on him.
fn rides(stature: f32, plan: &[(f32, f32, f32)], hz: f32, mut each: impl FnMut(Shot)) {
    let (walk, build) = (level(stature), Build::pony(1.).unwrap());
    let ground = |_: Vec2| 0.;
    let mut goes = Strider::new(&build, Vec2::ZERO, 0.4, 1, ground);
    goes.spurred = true;
    let stood = stands(&walk, &build, goes.at(), goes.bearing());
    let mut rider = Rider::new();
    // The horse goes the same way whatever the frame rate is.
    let fine = (720. / hz).round() as usize;
    for n in 0..(plan.last().unwrap().0 * hz) as usize {
        for k in n * fine..(n + 1) * fine {
            let t = k as f32 / 720.;
            let &(_, speed, turn) = plan.iter().find(|row| t < row.0).unwrap();
            goes.advance(1. / 720., Want { speed, turn }, ground, |_, _| true);
        }
        let t = (n + 1) as f32 / hz;
        let mut horse = goes.frame(&build, ground);
        let mut man = stood.clone();
        rider.pose(&walk, &mut man, &build, &horse, (1., asks(&goes)), 1. / hz);
        rider.holds(&build, &mut horse, 1. / hz);
        rider.irons(&build, &mut horse);
        each(Shot {
            t,
            walk: &walk,
            build: &build,
            man: &man,
            horse: &horse,
            fists: rider.fists,
        });
    }
}

/// He gets up in `UP` seconds, sits for a moment and gets down in `DOWN`.
fn mounts(stature: f32, hz: f32, mut each: impl FnMut(f32, Shot)) {
    let (walk, build) = (level(stature), Build::pony(1.).unwrap());
    let ground = |_: Vec2| 0.;
    let mut goes = Strider::new(&build, Vec2::ZERO, 0.4, 1, ground);
    let stood = stands(&walk, &build, goes.at(), goes.bearing());
    let mut rider = Rider::new();
    for n in 0..((UP + DOWN + 1.5) * hz) as usize {
        let t = n as f32 / hz;
        let up = ((t - 0.5) / UP).clamp(0., 1.);
        let up = up.min(1. - ((t - 1. - UP) / DOWN).clamp(0., 1.));
        goes.advance(1. / hz, Want::default(), ground, |_, _| true);
        let mut horse = goes.frame(&build, ground);
        let mut man = stood.clone();
        rider.pose(&walk, &mut man, &build, &horse, (up, asks(&goes)), 1. / hz);
        rider.holds(&build, &mut horse, 1. / hz);
        rider.irons(&build, &mut horse);
        let shot = Shot {
            t,
            walk: &walk,
            build: &build,
            man: &man,
            horse: &horse,
            fists: rider.fists,
        };
        each(up, shot);
    }
}

/// The largest of what was seen, and the smallest.
#[derive(Clone, Copy, Debug)]
struct Span(f32, f32);

impl Span {
    const NONE: Self = Self(f32::MAX, f32::MIN);

    fn with(&mut self, v: f32) {
        *self = Self(self.0.min(v), self.1.max(v));
    }
}

#[test]
fn he_sits_in_the_saddle_at_every_gait() {
    for (stature, hz) in [(-0.06, 60.), (0., 30.), (0., 144.), (0.05, 60.)] {
        let [mut soles, mut hands, mut hips] = [0f32; 3];
        let [mut wrists, mut elbows, mut knees] = [Span::NONE; 3];
        let [mut apart, mut high, mut out_there] = [Span::NONE; 3];
        let mut room = [f32::MAX; 3];
        rides(stature, &ALL, hz, |it| {
            let rest = |name: &str| it.build.rest(name).unwrap();
            let seat = rest("seat") + Vec3::Z * SEATED;
            hips = hips.max(it.hips().distance(seat));
            for i in [0, 1] {
                let [hip, knee, ankle, sole] = it.leg(i);
                let iron = Build::carries(it.horse, 50 + i);
                let tread = iron.point(rest(["tread-right", "tread-left"][i]));
                let trunk = Build::carries(it.horse, TRUNK);
                soles = soles.max(trunk.point(sole).distance(tread));
                let [shoulder, elbow, wrist, holds] = it.arm(i);
                let out = Vec3::new(side(i), 1., 1.);
                let strap = trunk.undo().point(it.fists.unwrap()[i].at);
                hands = hands.max(holds.distance(strap));
                // His elbows are clear of his sides, seen from behind.
                out_there.with((elbow.x - shoulder.x) * out.x);
                // They are over the front bow, apart from each other.
                let place = strap - rest("hands");
                apart.with(place.x * out.x);
                high.with(place.z);
                wrists.with(Walk::wrist(it.man, i).to_degrees());
                elbows.with(bend([shoulder, elbow, wrist]));
                knees.with(bend([hip, knee, ankle]));
                for (least, is) in room.iter_mut().zip(it.room(i)) {
                    *least = least.min(is);
                }
            }
        });
        println!(
            "{stature} at {hz}: soles {soles:.4} hands {hands:.4} hips {hips:.4} \
             wrists {wrists:.1?} elbows {elbows:.1?} knees {knees:.1?} room {room:.4?} \
             apart {apart:.3?} high {high:.3?} elbows out {out_there:.3?}"
        );
        assert!(out_there.0 > 0.03, "{out_there:?}");
        assert!(soles < 0.015 && hands < 0.015 && hips < 0.045);
        assert!(
            apart.0 > 0.02 && apart.1 < 0.17 && high.0 > 0.02,
            "{apart:?} {high:?}"
        );
        assert!(wrists.1 < 40. && elbows.0 > 10. && elbows.1 < 110.);
        assert!(knees.0 > 10. && knees.1 < 70.);
        assert!(room[0] > -FLESH && room[1] > -GIVES && room[2] > 0.);
    }
}

/// How fast each joint turns against the one that carries it, in degrees a
/// second, and how fast head, hips, feet and hands go against the horse.
fn speeds(before: &Shot, now: &Shot, hz: f32) -> [f32; 5] {
    let own = |f: &Frame, i: usize| {
        let by = carrier(i).map_or(Quat::IDENTITY, |by| f.joints[by].rotation);
        by.conjugate() * f.joints[i].rotation
    };
    let turns = (1..JOINTS).map(|i| own(before.man, i).angle_between(own(now.man, i)));
    let far = |a: Vec3, b: Vec3| hz * a.distance(b);
    let top = Vec3::Z * 1.7;
    let both = |at: &dyn Fn(&Shot, usize) -> Vec3| {
        let [a, b] = [0, 1].map(|i| far(at(before, i), at(now, i)));
        a.max(b)
    };
    [
        hz * turns.fold(0., f32::max).to_degrees(),
        far(before.seen(HEAD).point(top), now.seen(HEAD).point(top)),
        far(before.hips(), now.hips()),
        both(&|it, i| it.leg(i)[3]),
        both(&|it, i| it.arm(i)[2]),
    ]
}

fn fastest(most: &mut [f32; 5], last: &mut Option<(Frame, Frame)>, it: &Shot, hz: f32) {
    if let Some((man, horse)) = last {
        let before = Shot { man, horse, ..*it };
        for (most, is) in most.iter_mut().zip(speeds(&before, it, hz)) {
            *most = most.max(is);
        }
    }
    *last = Some((it.man.clone(), it.horse.clone()));
}

#[test]
fn nothing_in_him_jumps_when_the_horse_changes_his_gait() {
    for hz in [30., 60., 144.] {
        let (mut most, mut last) = ([0f32; 5], None);
        rides(0., &ALL, hz, |it| fastest(&mut most, &mut last, &it, hz));
        println!("{hz}: turns {:.0}, head {:.2?}", most[0], &most[1..]);
        assert!(most[0] < 400. && most[1] < 1.4, "{most:?}");
    }
}

#[test]
fn he_goes_with_the_horse_the_same_way_at_every_frame_rate() {
    // Where his head is over the horse twice a second.
    let heads = |hz: f32| {
        let mut all = vec![];
        rides(0., &ALL, hz, |it| {
            if ((it.t * hz).round() as usize).is_multiple_of(hz as usize / 2) {
                all.push(it.seen(HEAD).point(Vec3::Z * 1.7));
            }
        });
        all
    };
    let one = heads(120.);
    for hz in [30., 60., 144.] {
        let off = one.iter().zip(heads(hz)).map(|(a, b)| a.distance(b));
        let off = off.fold(0., f32::max);
        println!("{hz}: {off:.4}");
        assert!(off < 0.005, "{hz}: {off}");
    }
}

#[test]
fn he_gets_up_and_down_without_a_jump() {
    for (stature, hz) in [(-0.06, 60.), (0., 30.), (0., 60.), (0., 144.), (0.05, 60.)] {
        let (mut most, mut last) = ([0f32; 5], None);
        let [mut wrists, mut elbows, mut knees] = [Span::NONE; 3];
        let mut first = None;
        mounts(stature, hz, |up, it| {
            fastest(&mut most, &mut last, &it, hz);
            for i in [0, 1] {
                let [shoulder, elbow, wrist, _] = it.arm(i);
                let [hip, knee, ankle, _] = it.leg(i);
                wrists.with(Walk::wrist(it.man, i).to_degrees());
                elbows.with(bend([shoulder, elbow, wrist]));
                knees.with(bend([hip, knee, ankle]));
            }
            let start = first.get_or_insert_with(|| it.man.clone());
            if up == 0. {
                assert!(it.man.joints == start.joints && it.man.root == start.root);
            }
        });
        println!(
            "{stature} at {hz}: turns {:.0}, head, hips, feet, hands {:.2?}, \
             wrists {wrists:.1?} elbows {elbows:.1?} knees {knees:.1?}",
            most[0],
            &most[1..]
        );
        let [turns, head, hips, feet, hands] = most;
        assert!(turns < 1400. && head < 2.0 && hips < 1.6 && feet < 3.6 && hands < 5.5);
        assert!(wrists.1 < 50. && elbows.1 < 145. && knees.1 < 145.);
    }
}

#[test]
fn his_right_leg_goes_over_the_croup_and_touches_nothing() {
    for stature in STATURES {
        let mut least = (f32::MAX, 0.);
        let mut over = (f32::MAX, 0.);
        let mut was = 1f32;
        let mut ankles = [Span::NONE; 3];
        mounts(stature, 120., |up, it| {
            // While nothing holds the foot it neither hooks nor twists.
            if (0.54..0.78).contains(&up) {
                let [shin, foot] = [SHIN, FOOT].map(|n| it.man.joint(limb(0) + n).rotation);
                let bent = (shin.conjugate() * foot).to_scaled_axis();
                for (ankle, by) in ankles.iter_mut().zip(bent.to_array()) {
                    ankle.with(by.to_degrees());
                }
            }
            let rooms = [0, 1].map(|i| it.room(i));
            for room in rooms.into_iter().flatten() {
                if room < least.0 {
                    least = (room, up);
                }
            }
            // From one side to the other he goes behind the saddle.
            let [_, _, ankle, ball] = it.leg(0);
            if was.signum() != ball.x.signum() {
                assert!(ball.y > 0.5, "{up}: {ball}");
                over = (ball.z.min(ankle.z), up);
            }
            was = ball.x;
        });
        println!("{stature}: least {least:.4?}, over the croup {over:.3?}, {ankles:.0?}");
        let [down, roll, turn] = ankles;
        assert!(down.0 > 25. && down.1 < 50., "{stature}: {down:?}");
        for side in [roll, turn] {
            assert!(side.0 > -12. && side.1 < 12., "{stature}: {side:?}");
        }
        assert!(least.0 > -GIVES, "{stature}: {least:?}");
        assert!(over.0 > 1.29 + THICK[3], "{stature}: {over:?}");
    }
}

#[test]
fn he_leans_into_a_bend_and_is_late_when_the_horse_starts_or_stops() {
    let plan = [
        (2., 0., 0.),
        (6., 2.9, 0.),
        (12., 2.9, 0.5),
        (14., 2.9, 0.),
        (20., 0., 0.),
    ];
    let mut leans: Vec<(f32, Vec3)> = vec![];
    rides(0., &plan, 60., |it| {
        let turn = heading(it.horse.facing.unwrap());
        let lean = turn.conjugate() * (it.man.joint(CHEST).rotation * Vec3::Z);
        leans.push((it.t, lean));
    });
    let mean = |from: f32, to: f32| {
        let all = leans.iter().filter(|it| (from..to).contains(&it.0));
        let (sum, n) = all.fold((Vec3::ZERO, 0.), |(sum, n), it| (sum + it.1, n + 1.));
        sum / n
    };
    let [stands, starts, goes, bends, stops] =
        [(1., 2.), (2.6, 3.6), (5., 6.), (9., 12.), (14.1, 14.8)].map(|(a, b)| mean(a, b));
    println!("{stands:.3} {starts:.3} {goes:.3} {bends:.3} {stops:.3}");
    assert!(starts.y > stands.y + 0.01 && stops.y < goes.y - 0.01);
    assert!(
        bends.x > goes.x + 0.05,
        "a turn to his left takes him there"
    );
}

#[test]
fn a_horse_that_is_set_down_elsewhere_does_not_shake_him() {
    let (walk, build) = (level(0.), Build::pony(1.).unwrap());
    let mut rider = Rider::new();
    let mut poses = [Vec2::ZERO, Vec2::new(40., -7.)].map(|at| {
        let goes = Strider::new(&build, at, 0.4, 1, |_| 0.);
        let horse = goes.frame(&build, |_| 0.);
        let mut man = stands(&walk, &build, at, 0.4);
        rider.pose(&walk, &mut man, &build, &horse, (1., asks(&goes)), 1. / 60.);
        man.joints
    });
    let [a, b] = &mut poses;
    for (a, b) in a.iter().zip(b) {
        assert!(a.offset.distance(b.offset) < 1e-3);
    }
}
