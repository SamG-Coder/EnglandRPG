//! Single measured blows. One man swings once in a given direction from a
//! given distance and the other stands in his guard.
use super::*;

pub(super) struct Blow {
    pub degrees: f32,
    pub gap: f32,
    /// Seconds from first touch until no part of the blade is left inside.
    pub lodged: f32,
    pub buried: f32,
    pub report: serde_json::Value,
}

/// One stroke at the other man.
#[derive(Clone, Copy)]
pub(super) struct Try {
    pub degrees: f32,
    /// Where he stands as the arm is drawn back. He may still step away.
    pub gap: f32,
    /// How long to watch from the start.
    pub seconds: f32,
    /// An alert man sees every stroke coming and the other never does.
    pub alert: bool,
    /// Steps before the pull, and how many that takes.
    pub wait: usize,
    pub pull: usize,
    /// Counts of the mouse in all.
    pub far: f32,
    /// How much of his strength hunger and tiredness have left him.
    pub vigour: f32,
    /// The other man has no sword and holds his fists up.
    pub bare: bool,
}

impl Try {
    /// A quick cut that nobody sees coming.
    pub fn quick(degrees: f32, gap: f32) -> Self {
        Self {
            degrees,
            gap,
            seconds: 1.7,
            alert: false,
            wait: 0,
            pull: 40,
            far: 140.,
            vigour: 1.,
            bare: false,
        }
    }

    /// The same with all he has.
    pub fn full(degrees: f32, gap: f32) -> Self {
        Self {
            seconds: 2.1,
            pull: 80,
            far: 520.,
            ..Self::quick(degrees, gap)
        }
    }
}

/// Strike once and see what comes of it.
pub(super) fn swing(duel: &mut Duel, floor: &Footing, stroke: Try) -> Blow {
    let Try {
        degrees,
        gap,
        seconds,
        alert,
        wait,
        pull,
        far,
        vigour,
        bare,
    } = stroke;
    let feet = Vec3::NEG_Y * (2.02 - gap);
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, floor).unwrap();
    duel.rival.skill = if alert { 9. } else { 0. };
    duel.feel(vigour);
    duel.fighters[1].bare = bare;
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let (mut lodged, mut buried) = (0., 0f32);
    for (i, dt) in [0.]
        .into_iter()
        .chain([STEP].into_iter().cycle())
        .take(wait + (seconds * RATE as f32) as usize)
        .enumerate()
    {
        if i == wait + 24 {
            duel.press(true);
        }
        if (wait + 24..wait + 24 + pull).contains(&i) {
            duel.drag(Vec2::from_angle(degrees.to_radians()) * (-far / pull as f32));
        }
        if i == wait + 24 + pull {
            duel.press(false);
        }
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, dt);
        let deep = duel.fighters[0].touch[1].buried();
        buried = buried.max(deep);
        if deep > 0. {
            lodged += dt;
        }
    }
    Blow {
        degrees,
        gap,
        lodged,
        buried,
        report: duel.report(),
    }
}

/// From every side and three distances.
fn all_round(stroke: fn(f32, f32) -> Try) -> Vec<Try> {
    (0..24)
        .flat_map(|d| [0.85, 1.0, 1.15].map(|gap| stroke(d as f32 * 15., gap)))
        .collect()
}

/// Each on its own, by the same man.
fn all(strokes: &[Try]) -> Vec<Blow> {
    std::thread::scope(|s| {
        let threads: Vec<_> = strokes
            .chunks(strokes.len().div_ceil(6))
            .map(|strokes| {
                s.spawn(move || {
                    let (mut duel, floor) = fitted();
                    (strokes.iter())
                        .map(|&stroke| swing(&mut duel, &floor, stroke))
                        .collect::<Vec<_>>()
                })
            })
            .collect();
        (threads.into_iter())
            .flat_map(|t| t.join().unwrap())
            .collect()
    })
}

