//! He goes through all his gaits, over level and over rough ground.
use super::{super::stride::*, *};

const TOES: [&str; 4] = [
    "fore-toe-right",
    "fore-toe-left",
    "hind-toe-right",
    "hind-toe-left",
];

/// Up to which second he is asked for which speed and which turn.
type Plan<'a> = &'a [(f32, f32, f32)];
const ALL: Plan = &[
    (2., 0., 0.),
    (7., 1.4, 0.),
    (12., 2.9, 0.4),
    (18., 5.2, -0.3),
    (26., 0., 0.),
];

fn rough(p: Vec2) -> f32 {
    0.10 * p.x - 0.06 * p.y + 0.02 * (3. * p.x).sin() + 0.015 * (2.1 * p.y).cos()
}

fn goes(plan: Plan, hz: f32, ground: fn(Vec2) -> f32, mut each: impl FnMut(f32, &Strider, Frame)) {
    let build = pony();
    let mut it = Strider::new(&build, Vec2::ZERO, 0.4, 1, ground);
    let end = plan.last().unwrap().0;
    for i in 0..(end * hz) as usize {
        let t = i as f32 / hz;
        let &(_, speed, turn) = plan.iter().find(|row| t < row.0).unwrap();
        it.advance(1. / hz, Want { speed, turn }, ground, |_, _| true);
        each(t, &it, it.frame(&build, ground));
    }
}

#[test]
fn a_hoof_stays_where_it_was_put() {
    let build = pony();
    // On rough ground a stretched leg may drag its hoof a little.
    let level: fn(Vec2) -> f32 = |_| 0.;
    for (ground, most) in [(level, 0.02), (rough, 0.05)] {
        // For how many pictures each hoof has been down, and where it was put.
        let mut prints = [(0, Vec3::ZERO); 4];
        let mut slides = (0., 0., "");
        let mut gap = 0_f32;
        goes(ALL, 120., ground, |t, it, frame| {
            for (i, name) in TOES.into_iter().enumerate() {
                // While he only stands there he rests one hind leg or the other.
                if !it.stands_on(i) || it.calm() > 0. {
                    prints[i].0 = 0;
                    continue;
                }
                let toe = build.point(&frame, name).unwrap();
                prints[i].0 += 1;
                // The first of them still shows how it comes down.
                match prints[i].0 {
                    1 => continue,
                    2 => prints[i].1 = toe,
                    _ => {}
                }
                let far = toe.distance(prints[i].1);
                if far > slides.0 {
                    slides = (far, t, name);
                }
                gap = gap.max((toe.z - ground(toe.truncate())).abs());
            }
        });
        assert!(slides.0 < most && gap < most, "{slides:?} {gap}");
    }
}

#[test]
fn he_goes_the_same_way_at_every_frame_rate() {
    let end = |hz| {
        let mut last = (Vec2::ZERO, 0., 0.);
        goes(&ALL[..4], hz, rough, |_, it, _| {
            last = (it.at(), it.bearing(), it.speed())
        });
        last
    };
    let one = end(120.);
    assert!(one.0.length() > 30.);
    for hz in [30., 60., 144.] {
        let other = end(hz);
        // The last picture comes up to one step sooner or later.
        assert!(one.0.distance(other.0) < 0.2, "{hz} {one:?} {other:?}");
        assert!((one.1 - other.1).abs() < 0.02, "{hz}");
    }
}

#[test]
fn nothing_in_him_jerks_when_he_changes_his_gait() {
    let build = pony();
    let mut before: Option<Frame> = None;
    goes(ALL, 120., rough, |t, it, frame| {
        if let Some(before) = &before {
            for name in [
                "muzzle",
                "withers",
                "seat",
                "hind-toe-left",
                "fore-toe-right",
            ] {
                let [a, b] = [before, &frame].map(|f| build.point(f, name).unwrap());
                let fast = 120. * a.distance(b);
                let most = if name.contains("toe") { 4.5 } else { 1.3 } * it.speed() + 2.2;
                assert!(fast < most, "{t} {name} {fast} of {most}");
            }
            for joint in 0..COUNT {
                let turn = |f: &Frame| {
                    let by = build.by[joint].map_or(Quat::IDENTITY, |by| f.joints[by].rotation);
                    by.conjugate() * f.joints[joint].rotation
                };
                let by = 120. * turn(before).angle_between(turn(&frame));
                assert!(
                    by.to_degrees() < 2600.,
                    "{t} {} {}",
                    build.names[joint],
                    by.to_degrees()
                );
            }
        }
        before = Some(frame);
    });
}

#[test]
fn every_gait_has_an_order_of_its_own() {
    // How many hooves are on the ground, by share of the time, and how often the
    // two of a diagonal are down together.
    let counts = |speed: f32| {
        let (mut down, mut pairs, mut n) = ([0.; 5], 0., 0.);
        goes(
            &[(12., speed, 0.)],
            120.,
            |_| 0.,
            |t, it, _| {
                if t > 8. {
                    let on: [bool; 4] = std::array::from_fn(|i| it.stands_on(i));
                    down[on.into_iter().filter(|on| *on).count()] += 1.;
                    pairs += f32::from(on[0] == on[3] && on[1] == on[2]);
                    n += 1.;
                }
            },
        );
        (down.map(|d: f32| d / n), pairs / n)
    };
    let (walk, _) = counts(1.4);
    assert!(
        walk[0] + walk[1] + walk[4] < 0.01 && walk[2] > 0.3 && walk[3] > 0.3,
        "{walk:?}"
    );
    let (trot, pairs) = counts(2.9);
    assert!(
        (0.05..0.35).contains(&trot[0]) && pairs > 0.9,
        "{trot:?} {pairs}"
    );
    let (canter, _) = counts(5.);
    assert!(
        canter[0] > 0.05 && canter[1] > 0.2 && canter[3] > 0.05,
        "{canter:?}"
    );
}

#[test]
fn he_comes_to_a_stand_and_then_rests() {
    let mut last = None;
    goes(ALL, 60., rough, |_, it, _| {
        last = Some((
            it.speed(),
            std::array::from_fn::<_, 4, _>(|i| it.stands_on(i)),
            it.calm(),
        ));
    });
    assert_eq!(last, Some((0., [true; 4], 1.)));
}
