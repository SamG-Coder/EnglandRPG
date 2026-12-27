//! The yard with the horses as it stands in the living village: its places
//! for men can be walked to, and a horse has room wherever it has to go.
use super::{EYE, Footing, Obstacle, Scene};
use crate::ways::Ways;
use glam::{Vec2, Vec3};
use serde_json::{Value, json};
use std::{collections::VecDeque, env, f32::consts::TAU, path::PathBuf};

/// Half the length and half the width of a horse.
const HORSE: Vec2 = Vec2::new(1.1, 0.275);
/// It is tried on places so many metres apart and on so many sides.
const STEP: f32 = 0.0625;
const SIDES: usize = 48;
/// The two corners of the ground that is looked at.
const AREA: [Vec2; 2] = [Vec2::new(-7., -84.), Vec2::new(20., -60.)];

struct Spot {
    name: String,
    at: Vec3,
    faces: Vec2,
    horse: bool,
}

fn numbers<const N: usize>(value: &Value) -> [f32; N] {
    let all: Vec<f32> = serde_json::from_value(value.clone()).unwrap();
    all.try_into().unwrap()
}

/// Every place of the list that says which way somebody looks.
fn spots(value: &Value, name: &str, found: &mut Vec<Spot>) {
    if value.get("at").is_some() && value.get("faces").is_some() {
        found.push(Spot {
            name: name.into(),
            at: Vec3::from(numbers(&value["at"])),
            faces: Vec2::from(numbers(&value["faces"])),
            horse: name.contains("horse"),
        });
        return;
    }
    match value {
        Value::Object(fields) => {
            for (key, value) in fields {
                spots(value, &format!("{name} {key}"), found);
            }
        }
        Value::Array(rows) => {
            for (i, value) in rows.iter().enumerate() {
                spots(value, &format!("{name} {i}"), found);
            }
        }
        _ => {}
    }
}

fn places() -> (Value, Vec<Spot>) {
    let list = serde_json::from_str(include_str!("../../assets/life/yard.json")).unwrap();
    let mut found = vec![];
    spots(&list, "", &mut found);
    (list, found)
}

pub(crate) fn scene() -> Scene {
    let file = |key: &str, other: &str| env::var_os(key).map_or(other.into(), PathBuf::from);
    let village = file("ENGLANDRPG_SITE", "out/holding/village.json");
    let yard = file("ENGLANDRPG_YARD", "out/yard/yard.json");
    let rooms = env::var_os("ENGLANDRPG_ROOMS").map(PathBuf::from);
    let added: Vec<_> = [&yard].into_iter().chain(&rooms).map(|p| &**p).collect();
    let stable = crate::scene::Stable {
        added: &added,
        ..Default::default()
    };
    Scene::load_with_stable(&village, None, None, &[], &[], &[], stable).unwrap()
}

pub(crate) fn floor() -> Footing {
    let scene = scene();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    floor
}

/// Every corner of the parts with these names.
fn corners(scene: &Scene, names: &Value) -> Vec<Vec3> {
    let names: Vec<String> = serde_json::from_value(names.clone()).unwrap();
    let mut found = vec![];
    for name in &names {
        let part = scene.parts.iter().find(|part| part.name == *name);
        let part = part.unwrap_or_else(|| panic!("there is no {name}"));
        let [first, count] = [part.first, part.count].map(|n| 3 * n as usize);
        let used = scene.indices[first..first + count].iter();
        found.extend(used.map(|&i| scene.vertices[i as usize].position.truncate()));
    }
    found
}

/// The barriers of the yard that belong to a thing of the list.
fn barriers(thing: &Value) -> Vec<[f32; 4]> {
    serde_json::from_value(thing["barriers"].clone()).unwrap()
}

fn same([x0, y0, x1, y1]: [f32; 4], [lo, hi]: [Vec2; 2]) -> bool {
    lo.abs_diff_eq(Vec2::new(x0, y0), 2e-3) && hi.abs_diff_eq(Vec2::new(x1, y1), 2e-3)
}

/// Where men stand and work.
pub(crate) fn men() -> Vec<Vec2> {
    let men = places().1.into_iter().filter(|spot| !spot.horse);
    men.map(|spot| spot.at.truncate()).collect()
}

/// Where a horse can get to from the lane without leaving its feet or
/// pushing through anything. It goes forwards and backwards and turns.
struct Range {
    solids: Vec<Vec<Obstacle>>,
    reached: Vec<bool>,
}

impl Range {
    const COLS: usize = ((AREA[1].x - AREA[0].x) / STEP) as usize;
    const ROWS: usize = ((AREA[1].y - AREA[0].y) / STEP) as usize;

    fn cell(p: Vec2) -> [usize; 2] {
        ((p - AREA[0]) / STEP)
            .round()
            .to_array()
            .map(|v| v as usize)
    }

    fn side(faces: Vec2) -> usize {
        (faces.to_angle() / TAU * SIDES as f32)
            .round()
            .rem_euclid(SIDES as f32) as usize
    }

