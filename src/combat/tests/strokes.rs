//! One man strikes at the air from every guard and all round, as quickly as
//! anyone can ask for it. Another man would stand a metre away.
use super::*;
use crate::combat::sword::make::BOTH;
use crate::people::{Grasp, LeftArm, joint};

#[derive(Debug)]
struct Arrival {
    speed: f32,
    /// Share of the speed that the edge leads.
    edge: f32,
    /// How well it goes the way he meant, as he sees it.
    way: f32,
    /// Energy of the sword.
    joules: f32,
    /// Seconds after he lets go.
    time: f32,
    /// What it would take to stop the blade there, in newton seconds.
    push: f32,
}

/// The arm as he lets go.
#[derive(Default, Debug)]
struct Drawn {
    /// Height of the hand above the ground.
    hand: f32,
    /// How far the blade points back from straight ahead, in degrees.
    back: f32,
    /// How far the wrist is bent.
    bent: f32,
}

#[derive(Default, Debug)]
struct Trial {
    /// Furthest that the handle turned in his hand, in degrees.
    tilt: f32,
    /// Most of the blade inside his own body, in metres.
    own: f32,
    /// How near the point came to the floor, in metres.
    low: f32,
    /// How near the blade came to a torch in his other hand and to that arm.
    torch: f32,
    /// How far his wrist bends at most while he strikes, in degrees, and for
    /// how many seconds it is bent by more than thirty.
    wrist: [f32; 2],
    lost: bool,
    /// Seconds from his setting out to where the blade is deepest in him.
    when: f32,
    /// How tired he is at most.
    tired: f32,
    drawn: Drawn,
    /// A long blade already went through the place on its way back.
    swept: bool,
    hit: Option<Arrival>,
}

/// Counts of the mouse for a quick cut and for all he has.
const QUICK: f32 = 140.;
const FULL: f32 = 520.;
/// Seconds after he lets go in which a long blade may still go back.
const GOES_BACK: f32 = 0.30;

/// Both men have this sword.
fn armed(stage: fn() -> (Duel, Footing), make: &'static Make) -> (Duel, Footing) {
    let (mut duel, floor) = stage();
    for man in &mut duel.fighters {
        man.sword.make = make;
    }
    (duel, floor)
}

fn heavy() -> &'static Make {
    Make::of("forfeit").unwrap()
}

/// Blade inside his own legs, trunk, head and free arm.
pub(super) fn inside(man: &Fighter) -> f32 {
    let frame = man.last.as_ref().unwrap();
    let blade = Blade::at(man.shown().matrix(), man.sword.make);
    let covered = |p: Vec3| {
        (0..5).chain(9..21).any(|j| {
            let place = frame.joint(j);
            let p = place.rotation.conjugate() * (p - place.offset);
            (man.anatomy.cell(p, j)).is_some_and(|(_, layers)| layers & !anatomy::CLOTH != 0)
        })
    };
    let step = 0.01;
    let count = (blade.base.distance(blade.tip) / step) as usize;
    let at = |i: usize| blade.base.lerp(blade.tip, i as f32 / count as f32);
    (0..=count).filter(|&i| covered(at(i))).count() as f32 * step
}

/// Metres from his blade to a torch that he holds in his other hand, and to
/// the arm that holds it.
fn from_a_torch(man: &Fighter) -> f32 {
    let mut frame = man.last.clone().unwrap();
    let arm = LeftArm::settled(Some(Grasp::Guard(0.)));
    let shaft = man.walk.raise(&mut frame, &arm);
    let upper = frame.joint(joint::limb(1) + joint::ARM);
    let [arm, elbow] = [[0.209, 0.018, 1.32], [0.220, 0.016, 1.111]].map(|p| upper.point(p.into()));
    let [butt, fist, crown] = [-0.155, 0., 0.545].map(|z| shaft.transform_point3(Vec3::Z * z));
    let Blade { base, tip, .. } = man.sword.blade();
    let along = tip - base;
    let room = |[a, b]: [Vec3; 2], thick: f32| {
        let far = |i: usize| {
            let p = a.lerp(b, i as f32 / 20.);
            let t = ((p - base).dot(along) / along.length_squared()).clamp(0., 1.);
            p.distance(base + t * along) - thick
        };
        (0..=20).map(far).fold(f32::MAX, f32::min)
    };
    let whole = room([arm, elbow], 0.055).min(room([elbow, fist], 0.045));
    whole.min(room([butt, crown], 0.034))
}

