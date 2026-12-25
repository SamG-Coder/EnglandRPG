//! The sword at his side, out of the scabbard into his hand and back.
use super::*;
use crate::{
    combat::hang::{BROAD, CHAPE, MOUTH, THICK},
    people::{
        joint::{HAND, WAIST, limb},
        sword::nearest,
    },
};

/// He stands or walks straight on under a truce that does not bind him.
/// `act` comes after every step, and `see` before it.
fn goes(
    (duel, floor): &mut (Duel, Footing),
    speed: f32,
    seconds: f32,
    mut act: impl FnMut(&mut Duel, f32),
    mut see: impl FnMut(&Fighter, f32),
) {
    duel.agree(Some(Truce {
        eye: Vec3::new(-6., -6., EYE),
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    }));
    let mut eye = Vec3::new(4., 3., EYE);
    duel.reset(eye, Vec3::NEG_Y, floor).unwrap();
    let mut gait = Locomotion::new(eye - Vec3::Z * EYE, -std::f32::consts::FRAC_PI_2);
    for i in 0..(seconds / STEP) as usize {
        let (dt, t) = (if i == 0 { 0. } else { STEP }, i as f32 * STEP);
        eye = duel.constrain(floor, eye, eye + Vec3::NEG_X * speed * dt, dt);
        gait.regard(None);
        let feet = eye - Vec3::Z * EYE;
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, eye, dt);
        see(&duel.fighters[0], t);
        act(duel, t);
    }
}

/// Where the sword is, as his waist sees it.
fn at_his_side(man: &Fighter) -> Rigid {
    let waist = man.last.as_ref().unwrap().joint(WAIST);
    waist.undo().then(man.shown())
}

/// Metres from this line to the rods of his body from this one on.
fn off_him(man: &Fighter, line: [Vec3; 2], rods: std::ops::Range<usize>) -> f32 {
    let frame = man.last.as_ref().unwrap();
    let placed = std::array::from_fn(|i| frame.joint(i));
    let body = man.walk.obstacles(&placed);
    let far = body[rods].iter().map(|rod| {
        let [p, q] = nearest(line, rod.ends);
        p.distance(q) - rod.radius
    });
    far.fold(f32::MAX, f32::min)
}

/// How fast the handle moves beside him and how fast the sword turns, at
/// most.
#[derive(Default)]
struct Pace {
    last: Option<Rigid>,
    most: [f32; 2],
}

impl Pace {
    fn follow(&mut self, man: &Fighter) {
        self.goes_on(man, man.shown());
    }

    fn goes_on(&mut self, man: &Fighter, mut now: Rigid) {
        now.offset -= man.last.as_ref().unwrap().root;
        if let Some(old) = self.last.replace(now) {
            let way = old.offset.distance(now.offset);
            let turn = old.rotation.angle_between(now.rotation);
            let [a, b] = self.most;
            self.most = [a.max(way / STEP), b.max(turn / STEP)];
        }
    }
}

/// Every sword comes out and goes back without a leap and on an easy wrist,
/// and he carries it as he always did. Standing and walking.
#[test]
fn combat_he_draws_a_sword_and_puts_it_away() {
    let mut stage = mannequins();
    for make in Make::all() {
        for speed in [0., 1.4] {
            let (mut hung, mut pace) = (None, Pace::default());
            let (mut bent, mut held) = (0f32, [f32::MAX, 0.]);
            let act = |duel: &mut Duel, t| duel.gird(Some(make), (1.0..5.).contains(&t));
            goes(&mut stage, speed, 9., act, |man, t| {
                if t < 0.1 {
                    return;
                }
                assert!(std::ptr::eq(man.sword.make, make));
                pace.follow(man);
                let side = at_his_side(man);
                if t < 1. {
                    assert!(man.bare && !man.sword.held());
                    hung = Some(side);
                }
                if man.sword.held() || man.gird.as_ref().unwrap().grasps() {
                    bent = bent.max(strokes::bend(man));
                }
                if man.sword.held() {
                    held = [held[0].min(t), t];
                }
                if (4.0..5.).contains(&t) {
                    let low = man.sword.blade().tip.z;
                    assert!(!man.bare && man.sword.held());
                    assert!((0.10..0.75).contains(&low), "the point is at {low:.2} m");
                    assert!(strokes::bend(man) < 24. && strokes::inside(man) < 0.015);
                    // At peace one hand carries the long one as well.
                    assert!(!man.arm.other.there());
                }
                if t > 8.5 {
                    let back = hung.unwrap();
                    // On his way it swings.
                    let [far, turned] = if speed > 0. {
                        [0.03, 0.2]
                    } else {
                        // The longest one still swings a millimetre.
                        [2e-3, 2e-2]
                    };
                    let off = side.offset.distance(back.offset);
                    let by = side.rotation.angle_between(back.rotation);
                    let hangs = man.bare && off < far && by < turned;
                    assert!(
                        hangs,
                        "{} at {t:.2} s: bare {}, {off} m and {by} rad off",
                        make.id, man.bare
                    );
                }
            });
            let ([from, to], [way, turn]) = (held, pace.most);
            println!(
                "{} at {speed} m/s: his from {from:.2} to {to:.2} s, wrist {bent:.0} degrees, \
                 handle {way:.1} m/s, {turn:.1} rad/s",
                make.id
            );
            // The long one takes a little more than the others.
            assert!(bent < 34., "a bent wrist");
            assert!(way < 4.5 && turn < 12., "it leaps");
        }
    }
}

