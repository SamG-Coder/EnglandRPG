//! People on their rounds, without a picture.
use super::*;
use crate::{
    combat::{Duel, tests::mannequins},
    parish::{Act, Lock},
    viewer::bout::{Lead, World},
    viewer::player::Player,
    weather::Sample,
};
use std::{collections::BTreeSet, env, path::PathBuf, time::Duration};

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
pub(in crate::viewer::living) const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -20], [0, 20]] }],
    "places": [
    { "id": "bed", "at": [-12, 8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "stand", "at": [2, -14], "faces": [-1, 0.5], "does": "work", "basis": "C" },
    { "id": "bunk", "at": [-12, -8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "stack", "at": [3, 14], "faces": [0, 1], "does": "work", "basis": "C" },
    { "id": "porch", "at": [-8.5, 1], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "field", "at": [25, 5], "faces": [0, -1], "next": [1, 0], "does": "work",
        "basis": "C" },
    { "id": "yard", "at": [-24, 14], "faces": [0, 1], "does": "work", "basis": "C" }
] }"#;
/// On the first morning both set out at six, less than a minute apart, and in
/// the evening at six again. Of the others nobody has a body.
pub(in crate::viewer::living) const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "south", "basis": "C", "legs": [
        { "from": 0.3472, "to": "stand", "wet": "bed" }, { "from": 11.4216, "to": "bed" }] },
    { "id": "north", "basis": "C", "legs": [
        { "from": 0.3617, "to": "stack" }, { "from": 11.6945, "to": "bunk" }] },
    { "id": "out", "basis": "C", "legs": [
        { "from": 1, "to": "field", "wet": "bunk" }, { "from": 11, "to": "bunk" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "south" },
    { "who": "alan", "pace": 1.35, "work": "north" },
    { "who": "john-carter", "work": "out" },
    { "who": "henry-rogerson", "work": "out" }
] }"#;

/// The live view without a picture.
pub(in crate::viewer::living) struct Stage {
    pub(in crate::viewer::living) living: Living,
    pub(in crate::viewer::living) bout: Bout,
    player: Player,
    pub(in crate::viewer::living) floor: Footing,
    pub(in crate::viewer::living) view: scene::Camera,
    pub(in crate::viewer::living) frames: Vec<Frame>,
    gate: Option<gate::Gate>,
    weather: Sample,
    /// How many times faster the clock goes.
    haste: f32,
    /// The lens stays beside this man instead of the player.
    beside: Option<usize>,
    /// How near any two of them have come to each other.
    nearest: f32,
    /// What the systems took for the last picture.
    pub(in crate::viewer::living) took: Duration,
}

pub(in crate::viewer::living) const CAST: [&str; 3] = ["william", "nicholas", "alan"];

impl Stage {
    fn new(cast: &[&str], rounds: &'static Rounds, floor: Footing, eye: Vec2) -> Self {
        Self::of(mannequins().0, cast, rounds, floor, eye)
    }

