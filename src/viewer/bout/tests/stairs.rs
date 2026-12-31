//! The stairs of the houses under his boots, by the keys and the pointer as in
//! play. He goes up, about the room above and down again, and the lens follows
//! him.
use super::{
    super::super::{living::doors::Doors, understudy::Understudy},
    *,
};
use crate::{
    footing::lofts::{Loft, On},
    people::{
        joint::{HEAD, PELVIS},
        landmarks,
    },
    scene::Scene,
};

const HZ: f64 = 30.;
/// How thick the steps are, in metres.
const PLANK: f32 = 0.036;

/// One picture of a climb. All of it is written out for whoever looks for the
/// cause of a fault.
#[derive(Clone, Copy, Debug)]
#[expect(dead_code)]
struct Seen {
    time: f64,
    /// How far up the stairs he is and how far beside their middle.
    at: Vec2,
    eye: f32,
    on: Option<On>,
    /// The angle between his back and the plumb line, in degrees.
    lean: f32,
    /// How far the lowest point of either sole lies above the step below it.
    /// The steps are planks without a board between them, so a heel may lie
    /// under the next one.
    soles: [f32; 2],
    /// How deep any point of them is within a plank.
    wood: f32,
    /// From his eyes to the lens, whether nothing is between them, and where
    /// it is in the axes of the stairs.
    lens: f32,
    from: Vec3,
    sees: bool,
    /// It is in the open and not in the wood of the stairs or of the floor.
    open: bool,
    /// He is within the walls of the house.
    within: bool,
    down: bool,
}

struct Climb {
    rig: Rig,
    doors: Doors,
    loft: std::sync::Arc<Loft>,
    marks: Vec<landmarks::Landmark>,
    seen: Vec<Seen>,
}

impl Climb {
    fn new(duel: Duel, floor: Footing, doors: Doors) -> Self {
        let loft = doors.lofts()[0].clone();
        let mut rig = Rig::at_peace((duel, floor));
        // The other man is far away.
        let (second, away) = (rig.bout.duel.second(), Vec3::new(7., 7., 1.6));
        rig.bout.puts(second, away, Vec2::Y, &rig.floor);
        let marks = rig.player.man().landmarks();
        Self {
            rig,
            doors,
            loft,
            marks,
            seen: vec![],
        }
    }

    /// He stands before the stairs of this house and has them before him.
    fn begin(&mut self, loft: std::sync::Arc<Loft>) {
        self.loft = loft;
        let [foot, top, _] = self.loft.way();
        let start = foot + (foot - top).normalize() * 0.3;
        let rig = &mut self.rig;
        rig.floor.aloft = None;
        self.doors.leaves();
        if rig.bout.duel.down() {
            rig.bout.restart(home(), &rig.floor).unwrap();
        }
        let eye = rig.floor.step(start.extend(0.), Vec3::ZERO);
        rig.view = chase::control(eye, (top - foot).extend(0.));
        rig.player = Player::standing(rig.bout.duel.walk(0), rig.view);
        self.seen.clear();
    }

    fn note(&mut self, shown: &Shown, lens: Camera) {
        let (rig, loft) = (&self.rig, &self.loft);
        let frame = &shown.frames[0];
        let eye = rig.view.eye;
        let up =
            frame.joint(HEAD).point(Vec3::Z * 1.62) - frame.joint(PELVIS).point(Vec3::Z * 0.95);
        let places = landmarks::seen(&self.marks, frame);
        let above = ["left", "right"].map(|side| {
            let own = self.marks.iter().zip(&places).filter(|(mark, _)| {
                let sole = ["heel", "ball", "toe"]
                    .iter()
                    .any(|it| mark.name.ends_with(it));
                mark.name.starts_with(side) && sole
            });
            own.map(|(_, p)| p.z - rig.floor.ground_height(p.truncate()))
                .collect::<Vec<_>>()
        });
        let soles = above
            .each_ref()
            .map(|all| all.iter().copied().fold(f32::MAX, f32::min));
        let inside = above.iter().flatten().filter(|z| **z > -PLANK);
        let wood = inside.fold(0f32, |most, z| most.max(-z));
        let far = lens.eye.distance(eye);
        let sees = rig.floor.camera_distance(eye, lens.eye, 0.02) > far - 0.05;
        self.seen.push(Seen {
            time: rig.time,
            at: loft.along(eye.truncate()),
            eye: eye.z,
            on: rig.floor.aloft.as_ref().map(|it| it.on()),
            lean: up.normalize().z.acos().to_degrees(),
            soles,
            wood,
            lens: far,
            from: loft
                .along(lens.eye.truncate())
                .extend(lens.eye.z - loft.level),
            sees,
            open: loft.lets(lens.eye, 0.),
            within: loft.shelters(eye.truncate()),
            down: rig.bout.duel.down(),
        });
    }

    /// He goes to a point as in a review. Whether he gets there.
    fn goes(&mut self, to: Vec2) -> bool {
        let until = self.rig.time + 14.;
        while self.rig.time < until {
            let rig = &mut self.rig;
            let left = to - rig.view.eye.truncate();
            if left.length() < 0.09 {
                return true;
            }
            let level = left.normalize_or(rig.view.forward.truncate());
            let mut acts = vec![];
            let dt = (1. / HZ) as f32;
            let off = Understudy::look(&rig.view, level.extend(-0.2), dt, &mut acts);
            let goes = off < 0.12 || off < 0.6 && left.length() > 2.;
            acts.push(Act::Key(K::KeyW, goes));
            let now = rig.time;
            let acts: Vec<_> = acts.into_iter().map(|act| (now, act)).collect();
            let shown = rig.draw(now + 1. / HZ, &mut acts.iter());
            let lens = (rig.player).follow(rig.view, &rig.floor, dt, 16. / 9.);
            self.doors.climbs(&mut rig.floor, rig.view.eye);
            self.note(&shown, lens);
        }
        false
    }

