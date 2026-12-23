use super::{stand::*, *};
use glam::Vec2;

mod going;

fn pony() -> Build {
    Build::pony(1.).unwrap()
}

/// The largest distance between two placements on something a hand long.
fn apart(a: Rigid, b: Rigid) -> f32 {
    let corners = [Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::Z].map(|v| 0.1 * v);
    let far = corners.map(|v| a.point(v).distance(b.point(v)));
    far.into_iter().fold(0., f32::max)
}

#[test]
fn the_file_and_the_code_mean_the_same_joints() {
    let build = pony();
    let names = [
        (TRUNK, "trunk"),
        (CROUP, "croup"),
        (NECK + 2, "neck-3"),
        (HEAD, "head"),
        (MUZZLE, "muzzle"),
        (EAR + 1, "ear-left"),
        (LID, "lid-right-upper"),
        (LID + 3, "lid-left-lower"),
        (TAIL + 5, "tail-6"),
        (BELLY, "belly"),
        (MANE + 2, "mane-3"),
        (FORELOCK, "forelock"),
        (limb(false, false), "blade-right"),
        (limb(true, false) + SHOULDER, "shoulder-left"),
        (limb(true, false) + ELBOW, "elbow-left"),
        (limb(false, false) + KNEE, "knee-right"),
        (fetlock(false, false), "fore-fetlock-right"),
        (fetlock(true, false) + 1, "fore-coffin-left"),
        (limb(false, true) + HIP, "hip-right"),
        (limb(true, true) + STIFLE, "stifle-left"),
        (limb(true, true) + HOCK, "hock-left"),
        (fetlock(true, true), "hind-fetlock-left"),
        (fetlock(false, true) + 1, "hind-coffin-right"),
    ];
    for (number, name) in names {
        assert_eq!(build.joint(name), Some(number), "{name}");
    }
    let small = Build::pony(0.95).unwrap();
    assert!((small.withers - 0.95 * build.withers).abs() < 1e-6);
    assert!(Build::pony(3.).is_err());
}

#[test]
fn his_mane_hangs_down_however_he_holds_his_neck() {
    let build = pony();
    for (neck, head) in [(0., 0.), (25., -30.), (-20., 10.), (-40., 5.)] {
        let mut pose = Pose::default();
        pose.bend(NECK, [-neck, 0., 15.]);
        pose.bend(NECK + 1, [-0.4 * neck, 0., 5.]);
        pose.bend(HEAD, [head, 0., 0.]);
        build.hang(&mut pose);
        // A hair on his crest that hangs straight down while he stands square.
        let root = Vec3::new(0., -0.70, 1.36);
        let place = |far: f32| {
            let at = root + Vec3::NEG_Z * far;
            let [skin, hair] = [NECK + 1, MANE + 1].map(|j| build.place(&pose, j).point(at));
            skin.lerp(hair, far / 0.4)
        };
        let way = place(0.3) - place(0.);
        assert!((way.length() - 0.3).abs() < 0.01, "{neck} {way}");
        assert!(
            way.normalize().angle_between(Vec3::NEG_Z) < 0.06,
            "{neck} {way}"
        );
    }
}

#[test]
fn a_square_pose_leaves_everything_where_it_was() {
    let build = pony();
    let (root, facing) = (Vec3::new(4., -7., 0.3), Quat::from_rotation_z(0.8));
    let frame = build.frame(&Pose::default(), root, facing, 1.);
    for name in ["withers", "seat", "muzzle", "bit-left", "hind-toe-right"] {
        let there = root + facing * build.rest(name).unwrap();
        assert!(build.point(&frame, name).unwrap().distance(there) < 1e-5);
        // The card has him lying in its box.
        let stored = STORED.point(build.rest(name).unwrap());
        assert!(stored.x.abs() < 1. && stored.y.abs() < 1. && (-1.0..3.).contains(&stored.z));
    }
    assert!(build.point(&frame, "horn").is_none());
}