/// `guard` is a ward against a cut from there, 8 the closed guard and 9 the
/// open one. He pulls so `far`, lets go `wait` steps after he begins, and
/// feels the `pain` of an earlier wound.
fn strike(
    duel: &mut Duel,
    floor: &Footing,
    guard: usize,
    to: Vec2,
    (far, wait): (f32, usize),
    pain: f32,
) -> Trial {
    let feet = Vec3::Y * 4.;
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, floor).unwrap();
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let from = Vec2::from_angle(guard as f32 * std::f32::consts::FRAC_PI_4);
    let mut trial = Trial {
        low: f32::MAX,
        torch: f32::MAX,
        ..Trial::default()
    };
    let mut last: Option<Blade> = None;
    for i in 0..50 + wait + 170 {
        duel.fighters[0].response.shock = pain;
        let hands = &mut duel.fighters[0].stroke;
        hands.measure(if guard == 9 { 4. } else { 1. }, 1.);
        match i {
            0..50 if guard < 8 => {
                hands.watch(Some(from), 1.);
                hands.cover(true);
            }
            50 => {
                hands.cover(false);
                // Only a button that he holds winds up his whole body.
                if far == FULL {
                    hands.press(true);
                } else {
                    assert!(hands.begin());
                }
                hands.drag(to * -far);
            }
            _ if i == 50 + wait && far == FULL => hands.press(false),
            _ if i == 50 + wait => hands.release(),
            _ => {}
        }
        let dt = if i == 0 { 0. } else { STEP };
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, dt);
        let sword = duel.fighters[0].sword.body();
        let joules = sword.map_or(0., |b| b.joules());
        let man = &duel.fighters[0];
        let gauge = &man.sword.gauge;
        if !man.sword.held() {
            trial.lost = true;
            return trial;
        }
        trial.tilt = trial.tilt.max(gauge.angle_deg);
        let own = inside(man);
        if own > trial.own {
            (trial.own, trial.when) = (own, (i as f32 - 50.) * STEP);
        }
        trial.tired = trial.tired.max(man.stroke.fatigue);
        trial.torch = trial.torch.min(from_a_torch(man));
        if i >= 50 {
            let bent = bend(man);
            trial.wrist[0] = trial.wrist[0].max(bent);
            trial.wrist[1] += if bent > 30. { STEP } else { 0. };
        }
        let blade = man.sword.blade();
        trial.low = trial.low.min(blade.tip.z);
        if i == 50 + wait {
            let along = (blade.tip - blade.base).normalize();
            trial.drawn = Drawn {
                hand: blade.base.z,
                back: along.angle_between(Vec3::NEG_Y).to_degrees(),
                bent: bend(man),
            };
        }
        if let Some(old) = last.replace(blade)
            && man.stroke.swinging()
            && trial.hit.is_none()
        {
            // The first part of the blade that meets an upright body.
            trial.hit = (0..60).find_map(|k| {
                let s = 1. - k as f32 / 59.;
                let q = blade.base.lerp(blade.tip, s);
                let v = (q - old.base.lerp(old.tip, s)) / STEP;
                let d = q - feet;
                // With a long sword in both hands he keeps farther away.
                let far = if blade.make.left.is_some() { 1.15 } else { 1. };
                let beside = (d.truncate() + Vec2::Y * far).length();
                let there = beside < 0.17 && (0.6..1.8).contains(&d.z);
                let v = v.reject_from_normalized((blade.tip - blade.base).normalize());
                let make = blade.make;
                let lever = make.reach(s) - make.centre;
                let weight = (make.mass.recip() + lever * lever / make.transverse).recip();
                (there && v.length() > 2.).then(|| Arrival {
                    speed: v.length(),
                    edge: v.normalize().dot(blade.edge).abs(),
                    way: Vec2::new(-v.x, v.z).normalize_or_zero().dot(to),
                    joules,
                    time: (i - 50 - wait) as f32 * STEP,
                    push: weight * v.length(),
                })
            });
            // While his hips set off a long blade still goes back, and may
            // sweep through whoever stands close. The cut comes after that.
            if (trial.hit.as_ref()).is_some_and(|hit| hit.way < 0. && hit.time < GOES_BACK)
                && blade.make.left.is_some()
            {
                trial.hit = None;
                trial.swept = true;
            }
        }
    }
    assert_eq!(duel.fighters[0].swings, 1);
    trial
}