    /// Whoever of the cast has a place in this duel could fight.
    pub(in crate::viewer::living) fn of(
        duel: Duel,
        cast: &[&str],
        rounds: &'static Rounds,
        mut floor: Footing,
        eye: Vec2,
    ) -> Self {
        let cast: Vec<String> = cast.iter().map(|who| (*who).to_owned()).collect();
        let mut living = Living::new(cast.clone(), &["short-linen".into()], None).unwrap();
        // Nobody has anything to say to him that belongs to the story.
        for talk in crate::parish::story::talks() {
            living.parish.has_had(&talk.id);
        }
        let walk = |i: usize| duel.walk(if duel.can_fight(i) { i } else { i.min(1) });
        let walks: Vec<_> = (0..cast.len()).map(walk).collect();
        living
            .systems
            .doom
            .settle(walks.clone(), Place::Wharram, &mut floor);
        living.systems.law.settle(walks.clone());
        if rounds.place("smith-stand").is_some() {
            living.systems.labour.settle(walks.clone(), &mut floor);
        }
        if rounds.place("watch-south").is_some() {
            living.systems.watching.settle(walks.clone(), &mut floor);
        }
        let now = living.parish.now;
        let village = Village::new(rounds, walks, &cast, now, &mut floor).unwrap();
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
            gate: None,
            weather: Sample::default(),
            haste: 1.,
            beside: None,
            nearest: f32::MAX,
            took: Duration::ZERO,
        }
    }

    pub(in crate::viewer::living) fn small(eye: Vec2) -> Self {
        Self::with("alan", eye)
    }

    /// The small village, with this man in the south house. Alan has his
    /// place in the list instead.
    pub(in crate::viewer::living) fn with(who: &str, eye: Vec2) -> Self {
        let edge = Vec2::splat(30.);
        let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
        let rounds = ROUNDS.replace("alan", "?").replace(who, "alan");
        let rounds = Rounds::of(PLACES, &rounds.replace('?', who)).unwrap();
        let rounds = Box::leak(Box::new(rounds));
        Self::new(
            &["william", "nicholas", who],
            rounds,
            floor.with_solids(&HOUSES),
            eye,
        )
    }

    /// With other people and other places.
    pub(in crate::viewer::living) fn elsewhere(
        cast: &[&str],
        [places, rounds]: [&str; 2],
        floor: Footing,
        eye: Vec2,
    ) -> Self {
        let rounds = Rounds::of(places, rounds).unwrap();
        Self::new(cast, Box::leak(Box::new(rounds)), floor, eye)
    }

    /// One of the places of the game with its own days, on level ground.
    pub(in crate::viewer::living) fn real(cast: &[&str], place: Place, eye: Vec2) -> Self {
        let edge = Vec2::splat(700.);
        // Each of them lies as high as the locks between them have it.
        let high = match place {
            Place::Way => 40.,
            Place::York => 86.8,
            _ => 0.,
        };
        let floor = Footing::level([-edge, edge], eye).unwrap();
        let mut it = Self::new(cast, Rounds::at(place), floor.lies_at(high), eye);
        it.living.systems.place = place;
        it.living.parish.arrives(place);
        it
    }

    /// He goes over a lock into that place, as `Live::crosses` has it. Returns
    /// the one that he leaves.
    pub(in crate::viewer::living) fn crosses(&mut self, mut there: Self, lock: &Lock) -> Self {
        assert!(self.living.may_cross(&there.living));
        let by = lock.shift();
        (there.living).takes_over(&mut self.living, lock, &mut there.floor);
        there.bout.takes_over(&mut self.bout, by);
        there.view = self.view;
        there.view.eye += by;
        there.player = Player::standing(there.bout.duel.walk(0), there.view);
        there.weather = self.weather;
        std::mem::replace(self, there)
    }

    /// He is on his feet again. His legs do not bear it when a test pushes him
    /// along, and he has fallen by then.
    pub(in crate::viewer::living) fn gets_up(&mut self) {
        self.bout.restart(self.view, &self.floor).unwrap();
    }

    /// One picture, as `Live::draw` makes it.
    pub(in crate::viewer::living) fn draw(&mut self, dt: f32) {
        let man = self.beside.and_then(|man| self.frames.get(man));
        let lens = man.map(|man| {
            let to = man.root + Vec3::Z * 1.2;
            scene::Camera::new(to + Vec3::new(3., 1., 0.), to, 60.).unwrap()
        });
        // Ways are found before the next picture, as if a search took no time.
        self.village().finder.settle();
        let dt = self.living.pass(dt);
        self.living.jumped();
        if let Some(there) = self.living.moved(&self.floor) {
            self.view = there;
            self.gets_up();
        }
        if self.haste != 1. && self.living.passage.is_none() {
            let more = self.living.passed * f64::from(self.haste - 1.);
            self.living.parish.pass(more, false);
            self.living.passed += more;
        }
        let (reins, eye) = (self.bout.reins(), self.view.eye);
        let carried = (self.living).rides(dt, reins, eye, &mut self.floor);
        let world = World {
            player: &mut self.player,
            floor: &mut self.floor,
            gate: self.gate.as_mut(),
            errand: None,
            kept: self.living.keeps_him(),
            laden: self.living.is_laden(),
            way: self.living.way(),
            tether: self.living.tether(),
            carried,
        };
        let shown = self.bout.advance(dt, self.view, Lead::Player, world);
        self.view = shown.control;
        self.frames = shown.frames;
        let around = Around {
            floor: &mut self.floor,
            bout: Some(&mut self.bout),
            errand: None,
            gate: self.gate.as_mut(),
            view: self.view,
            lens: lens.unwrap_or(self.view),
            weather: self.weather,
        };
        let begun = Instant::now();
        (self.living.advance(dt, around, &mut self.frames)).unwrap();
        self.took = begun.elapsed();
        // The horses come after the men.
        let men = self.living.cast.len();
        assert!(self.frames.len() >= men);
        // Those who stand in each other's way may touch, but no more.
        for a in 1..men {
            for b in 0..a {
                self.nearest = self.nearest.min(self.at(a).distance(self.at(b)));
            }
        }
    }

    pub(in crate::viewer::living) fn press(&mut self, key: K) -> bool {
        let around = Around {
            floor: &mut self.floor,
            bout: Some(&mut self.bout),
            errand: None,
            gate: self.gate.as_mut(),
            view: self.view,
            lens: self.view,
            weather: self.weather,
        };
        self.living.press(key, around)
    }

    pub(in crate::viewer::living) fn run(&mut self, hz: f32, seconds: f32) {
        for _ in 0..(seconds * hz).round() as usize {
            self.draw(1. / hz);
        }
    }

    pub(in crate::viewer::living) fn at(&self, i: usize) -> Vec2 {
        self.frames[i].root.truncate()
    }

    fn village(&mut self) -> &mut Village {
        self.living.systems.folk.0.as_mut().unwrap()
    }

    /// He belongs there from now on, whatever the hour says, and sets out
    /// after so many seconds.
    fn belongs(&mut self, i: usize, place: &str, wait: f32) {
        let village = self.village();
        let man = &mut village.all[i - 1];
        man.place = village.rounds.place(place).unwrap();
        (man.goes, man.left, man.wait) = (Goes::Soon, 1e9, wait);
    }

    /// Both are there at once, and stay.
    pub(in crate::viewer::living) fn put(&mut self, places: [&str; 2]) {
        self.draw(1. / 60.);
        for (i, place) in (1..).zip(places) {
            self.belongs(i, place, 0.);
        }
        let village = self.living.systems.folk.0.as_mut().unwrap();
        let [first, second] = [0, 1].map(|i| {
            let man = &mut village.all[i];
            man.goes = Goes::Nowhere;
            village.rounds.spot(man.round.unwrap(), man.place)
        });
        let eye = self.floor.step(first[0].extend(0.), Vec3::ZERO);
        village.stood = Some([self.view.eye.truncate(), first[0]]);
        let man = self.bout.duel.second();
        self.bout.puts(man, eye, first[1], &self.floor);
        (village.others).put(0, second, &mut self.floor).unwrap();
    }

    /// Each of the others is there at once, and stays unless he is sent away.
    pub(in crate::viewer::living) fn stays(&mut self, spots: &[Vec2]) {
        self.draw(1. / 60.);
        let village = self.living.systems.folk.0.as_mut().unwrap();
        for (i, at) in spots.iter().enumerate() {
            let side = (self.view.eye.truncate() - at).normalize_or(Vec2::X);
            let man = &mut village.all[i];
            (man.goes, man.left, man.next) = (Goes::Nowhere, 1e9, None);
            (man.asked, man.way, man.since) = (None, None, None);
            match &mut village.all[i].feet {
                Feet::Duel => {
                    let eye = self.floor.step(at.extend(0.), Vec3::ZERO);
                    village.stood = Some([self.view.eye.truncate(), *at]);
                    let man = self.bout.duel.second();
                    self.bout.puts(man, eye, side, &self.floor);
                }
                Feet::Neighbour(n) => {
                    let there = [*at, side];
                    (village.others).put(*n, there, &mut self.floor).unwrap();
                }
                Feet::Point(there, way) => (*there, *way) = ([*at, side], None),
            }
        }
    }

    /// The player is there at once.
    pub(in crate::viewer::living) fn moves(&mut self, at: Vec2) {
        self.view.eye = self.floor.step(at.extend(0.), Vec3::ZERO);
    }

    /// His place, what he does there, and whether he stands as he should.
    pub(in crate::viewer::living) fn state(&self, i: usize) -> (&str, Option<Act>, bool) {
        let who = &self.living.cast[i];
        let man = &self.living.parish.folk[who];
        let Some(village) = &self.living.systems.folk.0 else {
            unreachable!();
        };
        let [round, place] = [village.rounds.number(who), village.rounds.place(&man.place)];
        let [spot, side] = village.rounds.spot(round.unwrap(), place.unwrap());
        let front = (self.frames[i].facing.unwrap() * Vec3::NEG_Y).truncate();
        let right = spot.distance(self.at(i)) < 0.1 && front.angle_to(side).abs() < 0.2;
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
    pass(&mut stage, 24. + 6.2 - hour);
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

/// Somebody who plays from a list is put somewhere else, and the duel begins
/// anew.
#[test]
fn a_duel_that_begins_anew_leaves_him_where_he_was() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(5.98);
    stage.run(30., 9.);
    let begins = |stage: &mut Stage| {
        let before = stage.at(1);
        let view = chase::control(FAR_AWAY.extend(crate::footing::EYE), Vec3::Y);
        stage.bout.restart(view, &stage.floor).unwrap();
        stage.draw(1. / 30.);
        let far = stage.at(1).distance(before);
        assert!(far < 0.1, "he is {far} m from where he was");
    };
    assert_eq!(stage.state(1).1, None);
    begins(&mut stage);
    stage.run(30., 40.);
    assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
    begins(&mut stage);
    stage.run(30., 1.);
    assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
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

/// One goes out of the house and the other one in. Whenever they meet, in the
/// door or before it, one of them makes room.
#[test]
fn two_who_meet_in_a_door_both_get_through() {
    let mut longest = 0f32;
    for (i, hz) in (0..20).zip([30., 60., 144., 60.].into_iter().cycle()) {
        let mut stage = Stage::small(FAR_AWAY);
        stage.living.go_on_to(12.);
        stage.put(["bed", "porch"]);
        stage.nearest = f32::MAX;
        let wait = 0.25 * i as f32;
        stage.belongs(1, "stand", 0.);
        stage.belongs(2, "bed", wait);
        let works = ("stand", Some(Act::Work), true);
        let sleeps = ("bed", Some(Act::Sleep), true);
        let mut took = 0f32;
        while [stage.state(1), stage.state(2)] != [works, sleeps] {
            stage.run(hz, 0.5);
            took += 0.5;
            assert!(
                took < 60.,
                "{hz} Hz, {wait} s: they are at {} and {}",
                stage.at(1),
                stage.at(2)
            );
        }
        longest = longest.max(took);
        assert!(stage.nearest > 0.55, "{hz} Hz: {} m", stage.nearest);
    }
    assert!(longest < 45., "{longest} s");
}

/// He waits, sees that there is no other way, steps aside, and goes on once
/// the door is free.
#[test]
fn who_finds_the_player_in_a_door_steps_aside_and_goes_in_later() {
    for hz in [30., 60., 144.] {
        let door = Vec2::new(-8.45, 4.1);
        let mut stage = Stage::small(door);
        stage.living.go_on_to(12.);
        stage.put(["stand", "stack"]);
        let eye = stage.view.eye;
        stage.belongs(2, "bed", 0.);
        stage.nearest = f32::MAX;
        let mut aside = false;
        for _ in 0..90 {
            stage.run(hz, 0.5);
            aside |= matches!(stage.village().all[1].goes, Goes::Aside);
        }
        assert!(aside && stage.nearest > 0.55, "{hz} Hz: {}", stage.nearest);
        assert_eq!(stage.view.eye, eye);
        assert!((0.8..5.).contains(&stage.at(2).distance(door)));
        stage.moves(FAR_AWAY);
        stage.run(hz, 40.);
        assert_eq!(stage.state(2), ("bed", Some(Act::Sleep), true), "{hz} Hz");
    }
}

/// Both have to go out and wait side by side until he is gone.
#[test]
fn two_behind_a_blocked_door_keep_apart_and_both_come_out() {
    for hz in [30., 60., 144.] {
        let door = Vec2::new(-8.45, 4.1);
        let mut stage = Stage::small(door);
        stage.living.go_on_to(12.);
        stage.put(["bed", "bed"]);
        stage.belongs(1, "stand", 0.);
        stage.belongs(2, "stack", 1.5);
        // They begin in the same place, and the first sets out at once.
        stage.run(hz, 1.);
        stage.nearest = f32::MAX;
        stage.run(hz, 99.);
        assert!(stage.nearest > 0.55, "{hz} Hz: {} m", stage.nearest);
        assert!([1, 2].iter().all(|i| stage.at(*i).y > 4.));
        stage.moves(FAR_AWAY);
        stage.run(hz, 60.);
        assert!(stage.nearest > 0.55, "{hz} Hz: {} m", stage.nearest);
        let works = |place| (place, Some(Act::Work), true);
        assert_eq!(stage.state(1), works("stand"), "{hz} Hz");
        assert_eq!(stage.state(2), works("stack"), "{hz} Hz");
    }
}

/// Whoever turns a leaf has a hand on its top rail, and takes hold and lets go
/// without a jerk, over the rail and not through the bars. If somebody has one
/// there: how many metres it is from the rail, how far the palm is from looking
/// down, how far the wrist is bent, and how far he is from having the leaf
/// before him and the hand at its free end.
fn hand_on_the_leaf(stage: &Stage, last: &mut [[Vec3; 2]; 2], hz: f32) -> Option<[f32; 4]> {
    let gate = stage.gate.as_ref().unwrap();
    let rails = [0, 1].map(|leaf| gate.rail(leaf));
    let mut holds = None;
    for i in [0, 1] {
        let village = stage.living.systems.folk.0.as_ref().unwrap();
        let (man, walk) = (&village.all[i], &village.walks[i]);
        let frame = &stage.frames[i + 1];
        for (hand, last) in last[i].iter_mut().enumerate() {
            let [at, looks, tip] = walk.palm(frame, hand);
            for (leaf, [rail, along]) in rails.iter().enumerate() {
                let [_, yard] = gate.end(leaf, gate.shut()[leaf]);
                let off = tip - *rail;
                let beside = off.truncate().dot(yard).abs() > 0.04;
                let on = (-1.3..0.1).contains(&off.dot(*along));
                assert!(beside || !on || off.z > -0.03, "{hz} Hz, {hand}: {off}");
            }
            let fast = at.distance(*last) * hz;
            assert!(*last == Vec3::ZERO || fast < 5., "{hz} Hz, {i}: {fast} m/s");
            *last = at;
            if let Some((leaf, _)) = man.turns()
                && man.rail.is_some_and(|(held, _)| held == hand)
                && man.grip >= 1.
            {
                let [rail, free] = rails[leaf];
                let right = frame.facing.unwrap() * Vec3::NEG_X;
                let side = right.dot(free) * [1., -1.][hand];
                let bent = Walk::wrist(frame, hand);
                holds = Some([at.distance(rail), 1. + looks.z, bent, 1. - side]);
            }
        }
    }
    holds
}

/// A fence with the gate in it stands between the two of them.
#[test]
fn the_gate_is_opened_and_shut_again_by_whoever_goes_through() {
    let fence = [[-0.28, -20., -0.04, 7.9], [-0.28, 11.5, -0.04, 20.]];
    for hz in [30., 60., 144.] {
        // Both ways, and with somebody in the way of the leaf. The rail is a
        // little lower on one side than on the other.
        for (player, late, high) in [([14., 9.], false, 0.57), ([-1.3, 8.3], true, 0.80)] {
            let edge = Vec2::splat(30.);
            let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
            let mut floor = floor.with_solids(&fence);
            let mut gate = gate::tests::pair().raised(high);
            floor.moving = gate.obstacles().to_vec();
            gate.set(&mut floor, [true; 2]);
            let rounds = Box::leak(Box::new(Rounds::of(PLACES, ROUNDS).unwrap()));
            let mut stage = Stage::new(&CAST, rounds, floor, player.into());
            stage.gate = Some(gate);
            // The second of them is always moved in full, the other one only
            // where somebody can see him.
            stage.beside = Some(2);
            stage.living.go_on_to(12.);
            stage.put(["stand", "yard"]);
            stage.belongs(1, "yard", 0.);
            stage.belongs(2, "stand", 0.);
            let eye = stage.view.eye;
            let mut open = 1f32;
            let mut last = [1f32; 2];
            let (mut palms, mut held) = ([[Vec3::ZERO; 2]; 2], 0.);
            let mut worst = [0f32; 4];
            let mut run = |stage: &mut Stage, seconds: f32| {
                for _ in 0..(seconds * hz) as usize {
                    stage.draw(1. / hz);
                    let shut = stage.gate.as_ref().unwrap().shut();
                    for (now, last) in shut.iter().zip(&mut last) {
                        assert!((now - *last).abs() < 1.2 / hz, "it jumps");
                        *last = *now;
                    }
                    open = open.min(shut[0].min(shut[1]));
                    if let Some(how) = hand_on_the_leaf(stage, &mut palms, hz) {
                        held += 1. / hz;
                        worst = std::array::from_fn(|i| worst[i].max(how[i]));
                    }
                }
                [open, held]
            };
            run(&mut stage, 25.);
            if late {
                // He cannot open it against somebody who stands behind it.
                stage.moves(Vec2::new(14., 9.));
            }
            let [open, held] = run(&mut stage, 75.);
            assert!((0.3..0.45).contains(&open), "{hz} Hz: {open}");
            assert!((5.0..25.).contains(&held), "{hz} Hz: {held} s");
            println!("{hz} Hz, {held} s: {worst:?}");
            let [off, tilt, bent, aside] = worst;
            assert!(off < 0.04 && tilt < 0.07 && bent < 0.65 && aside < 0.3);
            let gate = stage.gate.as_ref().unwrap();
            assert!(gate.closed() && gate.held.is_none(), "{:?}", gate.shut());
            let works = |place| (place, Some(Act::Work), true);
            assert_eq!(stage.state(1), works("yard"), "{hz} Hz {player:?}");
            assert_eq!(stage.state(2), works("stand"), "{hz} Hz {player:?}");
            assert!(late || stage.view.eye == eye);
        }
    }
}

/// Whether the duel moves somebody or not, the player does not swing the
/// gate into him. When he is gone, or stands behind it, it goes.
#[test]
fn the_player_shuts_the_gate_on_nobody() {
    let fence = [[-0.28, -20., -0.04, 7.9], [-0.28, 11.5, -0.04, 20.]];
    for (who, there) in [1, 2]
        .into_iter()
        .flat_map(|who| [0.3, 0.8].map(|there| (who, there)))
    {
        let edge = Vec2::splat(30.);
        let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
        let mut floor = floor.with_solids(&fence);
        let mut gate = gate::tests::pair().raised(0.57);
        floor.moving = gate.obstacles().to_vec();
        gate.set(&mut floor, [false; 2]);
        let hinge = gate.along(0).next().unwrap();
        let spot = hinge.lerp(gate.end(0, there)[0], 0.75);
        let at = format!("\"at\": [{}, {}]", spot.x, spot.y);
        let places = PLACES.replace("\"at\": [2, -14]", &at);
        let rounds = Box::leak(Box::new(Rounds::of(&places, ROUNDS).unwrap()));
        let view = gate.visit(&floor, 0).unwrap();
        let mut stage = Stage::new(&CAST, rounds, floor, view.eye.truncate());
        stage.gate = Some(gate);
        stage.living.go_on_to(12.);
        stage.put(if who == 1 {
            ["stand", "yard"]
        } else {
            ["yard", "stand"]
        });
        stage.view = view;
        stage.run(60., 0.5);
        let shuts = |stage: &mut Stage| {
            let men = stage.bout.duel.men();
            let gate = stage.gate.as_mut().unwrap();
            gate.interact(view, &stage.floor, false, &men)
        };
        assert_ne!(shuts(&mut stage), Some(""), "{who} at {spot}");
        stage.put(["bed", "yard"]);
        stage.draw(1. / 60.);
        assert_eq!(shuts(&mut stage), Some(""), "{who} has gone from {spot}");
    }
}

#[test]
fn who_is_spoken_to_stops_and_turns_round() {
    for hz in [30., 60., 144.] {
        let mut stage = Stage::small(FAR_AWAY);
        stage.living.go_on_to(12.);
        stage.put(["stand", "stack"]);
        let facing = |stage: &Stage, i: usize| {
            let front = stage.frames[i].facing.unwrap() * Vec3::NEG_Y;
            front.truncate()
        };
        // Whoever comes near only gets a look from him.
        let near = Vec2::new(3.6, -13.);
        stage.moves(near);
        stage.run(hz, 8.);
        assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
        stage.living.parish.call("nicholas", near, 60.);
        stage.run(hz, 3.);
        let to = (near - stage.at(1)).normalize();
        assert!(facing(&stage, 1).dot(to) > 0.97, "{}", facing(&stage, 1));
        stage.run(hz, 6.);
        assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
        // And on his way.
        stage.belongs(2, "stand", 0.);
        stage.run(hz, 4.);
        let from = stage.at(2) + Vec2::X * 3.;
        stage.living.parish.call("alan", from, 60.);
        stage.run(hz, 1.);
        let there = stage.at(2);
        stage.run(hz, 2.5);
        assert!(stage.at(2).distance(there) < 0.05);
        assert!(facing(&stage, 2).dot(Vec2::X) > 0.97);
        assert!(stage.living.parish.folk["alan"].called.is_some());
        stage.run(hz, 30.);
        assert!(stage.living.parish.folk["alan"].called.is_none());
        // Nicholas stands there already.
        let far = stage.at(2).distance(stage.at(1));
        assert!((0.8..1.3).contains(&far), "{hz} Hz: {far} m");
    }
}

#[test]
fn the_smith_turns_to_whoever_wants_to_trade_with_him() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.put(["stand", "stack"]);
    let near = Vec2::new(3.6, -13.);
    stage.moves(near);
    let to = (near - stage.at(1)).normalize();
    stage.view.forward = -to.extend(0.);
    let turned = |stage: &Stage| {
        let front = stage.frames[1].facing.unwrap() * Vec3::NEG_Y;
        front.truncate().dot(to) > 0.97
    };
    stage.run(30., 3.);
    assert_eq!(stage.living.hint, "X   Trade with Nicholas Smyth");
    assert!(!turned(&stage));
    assert!(stage.press(K::KeyX) && stage.living.wants_page().is_some());
    stage.run(30., 3.);
    assert!(turned(&stage));
    stage.run(30., 6.);
    assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
}

