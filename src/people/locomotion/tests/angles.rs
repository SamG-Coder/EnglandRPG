//! The angles of his joints over a stride, beside those of people who walk and
//! run. The values of both are in docs/engineering/gait.md.
use super::*;

/// One moment of a stride, seen from himself. Angles in degrees, lengths in
/// metres. Forward, up and to his left count as more.
pub(super) struct Moment {
    /// Share of the stride since his right heel came down.
    pub share: f32,
    /// Thigh against the upright, knee, and sole against the ground, of the
    /// right leg and then the left.
    pub thigh: [f32; 2],
    pub knee: [f32; 2],
    pub sole: [f32; 2],
    /// The lowest place of each boot above the ground.
    pub clear: [f32; 2],
    /// Turn to his left, right side down and bow, of hips, chest and head.
    pub trunk: [[f32; 3]; 3],
    /// Upper arm against the upright and bend of the elbow.
    pub arm: [f32; 2],
    pub elbow: [f32; 2],
    /// The hips above the ground, and beside and before the middle.
    pub hips: Vec3,
    /// Hip, knee, ankle, heel, ball and toe, then shoulder, elbow and hand,
    /// right and left, and hips, neck and crown, for drawings.
    points: Vec<Vec3>,
}

fn degrees(ahead: f32, up: f32) -> f32 {
    ahead.atan2(up).to_degrees()
}

fn moment(rig: &Walk, f: &Frame, at: Vec3) -> Moment {
    let h = rig.stature;
    let root = Vec3::Z * f.root.z + f.facing.unwrap().conjugate() * (f.root - at).with_z(0.);
    let point = |joint: usize, p: Vec3| root + f.joints[joint].point(p);
    let leg = |i: usize| {
        let (k, x) = (limb(i), 0.087 * side(i));
        let sole = |joint, y| point(k + joint, Vec3::new(x, y, rig.sole_z));
        [
            point(PELVIS, Vec3::new(x, 0.004, 0.876 + 0.696 * h)),
            point(k + THIGH, Vec3::new(x, -0.015, 0.482 + 0.414 * h)),
            point(k + SHIN, Vec3::new(x, 0.006, 0.069)),
            sole(FOOT, 0.069),
            sole(FOOT, -0.135),
            sole(TOE, -0.205),
        ]
    };
    let arm = |i: usize| {
        let (k, s) = (limb(i), side(i));
        [
            point(k + CLAVICLE, rig.shoulder(i)),
            point(k + ARM, Vec3::new(0.220 * s, 0.016, 1.111 + 0.674 * h)),
            point(k + FOREARM, Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h)),
        ]
    };
    let legs = [0, 1].map(leg);
    let arms = [0, 1].map(arm);
    // How far the line from a to b leans forward from hanging down.
    let hangs = |a: Vec3, b: Vec3| degrees(a.y - b.y, a.z - b.z);
    let trunk = [PELVIS, CHEST, HEAD].map(|joint| {
        let [x, z] = [Vec3::X, Vec3::Z].map(|v| f.joints[joint].rotation * v);
        [degrees(x.y, x.x), degrees(x.z, x.x), degrees(-z.y, z.z)]
    });
    let mut points = vec![];
    for i in 0..2 {
        points.extend(legs[i]);
        points.extend(arms[i]);
    }
    points.extend([
        point(PELVIS, Vec3::Z * (0.876 + 0.696 * h)),
        point(CHEST, Vec3::Z * (1.42 + 0.95 * h)),
        point(HEAD, Vec3::Z * (1.74 + h)),
    ]);
    Moment {
        share: 0.,
        thigh: legs.map(|l| hangs(l[0], l[1])),
        knee: legs.map(|l| hangs(l[0], l[1]) - hangs(l[1], l[2])),
        sole: legs.map(|l| degrees(l[4].z - l[3].z, l[3].y - l[4].y)),
        clear: legs.map(|l| l[3].z.min(l[4].z).min(l[5].z)),
        trunk,
        arm: arms.map(|a| hangs(a[0], a[1])),
        elbow: arms.map(|a| (a[1] - a[0]).angle_between(a[2] - a[1]).to_degrees()),
        hips: root,
        points,
    }
}