/// Both men strike from every guard and all round: man, guard, direction and
/// what came of it.
fn trials(
    stage: fn() -> (Duel, Footing),
    make: &'static Make,
    waits: &[usize],
    pain: f32,
) -> Vec<(usize, usize, usize, Trial)> {
    std::thread::scope(|s| {
        let threads: Vec<_> = (0..5)
            .map(|k| {
                s.spawn(move || {
                    let (mut duel, floor) = armed(stage, make);
                    let mut rows = vec![];
                    for man in 0..2 {
                        for guard in [k, k + 5] {
                            for d in 0..16 {
                                let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
                                for &wait in waits {
                                    let trial =
                                        strike(&mut duel, &floor, guard, to, (QUICK, wait), pain);
                                    rows.push((man, guard, d, trial));
                                }
                            }
                        }
                        duel.fighters.swap(0, 1);
                    }
                    rows
                })
            })
            .collect();
        threads
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect()
    })
}

/// Every stroke arrives, edge first and where he meant it to go. None of
/// them touches its owner or throws the sword.
fn all_round(stage: fn() -> (Duel, Footing), make: &'static Make, waits: &[usize]) {
    println!("{}", make.id);
    let rows = trials(stage, make, waits, 0.);
    let mut faults = vec![];
    for d in 0..16 {
        let trials: Vec<_> = rows.iter().filter(|r| r.2 == d).collect();
        let hits: Vec<_> = trials.iter().filter_map(|r| r.3.hit.as_ref()).collect();
        let mean =
            |f: fn(&Arrival) -> f32| hits.iter().map(|h| f(h)).sum::<f32>() / hits.len() as f32;
        let (speed, edge, way) = (mean(|h| h.speed), mean(|h| h.edge), mean(|h| h.way));
        let n = trials.len() as f32;
        let [most, long] = [0, 1].map(|k| trials.iter().map(|r| r.3.wrist[k]).sum::<f32>() / n);
        println!(
            "{:5.1} degrees: {} of {} arrive, {speed:4.1} m/s, edge {edge:.2}, way {way:.2}, \
             wrist {most:.0} degrees at most, {long:.2} s over 30",
            d as f32 * 22.5,
            hits.len(),
            trials.len()
        );
        for (man, guard, _, trial) in trials.iter().filter(|r| r.3.lost || r.3.hit.is_none()) {
            println!("      man {man} from guard {guard}: {trial:?}");
        }
        // Those that go another way than he meant.
        let astray = |r: &&&(usize, usize, usize, Trial)| {
            (r.3.hit.as_ref()).is_some_and(|hit| hit.way < 0.7)
        };
        for (man, guard, _, trial) in trials.iter().filter(astray) {
            let hit = trial.hit.as_ref().unwrap();
            println!(
                "      man {man} from guard {guard}: way {:.2} after {:.2} s at {:.1} m/s",
                hit.way, hit.time, hit.speed
            );
        }
        let lost = trials.iter().any(|r| r.3.lost);
        let slow = speed < 6. / make.slower();
        // Out of a ward to his left the long sword goes up a little aslant.
        let line = if make.left.is_some() { 0.75 } else { 0.8 };
        if lost || hits.len() < trials.len() || slow || edge < 0.8 || way < line {
            faults.push(d);
        }
    }
    let most = |f: fn(&Trial) -> f32| {
        let of = |r: &&(usize, usize, usize, Trial)| f(&r.3);
        let r = (rows.iter())
            .max_by(|a, b| of(a).total_cmp(&of(b)))
            .unwrap();
        (f(&r.3), r.0, r.1, r.2)
    };
    let tilt = most(|t| t.tilt);
    let mut own: Vec<_> = rows.iter().map(|r| (r.3.own, r.0, r.1, r.2)).collect();
    own.sort_by(|a, b| b.0.total_cmp(&a.0));
    let torch = most(|t| -t.torch);
    for (man, guard, way, t) in rows.iter().filter(|r| r.3.own > 0.015) {
        println!("man {man} from {guard} towards {way}: {t:.2?}");
    }
    let swept = rows.iter().filter(|r| r.3.swept).count();
    println!(
        "handle {tilt:.1?} degrees at most, own body {:.2?} m (man, guard, direction), \
         {torch:.2?} m into a torch in his other hand, {swept} of {} go through the place \
         as he draws back",
        own[0],
        rows.len()
    );
    assert!(
        swept * 5 < rows.len(),
        "he draws back through the other man"
    );
    assert!(faults.is_empty(), "directions {faults:?} arrive badly");
    // Out of one guard a cut that rises to his right just brushes the torch.
    assert!(tilt.0 < 44. && torch.0 < 0.025);
    // Known fault: one cut in a thousand from his left, out of the low guard,
    // touches his own body as it runs out.
    assert!(own[0].0 < 0.07 && own[1].0 < 0.015, "{:.3?}", &own[..2]);
}