/// Nobody can see these two. They go on all the same.
#[test]
fn everybody_without_a_body_is_somewhere_all_the_same() {
    for (hz, haste) in [(30., 1.), (60., 3.), (144., 1.)] {
        let mut stage = Stage::small(FAR_AWAY);
        stage.haste = haste;
        stage.living.go_on_to(5.);
        stage.draw(1. / hz);
        let john = |stage: &Stage| stage.living.parish.folk["john-carter"].clone();
        let (place, does) = ("bunk".to_owned(), Some(Act::Sleep));
        assert_eq!((john(&stage).place, john(&stage).does), (place, does));
        assert_eq!(stage.living.parish.folk.len(), 4);
        let from = Vec2::from(john(&stage).at);
        // He sets out in the seventh hour and has some forty metres to go.
        let (mut walked, mut last, mut turns) = (0f32, from, BTreeSet::new());
        for _ in 0..(900. * hz / haste) as usize {
            stage.draw(1. / hz);
            let now = john(&stage);
            let at = Vec2::from(now.at);
            assert!(at.distance(last) < 1.6 / hz, "he jumps to {at}");
            walked += at.distance(last);
            last = at;
            turns.insert(format!("{} {:?}", now.place, now.does));
        }
        assert!((35.0..75.).contains(&walked), "{hz} Hz: {walked} m");
        assert_eq!(turns.len(), 3, "{turns:?}");
        let field = |stage: &Stage| {
            let folk = &stage.living.parish.folk;
            ["john-carter", "henry-rogerson"].map(|who| (folk[who].place.clone(), folk[who].at))
        };
        let spots = [[25., 5.], [26., 5.]].map(|at| ("field".to_owned(), at));
        assert_eq!(field(&stage), spots);
        // After a night in the dark they are in bed, and on their way in the
        // middle of it.
        stage.living.go_on_to(23.);
        stage.draw(1. / hz);
        assert_eq!(john(&stage).does, Some(Act::Sleep));
    }
}

