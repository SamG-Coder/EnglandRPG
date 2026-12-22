use super::*;
use crate::people::tests::level;

/// Proportions of the two fitted men on level ground.
fn men() -> [Walk; 2] {
    [(0.014_608_151, 0.054_978), (-0.035_391_85, 0.097_738)].map(|(height, spread)| {
        let mut walk = level(height);
        walk.spread = spread;
        walk
    })
}

#[test]
fn wander_is_bounded_and_never_jerks() {
    for n in men().map(|w| Nature::of(&w)) {
        let dt = 0.01;
        for k in 0..30_000 {
            let [a, b, c] = [-1, 0, 1].map(|i| n.wander(SWAY, f64::from(k + i) * dt));
            assert!(b.abs() <= 1.);
            let bend = (a - 2. * b + c) / (dt * dt) as f32;
            assert!(bend.abs() < 4.1, "corner of {bend} at {k}");
        }
    }
}

#[test]
fn habits_follow_each_other_without_a_rhythm() {
    let n = Nature::of(&men()[0]);
    for habit in [WEIGHT, FIDGET] {
        let mut starts: Vec<f64> = vec![];
        let mut last = i64::MIN;
        for tick in 0..36_000 {
            let t = f64::from(tick) / 60.;
            let (k, since) = n.latest(habit, t);
            assert!(since >= 0. && k >= last);
            if k > last {
                starts.push(t - f64::from(since));
            }
            last = k;
        }
        let gaps: Vec<f64> = starts.windows(2).map(|w| w[1] - w[0]).collect();
        let mean = gaps.iter().sum::<f64>() / gaps.len() as f64;
        assert!((mean / habit.mean - 1.).abs() < 0.1);
        let [low, high] = gaps
            .iter()
            .fold([f64::MAX, 0.], |[a, b], &g| [a.min(g), b.max(g)]);
        assert!(high > 2. * low, "{low} to {high} seconds is a rhythm");
    }
}

#[test]
fn breath_and_fatigue_do_not_depend_on_how_time_is_cut_up() {
    let run = |parts: usize| {
        let mut v = Vital::default();
        for (work, idle, seconds) in [(0.9, false, 6.), (0., true, 9.), (0.2, false, 2.)] {
            for _ in 0..parts {
                v.advance(work, idle, [13., 38.], seconds / parts as f32);
            }
        }
        v
    };
    let whole = run(1);
    assert!(whole.exertion > 0.1 && whole.breath > 3.);
    for parts in [7, 60, 1440] {
        let v = run(parts);
        assert!((v.exertion - whole.exertion).abs() < 1e-4);
        assert!((v.breath - whole.breath).abs() < 1e-3);
        assert!((v.ease - whole.ease).abs() < 1e-3);
    }
}

#[test]
fn any_moment_can_be_asked_for_first() {
    for walk in men() {
        let times: Vec<f32> = (0..400).map(|i| i as f32 * 0.0731).collect();
        let forward: Vec<_> = times.iter().map(|&t| walk.sample(t).joints).collect();
        for (k, &t) in times.iter().enumerate().rev() {
            assert_eq!(walk.sample(t).joints, forward[k]);
        }
    }
}

#[test]
fn a_still_shows_two_different_men_with_open_eyes() {
    let [a, b] = men().map(|w| w.sample(0.));
    let hips = |f: &crate::people::Frame| (f.joints[PELVIS].rotation * Vec3::X).z;
    assert!(hips(&a) * hips(&b) < 0., "both rest on the same leg");
    assert!(hips(&a).abs().min(hips(&b).abs()) > 0.02);
    for f in [a, b] {
        for i in 0..2 {
            let ray = f.joints[HEAD].rotation.conjugate() * f.joints[EYE + i].rotation;
            assert!(ray.angle_between(Quat::IDENTITY) < 0.1);
            let lid = f.joints[HEAD].rotation.conjugate() * f.joints[LID + i].rotation;
            assert!(lid.angle_between(Quat::IDENTITY) < 0.06, "blinking");
        }
        // Where each hand hangs, mirrored, and how far its fingers close.
        let [right, left] = [0, 1].map(|i| {
            let k = limb(i) + HAND;
            let palm = f.joints[k].point(Vec3::new(0.232 * side(i), -0.037, 0.745));
            let turn = |d| {
                let tip = f.joints[finger(i, d) + 2].rotation;
                f.joints[k].rotation.angle_between(tip)
            };
            let bend = [0, 1, 2, 3].map(turn).iter().sum::<f32>() / 4.;
            (palm * Vec3::new(side(i), 1., 1.), bend)
        });
        let apart = right.0.distance(left.0);
        assert!(apart > 0.03, "arms alike, {apart}");
        let unlike = (right.1 - left.1).abs();
        assert!(unlike > 0.08, "hands alike, {unlike}");
    }
}

#[test]
fn he_blinks_like_a_person() {
    for walk in men() {
        let mut shut = false;
        let mut blinks = 0;
        let mut closed = 0;
        for tick in 0..120 * 60 {
            let f = walk.sample(6. + tick as f32 / 120.);
            let turn = f.joints[HEAD].rotation.conjugate() * f.joints[LID].rotation;
            let now = turn.angle_between(Quat::IDENTITY) > 0.45;
            blinks += usize::from(now && !shut);
            closed += usize::from(now);
            shut = now;
        }
        // Ten to thirty a minute, each over in a fifth of a second.
        assert!((10..=30).contains(&blinks), "{blinks} blinks in a minute");
        assert!(closed < 24 * blinks);
    }
}

#[test]
fn the_belly_goes_out_with_a_breath_and_never_owns_the_skin() {
    use crate::people::{Region, weights};
    let walk = &men()[0];
    let pose = |air: f32| {
        let mut j = [Rigid::ID; JOINTS];
        walk.inhale(&mut j, air);
        j.map(Rigid::dual)
    };
    let [out, calm, blown] = [0., 1., 3.2].map(pose);
    let at = |p: Vec3, j: &_| weights(p, walk, Region::Body, None).resolve(j).point(p);
    let belly = Vec3::new(0.02, -0.11, 1.15);
    let give = |j| at(belly, j).distance(at(belly, &out));
    assert!((0.003..0.007).contains(&give(&calm)), "{}", give(&calm));
    assert!((0.009..0.022).contains(&give(&blown)), "{}", give(&blown));
    let back = Vec3::new(0.02, 0.09, 1.10);
    assert!(at(back, &calm).distance(at(back, &out)) < 0.002);
    for k in 0..40 * 24 {
        let (level, x) = (k / 24, k % 24);
        let p = Vec3::new(0.008 * x as f32, -0.12, 0.93 + 0.01 * level as f32);
        assert_ne!(weights(p, walk, Region::Body, None).dominant(), BREATH);
    }
}