/// A whole stride at this speed on level ground, from one right heel to the
/// next, and how long it takes.
pub(super) fn stride(rig: &Walk, speed: f32) -> (Vec<Moment>, f32) {
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    let mut at = Vec3::ZERO;
    let mut now = vec![];
    let mut heels = vec![];
    for tick in 0..1200 {
        at.y -= speed / RATE;
        let motion = actor.step(rig, at, 1. / RATE, |_| 0.);
        if motion.landing == Some(1) {
            heels.push(tick);
        }
        now.push(moment(rig, &motion.frame, at));
    }
    let [.., from, to] = heels[..] else {
        panic!("he does not walk")
    };
    let mut one: Vec<_> = now.drain(from..to).collect();
    for (i, m) in one.iter_mut().enumerate() {
        m.share = i as f32 / (to - from) as f32;
    }
    (one, (to - from) as f32 / RATE)
}

fn stiff() -> Walk {
    let mut rig = level();
    rig.spread = 0.;
    rig
}

/// As docs/engineering/people/women.md says.
#[test]
fn a_woman_takes_quicker_steps_and_tips_her_hips_further() {
    let mut rig = stiff();
    let of = |rig: &Walk| {
        let (all, takes) = stride(rig, 1.2);
        let tips = all.iter().map(|m| m.trunk[0][1]);
        let most = tips.clone().fold(f32::MIN, f32::max);
        (takes, most - tips.fold(f32::MAX, f32::min))
    };
    let (his, tips) = of(&rig);
    rig.inset = [0.030, 0.026];
    let (hers, further) = of(&rig);
    assert!((1.03..1.07).contains(&(his / hers)), "{his} and {hers} s");
    let share = further / tips;
    assert!((1.2..1.4).contains(&share), "{tips} and {further} degrees");
}

/// The oldest woman of York is 1.54 m tall.
#[test]
fn a_very_short_woman_walks_with_her_soles_on_the_ground() {
    let mut rig = stiff();
    rig.stature = -0.192;
    rig.inset = [0.036, 0.030];
    rig.validate().unwrap();
    for speed in [0.8, 1.2, 1.6] {
        let (all, takes) = stride(&rig, speed);
        assert!((0.7..1.5).contains(&takes), "{takes} s at {speed} m/s");
        for m in &all {
            let [lower, upper] = [m.clear[0].min(m.clear[1]), m.clear[0].max(m.clear[1])];
            assert!((-0.012..0.012).contains(&lower), "{lower} m at {speed} m/s");
            assert!(upper < 0.12, "{upper} m at {speed} m/s");
            for knee in m.knee {
                assert!(
                    (-3.0..80.0).contains(&knee),
                    "{knee} degrees at {speed} m/s"
                );
            }
        }
    }
    rig.stature = -0.25;
    assert!(rig.validate().is_err());
}

#[test]
#[ignore = "prints the strides for a drawing"]
fn prints_his_strides() {
    let rig = stiff();
    for speed in [0.8, 1.25, 1.6, 1.85, 2.5, 4.] {
        let (all, takes) = stride(&rig, speed);
        println!("@ {speed} {takes}");
        for m in all {
            let mut line = vec![m.share];
            for i in 0..2 {
                line.extend([m.thigh[i], m.knee[i], m.sole[i], m.clear[i]]);
                line.extend([m.arm[i], m.elbow[i]]);
            }
            line.extend(m.trunk.as_flattened());
            line.extend(m.hips.to_array());
            line.extend(m.points.iter().flat_map(|p| p.to_array()));
            let line: Vec<_> = line.iter().map(|v| format!("{v:.4}")).collect();
            println!("= {}", line.join(" "));
        }
    }
}