    fn new(floor: &Footing) -> Self {
        // What stands near each cell, so that few have to be asked.
        let mut solids = vec![vec![]; Self::COLS * Self::ROWS];
        for [lo, hi] in floor.solids() {
            let reach = HORSE.length() + STEP;
            let from = (lo - reach).max(AREA[0]);
            let to = (hi + reach).min(AREA[1] - STEP);
            if from.cmpge(to).any() {
                continue;
            }
            let ([x0, y0], [x1, y1]) = (Self::cell(from), Self::cell(to));
            for y in y0..=y1.min(Self::ROWS - 1) {
                for x in x0..=x1.min(Self::COLS - 1) {
                    solids[y * Self::COLS + x].push(Obstacle {
                        centre: 0.5 * (lo + hi),
                        along: Vec2::X,
                        half: 0.5 * (hi - lo),
                    });
                }
            }
        }
        let reached = vec![false; Self::COLS * Self::ROWS * SIDES];
        Self { solids, reached }
    }

    fn free(&self, centre: Vec2, along: Vec2) -> bool {
        let [x, y] = Self::cell(centre);
        let horse = Obstacle {
            centre,
            along,
            half: HORSE,
        };
        (3..Self::COLS - 3).contains(&x)
            && (3..Self::ROWS - 3).contains(&y)
            && !(self.solids[y * Self::COLS + x].iter()).any(|solid| solid.intersects(horse))
    }

    fn flood(&mut self, from: Vec2, faces: Vec2) {
        let mut open = VecDeque::from([(Self::cell(from), Self::side(faces))]);
        while let Some(([x, y], side)) = open.pop_front() {
            let place = (y * Self::COLS + x) * SIDES + side;
            let along = Vec2::from_angle(side as f32 * TAU / SIDES as f32);
            let centre = AREA[0] + STEP * Vec2::new(x as f32, y as f32);
            if self.reached[place] || !self.free(centre, along) {
                continue;
            }
            self.reached[place] = true;
            open.push_back(([x, y], (side + 1) % SIDES));
            open.push_back(([x, y], (side + SIDES - 1) % SIDES));
            for (dx, dy) in [
                (1, 0),
                (1, 1),
                (0, 1),
                (-1, 1),
                (-1, 0),
                (-1, -1),
                (0, -1),
                (1, -1),
            ] {
                let way = Vec2::new(dx as f32, dy as f32).normalize();
                if way.dot(along).abs() > 0.9 {
                    let to = [x.wrapping_add_signed(dx), y.wrapping_add_signed(dy)];
                    open.push_back((to, side));
                }
            }
        }
    }

    fn has(&self, at: Vec2, faces: Vec2) -> bool {
        let [x, y] = Self::cell(at);
        self.reached[(y * Self::COLS + x) * SIDES + Self::side(faces)]
    }
}