#[test]
fn a_hoof_goes_where_it_is_put() {
    let build = pony();
    for (left, hind) in [(false, false), (true, false), (false, true), (true, true)] {
        for (i, by) in [
            Vec3::ZERO,
            Vec3::new(0.02, -0.12, 0.06),
            Vec3::new(-0.03, 0.10, 0.04),
            Vec3::new(0., -0.05, 0.25),
        ]
        .into_iter()
        .enumerate()
        {
            let mut pose = Pose::default();
            pose.bend(TRUNK, [3., 2., 0.]);
            pose.shift[TRUNK].z = -0.02;
            pose.bend(fetlock(left, hind) + 1, [10., 0., 0.]);
            if i == 3 && !hind {
                pose.bend(limb(left, false) + KNEE, [50., 0., 0.]);
            }
            let coffin = fetlock(left, hind) + 1;
            let tip = Quat::from_rotation_x(0.2 * i as f32);
            let hoof = about(build.at[coffin], tip, by);
            build.plant(&mut pose, left, hind, hoof);
            let there = build.place(&pose, coffin);
            assert!(apart(there, hoof) < 1e-3, "{left} {hind} {by}");
        }
    }
}

/// The largest gap between a hoof that carries him and the ground, and the
/// largest that one of its ends has below it.
fn gaps(build: &Build, frame: &Frame, ground: impl Fn(Vec2) -> f32) -> [f32; 2] {
    let mut out = [0_f32; 2];
    for end in ["fore-toe", "fore-heel", "hind-toe", "hind-heel"] {
        for side in ["right", "left"] {
            let p = build.point(frame, &format!("{end}-{side}")).unwrap();
            let gap = p.z - ground(p.truncate());
            out[1] = out[1].max(-gap);
            if end.starts_with("fore") {
                out[0] = out[0].max(gap);
            }
        }
    }
    out
}

#[test]
fn he_stands_on_his_hooves_whatever_the_slope() {
    let build = pony();
    let slope = |p: Vec2| 0.10 * p.x - 0.06 * p.y + 0.02 * (3. * p.x).sin();
    for (i, to) in [Vec2::X, Vec2::Y, -Vec2::X, Vec2::new(1., -1.)]
        .into_iter()
        .enumerate()
    {
        let at = Vec2::new(13., 22.);
        let spot = Spot { at, to: at + to };
        for step in 0..400 {
            let now = 0.37 * f64::from(step);
            let frame = stands(&build, spot, slope, now, i as u32);
            let [above, below] = gaps(&build, &frame, slope);
            assert!(above < 0.003 && below < 0.004, "{now} {above} {below}");
        }
    }
}

#[test]
fn nothing_about_him_jumps_and_he_does_something_all_the_time() {
    let build = pony();
    let spot = Spot {
        at: Vec2::ZERO,
        to: Vec2::X,
    };
    let at = |now| stands(&build, spot, |_| 0., now, 1);
    let mut last = at(0.);
    let (mut fastest, mut moved) = (0_f32, [0_f32; 4]);
    let first = last.clone();
    for step in 1..60 * 120 {
        let frame = at(f64::from(step) / 120.);
        for name in ["muzzle", "withers", "hind-toe-left", "hind-heel-right"] {
            let [a, b] = [&last, &frame].map(|f| build.point(f, name).unwrap());
            fastest = fastest.max(120. * a.distance(b));
        }
        let hocks = [false, true].map(|left| limb(left, true) + HOCK);
        for (far, joints) in moved
            .iter_mut()
            .zip([&[EAR][..], &[LID], &[TAIL + 5], &hocks])
        {
            for &joint in joints {
                let turn = |f: &Frame| Build::carries(f, joint).rotation;
                *far = far.max(turn(&first).angle_between(turn(&frame)));
            }
        }
        last = frame;
    }
    assert!(fastest < 0.45, "{fastest} m/s");
    assert!(moved.into_iter().all(|far| far > 0.1), "{moved:?}");
}
