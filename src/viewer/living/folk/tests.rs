//! People on their rounds, without a picture.
use super::*;
use crate::{
    combat::tests::{fitted, mannequins},
    parish::Act,
    viewer::bout::{Lead, World},
    viewer::player::Player,
};
use std::{env, f32::consts::FRAC_PI_3, path::PathBuf};

/// Two houses on the west side of a lane, each with its door in the south
/// wall. Each man works at the other end of the lane.
const HOUSES: [[f32; 4]; 10] = [
    [-14., 10., -6., 10.3],
    [-14., 4., -13.7, 10.],
    [-6.3, 4., -6., 10.],
    [-14., 4., -9., 4.3],
    [-7.9, 4., -6., 4.3],
    [-14., -6., -6., -5.7],
    [-14., -12., -13.7, -6.],
    [-6.3, -12., -6., -6.],
    [-14., -12., -9., -11.7],
    [-7.9, -12., -6., -11.7],
];
const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -20], [0, 20]] }],
    "places": [
    { "id": "bed", "at": [-12, 8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "stand", "at": [2, -14], "faces": [-1, 0.5], "does": "work", "basis": "C" },
    { "id": "bunk", "at": [-12, -8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "stack", "at": [3, 14], "faces": [0, 1], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "rounds": [
    { "who": "nicholas", "pace": 1.25, "basis": "C", "work": [
        { "from": 6, "to": "stand" }, { "from": 18, "to": "bed" }] },
    { "who": "alan", "pace": 1.35, "basis": "C", "work": [
        { "from": 5.99, "to": "stack" }, { "from": 18.1, "to": "bunk" }] }
] }"#;

/// The live view without a picture.
struct Stage {
    living: Living,
    bout: Bout,
    player: Player,
    floor: Footing,
    view: scene::Camera,
    frames: Vec<Frame>,
    /// The lens stays beside this man instead of the player.
    beside: Option<usize>,
    /// How near any two of them have come to each other, and the seconds that
    /// each picture took.
    nearest: f32,
    took: Vec<f32>,
}

impl Stage {
    fn new(rounds: Rounds, mut floor: Footing, duel: crate::combat::Duel, eye: Vec2) -> Self {
        let cast = ["william", "nicholas", "alan"].map(str::to_owned);
        let mut living = Living::new(cast.to_vec(), &["short-linen".into()], None).unwrap();
        let walks = [0, 1, 1].map(|i| duel.walk(i)).to_vec();
        let village = Village::new(rounds, walks, &cast, &mut floor).unwrap();
        living.systems.folk = Folk(Some(village));
        let view = chase::control(floor.step(eye.extend(0.), Vec3::ZERO), Vec3::X);
        let player = Player::standing(duel.walk(0), view);
        let mut bout = Bout::new(Box::new(duel), view);
        let truce = Truce {
            eye: floor.step((eye + Vec2::Y * 2.).extend(0.), Vec3::ZERO),
            look: Vec2::X,
            armed: [false; 2],
            free: true,
        };
        bout.duel.agree(Some(truce));
        bout.restart(view, &floor).unwrap();
        Self {
            living,
            bout,
            player,
            floor,
            view,
            frames: vec![],
            beside: None,
            nearest: f32::MAX,
            took: vec![],
        }
    }

    fn small(eye: Vec2) -> Self {
        let edge = Vec2::splat(30.);
        let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
        let rounds = Rounds::of(PLACES, ROUNDS).unwrap();
        Self::new(rounds, floor.with_solids(&HOUSES), mannequins().0, eye)
    }

    /// One picture, as `Live::draw` makes it.
    fn draw(&mut self, dt: f32) {
        let man = self.beside.and_then(|man| self.frames.get(man));
        let lens = man.map(|man| {
            let to = man.root + Vec3::Z * 1.2;
            scene::Camera::new(to + Vec3::new(3., 1., 0.), to, 60.).unwrap()
        });
        let dt = self.living.pass(dt);
        self.living.jumped();
        let world = World {
            player: &mut self.player,
            floor: &mut self.floor,
            gate: None,
            errand: None,
            kept: false,
            way: None,
        };
        let shown = self.bout.advance(dt, self.view, Lead::Player, world);
        self.view = shown.control;
        self.frames = shown.frames;
        let around = Around {
            floor: &mut self.floor,
            bout: Some(&mut self.bout),
            errand: None,
            gate: None,
            view: self.view,
            lens: lens.unwrap_or(self.view),
            weather: Default::default(),
        };
        let begun = Instant::now();
        (self.living.advance(dt, around, &mut self.frames)).unwrap();
        self.took.push(begun.elapsed().as_secs_f32());
        assert_eq!(self.frames.len(), 3);
        // Those who stand in each other's way may touch, but no more.
        let at = [0, 1, 2].map(|i| self.at(i));
        for (a, b) in [(0, 1), (0, 2), (1, 2)] {
            self.nearest = self.nearest.min(at[a].distance(at[b]));
        }
    }

    fn run(&mut self, hz: f32, seconds: f32) {
        for _ in 0..(seconds * hz).round() as usize {
            self.draw(1. / hz);
        }
    }

    fn at(&self, i: usize) -> Vec2 {
        self.frames[i].root.truncate()
    }

    /// His place, what he does there, and whether he stands as he should.
    fn state(&self, i: usize) -> (&str, Option<Act>, bool) {
        let who = ["", "nicholas", "alan"][i];
        let man = &self.living.parish.folk[who];
        let Some(village) = &self.living.systems.folk.0 else {
            unreachable!();
        };
        let place = &village.rounds.places[village.rounds.number(&man.place).unwrap()];
        let front = (self.frames[i].facing.unwrap() * Vec3::NEG_Y).truncate();
        let right = Vec2::from(place.at).distance(self.at(i)) < 0.1
            && front.angle_to(place.faces.into()).abs() < 0.2;
        (&man.place, man.does, right)
    }
}

const FAR_AWAY: Vec2 = Vec2::new(18., -18.);

#[test]
fn they_leave_their_beds_and_stand_at_their_work_at_any_rate() {
    let mut roads: Vec<Vec<[Vec2; 2]>> = vec![];
    for hz in [30f32, 60., 144.] {
        let mut stage = Stage::small(FAR_AWAY);
        stage.living.go_on_to(5.95);
        stage.draw(1. / hz);
        let asleep = |place| (place, Some(Act::Sleep), true);
        assert_eq!([1, 2].map(|i| stage.state(i)), ["bed", "bunk"].map(asleep));
        let mut road = vec![];
        for _ in 0..10 {
            stage.run(hz, 5.);
            road.push([1, 2].map(|i| stage.at(i)));
        }
        let works = |place| (place, Some(Act::Work), true);
        assert_eq!(
            [1, 2].map(|i| stage.state(i)),
            ["stand", "stack"].map(works)
        );
        // They have met in the lane.
        let near = stage.nearest;
        assert!((0.55..3.).contains(&near), "{hz} Hz: {near} m");
        roads.push(road);
    }
    for (i, slow) in roads[0].iter().enumerate() {
        for road in &roads[1..] {
            for (a, b) in slow.iter().zip(road[i]) {
                assert!(a.distance(b) < 0.25, "{a} and {b} after {} s", 5 * i + 5);
            }
        }
    }
}

#[test]
fn a_night_in_the_dark_finds_everybody_in_his_bed() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.run(30., 1.);
    assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
    let pass = |stage: &mut Stage, hours: f64| {
        stage.living.passage = Some(Passage {
            seconds: hours * 3600.,
            asleep: false,
            age: 0.,
            line: "",
        });
        stage.run(30., 5.);
    };
    pass(&mut stage, 10.);
    assert_eq!(stage.state(1), ("bed", Some(Act::Sleep), true));
    assert_eq!(stage.state(2), ("bunk", Some(Act::Sleep), true));
    // Early in the morning both are on their way. The picture was dark for
    // two seconds only, and they go on in the light.
    let hour = stage.living.parish.now.hour();
    pass(&mut stage, 24. + 6.02 - hour);
    assert_eq!((stage.state(1).0, stage.state(1).1), ("stand", None));
    let before = stage.at(1);
    stage.run(30., 2.);
    let gone = stage.at(1).distance(before);
    assert!((2.0..2.6).contains(&gone), "{gone} m in two seconds");
}

#[test]
fn a_saved_village_goes_on_as_it_was_left() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(5.98);
    stage.run(30., 9.);
    let parish = stage.living.parish.clone();
    assert!([1, 2].iter().all(|i| stage.state(*i).1.is_none()));
    let mut again = Stage::small(FAR_AWAY);
    again.living.parish = parish;
    again.draw(1. / 30.);
    for i in [1, 2] {
        let far = stage.at(i).distance(again.at(i));
        assert!(far < 0.1, "he is {far} m from where he was");
    }
    again.run(30., 40.);
    assert_eq!(again.state(1), ("stand", Some(Act::Work), true));
    assert_eq!(again.state(2), ("stack", Some(Act::Work), true));
    // Who is struck down wakes up in the morning, and so do the others.
    again.living.carried_home();
    again.draw(1. / 30.);
    assert_eq!(again.state(2), ("bunk", Some(Act::Sleep), true));
}

/// The player stands in the lane, in the door and where somebody works.
#[test]
fn nobody_walks_over_the_player_or_stops_for_good() {
    for (at, comes) in [([0., -1.], true), ([-8.4, 3.6], false), ([2., -14.], true)] {
        let mut stage = Stage::small(at.into());
        stage.living.go_on_to(5.98);
        let eye = stage.view.eye;
        stage.run(60., 60.);
        assert_eq!(stage.view.eye, eye, "somebody pushed him at {eye}");
        assert!(stage.nearest > 0.55, "{} m from {eye}", stage.nearest);
        let near = stage.at(1).distance(Vec2::new(2., -14.));
        assert_eq!(near < 1.1, comes, "he came as far as {}", stage.at(1));
        assert_eq!(stage.state(2), ("stack", Some(Act::Work), true));
    }
}

#[test]
fn who_is_put_where_somebody_stands_stands_beside_him() {
    let mut stage = Stage::small(Vec2::new(-12., 8.));
    stage.living.go_on_to(23.);
    let eye = stage.view.eye;
    stage.run(60., 3.);
    let far = stage.at(1).distance(stage.at(0));
    assert!((0.9..1.5).contains(&far), "he is {far} m beside him");
    let (place, does, _) = stage.state(1);
    assert_eq!((place, does), ("bed", Some(Act::Sleep)));
    assert_eq!(stage.view.eye, eye);
}

/// The places and the ways of the real village.
fn village() -> Footing {
    let name = env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| PathBuf::from("out/holding/village.json"), PathBuf::from);
    let scene = Scene::load(&name).expect("load the actual playable export");
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    floor
}