#[test]
fn the_rain_sends_them_in_and_the_dry_ground_out_again() {
    let mut stage = Stage::small(FAR_AWAY);
    stage.living.go_on_to(9.);
    stage.run(30., 1.);
    let state = |stage: &Stage| {
        let folk = &stage.living.parish.folk;
        ["nicholas", "alan", "john-carter"].map(|who| folk[who].place.clone())
    };
    let dry = ["stand", "stack", "field"].map(str::to_owned);
    let wet = ["bed", "stack", "bunk"].map(str::to_owned);
    assert_eq!(state(&stage), dry);
    // A drizzle keeps nobody at home.
    stage.weather.rate = 0.13;
    stage.run(30., 30.);
    assert_eq!(state(&stage), dry);
    stage.weather.rate = 0.5;
    stage.run(30., 60.);
    assert_eq!(state(&stage), wet);
    assert_eq!(stage.state(1), ("bed", Some(Act::Sleep), true));
    // An hour after the rain it is still wet, and three hours after it dry.
    stage.weather.rate = 0.;
    stage.run(30., 240.);
    assert_eq!(state(&stage), wet);
    stage.run(30., 480.);
    assert_eq!(state(&stage), dry);
    assert_eq!(stage.state(1), ("stand", Some(Act::Work), true));
    // Where it rains already they are inside at once.
    let mut stage = Stage::small(FAR_AWAY);
    stage.weather.rate = 0.5;
    stage.living.go_on_to(9.);
    stage.draw(1. / 30.);
    assert_eq!(state(&stage), wet);
    assert_eq!(stage.state(1), ("bed", Some(Act::Sleep), true));
}