    /// Up, about the room and down again. What went wrong, if anything did.
    fn climbs(&mut self) -> Vec<String> {
        let [foot, top, aside] = self.loft.way();
        let back = (foot - top).normalize();
        let ways = [
            ("up", top),
            ("off the landing", aside),
            ("about", aside + 0.8 * back),
            ("back", aside),
            ("to the landing", top),
            ("down", foot),
        ];
        let mut wrong = vec![];
        for (what, to) in ways {
            if !self.goes(to) {
                let last = self.seen.last();
                wrong.push(format!("he does not get {what}, {last:?}"));
                break;
            }
        }
        let mut worst = |what: &str, most: usize, bad: &dyn Fn(&Seen) -> bool| {
            let all: Vec<_> = self.seen.iter().filter(|it| bad(it)).collect();
            if all.len() > most {
                let count = all.len();
                wrong.push(format!("{what} in {count} pictures, first {:?}", all[0]));
            }
        };
        worst("he fell", 0, &|it| it.down);
        let events = self.rig.bout.duel.report()["events"].clone();
        let falls = events
            .as_array()
            .into_iter()
            .flatten()
            .filter(|it| it["kind"] == "down");
        falls.for_each(|it| println!("{it}"));
        worst("he leans", 0, &|it| it.lean > 20.);
        worst("he is outside", 0, &|it| !it.within);
        worst("his boots are in the wood", 4, &|it| it.wood > 0.025);
        worst("he floats", 4, &|it| it.soles[0].min(it.soles[1]) > 0.06);
        worst("the lens is in the wood", 1, &|it| !it.open);
        // It takes a moment to get past the edge of the floor above.
        worst("the lens does not see his head", 15, &|it| !it.sees);
        wrong
    }
}

/// A house with stairs of so many steps, each so high and so long.
fn house(high: f32, long: f32, steps: u32, east: bool) -> Loft {
    let (landing, wide, deep) = (0.62, 6.2, 4.6);
    let run = long * (steps - 1) as f32 + landing;
    let (x0, x1) = if east {
        (wide - 0.24 - run, wide - 0.24)
    } else {
        (0.24, 0.24 + run)
    };
    serde_json::from_value(serde_json::json!({
        "at": [-3., -2.], "yaw": 0.4, "foot": 0., "level": high * steps as f32,
        "room": [0.24, -0.1, wide - 0.24, deep - 0.24],
        "stairs": [x0, deep - 1.1, x1, deep - 0.24],
        "east": east, "steps": steps, "landing": landing, "solids": []}))
    .unwrap()
}

/// As steep as in the houses of York: up and down on his feet and upright, one
/// step after the other, and the lens goes with him.
#[test]
fn combat_steep_stairs_fell_nobody() {
    let mut wrong = vec![];
    for (high, long) in [
        (0.17, 0.26),
        (0.19, 0.22),
        (0.195, 0.2),
        (0.2, 0.194),
        (0.205, 0.18),
    ] {
        for east in [true, false] {
            let doors = Doors::with(vec![house(high, long, 13, east)]);
            let (duel, floor) = mannequins();
            let mut climb = Climb::new(duel, floor, doors);
            climb.begin(climb.loft.clone());
            let bad = climb.climbs();
            let most = climb.seen.iter().map(|it| it.lean).fold(0., f32::max);
            println!("{high} by {long}, {east}: he leans {most:.0}°, {bad:#?}");
            wrong.extend(bad);
        }
    }
    assert!(wrong.is_empty(), "{wrong:#?}");
}

/// Every so many-th house of York (`ENGLANDRPG_EACH`), with the two fitted men,
/// or the one named by `ENGLANDRPG_LOFT` with all that he does.
#[test]
#[ignore = "requires a prepared York and two fitted residents"]
fn he_climbs_the_stairs_of_york_on_his_feet() {
    let name = std::env::var_os("ENGLANDRPG_YORK").expect("name the scene of York");
    let scene = Scene::load(&PathBuf::from(name)).unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    let mut doors = Doors::default();
    doors.settle(&scene);
    let all = doors.lofts().to_vec();
    let one = std::env::var("ENGLANDRPG_LOFT").map(|it| it.parse::<usize>().unwrap());
    let each = std::env::var("ENGLANDRPG_EACH").map_or(29, |it| it.parse().unwrap());
    let some: Vec<usize> = match one {
        Ok(one) => vec![one],
        Err(_) => (0..all.len()).step_by(each).collect(),
    };
    let mut climb = Climb::new(fitted().0, floor, doors);
    let mut wrong = 0;
    for i in &some {
        climb.begin(all[*i].clone());
        let bad = climb.climbs();
        if one.is_ok() {
            climb.seen.iter().for_each(|it| println!("{it:.2?}"));
        }
        let most = climb.seen.iter().map(|it| it.lean).fold(0., f32::max);
        println!("{i} at {:?}: he leans {most:.0}°", all[*i].at);
        bad.iter().for_each(|it| println!("    {it}"));
        wrong += usize::from(!bad.is_empty());
    }
    println!("{wrong} of {} stairs are not right", some.len());
    assert!(wrong == 0);
}