/// The other hand comes to a long handle in front of him, and not through
/// his belly. He draws, carries the sword at peace, and then takes his guard.
#[test]
fn combat_the_other_hand_comes_round_his_belly() {
    let mut stage = mannequins();
    let make = Make::all().iter().find(|make| make.left.is_some()).unwrap();
    for speed in [0., 1.4] {
        let (mut near, mut had) = (f32::MAX, false);
        let act = |duel: &mut Duel, t| {
            duel.gird(Some(make), t > 1.);
            duel.cover(t > 4.);
        };
        goes(&mut stage, speed, 7., act, |man, t| {
            if t < 4. {
                return;
            }
            had |= man.arm.other.there();
            let frame = man.last.as_ref().unwrap();
            let palm = frame
                .joint(limb(1) + HAND)
                .point(Vec3::new(0.245, -0.03, 0.80));
            // Hips and chest.
            near = near.min(off_him(man, [palm; 2], 4..6));
        });
        println!("at {speed} m/s: {:.0} mm", near * 1e3);
        assert!(had, "it never comes");
        assert!(near > -0.01, "through his belly");
    }
}

/// Standing, walking and running the sword at his side stays clear of his
/// left arm and leg and of the ground, from its pommel to the end of the
/// scabbard. The second man is the shortest of those who could own one.
#[test]
fn combat_a_sword_at_his_side_keeps_clear_of_him() {
    for stature in [0.015, -0.0654] {
        let mut stage = shells(&[stature, -0.035]);
        for make in Make::all() {
            let pommel = make.ends().map(|end| end.z).fold(0., f32::min);
            let whole = [pommel, make.steel[1] + CHAPE];
            for speed in [0., 1.4, 3.9] {
                let (mut own, mut near, mut low) = (0f32, [f32::MAX; 2], f32::MAX);
                let act = |duel: &mut Duel, _| {
                    duel.sling(true);
                    duel.gird(Some(make), false);
                };
                goes(&mut stage, speed, 3., act, |man, t| {
                    if t < 0.1 {
                        return;
                    }
                    let line = whole.map(|z| man.shown().point(z * Vec3::Z));
                    own = own.max(strokes::inside(man));
                    low = low.min(line[1].z);
                    let limbs = [7..9, 2..4].map(|rods| off_him(man, line, rods));
                    near = [near[0].min(limbs[0]), near[1].min(limbs[1])];
                });
                println!(
                    "{stature}, {} at {speed} m/s: {own:.2} m in his body, {:.3} m from his \
                     sleeve, {:.3} m from his leg, {low:.3} m above the ground",
                    make.id, near[0], near[1]
                );
                assert!(own < 0.015 && near[0] > -0.015 && near[1] > 0.);
                let easy = stature > 0. && make.left.is_none();
                assert!(low > if easy { 0.25 } else { 0.19 });
            }
        }
    }
}