mod errands;
mod talk;
mod week;
mod wounds;

/// The player stands in the lane before both doors and turns round slowly.
#[test]
fn in_york_whoever_is_at_home_is_out_of_sight_and_nobody_sees_him_go() {
    let mut stage = Stage::small(Vec2::new(-1., -1.));
    stage.living.parish.place = crate::parish::Place::York;
    let who = "alan";
    let hidden = |stage: &Stage| stage.living.parish.hidden.contains(who);
    let mut went = 0;
    for (hour, begins) in [(5.9, true), (18.1, false)] {
        stage.living.go_on_to(hour);
        stage.draw(1. / 30.);
        assert_eq!(hidden(&stage), begins, "at {hour}");
        for i in 0..30 * 90 {
            let away = Vec2::from_angle(i as f32 / 30. * 0.4);
            stage.view = chase::control(stage.view.eye, away.extend(0.));
            let before = (hidden(&stage), stage.at(2));
            stage.draw(1. / 30.);
            if hidden(&stage) != before.0 {
                // The lens looks elsewhere, or a wall is before him.
                let feet = before.1.extend(0.);
                let looks = neighbours::seen(feet, true, &stage.view);
                let head = feet + 1.5 * Vec3::Z;
                let plain = looks && stage.floor.in_sight(stage.view.eye, head);
                assert!(!plain, "at {hour}: {feet}");
                went += 1;
            }
        }
        assert_eq!(hidden(&stage), !begins, "after {hour}");
    }
    assert_eq!(went, 2);
}