/// What a swing with all he has does to a man who does not see it coming,
/// and to one who raises his guard against it.
#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_full_swings_hit_harder() {
    let mut most = vec![];
    for (name, stroke) in [
        ("quick", Try::quick as fn(f32, f32) -> Try),
        ("full", Try::full),
    ] {
        for alert in [false, true] {
            let strokes: Vec<Try> = (all_round(stroke).into_iter())
                .map(|stroke| Try { alert, ..stroke })
                .collect();
            let rows = all(&strokes);
            let count = |kind: &str, who: &str, man: u64| {
                let there = |b: &&Blow| {
                    let events = b.report["events"].as_array().unwrap();
                    let his = |e: &serde_json::Value| who.is_empty() || e[who] == man;
                    events.iter().any(|e| e["kind"] == kind && his(e))
                };
                rows.iter().filter(there).count()
            };
            let hurt = [
                count("contact", "target", 1),
                count("parry", "", 0),
                count("broken", "target", 1),
                count("severed", "target", 1),
                count("release", "by", 1),
                count("down", "who", 1),
                count("release", "by", 0),
                count("down", "who", 0),
            ];
            println!(
                "{name:5} at {}: {} struck, {} parried, {} broken, {} off, {} disarmed, {} fell | \
                 he lost his own sword {} times and fell {}",
                if alert {
                    "a raised guard"
                } else {
                    "an open man"
                },
                hurt[0],
                hurt[1],
                hurt[2],
                hurt[3],
                hurt[4],
                hurt[5],
                hurt[6],
                hurt[7]
            );
            most.push(hurt);
        }
    }
    let (quick, full) = (most[0], most[2]);
    assert!(
        full[2] + full[3] > quick[2] + quick[3] + 5,
        "{quick:?} {full:?}"
    );
}

#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_blows() {
    let start = std::time::Instant::now();
    let rows = all(&all_round(Try::quick));
    let mut out = String::new();
    for b in &rows {
        let r = &b.report;
        let hit = r["events"]
            .as_array()
            .unwrap()
            .iter()
            .find(|e| e["kind"] == "contact" && e["by"] == 0);
        let cut = r["actors"][1]["cuts"].get(0);
        out += &serde_json::json!({"degrees":b.degrees,"gap":b.gap,"lodged":b.lodged,"buried":b.buried,"report":r}).to_string();
        out.push('\n');
        let (Some(hit), Some(cut)) = (hit, cut) else {
            continue;
        };
        let f = |v: &serde_json::Value| v.as_f64().unwrap();
        let speed =
            Vec3::from_array(serde_json::from_value(hit["velocity"].clone()).unwrap()).length();
        let cm2 = |k: &str| f(&cut["area"][k]) * 1e4;
        if env::var_os("BLOWS_VERBOSE").is_some() {
            println!(
                "{:4} {:.2}  joint {:2} at {:.2} {:4.1} m/s {:4.1} J  open {:4.1} deep {:4.1} cm | cm2 cloth {:3.0} skin {:3.0} muscle {:3.0} vessel {:4.1} organ {:3.0} bone {:4.1} | {:3.0} ms, lodged {:.2} s up to {:4.1} cm | shock {:.2} flow {:.3} {}",
                b.degrees,
                b.gap,
                cut["joint"],
                f(&hit["blade_fraction"]),
                speed,
                f(&hit["joules"]),
                f(&cut["length"]) * 100.,
                f(&cut["depth"]) * 100.,
                cm2("cloth"),
                cm2("skin"),
                cm2("muscle"),
                cm2("vessels"),
                cm2("organs"),
                cm2("bone"),
                f(&hit["seconds"]) * 1000.,
                b.lodged,
                b.buried * 100.,
                f(&r["actors"][1]["shock"]),
                f(&r["actors"][1]["rate"]),
                r["actors"][1]["state"].as_str().unwrap()
            );
        }
    }
    if let Some(dir) = env::var_os("ENGLANDRPG_ARM_DUMP") {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(PathBuf::from(dir).join("blows.ndjson"), out).unwrap();
    }
    println!(
        "{} blows in {:.1} s",
        rows.len(),
        start.elapsed().as_secs_f32()
    );
}

/// A guard raised in time has to meet the cut, whichever way it comes.
#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_parries() {
    // They sway while they stand, so every cut comes at three moments.
    let jobs: Vec<Try> = (0..24)
        .flat_map(|d| [0.95, 1.05, 1.15].map(|gap| Try::quick(d as f32 * 15., gap)))
        .flat_map(|stroke| {
            [0, 130, 260].map(|wait| Try {
                seconds: 1.35,
                alert: true,
                wait,
                ..stroke
            })
        })
        .collect();
    let rows = all(&jobs);
    let mut total = [0; 4];
    for b in &rows {
        let events = b.report["events"].as_array().unwrap();
        let find = |kind: &str| events.iter().find(|e| e["kind"] == kind && e["by"] != 1);
        let (parry, hit) = (find("parry"), find("contact"));
        let joules = hit.map_or(0., |h| h["joules"].as_f64().unwrap());
        let word = match (parry, hit) {
            (Some(_), None) => "parried",
            (Some(_), Some(_)) => "parried, then struck",
            (None, Some(_)) => "struck",
            _ => "missed",
        };
        total[["parried", "parried, then struck", "struck", "missed"]
            .iter()
            .position(|w| *w == word)
            .unwrap()] += 1;
        if b.gap == 1.05 {
            println!("{:4} {word:22} {joules:4.1} J", b.degrees);
        }
    }
    println!("parried, parried then struck, struck, missed {total:?}");
    assert!(total[0] >= 140, "the guard let too much through");
}