/// From its mouth on the blade slides along the scabbard and never goes
/// through the leather. Afterwards the empty scabbard hangs again without a
/// leap, and so it does before the sword comes back.
#[test]
fn combat_the_blade_goes_through_the_mouth_of_the_scabbard() {
    let mut stage = mannequins();
    for make in Make::all() {
        for speed in [0., 1.4] {
            let (mut beside, mut turned, mut pace) = (0f32, 0f32, Pace::default());
            let (mut inside, mut times) = (vec![], vec![]);
            let act = |duel: &mut Duel, t| {
                duel.sling(true);
                duel.gird(Some(make), (1.0..4.).contains(&t));
            };
            goes(&mut stage, speed, 7., act, |man, t| {
                if t < 0.1 {
                    return;
                }
                let sheath = man.hang.as_ref().unwrap().place();
                pace.goes_on(man, sheath);
                let own = sheath.undo().then(man.shown());
                let point = own.point(make.steel[1] * Vec3::Z);
                let along = own.rotation * Vec3::Z;
                let mouth = own.offset + (MOUTH - own.offset.z) / along.z * along;
                // As broad and as thick as the scabbard with its leather. Farther
                // out the point passes beside it.
                let within = Vec2::new(point.x / (BROAD + 3e-3), point.y / (THICK + 3e-3));
                let deep = point.z > MOUTH && within.length() < 1.;
                if deep {
                    let off = point.truncate().length().max(mouth.truncate().length());
                    beside = beside.max(off);
                    turned = turned.max((own.rotation * Vec3::X).angle_between(Vec3::X));
                }
                if inside.last() != Some(&deep) {
                    inside.push(deep);
                    times.push(t);
                }
            });
            let [way, turn] = pace.most;
            println!(
                "{} at {speed} m/s: {:.1} mm beside, {turned:.3} rad turned, the scabbard moves \
                 {way:.1} m/s and turns {turn:.1} rad/s",
                make.id,
                1000. * beside
            );
            assert_eq!(
                inside,
                [true, false, true],
                "it goes out and in once: {times:.2?} s"
            );
            // The leather leaves the blade more room than that.
            assert!(beside < 6e-3 && turned < 0.05, "through the leather");
            assert!(way < 2. && turn < 12., "the scabbard leaps");
        }
    }
}

/// It swings a little with his steps, never through his leg or over the
/// ground, and hangs still when he stands.
#[test]
fn combat_the_scabbard_swings_with_his_steps() {
    let mut stage = mannequins();
    let makes = ["forfeit", "long"].map(|kind| Make::of(kind).unwrap());
    for (make, speed) in makes
        .iter()
        .flat_map(|make| [0., 1.4, 3.9].map(|at| (*make, at)))
    {
        let (mut ends, mut near, mut low) = ([Vec3::MAX, Vec3::MIN], f32::MAX, f32::MAX);
        let act = |duel: &mut Duel, _| duel.gird(Some(make), false);
        goes(&mut stage, speed, 5., act, |man, t| {
            if t < 2. {
                return;
            }
            let end = make.steel[1] * Vec3::Z;
            let there = at_his_side(man).point(end);
            ends = [ends[0].min(there), ends[1].max(there)];
            let line = [Vec3::ZERO, end].map(|p| man.shown().point(p));
            near = near.min(off_him(man, line, 2..4));
            low = low.min(line[1].z);
        });
        let swings = ends[0].distance(ends[1]);
        println!(
            "{} at {speed} m/s: its end swings {swings:.3} m, {near:.3} m off his leg, {low:.3} m up",
            make.id
        );
        assert!(near > 0. && low > if make.left.is_some() { 0.19 } else { 0.2 });
        // The end of a longer one goes farther.
        let much = if speed > 0. { 0.01..0.245 } else { 0. ..0.01 };
        assert!(much.contains(&(swings / make.steel[1])));
    }
}

/// He turns round in the middle of it and takes another sword while the
/// first is in his hand. The first goes back before the second is there.
#[test]
fn combat_another_sword_waits_until_the_first_is_away() {
    let mut seen = vec![];
    let act = |duel: &mut Duel, t: f32| {
        let (which, drawn) = match t {
            ..0.5 => (0, false),
            ..1.2 => (0, true),
            ..1.5 => (0, false),
            ..4. => (0, true),
            _ => (1, true),
        };
        duel.gird(Make::one_handed().get(which), drawn);
    };
    goes(&mut mannequins(), 0., 9., act, |man, _| {
        let now = (man.sword.make.index(), man.bare, man.sword.held());
        if seen.last() != Some(&now) {
            seen.push(now);
        }
    });
    let whole = [
        (0, true, false),
        (0, false, false),
        (0, false, true),
        (0, false, false),
        (0, true, false),
        (1, true, false),
        (1, false, false),
        (1, false, true),
    ];
    assert_eq!(seen, whole);
}

/// Nothing moves behind a page. The sword that he takes there is at his side
/// at once, whatever was in his hand, and one that he gives away is gone.
#[test]
fn combat_a_sword_changed_behind_a_page_has_changed_at_once() {
    let (first, other) = (Make::of("castile"), Make::of("forfeit"));
    let step = |t: f32| (t / STEP).round() as usize;
    let act = |duel: &mut Duel, t: f32| {
        let i = step(t);
        let (make, drawn) = match i {
            ..200 => (first, true),
            200..300 => (other, false),
            _ => (None, false),
        };
        assert_eq!(duel.change(make, drawn), matches!(i, 0 | 200 | 300));
        duel.gird(make, drawn);
    };
    goes(&mut mannequins(), 0., 3., act, |man, t| {
        let far = at_his_side(man).offset.length() > 10.;
        let now = (man.sword.make.index(), man.sword.held(), man.bare, far);
        match step(t) {
            0 | 1 => {}
            2..=200 => assert_eq!(now, (0, true, false, false)),
            201..=300 => assert_eq!(now, (1, false, true, false)),
            _ => assert!(man.bare && far),
        }
    });
}