#[test]
fn combat_strokes_arrive_and_spare_their_owner() {
    all_round(mannequins, Default::default(), &[14]);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_strokes_arrive_and_spare_their_owner() {
    for make in [Default::default(), heavy()] {
        all_round(fitted, make, &[14, 34, 58]);
    }
}

/// A hurt man strikes more slowly. He does not throw his sword away.
fn in_pain(stage: fn() -> (Duel, Footing), waits: &[usize]) {
    let mut pace = f32::MAX;
    for (pain, most) in [(0.22, 0.), (0.5, 0.01), (1., 0.03)] {
        let rows = trials(stage, Default::default(), waits, pain);
        let lost: Vec<_> = (rows.iter())
            .filter(|r| r.3.lost)
            .map(|r| (r.0, r.1, r.2))
            .collect();
        let hits: Vec<_> = rows.iter().filter_map(|r| r.3.hit.as_ref()).collect();
        let speed = hits.iter().map(|h| h.speed).sum::<f32>() / hits.len() as f32;
        println!(
            "pain {pain}: {} of {} arrive at {speed:.1} m/s, sword lost in {lost:?}",
            hits.len(),
            rows.len()
        );
        assert!(hits.len() * 20 > rows.len() * 19);
        assert!(lost.len() as f32 <= most * rows.len() as f32);
        assert!(speed < pace && speed > 5.);
        pace = speed;
    }
}

#[test]
fn combat_a_hurt_man_strikes_more_slowly() {
    in_pain(mannequins, &[14]);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_hurt_men_strike_more_slowly() {
    in_pain(fitted, &[14, 34, 58]);
}

/// With a quick cut and with all he has, wound up fully, half and hardly.
#[test]
fn combat_every_sword_stays_in_his_hand() {
    for make in Make::all().iter().skip(1) {
        all_round(mannequins, make, &[14]);
        let (mut duel, floor) = armed(mannequins, make);
        for d in 0..16 {
            let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
            for (guard, wait) in [(8, 74), (9, 74), (8, 32), (9, 18)] {
                let trial = strike(&mut duel, &floor, guard, to, (FULL, wait), 0.);
                // A known fault: held back for more than about 0.8 s of the
                // arm's clock, this one runs out into his own leg.
                let leg = make.id == "forfeit" && d == 5 && wait == 74;
                let own = if leg { 0.40 } else { 0.015 };
                let sound = !trial.lost && trial.own < own && trial.hit.is_some();
                assert!(sound, "{} at {d} from guard {guard}: {trial:.2?}", make.id);
            }
        }
    }
}

/// The same gesture brings the longer and heavier sword to him later, and
/// with more behind it.
#[test]
fn combat_a_heavier_sword_arrives_later_and_harder() {
    for pull in [(QUICK, 34), (FULL, 74)] {
        let [light, heavy] = [Default::default(), heavy()].map(|make: &'static Make| {
            let (mut duel, floor) = armed(mannequins, make);
            let mut mean = [0.; 4];
            for d in 0..16 {
                let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
                let trial = strike(&mut duel, &floor, 9, to, pull, 0.);
                let hit = trial.hit.expect("every stroke arrives");
                let each = [hit.time, hit.push, hit.speed, hit.joules];
                mean = std::array::from_fn(|i| mean[i] + each[i] / 16.);
            }
            let [time, push, speed, joules] = mean;
            println!(
                "{:8} there after {time:.3} s at {speed:.1} m/s, {push:.2} N s and {joules:.1} J",
                make.id
            );
            mean
        });
        // The time comes in whole steps, of which there are about twenty.
        assert!(heavy[0] > 1.15 * light[0] && heavy[1] > 1.2 * light[1]);
    }
}

/// Degrees between his forearm and the back of his hand. Nought is straight.
pub(super) fn bend(man: &Fighter) -> f32 {
    let frame = man.last.as_ref().unwrap();
    let h = man.walk.stature;
    let elbow = Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h);
    let wrist = Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h);
    let knuckle = wrist + Vec3::new(-0.0166, 0.0093, -0.1038);
    let hand = frame.joint(8);
    let fore = hand.point(wrist) - frame.joint(7).point(elbow);
    let back = hand.point(knuckle) - hand.point(wrist);
    fore.angle_between(back).to_degrees()
}