/// Thigh, knee and sole of people at every tenth of a stride.
type People = [[f32; 3]; 10];
const WALK: People = [
    [24., 5., 19.],
    [21., 18., 1.],
    [12., 18., -3.],
    [1., 11., -3.],
    [-10., 6., -5.],
    [-20., 11., -27.],
    [-12., 36., -65.],
    [6., 61., -65.],
    [20., 53., -34.],
    [25., 17., 9.],
];
const RUN: People = [
    [27., 14., 19.],
    [22., 37., 1.],
    [1., 37., -15.],
    [-20., 20., -55.],
    [-21., 36., -78.],
    [-4., 73., -90.],
    [20., 97., -85.],
    [38., 90., -56.],
    [45., 57., -12.],
    [36., 20., 20.],
];

#[test]
fn he_walks_and_runs_like_people() {
    let rig = stiff();
    for (speed, people, steps, most) in [
        (1.25, WALK, 104.0..=116.0, [4., 7., 7.]),
        (1.6, WALK, 116.0..=130.0, [5., 7., 7.]),
        (4., RUN, 168.0..=184.0, [5., 10., 8.]),
    ] {
        let (all, takes) = stride(&rig, speed);
        let pace = 120. / takes;
        assert!(steps.contains(&pace), "{speed} m/s: {pace} steps a minute");
        for (k, name) in ["thigh", "knee", "sole"].into_iter().enumerate() {
            let sum: f32 = (0..10)
                .map(|i| {
                    let m = &all[(i * all.len() + 5) / 10];
                    ([m.thigh[0], m.knee[0], m.sole[0]][k] - people[i][k]).powi(2)
                })
                .sum();
            let off = (sum / 10.).sqrt();
            assert!(off < most[k], "{speed} m/s: {name} off by {off} degrees");
        }
        let n = all.len();
        for i in 0..n {
            let at = |j: usize| &all[(i + j) % n];
            let folds = |j: usize| (at(j + 1).knee[0] - at(j).knee[0]) * RATE;
            let jolt = folds(1) - folds(0);
            assert!(
                jolt.abs() < 900.,
                "{speed} m/s: a jolt of {jolt} at {}",
                at(0).share
            );
            let m = at(0);
            assert!(m.knee[0] > 3., "{speed} m/s: a stiff knee at {}", m.share);
            assert!(m.clear[0] > -0.002, "{speed} m/s: a boot in the ground");
            if (0.70..0.90).contains(&m.share) {
                assert!(
                    m.clear[0] > 0.008,
                    "{speed} m/s: he stumbles at {}",
                    m.share
                );
            }
        }
    }
}

/// How far each boot that stands is turned against the hips.
fn twist(m: &Moment) -> [f32; 2] {
    [0, 1].map(|i| {
        let [ball, toe] = [m.points[9 * i + 4], m.points[9 * i + 5]];
        let turned = degrees(toe.x - ball.x, ball.y - toe.y);
        if m.clear[i] < 0.0015 { turned } else { 0. }
    })
}

#[test]
fn he_keeps_his_feet_under_him_wherever_he_is_sent() {
    let rig = stiff();
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    actor.regard(None);
    let mut at = Vec3::ZERO;
    let mut now = Vec2::ZERO;
    // Another way every half second, any of them, and now and then a rest.
    for tick in 0..120 * 90u32 {
        let k = tick / 57;
        let way = Vec2::from_angle(k as f32 * 2.399);
        let speed = [1.6, 4., 0., 1.6, 4., 1.25, 4.][k as usize % 7];
        actor.head((speed > 0.).then_some(way));
        // He goes where he faces and hardly at all while he turns.
        let facing = actor.facing();
        let goal = facing * speed * facing.dot(way).max(0.08);
        now = now.move_towards(goal, 6. / RATE);
        at += (now / RATE).extend(0.);
        let motion = actor.step(&rig, at, 1. / RATE, |_| 0.);
        let m = moment(&rig, &motion.frame, at);
        let seconds = tick as f32 / RATE;
        let low = m.hips.z;
        assert!(low > -0.20, "{seconds} s: he sinks to {low}");
        assert!(m.clear.iter().all(|c| *c > -0.004), "{seconds} s");
        for turned in twist(&m) {
            assert!(turned.abs() < 65., "{seconds} s: {turned} over a boot");
        }
    }
}