/// Z in the middle of a stroke. He ends it and leaves his guard, and only
/// then the sword goes to his side.
#[test]
fn combat_he_ends_his_stroke_before_he_puts_the_sword_away() {
    let mut pace = Pace::default();
    let mut there = 0.;
    let act = |duel: &mut Duel, t: f32| {
        let i = (t / STEP).round() as usize;
        match i {
            120 => duel.press(true),
            121..150 => _ = duel.drag(Vec2::new(-16., 5.)),
            150 => duel.press(false),
            _ => {}
        }
        duel.gird(Some(Default::default()), i < 155);
        assert_eq!(duel.on_guard(), duel.fighters[0].stroke.in_use());
    };
    goes(&mut mannequins(), 0., 6., act, |man, t| {
        assert!(t < 0.1 || !man.stroke.in_use() || man.sword.held());
        if t > 1. && !man.stroke.in_use() && man.stroke.sunk() {
            pace.follow(man);
        }
        if there == 0. && t > 1. && man.bare {
            there = t;
        }
    });
    let [way, turn] = pace.most;
    println!("at his side after {there:.2} s, handle {way:.1} m/s, {turn:.1} rad/s");
    assert!((2.5..5.).contains(&there) && way < 4.5 && turn < 12.);
}

/// It lies beside him while he sits or lies, and hangs at his side when he
/// stands. Nor can he draw it in between.
#[test]
fn combat_he_does_not_sit_down_on_his_sword() {
    let mut stage = mannequins();
    let sits = |t: f32| (1.004..3.004).contains(&t);
    let there = Rigid {
        rotation: Quat::from_rotation_x(1.6),
        offset: Vec3::new(3., 2., 0.02),
    };
    let act = |duel: &mut Duel, t| {
        duel.lay_aside(sits(t).then_some(there));
        duel.gird(Some(Default::default()), (2.0..2.9).contains(&t));
    };
    goes(&mut stage, 0., 4., act, |man, t| {
        if t > 0.1 {
            assert!(
                man.bare && (man.shown() == there) == sits(t - STEP),
                "at {t}"
            );
        }
    });
}

/// Nobody has a sword until he is given one, and one that he starts with in
/// his hand is there at once. Where a truce binds him he cannot use it.
#[test]
fn combat_a_drawn_sword_can_be_used_where_nothing_forbids_it() {
    let (mut duel, floor) = mannequins();
    for free in [true, false] {
        duel.agree(Some(Truce {
            eye: Vec3::new(-6., -6., EYE),
            look: Vec2::Y,
            armed: [false; 2],
            free,
        }));
        let eye = Vec3::Z * EYE;
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        let mut go = |duel: &mut Duel, steps: usize| {
            for _ in 0..steps {
                let walk = &duel.fighters[0].walk;
                let frame = gait.step(walk, Vec3::ZERO, STEP, |_| 0.).frame;
                duel.step(&floor, frame, eye, STEP);
            }
        };
        go(&mut duel, 5);
        duel.gird(None, true);
        go(&mut duel, 5);
        assert!(duel.bare() && !duel.armed());
        duel.gird(Make::of("forfeit"), true);
        go(&mut duel, 60);
        assert!(!duel.bare() && duel.armed() == free);
        duel.press(true);
        go(&mut duel, 2);
        assert!(duel.on_guard() == free && duel.foe().is_none());
        for _ in 0..30 {
            duel.drag(Vec2::new(-12., 4.));
            go(&mut duel, 1);
        }
        duel.press(false);
        go(&mut duel, 200);
        assert_eq!(duel.tally()[0].0, u32::from(free));
        assert!(!duel.dropped()[0]);
        // It falls, and he takes it up again.
        duel.fighters[0].sword.drop();
        go(&mut duel, 200);
        assert!(duel.lost().is_some_and(|at| at.z < 0.2) && !duel.bare());
        assert!(duel.dropped()[0]);
        duel.regain();
        go(&mut duel, 2);
        assert!(duel.lost().is_none() && duel.bare() && !duel.dropped()[0]);
        assert!(duel.fighters[0].shown().offset.z > 0.9);
    }
}
