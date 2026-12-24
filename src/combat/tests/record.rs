//! Writes down how a man moves through some strokes, step by step, so that
//! they can be compared with measured movements.
use super::*;
use std::io::BufWriter;

enum Do {
    Press(bool),
    Pull(Vec2),
    Guard(bool),
}

struct Take {
    name: &'static str,
    /// How far away the other man stands, and how the player walks towards
    /// him, in metres a second.
    apart: f32,
    pace: f32,
    seconds: f32,
    acts: Vec<(usize, Do)>,
}

fn click(at: usize) -> Vec<(usize, Do)> {
    vec![(at, Do::Press(true)), (at + 8, Do::Press(false))]
}

fn pull(at: usize, steps: usize, way: Vec2) -> Vec<(usize, Do)> {
    let by = way / steps as f32;
    let pulls = (at..at + steps).map(|i| (i, Do::Pull(by)));
    let ends = [(at, Do::Press(true)), (at + steps, Do::Press(false))];
    ends.into_iter().chain(pulls).collect()
}

fn takes() -> Vec<Take> {
    let take = |name, apart, pace, seconds, acts| Take {
        name,
        apart,
        pace,
        seconds,
        acts,
    };
    let four = |every: usize| (0..4).flat_map(|k| click(120 + k * every)).collect();
    let guard = |from, to| vec![(from, Do::Guard(true)), (to, Do::Guard(false))];
    vec![
        take("click", 6., 0., 3.5, click(120)),
        take("clicks", 6., 0., 6., four(74)),
        take("held", 6., 0., 4., pull(120, 90, Vec2::ZERO)),
        take("right", 6., 0., 3.5, pull(120, 30, Vec2::new(160., 0.))),
        take("left", 6., 0., 3.5, pull(120, 30, Vec2::new(-140., 40.))),
        take("over", 6., 0., 3.5, pull(120, 30, Vec2::new(0., 180.))),
        take("full", 6., 0., 4., pull(120, 66, Vec2::new(60., 460.))),
        take("walking", 6., 1.4, 3., click(160)),
        take("running", 7., 3.6, 2.2, click(110)),
        take("guard", 6., 0., 3.5, guard(120, 260)),
        take("hits", 1.75, 0., 5., four(74)),
    ]
}

/// The player goes through it and shows himself after every step.
fn go(take: &Take, (mut duel, floor): (Duel, Footing), mut seen: impl FnMut(&Duel)) {
    duel.skill(0.);
    let mut eye = Vec3::Z * EYE;
    duel.agree(Some(Truce {
        eye: Vec3::new(0., -take.apart, EYE),
        look: Vec2::Y,
        armed: [true; 2],
        free: true,
    }));
    duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
    duel.begin(true);
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    for i in 0..(take.seconds / STEP) as usize {
        let dt = if i == 0 { 0. } else { STEP };
        for (_, act) in take.acts.iter().filter(|(at, _)| *at == i) {
            match act {
                Do::Press(down) => duel.press(*down),
                Do::Pull(by) => _ = duel.drag(*by),
                Do::Guard(on) => duel.cover(*on),
            }
        }
        let look = Vec3::new(0., -1., -0.2).normalize();
        duel.look(look);
        // He sets off after a second.
        let pace = if i > 100 { take.pace } else { 0. };
        let way = Vec3::NEG_Y * pace * dt;
        eye = duel.constrain(&floor, eye, eye + way, dt);
        gait.face(duel.front(eye, look).truncate());
        let walk = duel.fighters[0].walk.clone();
        let frame = gait.step(&walk, eye - Vec3::Z * EYE, dt, |_| 0.).frame;
        duel.step(&floor, frame, eye, dt);
        seen(&duel);
    }
}

/// Somebody strikes twice with all his strength. First the mouse goes down
/// meanwhile, then to the left. Every step of that.
pub(crate) fn two_swings(walk: &Arc<Walk>) -> Vec<Frame> {
    let mut acts = pull(120, 90, Vec2::new(0., -520.));
    acts.extend(pull(336, 90, Vec2::new(-520., 0.)));
    let take = Take {
        name: "two",
        apart: 6.,
        pace: 0.,
        seconds: 4.6,
        acts,
    };
    let man = || Fighter::new(walk.clone(), anatomy::tests::mannequin(walk));
    let mut all = vec![];
    go(&take, stage([man(), man()]), |duel| {
        all.extend(duel.fighters[0].last.clone());
    });
    all
}

#[test]
#[ignore = "writes the poses of some strokes to out/checks/strokes"]
fn record_strokes() {
    let folder = PathBuf::from("out/checks/strokes");
    std::fs::create_dir_all(&folder).unwrap();
    std::thread::scope(|s| {
        for take in takes() {
            let path = folder.join(format!("{}.jsonl", take.name));
            s.spawn(move || {
                let mut file = BufWriter::new(File::create(path).unwrap());
                go(&take, mannequins(), |duel| {
                    duel.export_poses(&mut file).unwrap();
                });
            });
        }
    });
}