fn day(duel: crate::combat::Duel, beside: Option<usize>) {
    let mut floor = village();
    let begun = Instant::now();
    let rounds = Rounds::read().unwrap();
    let ways = Ways::new(&floor, &rounds.lanes);
    println!(
        "the ground took {:.0} ms",
        begun.elapsed().as_secs_f32() * 1e3
    );
    for lane in &rounds.lanes {
        for ends in lane.windows(2) {
            assert!(floor.clear(ends[0]) && floor.clear(ends[1]), "{ends:?}");
            let eye = floor.step(ends[0].extend(0.), Vec3::ZERO);
            let far = ends[0].distance(ends[1]);
            let there = (0..(far * 4.) as usize).fold(eye, |eye, _| {
                floor.step(eye, ((ends[1] - ends[0]) * 0.25 / far).extend(0.))
            });
            let missed = there.truncate().distance(ends[1]);
            assert!(missed < 0.26, "{missed} m short of {}", ends[1]);
        }
    }
    for place in &rounds.places {
        assert!(
            floor.clear(place.at.into()),
            "nobody can be at {}",
            place.id
        );
    }
    // To the church, to the manor and to the oven it is far.
    for to in [
        [-55.2, -229.0],
        [-47.4, 124.],
        [10.6, -53.04],
        [44.8, -23.2],
    ] {
        let begun = Instant::now();
        let way = ways.find(Vec2::new(-15.1, 35.75), to.into()).unwrap();
        let took = begun.elapsed().as_secs_f32() * 1e3;
        println!("{:6.1} m to {to:?} in {took:.0} ms", way.length());
        for i in 0..(way.length() * 10.) as usize {
            assert!(floor.clear(way.at(0.1 * i as f32)));
        }
    }
    let table = Vec2::new(-5.97, 15.806);
    let begun = Instant::now();
    floor.moving.truncate(2);
    let mut stage = Stage::new(rounds, floor, duel, table);
    println!(
        "settled after {:.0} ms",
        begun.elapsed().as_secs_f32() * 1e3
    );
    stage.beside = beside;
    let mut turned = 0f32;
    stage.draw(1. / 60.);
    for (hour, until, places) in [
        (5.5, 6.7, ["smith-stand", "corn-stack"]),
        (11.8, 12.7, ["north-house-hearth", "south-house-hearth"]),
        (12.95, 13.5, ["smith-stand", "cart"]),
        (18., 18.8, ["north-house-hearth", "south-house-hearth"]),
        (19.95, 20.7, ["north-house-bed", "south-house-bed"]),
    ] {
        stage.living.go_on_to(hour);
        let mut last = [(0., Vec2::ZERO); 2];
        for picture in 0.. {
            let now = stage.living.parish.now.hour();
            if now > until {
                break;
            }
            stage.draw(1. / 60.);
            let [smith, alan] = [1, 2].map(|i| stage.at(i));
            assert!(!stage.bout.duel.other_down(), "the smith fell at {smith}");
            if picture % 240 == 0 {
                println!("{now:6.3}  {smith:5.1}  {alan:5.1}");
            }
            // While nobody sees him he keeps his pose and is only a point.
            for (frame, last) in stage.frames[1..].iter().zip(&mut last) {
                let front = (frame.facing.unwrap() * Vec3::NEG_Y).truncate();
                if frame.time != last.0 && last.1 != Vec2::ZERO {
                    turned = turned.max(front.angle_to(last.1).abs());
                }
                *last = (frame.time, front);
            }
        }
        for (i, place) in places.iter().enumerate() {
            let (at, does, right) = stage.state(i + 1);
            println!("{until:5.2}  {at}  {does:?}  {}", stage.at(i + 1));
            assert_eq!((at, does.is_some(), right), (*place, true, true));
        }
    }
    stage.took.sort_by(f32::total_cmp);
    let [half, most, worst] = [0.5, 0.99, 1.]
        .map(|part| stage.took[(part * (stage.took.len() - 1) as f32) as usize] * 1e3);
    println!("a picture took {half:.3} ms, 99 in 100 {most:.3} ms, the worst {worst:.3} ms");
    println!("never nearer than {:.2} m", stage.nearest);
    println!("never turned by more than {turned:.3} in one picture");
    assert!(stage.nearest > 0.55 && turned < FRAC_PI_3 / 6.);
}

#[test]
#[ignore = "requires a prepared Village"]
fn two_men_live_a_day_on_the_real_ground() {
    day(mannequins().0, None);
}

#[test]
#[ignore = "requires a prepared Village and the two fitted residents"]
fn two_fitted_men_live_a_day_on_the_real_ground() {
    day(fitted().0, Some(2));
}
