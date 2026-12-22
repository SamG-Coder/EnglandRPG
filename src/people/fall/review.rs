//! Falls on the real ground of the village, written as routes that the
//! game replays offscreen. `tools/people/falls.py` turns them into strips
//! and movies.
use super::*;
use crate::{footing::Footing, people::Locomotion, people::Recorded, scene::Scene};
use serde_json::json;
use std::{env, fs, path::Path, path::PathBuf, time::Instant};

#[derive(Clone, Copy, PartialEq, Debug)]
enum Spot {
    Level,
    /// The steepest open ground on which a man can still stand.
    Bank,
    /// With his back close to a wall.
    House,
}
use Spot::{Bank, House, Level};

/// Name, place, heading in degrees from downhill or away from the wall,
/// cause, push ahead and to his left, walking speed before it, and whether
/// he gets up.
type Take = (&'static str, Spot, f32, Cause, [f32; 2], f32, bool);
const TAKES: [Take; 13] = [
    ("head-back", Level, 0., Cause::Head, [-0.9, 0.], 0., false),
    ("head-side", Level, 0., Cause::Head, [0.1, 0.9], 0., false),
    ("blow-front", Level, 0., Cause::Blow, [0.8, -0.3], 0., false),
    ("leg-right", Level, 0., Cause::Leg(0), [0.3, 0.1], 0., false),
    (
        "weakness",
        Level,
        0.,
        Cause::Weakness,
        [0., -0.3],
        0.,
        false,
    ),
    ("trip", Level, 0., Cause::Stumble, [1.4, 0.], 1.4, true),
    ("stagger", Level, 0., Cause::Stumble, [-1.2, 0.3], 0., true),
    ("bank-head", Bank, 0., Cause::Head, [0.8, 0.], 0., false),
    ("bank-blow", Bank, 90., Cause::Blow, [0., -0.8], 0., false),
    ("bank-leg", Bank, 0., Cause::Leg(1), [0.3, 0.], 0., false),
    (
        "bank-weak",
        Bank,
        180.,
        Cause::Weakness,
        [0., 0.3],
        0.,
        false,
    ),
    ("bank-slip", Bank, 180., Cause::Stumble, [-1., 0.], 0., true),
    ("wall", House, 0., Cause::Blow, [-0.9, 0.1], 0., false),
];

const RATE: f32 = 60.;
/// Seconds on his feet first, so that picture and clothing settle.
const HOLD: f32 = 1.2;
/// Metres from the camera to the man.
const FAR: f32 = 4.2;

fn turned(front: Vec2, degrees: f32) -> Vec2 {
    Vec2::from_angle(degrees.to_radians()).rotate(front)
}

/// Downhill over a stride.
fn fall_line(floor: &Footing, p: Vec2) -> Vec2 {
    let at = |x, y| floor.height(p + Vec2::new(x, y));
    Vec2::new(at(-0.7, 0.) - at(0.7, 0.), at(0., -0.7) - at(0., 0.7)) / 1.4
}

fn open(floor: &Footing, p: Vec2, reach: f32) -> bool {
    let mut found = Vec::new();
    floor.walls(p - reach, p + reach, &mut found);
    found.is_empty()
}

/// Way to a wall that rises straight behind a man in this place.
fn wall_behind(floor: &Footing, p: Vec2) -> Option<Vec2> {
    let from = p.extend(floor.height(p) + 0.7);
    (0..8).map(|k| turned(Vec2::X, 45. * k as f32)).find(|&b| {
        [[-0.5, 0.], [0., 0.], [0.5, 0.], [-0.5, 0.7], [0.5, 0.7]]
            .iter()
            .all(|&[side, up]| {
                let at = from + (b.perp() * side).extend(up);
                let gap = floor.camera_distance(at, at + b.extend(0.) * 1.2, 0.02);
                (0.42..0.60).contains(&gap)
            })
    })
}

/// A free line of sight from a man to a camera, as near as possible to the
/// wanted side.
fn view(floor: &Footing, p: Vec2, side: Vec2) -> Option<Vec3> {
    let from = p.extend(floor.height(p) + 0.9);
    [0., 15., -15., 30., -30., 45., -45., 60., -60., 80., -80.]
        .into_iter()
        .map(|a| {
            let to = p + turned(side, a) * FAR;
            to.extend((from.z + 0.35).max(floor.height(to) + 0.8))
        })
        .find(|&to| floor.camera_distance(from, to, 0.15) > from.distance(to) - 0.01)
        .map(|to| to - from)
}

/// The place with the lowest cost, on a grid of half metres.
fn search(from: Vec2, reach: i32, cost: impl Fn(Vec2) -> Option<f32>) -> Vec2 {
    let mut best = (f32::INFINITY, from);
    for i in -reach..=reach {
        for k in -reach..=reach {
            let p = from + Vec2::new(i as f32, k as f32) * 0.5;
            if let Some(c) = cost(p)
                && c < best.0
            {
                best = (c, p);
            }
        }
    }
    assert!(best.0.is_finite(), "no such place near {from}");
    best.1
}

/// One place of each kind, in the order of `Spot`.
fn spots(floor: &Footing, low: Vec2, high: Vec2) -> [Vec2; 3] {
    let yard = Vec2::new(5., 7.5);
    let level = search(yard, 12, |p| {
        let steep = fall_line(floor, p).length();
        (steep < 0.15 && open(floor, p, 1.8)).then(|| p.distance(yard) + 10. * steep)
    });
    // Anywhere on the site, with room to slide.
    let reach = (high - low).max_element() as i32;
    let bank = search(0.5 * (low + high), reach, |p| {
        let line = fall_line(floor, p);
        if p.clamp(low, high) != p || !(0.58..0.76).contains(&line.length()) {
            return None;
        }
        let down = line.normalize();
        let way = [-1., 0.7, 1.4, 2.1, 2.8].map(|s| fall_line(floor, p + down * s).dot(down));
        let even = way.iter().all(|s| (0.42..0.80).contains(s));
        let clear = even && open(floor, p, 1.4) && open(floor, p + down * 2., 1.4);
        let seen = clear && view(floor, p, down.perp()).is_some();
        seen.then(|| -line.length() - 0.2 * way.iter().sum::<f32>())
    });
    let house = search(Vec2::new(-4., 11.), 30, |p| {
        let back = wall_behind(floor, p)?;
        view(floor, p, -back)?;
        let steep = fall_line(floor, p - back).length();
        (steep < 0.2 && open(floor, p - back * 1.3, 0.7)).then_some(steep)
    });
    [level, bank, house]
}

/// One fall from the last moments of standing until he lies still or
/// stands again, as the steps of a route.
fn play(floor: &Footing, walk: &Arc<Walk>, take: &Take, spots: &[Vec2; 3], clock: f32) -> String {
    let &(name, spot, heading, cause, push, pace, rise) = take;
    let at = spots[spot as usize];
    let ground = |p: Vec2| floor.height(p);
    let front = match spot {
        Level => Vec2::from_angle(1.16).rotate(Vec2::NEG_Y),
        Bank => fall_line(floor, at).normalize(),
        House => -wall_behind(floor, at).unwrap(),
    };
    // Seen square to the slope, or from his left and front.
    let side = turned(front, if spot == Bank { 90. } else { 55. });
    let eye = view(floor, at, side).expect("a free view");
    let front = turned(front, heading);
    let yaw = front.x.atan2(-front.y);
    let dt = 1. / RATE;
    let mut gait = Locomotion::new((at - front * pace * HOLD).extend(0.), yaw);
    gait.face(front);
    let mut frames: Vec<Frame> = Vec::new();
    for k in 0..=(HOLD * RATE) as i32 {
        let p = at - front * pace * (HOLD - k as f32 * dt);
        let step = if k == 0 { 0. } else { dt };
        frames.push(gait.step(walk, p.extend(ground(p)), step, ground).frame);
    }
    let [earlier, last] = frames.last_chunk().unwrap();
    let push = front * push[0] + front.perp() * push[1];
    let mut fall = Fall::by(walk, last, push.extend(0.), cause).carry(earlier);
    if rise {
        fall.rise(walk);
    }
    let (mut after, mut up) = (0., None::<(Locomotion, Vec3)>);
    let mut cost = Vec::new();
    while after < 0.9 && frames.len() < 720 {
        let mut frame = match &mut up {
            None => {
                let began = Instant::now();
                let frame = fall.advance(dt, floor);
                if !fall.resting() {
                    cost.push(began.elapsed().as_secs_f32() * 1e6);
                }
                frame
            }
            Some((gait, centre)) => gait.step(walk, *centre, dt, ground).frame,
        };
        frame.time = frames.last().unwrap().time + dt;
        frames.push(frame);
        if up.is_none()
            && let Some((centre, yaw)) = fall.standing()
        {
            let mut gait = Locomotion::new(centre, yaw);
            gait.face(Vec2::from_angle(yaw).rotate(Vec2::NEG_Y));
            up = Some((gait, centre));
        }
        if fall.resting() {
            after += dt;
        }
    }
    let mean = cost.iter().sum::<f32>() / cost.len() as f32;
    println!(
        "{name:10} at {at:.2} height {:.2} grade {:.2} camera {eye:.2}, {} frames, \
         {mean:.0} us a frame, slowest {:.0} us",
        ground(at),
        fall_line(floor, at).length(),
        frames.len(),
        cost.iter().fold(0f32, |a, b| a.max(*b)),
    );
    // The camera goes with him once he leaves the place.
    let hip = |f: &Frame| f.root + f.facing.unwrap() * f.joints[PELVIS].point(Vec3::Z * 0.9);
    let mut went = Vec2::ZERO;
    let steps = frames.iter().enumerate().map(|(k, f)| {
        let gone = hip(f).truncate() - at;
        went += (gone - gone.clamp_length_max(0.25) - went) * (8. * dt);
        let aim = (at + went).extend(ground(at + went) + 0.62);
        json!({
            "time": {"wind": clock + k as f32 * dt},
            "cut": k == 0,
            "eye": (aim + eye + Vec3::Z * 0.28).to_array(),
            "aim": aim.to_array(),
            "fov": 58.,
            "actors": [Recorded::from(f)],
        })
    });
    json!(steps.collect::<Vec<_>>()).to_string()
}

/// The prepared village with its two men, and the part of it in use.
fn village(men: &[PathBuf; 2]) -> (Footing, Scene, [Vec2; 2]) {
    let site = Path::new("out/holding/village.json");
    let plants = site.with_extension("plants.json");
    let residents = men.each_ref().map(|p| p.as_path());
    let scene = Scene::load_for_view(site, None, Some(&plants), &residents, &[], &[]).unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    let area = scene.site.as_ref().unwrap();
    let bounds = [Vec2::from(area.lower) + 8., area.upper() - 8.];
    (floor, scene, bounds)
}

fn given(key: &str) -> PathBuf {
    PathBuf::from(env::var_os(key).unwrap_or_else(|| panic!("set {key}")))
}

#[test]
#[ignore = "needs the prepared village and two fitted men. Writes routes to ENGLANDRPG_FALLS"]
fn record_falls_in_the_village() {
    let out = given("ENGLANDRPG_FALLS");
    let men = ["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(given);
    let (floor, scene, [low, high]) = village(&men);
    let spots = spots(&floor, low, high);
    for (man, actor) in men.iter().zip(&scene.actors) {
        let folder = out.join(man.parent().unwrap().file_name().unwrap());
        fs::create_dir_all(&folder).unwrap();
        println!("{}", folder.display());
        for (i, take) in TAKES.iter().enumerate() {
            let route = play(&floor, &actor.walk, take, &spots, 10. * i as f32);
            fs::write(folder.join(format!("{}.json", take.0)), route).unwrap();
        }
    }
}

/// How far a resting man, as he is drawn, reaches into the ground and into
/// walls, rails and gates. A part that began inside one does not count.
fn depths(fall: &Fall, floor: &Footing) -> [f32; 2] {
    let root = fall.skin.root();
    let place = fall.skin.solids(&fall.pose());
    let mut walls = Vec::new();
    let [mut sunk, mut inside] = [0f32; 2];
    for ball in &fall.motion.body.balls {
        let p = place[ball.part].point(ball.centre) + root;
        sunk = sunk.max(floor.height(p.truncate()) + ball.radius - p.z);
        if fall.motion.contacts.stuck(ball.part) {
            continue;
        }
        walls.clear();
        floor.walls(p.truncate() - 0.4, p.truncate() + 0.4, &mut walls);
        for w in &walls {
            let out = p.distance(p.clamp(w.low, w.high));
            let face = (p - w.low).min(w.high - p);
            let deep = if out > 0. {
                -out
            } else {
                face.truncate().min_element().min(w.high.z - p.z)
            };
            inside = inside.max(deep + ball.radius);
        }
    }
    [sunk, inside]
}

#[test]
#[ignore = "needs the prepared village and two fitted men"]
fn falls_anywhere_in_the_village_come_to_rest() {
    let men = ["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(given);
    let (floor, scene, [low, high]) = village(&men);
    let ground = |p: Vec2| floor.height(p);
    let mut seed = 11u32;
    let mut random = || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / (1 << 24) as f32
    };
    let causes = [
        Cause::Head,
        Cause::Blow,
        Cause::Leg(0),
        Cause::Leg(1),
        Cause::Weakness,
        Cause::Stumble,
    ];
    // What is measured, and the most that passes.
    let most = [
        ("seconds until still", 7.),
        ("seconds deeper than 12 mm in the ground", 0.1),
        ("mm in the ground at rest", 8.),
        ("mm in a wall at rest", 25.),
    ];
    let mut all: [Vec<(f32, String)>; 4] = Default::default();
    for n in 0..720 {
        let (at, steep) = loop {
            let at = low + (high - low) * Vec2::new(random(), random());
            let steep = fall_line(&floor, at).length();
            // Every second man stands within reach of something solid.
            let beside = n % 2 == 1 && open(&floor, at, 0.8);
            if floor.clear(at) && steep < 0.75 && !beside {
                break (at, steep);
            }
        };
        let walk = &scene.actors[n / 6 % 2].walk;
        let cause = causes[n % 6];
        let yaw = std::f32::consts::TAU * random();
        let mut gait = Locomotion::new(at.extend(ground(at)), yaw);
        gait.face(Vec2::from_angle(yaw).rotate(Vec2::NEG_Y));
        let start = gait.step(walk, at.extend(ground(at)), 0., ground).frame;
        let push = Vec2::from_angle(std::f32::consts::TAU * random()) * (0.2 + 1.3 * random());
        let mut fall = Fall::by(walk, &start, push.extend(0.), cause);
        let rise = n % 12 == 5;
        if rise {
            fall.rise(walk);
        }
        let (mut still, mut deep) = (0., 0.);
        while !fall.resting() && still < 15. {
            let frame = fall.advance(STEP, &floor);
            assert!(frame.joints.iter().all(|j| j.matrix().is_finite()));
            still += STEP;
            // The last moment of a man getting up belongs to the gait, which
            // sets his boots a little into uneven ground.
            let led = fall.plan.finish(still).is_some_and(|(share, _)| share > 0.);
            if still > SETTLE && !led && fall.motion.contacts.depth > 0.012 {
                deep += STEP;
            }
        }
        // The last step has to be drawn as well.
        fall.advance(2. * STEP, &floor);
        let [sunk, inside] = match fall.standing() {
            // The gait's own stance passes through low timber.
            Some(_) => [0.; 2],
            None => depths(&fall, &floor),
        };
        let name = format!("{n} {cause:?} up {rise} at {at:.1} grade {steep:.2} push {push:.1}");
        for (list, value) in all.iter_mut().zip([still, deep, 1e3 * sunk, 1e3 * inside]) {
            list.push((value, name.clone()));
        }
    }
    for ((what, _), list) in most.iter().zip(&mut all) {
        list.sort_by(|a, b| b.0.total_cmp(&a.0));
        println!("{what}: median {:.2}", list[list.len() / 2].0);
        for (value, name) in &list[..4] {
            println!("  {value:7.2}  {name}");
        }
    }
    for ((what, most), list) in most.iter().zip(&all) {
        assert!(list[0].0 < *most, "{} {what}: {}", list[0].0, list[0].1);
    }
}