/// Alan and John Carter look alike. The body is with the one who is near the
/// player, and it goes from one to the other while he sees neither of them.
#[test]
fn whoever_is_near_has_the_body_that_two_share() {
    let mut stage = Stage::small(Vec2::new(26., -14.));
    let names = [vec![], vec![], vec!["john-carter".to_owned()]];
    stage.village().look_alike(&names).unwrap();
    stage.living.go_on_to(9.);
    stage.draw(1. / 30.);
    let places = [
        Vec2::new(2., -14.),
        Vec2::new(-24., 14.),
        Vec2::new(25., 5.),
    ];
    let spot = |who: &str| places[usize::from(who == "john-carter") + 1];
    // Neither goes anywhere, whatever the hour says.
    let settle = |stage: &mut Stage| {
        let village = stage.village();
        for man in &mut village.all[1..] {
            let place = if man.who == "alan" { "yard" } else { "field" };
            man.place = village.rounds.place(place).unwrap();
            man.left = 1e9;
        }
    };
    settle(&mut stage);
    let mut changes = 0;
    let views = [
        // He looks at the one without a body, and then away from him.
        (Vec2::new(26., -14.), "john-carter", "alan"),
        (Vec2::new(-26., -4.), "alan", "john-carter"),
        (Vec2::new(26., -14.), "john-carter", "alan"),
    ];
    for (eye, near, far) in views {
        stage.moves(eye);
        let looks = (spot(near) - eye).extend(0.);
        stage.view = chase::control(stage.view.eye, looks);
        stage.village().fresh = 1.;
        stage.village().stood = Some([eye; 2]);
        // Both have the time to get there.
        stage.run(30., 45.);
        assert_eq!(stage.living.cast[2], far, "he would see {near} appear");
        stage.view = chase::control(stage.view.eye, -looks);
        for _ in 0..3 {
            stage.draw(1. / 30.);
        }
        assert_eq!(stage.living.cast[2], near);
        assert!(
            stage.at(2).distance(spot(near)) < 1.5,
            "{near} is not there"
        );
        let folk = &stage.living.parish.folk;
        assert!(Vec2::from(folk[far].at).distance(spot(far)) < 1.5);
        changes += 1;
    }
    assert_eq!(changes, 3);
    // Whoever is spoken to keeps it.
    let until = stage.living.parish.now.after(3600.);
    let folk = &mut stage.living.parish.folk;
    folk.get_mut("john-carter").unwrap().called = Some(([20., 0.], until));
    stage.moves(Vec2::new(-26., -4.));
    stage.run(30., 1.);
    assert_eq!(stage.living.cast[2], "john-carter");
    // And whoever comes there at one blow finds the right one before him.
    let folk = &mut stage.living.parish.folk;
    folk.get_mut("john-carter").unwrap().called = None;
    let eye = Vec2::new(26., -14.);
    stage.moves(eye);
    let looks = (spot("alan") - Vec2::new(-26., -4.)).extend(0.);
    stage.run(30., 1.);
    assert_eq!(stage.living.cast[2], "john-carter");
    stage.moves(Vec2::new(-26., -4.));
    stage.view = chase::control(stage.view.eye, looks);
    stage.draw(1. / 30.);
    assert_eq!(stage.living.cast[2], "alan");
}