/// Whatever he strikes at, and however hungry he is, his own blow does not
/// take the sword out of his hand.
#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_he_keeps_his_own_sword() {
    let mut all_lost = 0;
    for (name, stroke) in [
        ("quick", Try::quick as fn(f32, f32) -> Try),
        ("full", Try::full),
    ] {
        for vigour in [1., 0.8, 0.64] {
            for bare in [false, true] {
                let strokes: Vec<Try> = (all_round(stroke).into_iter())
                    .map(|stroke| Try {
                        vigour,
                        bare,
                        ..stroke
                    })
                    .collect();
                let rows = all(&strokes);
                let mut lost = vec![];
                let mut struck = 0;
                for b in &rows {
                    let events = b.report["events"].as_array().unwrap();
                    struck += usize::from(
                        events
                            .iter()
                            .any(|e| e["kind"] == "contact" && e["by"] == 0),
                    );
                    if let Some(e) = events
                        .iter()
                        .find(|e| e["kind"] == "release" && e["by"] == 0)
                    {
                        lost.push(format!("{}/{} at {}", b.degrees, b.gap, e["time"]));
                    }
                }
                println!(
                    "{name} vigour {vigour} bare {bare}: {struck} struck, {} lost {lost:?}",
                    lost.len()
                );
                all_lost += lost.len();
            }
        }
    }
    assert!(all_lost < 4, "he lost his sword {all_lost} times");
}

/// He strikes at a man who is out of his reach, one stroke right after the
/// other, until he is out of breath. Neither that nor hunger takes the sword
/// out of his hand.
#[test]
#[ignore = "many strokes by the two fitted residents"]
fn fitted_he_keeps_his_sword_through_many_strokes() {
    let mut jobs = vec![];
    for man in 0..2 {
        for vigour in [1., 0.8, 0.64] {
            for every in [54, 74, 96] {
                for first in 0..4 {
                    jobs.push((man, vigour, every, first));
                }
            }
        }
    }
    let one = |(man, vigour, every, first): (usize, f32, usize, usize)| {
        let (mut duel, floor) = fitted();
        if man == 1 {
            duel.fighters.swap(0, 1);
        }
        let eye = Vec3::Z * EYE;
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        duel.rival.skill = 0.;
        duel.feel(vigour);
        duel.fighters[1].plea = Some(Default::default());
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        gait.face(Vec2::NEG_Y);
        let mut lost = None;
        let mut tilt: f32 = 0.;
        for i in 0..16 * every {
            let dt = if i == 0 { 0. } else { STEP };
            duel.look(Vec3::new(0., -1., -0.2).normalize());
            match i.checked_sub(20 + 6 * first).map(|i| i % every) {
                Some(0) => duel.press(true),
                Some(8) => duel.press(false),
                _ => {}
            }
            gait.lunge(duel.lunges());
            let walk = duel.fighters[0].walk.clone();
            let frame = gait.step(&walk, Vec3::ZERO, dt, |_| 0.).frame;
            duel.step(&floor, frame, eye, dt);
            let him = &duel.fighters[0];
            tilt = tilt.max(him.sword.gauge.angle_deg);
            if lost.is_none() && !him.sword.held() {
                lost = Some((him.swings, i as f32 * STEP));
            }
        }
        let him = &duel.fighters[0];
        (him.swings, lost, him.stroke.fatigue, tilt)
    };
    let rows: Vec<_> = std::thread::scope(|s| {
        let threads: Vec<_> = (jobs.chunks(jobs.len().div_ceil(6)))
            .map(|jobs| {
                s.spawn(move || jobs.iter().map(|&job| (job, one(job))).collect::<Vec<_>>())
            })
            .collect();
        (threads.into_iter())
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    let mut bad = 0;
    for ((man, vigour, every, first), (swings, lost, fatigue, tilt)) in rows {
        if let Some((n, at)) = lost {
            println!(
                "man {man} vigour {vigour} every {every} from {first}: lost in stroke {n} after {at:.2} s"
            );
            bad += 1;
        } else if first == 0 {
            println!(
                "man {man} vigour {vigour} every {every}: {swings} strokes, tired {fatigue:.2}, handle turned {tilt:.0} degrees"
            );
        }
    }
    assert!(bad == 0, "he lost his sword {bad} times");
}