#[test]
#[ignore = "needs the prepared village and the yard"]
fn men_and_horses_get_to_every_place_of_the_yard() {
    let floor = floor();
    let (list, spots) = places();
    let ways = Ways::new(&floor, &[]);
    let lane = Vec3::from(numbers(&list["entry"]["lane"]["at"])).truncate();
    let mut wrong = vec![];
    for spot in &spots {
        let at = spot.at.truncate();
        let ground = floor.ground_height(at);
        if (ground - spot.at.z).abs() > 0.04 {
            wrong.push(format!(
                "{} lies at {} and not at {ground}",
                spot.name, spot.at
            ));
        }
        if spot.horse {
            continue;
        }
        if !floor.clear(at) {
            wrong.push(format!("{} is not clear", spot.name));
        }
        match ways.find(lane, at) {
            None => wrong.push(format!("no way to {}", spot.name)),
            Some(way) if way.length() > 4. * lane.distance(at) + 4. => {
                wrong.push(format!("{} metres to {}", way.length(), spot.name));
            }
            Some(_) => {}
        }
        // He stands on it as high as the ground is there.
        let eye = floor.step(at.extend(0.), Vec3::ZERO);
        if (eye.z - EYE - ground).abs() > 0.06 {
            wrong.push(format!(
                "his feet are {} off at {}",
                eye.z - EYE - ground,
                spot.name
            ));
        }
    }
    let mut range = Range::new(&floor);
    range.flood(lane, Vec2::from(numbers(&list["entry"]["lane"]["faces"])));
    for spot in spots.iter().filter(|s| s.horse) {
        let at = spot.at.truncate();
        if !range.free(at, spot.faces) {
            wrong.push(format!("no room for {}", spot.name));
        } else if !range.has(at, spot.faces) {
            wrong.push(format!("a horse does not get to {}", spot.name));
        }
    }
    // It is led into each stall on a way of its own.
    for stall in list["stalls"].as_array().unwrap() {
        let way: Vec<[Vec2; 2]> = (stall["way"].as_array().unwrap().iter())
            .map(|p| {
                let at = Vec3::from(numbers(&p["at"])).truncate();
                [at, Vec2::from(numbers(&p["faces"]))]
            })
            .collect();
        for ends in way.windows(2) {
            for t in (0..=20).map(|i| i as f32 * 0.05) {
                let [at, faces] = [0, 1].map(|k| ends[0][k].lerp(ends[1][k], t));
                if !range.free(at, faces.normalize()) {
                    wrong.push(format!(
                        "the way to the {} stall is not free at {at}",
                        stall["id"]
                    ));
                }
            }
        }
    }
    // In the middle of the yard it turns on the spot.
    let yard = Vec3::from(numbers(&list["entry"]["yard"]["at"])).truncate();
    for side in 0..SIDES {
        let along = Vec2::from_angle(side as f32 * TAU / SIDES as f32);
        if !range.free(yard, along) {
            wrong.push(format!("it does not turn at {yard}, side {side}"));
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
    assert!(spots.iter().filter(|s| s.horse).count() >= 9 && spots.len() >= 30);
}

#[test]
fn doors_and_gates_of_the_yard_are_wide_enough_for_a_horse_and_a_cart() {
    let (list, spots) = places();
    let wide = |name: &str| list[name]["wide"].as_f64().unwrap();
    assert!(wide("entry") >= 2.6 && wide("gate") >= 2.);
    assert!(wide("door") >= 1.25 && list["door"]["high"].as_f64().unwrap() >= 2.1);
    for spot in spots {
        assert!((spot.faces.length() - 1.).abs() < 0.01, "{}", spot.name);
    }
}

#[test]
#[ignore = "needs the prepared village and the yard"]
fn leaves_and_wheels_of_the_yard_turn_where_the_list_says() {
    let scene = scene();
    let floor = Footing::new(&scene).unwrap();
    let (list, _) = places();
    let leaves = list["leaves"].as_array().unwrap();
    assert_eq!(leaves.len(), 6);
    for leaf in leaves {
        let name = &leaf["id"];
        let [pivot, horn] = ["pivot", "horn"].map(|key| Vec3::from(numbers(&leaf[key])));
        let shut = Vec2::from(numbers(&leaf["shut"]));
        let turn = Vec2::from_angle(leaf["turn"].as_f64().unwrap() as f32);
        let lies = |p: Vec3| {
            let p = turn.rotate((p - pivot).truncate());
            Vec2::new(p.dot(shut), shut.perp_dot(p))
        };
        // Shut, it lies in the opening from its hinge to where it is held.
        let hand = lies(horn);
        assert!(hand.normalize().x > 0.99, "{name}: {hand}");
        let all = corners(&scene, &leaf["parts"]);
        let most = all.iter().map(|&p| lies(p).x).fold(0., f32::max);
        assert!((0.8..1.02).contains(&(hand.x / most)), "{name}: {most}");
        for p in all {
            let at = lies(p);
            assert!(at.x > -0.06 && at.y.abs() < 0.11, "{name}: {at}");
        }
        // As it stands now, its own barriers and no others are around it.
        for own in barriers(leaf) {
            let count = floor.solids().filter(|&solid| same(own, solid)).count();
            assert_eq!(count, 1, "{name}");
        }
    }
    let cart = &list["cart"];
    let [axle, left] = ["axle", "left"].map(|key| Vec3::from(numbers(&cart[key])));
    let radius = cart["radius"].as_f64().unwrap() as f32;
    for wheel in cart["wheels"].as_array().unwrap() {
        let hub = Vec3::from(numbers(&wheel["hub"]));
        assert!((hub - axle).cross(left).length() < 0.01, "{hub}");
        let all = corners(&scene, &wheel["parts"]);
        let from = |p: &Vec3| (*p - hub).cross(left).length();
        let far = all.iter().map(from).fold(0., f32::max);
        assert!((far - radius).abs() < 0.01, "a wheel of {far}");
        // It stands on the ground and hardly sinks in.
        let low = |p: &Vec3| p.z - floor.ground_height(p.truncate());
        let least = all.iter().map(low).fold(f32::MAX, f32::min);
        assert!((-0.06..0.012).contains(&least), "{least} over the ground");
    }
    for names in [&cart["body"], &json!([cart["trestle"], cart["chocks"]])] {
        assert!(corners(&scene, names).len() > 1000);
    }
    // A horse has room between the shafts once the trestle is gone.
    let horse = Obstacle {
        centre: Vec3::from(numbers(&cart["horse"])).truncate(),
        along: Vec3::from(numbers(&cart["ahead"])).truncate().normalize(),
        half: HORSE,
    };
    let own = barriers(cart);
    for solid in floor.solids() {
        let [lo, hi] = solid;
        let it = Obstacle {
            centre: 0.5 * (lo + hi),
            along: Vec2::X,
            half: 0.5 * (hi - lo),
        };
        let goes = own.iter().any(|&own| same(own, solid));
        assert!(goes || !it.intersects(horse), "{lo} to {hi} is in its way");
    }
}