/// A shop with a wall on every side but for the opening over its board, which
/// is too narrow to walk through, and one door farther up the lane.
const SHOP: [[f32; 4]; 5] = [
    [-8., 2., -5., 2.3],
    [-8., -2., -5., -1.7],
    [-8., -2., -7.7, 2.3],
    [-5.3, 0.4, -5., 2.3],
    [-5.3, -2., -5., -0.1],
];
const TRADES: [&str; 2] = [
    r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -20], [0, 20]] }],
    "houses": [{ "id": "house", "bed": [[[-4, 12], [-1, 0]], [[-4, 9], [-1, 0]]], "table": [[[-4, 9], [-1, 0]]],
        "yard": [[[-4, 9], [1, 0]]], "basis": "C" }],
    "places": [
    { "id": "sells", "at": [-5.9, 0.15], "faces": [1, 0], "does": "work", "sells": "baker",
        "basis": "C" },
    { "id": "stand", "at": [2, -14], "faces": [-1, 0.5], "does": "work", "basis": "C" }
] }"#,
    r#"{ "about": "", "days": [
    { "id": "shop", "basis": "C", "legs": [
        { "from": 0.3617, "to": "sells" }, { "from": 5, "to": "stand" }, { "from": 8, "to": "sells" },
        { "from": 11.85, "to": "house-bed" }] },
    { "id": "lane", "basis": "C", "legs": [
        { "from": 0.3472, "to": "stand" }, { "from": 11.4216, "to": "house-bed" }] }
], "rounds": [
    { "who": "nicholas", "work": "lane", "lodges": "house" },
    { "who": "alan", "work": "shop", "lodges": "house" }
] }"#,
];