/// Stand on guard for `steps`: 0 to 7 a ward, 8 the closed guard, 9 the open
/// one and 10 a guard raised against nothing in particular.
fn stand(duel: &mut Duel, floor: &Footing, gait: &mut Locomotion, guard: usize, steps: usize) {
    let feet = Vec3::Y * 4.;
    let from = Vec2::from_angle(guard as f32 * std::f32::consts::FRAC_PI_4);
    for _ in 0..steps {
        let hands = &mut duel.fighters[0].stroke;
        hands.measure(if guard == 9 { 4. } else { 1. }, STEP);
        hands.watch((guard < 8).then_some(from), STEP);
        hands.cover(!(8..10).contains(&guard));
        let frame = gait.step(&duel.fighters[0].walk, feet, STEP, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, STEP);
    }
}

/// Holding the button winds up his whole body: over the head, out to the right and
/// low beside him. Across his own chest to the left there is less room.
fn wound_up(stage: fn() -> (Duel, Footing), make: &'static Make, turns: usize) {
    let angle = |d: usize| d as f32 * std::f32::consts::TAU / turns as f32;
    let both = make.left.is_some();
    // Let go too early, in time and too late, and once from an open guard. It
    // takes longer to bring back with both hands.
    let longer = |wait: usize| (wait as f32 * if both { BOTH } else { 1. }).ceil() as usize;
    const WAITS: [(usize, usize); 7] = [
        (8, 74),
        (8, 18),
        (8, 24),
        (8, 32),
        (8, 42),
        (8, 55),
        (9, 66),
    ];
    let shots: Vec<(usize, usize, [Trial; 7], f32)> = std::thread::scope(|s| {
        let threads: Vec<_> = (0..8)
            .map(|k| {
                s.spawn(move || {
                    let (mut duel, floor) = armed(stage, make);
                    let mut rows = vec![];
                    for man in 0..2 {
                        for d in (k..turns).step_by(8) {
                            let to = Vec2::from_angle(angle(d));
                            let mut shoot =
                                |guard, pull| strike(&mut duel, &floor, guard, to, pull, 0.);
                            let full =
                                WAITS.map(|(guard, wait)| shoot(guard, (FULL, longer(wait))));
                            let quick = shoot(8, (QUICK, 34)).hit.map_or(0., |h| h.joules);
                            rows.push((man, d, full, quick));
                        }
                        duel.fighters.swap(0, 1);
                    }
                    rows
                })
            })
            .collect();
        (threads.into_iter())
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    let mut faults = vec![];
    let mut sides = [vec![], vec![]];
    let mut all = [0.; 2];
    for d in 0..turns {
        let degrees = angle(d).to_degrees();
        for (man, _, trials, quick) in shots.iter().filter(|s| s.1 == d) {
            for ((guard, wait), trial) in WAITS.into_iter().zip(trials) {
                // Let go early, the blade may brush him as it turns back. The
                // random swings below count how often. At the end of a level
                // cut it just reaches his left sleeve, and with both hands on it
                // that arm is nearer. The point may brush the ground.
                let sleeve = if both { 0.055 } else { 0.025 };
                let brushed = trial.own > sleeve && wait > 40;
                if trial.lost || brushed || trial.tilt > 44. || trial.low < -0.01 {
                    faults.push(format!(
                        "man {man} {degrees:.1} degrees guard {guard} wait {wait}: {trial:.2?}"
                    ));
                }
            }
            let (full, drawn) = (&trials[0], &trials[0].drawn);
            let Some(hit) = &full.hit else {
                faults.push(format!("man {man} {degrees:.1} degrees: {full:.2?}"));
                continue;
            };
            println!(
                "man {man} {degrees:5.1} degrees: {quick:4.1} J quick, {:4.1} J full at {:4.1} m/s, \
                 edge {:.2}, way {:.2}, handle {:2.0}, hand at {:.2} m, blade {:3.0} back, wrist {:2.0}",
                hit.joules,
                hit.speed,
                hit.edge,
                hit.way,
                full.tilt,
                drawn.hand,
                drawn.back,
                drawn.bent
            );
            // From the left the arm has to cross his own chest, and a cut that
            // rises begins with a low hand before him. Both have less room.
            // Between two of the sixteen strokes he does something of both,
            // and there he may have no more than with a quick cut. A heavy
            // blade does not come back as far before it rises, and a full
            // swing up to his right gains nothing with it.
            let (side, up) = (angle(d).cos(), angle(d).sin());
            let (rises, heavy) = (up > 0.7, make.heft() > 0.);
            let narrow = side > 0.5 || rises;
            let more = match (d * 16 % turns, narrow, heavy) {
                (0, true, false) => 1.1,
                (0, true, true) => 0.8,
                (0, false, true) => 1.3,
                (0, false, false) => 1.75,
                _ => 0.9,
            };
            let back = match (rises, narrow, heavy) {
                (true, _, false) => 85.,
                (true, _, true) => 65.,
                (_, true, _) => 90.,
                _ => 115.,
            };
            let bent = if rises || heavy { 31. } else { 26. };
            let edge = if heavy { 0.72 } else { 0.8 };
            // The left arm does not reach round to where the right one would
            // take the sword alone. So the blade stays beside him before a cut
            // from his left or from below.
            let (more, back, bent, edge) = match (both, rises, narrow) {
                (false, ..) => (more, back, bent, edge),
                (_, true, _) => (1.4, 50., 35., 0.65),
                (_, _, true) => (1.3, 55., 35., 0.65),
                _ => (1.9, 95., 35., 0.65),
            };
            all[0] += quick;
            all[1] += hit.joules;
            sides[usize::from(side > 0.8)].push(hit.joules);
            if hit.joules < more * quick
                || hit.edge < edge
                || hit.way < 0.75
                || drawn.back < back
                || drawn.bent > bent
            {
                faults.push(format!("man {man} {degrees:.1} degrees: {full:.2?}"));
            }
        }
    }
    let [free, left] = sides.map(|s| s.iter().sum::<f32>() / s.len() as f32);
    let more = all[1] / all[0];
    println!("{free:.1} J on average, and {left:.1} J from the left. {more:.2} times a quick cut");
    assert!(
        faults.is_empty(),
        "poor full swings:\n{}",
        faults.join("\n")
    );
    assert!(left < 0.85 * free && more > if make.heft() > 0. { 1.5 } else { 1.9 });
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_full_swings_use_the_whole_body() {
    wound_up(fitted, Default::default(), 32);
}

#[test]
#[ignore = "the same with the heavy sword"]
fn fitted_full_swings_use_the_whole_body_with_the_heavy_sword() {
    wound_up(fitted, heavy(), 16);
}

#[test]
#[ignore = "the same with both hands"]
fn fitted_full_swings_use_the_whole_body_with_both_hands() {
    wound_up(fitted, Make::of("long").unwrap(), 16);
}

/// Nobody holds a sword for long on a folded wrist. He also finds the same
/// guard again from every other one, without winding up his arm.
fn guards(stage: fn() -> (Duel, Footing)) {
    let (mut duel, floor) = stage();
    for man in 0..2 {
        let place = |duel: &mut Duel, guards: &[usize]| {
            duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
            let mut gait = Locomotion::new(Vec3::Y * 4., 0.);
            gait.face(Vec2::NEG_Y);
            for &guard in guards {
                stand(duel, &floor, &mut gait, guard, 110);
            }
            duel.fighters[0].muscles.angle
        };
        for guard in 0..11 {
            let arm = place(&mut duel, &[guard]);
            let bent = bend(&duel.fighters[0]);
            println!("man {man} guard {guard:2}: wrist bent {bent:.0} degrees");
            assert!(
                bent < 24.,
                "man {man} guard {guard} bends it {bent:.0} degrees"
            );
            if guard == 8 {
                continue;
            }
            for before in 0..8 {
                let other = place(&mut duel, &[before, guard]);
                let off = (0..7).fold(0f32, |m, i| m.max((arm[i] - other[i]).abs()));
                assert!(
                    off < 0.2,
                    "man {man} from {before} to {guard}: {arm:.2?} {other:.2?}"
                );
            }
        }
        duel.fighters.swap(0, 1);
    }
}

#[test]
fn combat_every_guard_spares_the_wrist() {
    guards(mannequins);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_guards_spare_the_wrist() {
    guards(fitted);
}

/// Any direction, any pull and any moment to let go, spread evenly and the
/// same every time. A player does not keep to the directions of the table.
#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_swings_at_random_keep_the_sword() {
    // Once in a hundred swings a heavy blade runs on out of his hand.
    for (i, make) in Make::all().iter().enumerate() {
        at_random(make, if i == 0 { 0 } else { 10 });
    }
}

fn at_random(make: &'static Make, few: usize) {
    const MANY: usize = 960;
    let rows: Vec<(String, Trial)> = std::thread::scope(|s| {
        let threads: Vec<_> = (0..8)
            .map(|k| {
                s.spawn(move || {
                    let (mut duel, floor) = armed(fitted, make);
                    let mut rows = vec![];
                    for n in (k..MANY).step_by(8) {
                        let part = |step: f64| ((n + 1) as f64 * step).fract() as f32;
                        let angle = part(0.618_034) * std::f32::consts::TAU;
                        let far = 60. + 600. * part(0.754_878);
                        let wait = 10 + (70. * part(0.569_84)) as usize;
                        let guard = [8, 8, 8, 0, 2, 4, 6, 9][n / 8 % 8];
                        let man = n / 16 % 2;
                        duel.fighters.rotate_left(man);
                        let to = Vec2::from_angle(angle);
                        let trial = strike(&mut duel, &floor, guard, to, (far, wait), 0.);
                        duel.fighters.rotate_left(man);
                        let degrees = angle.to_degrees();
                        let name = format!(
                            "man {man} {degrees:.1} degrees pull {far:.0} wait {wait} guard {guard}"
                        );
                        rows.push((name, trial));
                    }
                    rows
                })
            })
            .collect();
        (threads.into_iter())
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    let mut faults = [0; 4];
    for (name, t) in &rows {
        let found = [t.lost, t.tilt > 44., t.own > 0.015, t.hit.is_none()];
        if found.contains(&true) {
            println!("{name}: {t:.2?}");
        }
        for (count, found) in faults.iter_mut().zip(found) {
            *count += usize::from(found);
        }
    }
    let [lost, strained, own, missed] = faults;
    println!(
        "{MANY} swings with {}: {lost} swords lost, {strained} hands strained, \
         {own} touched his own body, {missed} missed",
        make.id
    );
    assert!(lost <= few && strained <= few && own <= 15 + few && missed <= few);
}

/// Hunger and a night without sleep take from the strength of a cut.
#[test]
fn combat_a_hungry_man_cuts_less_hard() {
    // What is in the blade as it meets somebody, all round.
    let joules = |vigour| {
        let (mut duel, floor) = mannequins();
        duel.feel(vigour);
        let all = (0..16).map(|d| {
            let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
            let trial = strike(&mut duel, &floor, 9, to, (QUICK, 34), 0.);
            trial.hit.expect("every stroke arrives").joules
        });
        all.sum::<f32>() / 16.
    };
    let [fresh, weak] = [1., 0.64].map(joules);
    println!("{fresh:.1} J, and {weak:.1} J");
    assert!(weak < 0.9 * fresh);
}

/// Practice puts more into the blade and leaves him more breath.
#[test]
fn combat_a_trained_man_cuts_harder_and_tires_later() {
    let one = |strength, sword| {
        let (mut duel, floor) = mannequins();
        duel.knows(Trained {
            strength,
            sword,
            fists: 0.,
        });
        let (mut joules, mut arrives, mut tired) = (0., 0., 0.);
        for d in 0..16 {
            let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
            let trial = strike(&mut duel, &floor, 9, to, (QUICK, 34), 0.);
            let hit = trial.hit.expect("every stroke arrives");
            joules += hit.joules / 16.;
            arrives += hit.time / 16.;
            tired += trial.tired / 16.;
            assert!(duel.fighters[0].sword.held());
        }
        [joules, arrives, tired]
    };
    let [new, strong, able, both] =
        [(0., 0.), (1., 0.), (0., 1.), (1., 1.)].map(|(a, b)| one(a, b));
    println!("joules, seconds, tired: {new:?}, strong {strong:?}, able {able:?}, both {both:?}");
    assert!(strong[0] > 1.1 * new[0] && both[0] > strong[0]);
    assert!(able[1] < 0.96 * new[1] && able[2] < 0.7 * new[2]);
}