/// The player stands down the lane and turns round slowly.
#[test]
fn who_sells_in_a_shop_comes_to_the_board_from_inside_and_nobody_sees_it() {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
    let floor = floor.with_solids(&SHOP);
    let mut stage = Stage::elsewhere(&CAST, TRADES, floor, Vec2::new(-1., -9.));
    stage.living.parish.place = crate::parish::Place::York;
    let [door, board, stand] = [[-4., 9.], [-5.9, 0.15], [2., -14.]].map(Vec2::from);
    let hidden = |stage: &Stage| stage.living.parish.hidden.contains("alan");
    let near = |stage: &Stage, to: Vec2| stage.at(2).distance(to) < 1.2;
    let mut leaps = 0;
    for (hour, from, to) in [
        (5.9, door, board),
        (10.6, board, stand),
        (13.8, stand, board),
        (18.1, board, door),
    ] {
        stage.living.go_on_to(hour);
        stage.draw(1. / 30.);
        assert!(near(&stage, from), "at {hour}: {}", stage.at(2));
        assert_eq!(hidden(&stage), from == door, "at {hour}");
        for i in 0..30 * 150 {
            let away = Vec2::from_angle(i as f32 / 30. * 0.4);
            stage.view = chase::control(stage.view.eye, away.extend(0.));
            let (was, gone) = (stage.at(2), hidden(&stage));
            stage.draw(1. / 30.);
            let is = stage.at(2);
            if was.distance(is) < 0.5 {
                continue;
            }
            leaps += 1;
            assert!(near(&stage, door) || near(&stage, board), "{is}");
            for (at, there) in [(was, !gone), (is, !hidden(&stage))] {
                let feet = at.extend(0.);
                let looks = neighbours::seen(feet, true, &stage.view);
                let head = feet + 1.5 * Vec3::Z;
                let plain = looks && stage.floor.in_sight(stage.view.eye, head);
                assert!(!there || !plain, "at {hour}: from {was} to {is}");
            }
        }
        assert!(near(&stage, to), "after {hour}: {}", stage.at(2));
        assert_eq!(hidden(&stage), to == door, "after {hour}");
        assert!(stage.living.parish.at_work("alan") == (to != door));
    }
    // From the bed, to the door, in again, and to the bed.
    assert_eq!(leaps, 4);
}
