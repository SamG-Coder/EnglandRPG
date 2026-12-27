//! A night on the watch, without a picture.
use super::{
    staff::{HIGH, Staff},
    *,
};
use crate::{
    parish::{Calling, Date, Moment},
    people::{
        Locomotion,
        stroke::search::{TALL, bends},
        tests::level,
    },
    viewer::living::folk::tests::Stage,
    ways::Ways,
};
use std::collections::BTreeMap;

/// A man who has a staff and goes about on level ground.
struct Walker {
    walk: Walk,
    gait: Locomotion,
    at: Vec2,
    staff: Staff,
    frame: Frame,
}

/// How it is with him in one picture: how far his hand is from the staff and
/// how his arm is bent, where the foot of the staff is, and the hand as he
/// sees it.
struct Seen {
    pains: [f32; 4],
    foot: Vec3,
    hand: Vec3,
}

impl Walker {
    fn new(height: f32) -> Self {
        let walk = level(height);
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        let frame = gait.step(&walk, Vec3::ZERO, 0., |_| 0.).frame;
        let staff = Staff::beside(&frame);
        Self {
            walk,
            gait,
            at: Vec2::ZERO,
            staff,
            frame,
        }
    }

    fn goes(&mut self, velocity: Vec2, dt: f32) -> Seen {
        self.at += velocity * dt;
        let feet = self.at.extend(0.);
        self.frame = self.gait.step(&self.walk, feet, dt, |_| 0.).frame;
        let held = self.staff.step(&self.walk, &self.frame, dt, |_| 0.);
        let hands = [Some(held), None];
        let [missed, _] = hold(&self.walk, &mut self.frame, Trunk::default(), hands);
        let [bend, roll, elbow] = bends(&self.walk, &self.frame, 0);
        Seen {
            pains: [missed, bend, roll.abs(), elbow],
            foot: placed(&self.frame, held.thing).transform_point3(Vec3::NEG_Z * HIGH),
            hand: held.thing.point(Vec3::Z * held.at),
        }
    }
}

/// So fast he goes at this second, and what one calls that.
fn wish(at: f32) -> (Vec2, &'static str) {
    let ahead = Vec2::NEG_Y;
    match at {
        ..1. => (Vec2::ZERO, "stands"),
        ..7. => (1.6 * ahead, "walks"),
        ..10. => (1.6 * Vec2::X, "turns"),
        ..12. => (1.6 * Vec2::Y, "turns"),
        ..14. => (Vec2::ZERO, "stops"),
        ..16. => (1.1 * ahead, "turns"),
        ..20. => (4. * ahead, "runs"),
        ..23. => (1.6 * ahead, "slows"),
        _ => (Vec2::ZERO, "stops"),
    }
}

#[test]
fn he_walks_stands_and_runs_with_the_staff_and_it_never_hurts() {
    let mut bad = vec![];
    for height in TALL {
        for hz in [30f32, 60., 144.] {
            let mut man = Walker::new(height);
            let mut velocity = Vec2::ZERO;
            let mut worst = BTreeMap::<&str, [f32; 5]>::new();
            let mut last: Option<Seen> = None;
            let mut steps = vec![];
            for k in 0..(25. * hz) as usize {
                let at = k as f32 / hz;
                let (goal, doing) = wish(at);
                // Nobody starts or stops at once.
                velocity += (goal - velocity).clamp_length_max(9. / hz);
                let seen = man.goes(velocity, 1. / hz);
                let it = worst.entry(doing).or_default();
                for (worst, now) in it.iter_mut().zip(seen.pains) {
                    *worst = worst.max(now);
                }
                if let Some(last) = &last {
                    it[4] = it[4].max(seen.hand.distance(last.hand) * hz);
                    // While it is on the ground it stays where it is.
                    let on = |it: &Seen| it.foot.z.abs() < 1e-4;
                    if on(&seen) && on(last) && seen.foot.distance(last.foot) > 1e-3 {
                        bad.push(format!("it slides at {at:.2} s, {hz} Hz"));
                    }
                    if on(&seen) != on(last) && hz == 60. && at < 7. {
                        steps.push(format!("{at:.2}"));
                    }
                }
                last = Some(seen);
            }
            println!("{height} at {hz} Hz: {worst:.3?}\n{}", steps.join(" "));
            for (doing, [missed, bend, roll, elbow, fast]) in worst {
                let fits = missed < 0.01 && bend < 40. && roll < 78. && elbow < 136.;
                // He turns by up to nine radians a second.
                if !fits || fast > 7. {
                    bad.push(format!(
                        "{doing}: {missed:.3} {bend:.0} {roll:.0} {elbow:.0}"
                    ));
                }
            }
        }
    }
    assert!(bad.is_empty(), "{bad:#?}");
}

const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [
        [-1.9, -68], [-0.7, -60], [-2.8, -45], [1.78, -24], [2.4, -14], [2.5, 9.7],
        [2.95, 33], [9.7, 48], [16.3, 59.9]] }],
    "places": [
    { "id": "watch-south", "at": [-1.4, -66], "faces": [0, -1], "does": "watch", "basis": "C" },
    { "id": "yard", "at": [-14, -40], "faces": [1, 0], "does": "work", "basis": "C" },
    { "id": "stack", "at": [-14, 0], "faces": [1, 0], "does": "work", "basis": "C" },
    { "id": "bed", "at": [-10, -4], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "bunk", "at": [10, 20], "faces": [1, 0], "does": "sleep", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "constable", "basis": "C", "legs": [
        { "from": 0.2, "to": "yard" }, { "from": 13.8, "to": "bunk" }] },
    { "id": "alan", "basis": "C", "legs": [
        { "from": 0.5, "to": "stack" }, { "from": 12.5, "to": "bed" }] }
], "rounds": [
    { "who": "henry-rogerson", "pace": 1.3, "work": "constable" },
    { "who": "alan", "pace": 1.35, "work": "alan" }
] }"#;
const FIRST: [&str; 3] = ["william", MASTER, "alan"];
const LAST: [&str; 3] = ["william", "alan", MASTER];

/// The lane from its south end to its north end, and the people in it.
struct Night {
    it: Stage,
    hz: f32,
    velocity: Vec2,
    /// The worst of each thing that he does, as in `Seen`.
    pains: BTreeMap<String, [f32; 4]>,
    blows: Vec<Blow>,
}

impl Night {
    fn new(cast: [&str; 3], hz: f32, eye: Vec2) -> Self {
        let ends = [Vec2::new(-30., -76.), Vec2::new(30., 72.)];
        let floor = Footing::level(ends, eye).unwrap();
        let mut it = Stage::elsewhere(&cast, [PLACES, ROUNDS], floor, eye);
        let (year, month, day) = (1368, 9, 5);
        it.living.parish.now = Moment::at(Date { year, month, day }, 19.2);
        it.living.systems.watching.doors.all_there();
        let calling = Calling::of("watch").unwrap();
        assert_eq!(it.living.parish.serve(calling), Some(true));
        it.draw(0.);
        Self {
            it,
            hz,
            velocity: Vec2::ZERO,
            pains: BTreeMap::new(),
            blows: vec![],
        }
    }

    /// It is late, he has had lantern and staff for a while, and he is here.
    fn is_out(&mut self, at: Vec2) {
        self.it.living.go_on_to(22.);
        let parish = &mut self.it.living.parish;
        parish.beat.out = true;
        parish.man.torch = Some(lantern());
        self.draw();
        self.it.moves(at);
        self.runs(1.);
    }

    /// None of all that has hurt his arm.
    fn is_easy(&self) {
        let hurts = |it: &(&String, &[f32; 4])| {
            let [missed, bend, roll, elbow] = *it.1;
            missed > 0.01 || bend > 40. || roll > 78. || elbow > 136.
        };
        let bad: Vec<_> = self.pains.iter().filter(hurts).collect();
        assert!(bad.is_empty(), "{} Hz: {bad:.3?}", self.hz);
    }

    fn draw(&mut self) {
        self.it.draw(1. / self.hz);
        let struck = self.it.living.systems.watching.struck.take();
        self.blows.extend(struck.map(|(blow, _)| blow));
        let watching = &self.it.living.systems.watching;
        let act = watching.doing.as_ref();
        let act = act.filter(|it| it.approach.is_none());
        let doing = act.map_or("goes".into(), |it| format!("{:?}", it.act));
        let has = watching.own.is_some() || act.is_some();
        if has {
            let [bend, roll, elbow] = bends(&watching.walks[0], &self.it.frames[0], 0);
            // A turn on his heel lets him sink for a moment, and his hand is
            // too high on the staff until he stands again.
            let root = self.it.frames[0].root;
            if root.z < self.it.floor.ground_height(root.truncate()) - 0.1 {
                return;
            }
            let now = [watching.missed, bend, roll.abs(), elbow];
            if bend > 40. {
                let low = self.it.floor.ground_height(root.truncate()) - root.z;
                println!("wrist {bend:.0}, elbow {elbow:.0} at {root:.2}, {low:.3} low");
            }
            let worst = self.pains.entry(doing).or_default();
            *worst = std::array::from_fn(|k| worst[k].max(now[k]));
        }
    }

    fn runs(&mut self, seconds: f32) {
        for _ in 0..(seconds * self.hz) as usize {
            self.draw();
        }
    }

    fn looks(&mut self, at: Vec2) {
        let way = (at - self.it.view.eye.truncate()).normalize_or(Vec2::Y);
        self.it.view = chase::control(self.it.view.eye, way.extend(-0.1));
    }

    /// He walks there, and does not start or stop at once.
    fn walks(&mut self, to: Vec2) {
        for _ in 0..(200. * self.hz) as usize {
            let at = self.it.view.eye.truncate();
            let calls = self.it.living.hint().contains("Who goes there");
            if at.distance(to) < 0.03 || calls && self.velocity.length() < 0.1 {
                self.velocity = Vec2::ZERO;
                return;
            }
            self.looks(to);
            let fast = if calls { 0_f32 } else { 1.6 };
            let goal = (3. * (to - at)).clamp_length(fast.min(0.1), fast);
            self.velocity += (goal - self.velocity).clamp_length_max(9. / self.hz);
            self.it.moves(at + self.velocity / self.hz);
            self.draw();
        }
        panic!("he does not get to {to}: {}", self.it.view.eye);
    }

    /// He looks there and does what X says, until he is free again.
    fn does(&mut self, at: Vec2, line: &str) {
        self.looks(at);
        self.draw();
        self.draw();
        let hint = self.it.living.hint();
        assert!(hint.contains(line), "{hint} instead of {line}");
        assert!(self.it.press(K::KeyX));
        for _ in 0..(20. * self.hz) as usize {
            self.draw();
            if self.it.living.systems.watching.doing.is_none() {
                return;
            }
        }
        panic!("he does not {line}");
    }

    /// Somebody without a light comes towards him. He calls, and sends him
    /// home or lets him pass.
    fn is_met_by(&mut self, who: &str, sends: bool) -> bool {
        if !self.it.living.systems.watching.strays.is_out() {
            return false;
        }
        let i = self.it.living.cast.iter().position(|it| it == who);
        let i = i.unwrap();
        let until = |night: &mut Self, line: &str| {
            for _ in 0..(40. * night.hz) as usize {
                night.looks(night.it.at(i));
                night.draw();
                if night.it.living.hint().contains(line) {
                    return;
                }
            }
            panic!("no {line}, {} from him", night.it.at(i));
        };
        until(self, "Who goes there");
        assert!(self.it.press(K::KeyX));
        self.runs(1.);
        let stood = self.it.at(i);
        let to = self.it.view.eye.truncate().lerp(stood, 0.6);
        self.walks(to);
        until(self, "Let him pass");
        println!(
            "{} he stands {:.1} m away",
            self.hears(),
            stood.distance(to)
        );
        assert!(self.it.at(i).distance(stood) < 0.3);
        let front = (self.it.frames[i].facing.unwrap() * Vec3::NEG_Y).truncate();
        assert!(front.dot((to - stood).normalize()) > 0.9, "he turns to him");
        assert!(self.it.press(if sends { K::KeyX } else { K::KeyN }));
        self.draw();
        println!("{}", self.hears());
        let met = self.it.living.parish.beat.met;
        assert_eq!(met, Some(if sends { Met::Sent } else { Met::Passed }));
        self.runs(12.);
        let went = self.it.at(i);
        assert!(went.distance(stood) > 4., "{stood} to {went}");
        true
    }

    fn hears(&self) -> &'static str {
        self.it.living.cue.map_or("", |it| it.0)
    }
}

#[test]
fn a_whole_night_from_the_lantern_to_the_money() {
    for (cast, hz) in [(FIRST, 60.), (LAST, 30.), (FIRST, 144.)] {
        let mut night = Night::new(cast, hz, Vec2::new(-1., -58.));
        let had = night.it.living.parish.man.purse.sum();
        let i = cast.iter().position(|who| *who == MASTER).unwrap();
        // The constable comes to his place, and has lantern and staff there.
        night.runs(120.);
        let watching = &night.it.living.systems.watching;
        assert!(watching.there, "he is at {}", night.it.at(i));
        assert!(watching.staff.is_some());
        night.walks(Vec2::new(-1.3, -63.8));
        night.does(SOUTH[0], "Take the lantern and the staff");
        let parish = &night.it.living.parish;
        assert!(parish.beat.out && parish.man.torch.as_ref().is_some_and(is_his));
        println!("{hz} Hz: {:.1} h, {}", parish.now.hour(), night.hears());
        let mut met = 0;
        for round in 0..2 {
            for to in [[-2.8, -45.], [1.78, -24.], [2.5, -5.]] {
                night.walks(to.into());
                if round == 0 && night.is_met_by("alan", hz != 30.) {
                    met += 1;
                    night.walks(to.into());
                }
            }
            for to in [[2.5, 9.7], [2.95, 33.], [9.7, 48.], [12.5, 54.]] {
                night.walks(to.into());
            }
            assert!(night.it.living.parish.beat.turned);
            for to in [[2.95, 33.], [2.4, -14.], [-2.8, -45.], [-1.2, -63.6]] {
                night.walks(to.into());
            }
            println!(
                "{:.1} h, {}",
                night.it.living.parish.now.hour(),
                night.hears()
            );
            night.runs(1.);
        }
        assert_eq!(met, 1);
        assert_eq!(night.it.living.parish.man.purse.sum(), had);
        night.does(SOUTH[0], "Give back the lantern and the staff");
        let parish = &night.it.living.parish;
        println!("{:.1} h, {}", parish.now.hour(), night.hears());
        assert!(!parish.beat.out && parish.man.torch.is_none());
        assert_eq!(parish.man.purse.sum(), had + 4);
        assert!(parish.service.paid && parish.next_task().is_none());
        assert!(
            (0. ..4.).contains(&parish.now.hour()),
            "it is past midnight"
        );
        println!("{:.3?}", night.pains);
        night.is_easy();
    }
}

#[test]
fn the_lantern_that_he_puts_down_on_the_watch_is_not_stolen_when_he_takes_it_up() {
    let mut night = Night::new(FIRST, 30., Vec2::new(-1., -58.));
    night.runs(120.);
    night.walks(Vec2::new(-1.3, -63.8));
    night.does(SOUTH[0], "Take the lantern and the staff");
    night.walks(Vec2::new(-1., -58.));
    let it = &mut night.it;
    let lantern = it.living.parish.man.give(parish::At::Torch).unwrap();
    assert!(is_his(&lantern));
    (it.living).put_down(lantern, &it.floor, it.view.eye, 1.6);
    night.draw();
    let lies = |it: &Stage| {
        it.living
            .parish
            .lying
            .iter()
            .position(|on| is_his(&on.thing))
    };
    let i = lies(&night.it).unwrap();
    assert!(night.it.living.parish.lying[i].lent);
    assert!(
        night
            .it
            .living
            .parish
            .take_torch(i)
            .is_some_and(|it| is_his(&it))
    );
    night.runs(5.);
    let parish = &night.it.living.parish;
    assert!(parish.deeds.is_empty() && parish.asked.is_none() && lies(&night.it).is_none());
}

/// Every place of such a night, on the real ground.
#[test]
#[ignore = "needs the prepared village and the yard"]
fn nobody_stands_in_a_wall_and_a_way_leads_to_every_place() {
    let floor = crate::footing::yard_tests::floor();
    let ways = Ways::new(&floor, &parish::Rounds::all().lanes);
    let mut places = vec![SOUTH[0], SPARE, NORTH];
    places.extend((0..3).map(|i| Doors::stand(i)[0]));
    places.extend(Strays::places());
    // Before the constable there is room for the one who comes to him.
    let sides = [0f32, 0.4, -0.4].map(|turn| Vec2::from_angle(turn).rotate(SOUTH[1]));
    places.extend(sides.map(|side| SOUTH[0] + APART * side));
    for at in places {
        assert!(floor.clear(at), "{at} is in a wall");
        let way = ways.find(Vec2::new(1.78, -24.), at);
        let long = way.unwrap_or_else(|| panic!("no way to {at}")).length();
        assert!(
            long < 1.4 * at.distance(Vec2::new(1.78, -24.)) + 6.,
            "{long} m to {at}"
        );
    }
    for i in 0..3 {
        // The staff stands beside the wall and not in it.
        let foot = Doors::leans(i, &floor)[0].truncate();
        let far = (floor.solids()).map(|[lo, hi]| foot.distance(foot.clamp(lo, hi)));
        let far = far.fold(f32::MAX, f32::min);
        assert!(
            (0.05..0.4).contains(&far),
            "{i}: {foot} is {far} m from the wall"
        );
    }
}

#[test]
fn he_leans_his_staff_beside_a_door_and_knocks() {
    for hz in [30f32, 60., 144.] {
        let mut night = Night::new(FIRST, hz, Vec2::new(-1., -58.));
        night.is_out(Vec2::new(-10.8, -8.9));
        night.blows.clear();
        night.does(Vec2::new(-11.1, -6.7), "Try whether the door is shut");
        night.blows.retain(|it| *it != Blow::Staff);
        assert_eq!(night.blows, [Blow::Door; 2]);
        assert!(night.it.living.parish.beat.tried.iter().eq([&0]));
        assert!(night.it.living.systems.watching.own.is_some());
        // Once is enough.
        night.runs(1.);
        assert!(!night.it.living.hint().contains("door"));
        println!("{hz} Hz: {:.3?}", night.pains);
        night.is_easy();
    }
}

#[test]
fn the_staff_falls_when_he_needs_his_hand_and_he_takes_it_up_again() {
    for hz in [30f32, 60., 144.] {
        let mut night = Night::new(FIRST, hz, Vec2::new(-1., -58.));
        night.is_out(Vec2::new(-2.8, -45.));
        night.blows.clear();
        night.it.living.parish.man.held = Some(Thing::new("loaf"));
        night.runs(1.5);
        assert_eq!(night.blows, [Blow::Staff]);
        assert!(night.it.living.parish.beat.lies.is_some());
        let staff = night.it.living.systems.watching.staff.unwrap();
        assert!(staff.transform_vector3(Vec3::Z).z.abs() < 1e-3);
        let middle = staff.transform_point3(Vec3::ZERO);
        assert!((middle.z - staff::THICK).abs() < 1e-3, "{middle}");
        night.it.living.parish.man.held = None;
        night.does(middle.truncate(), "Take up the staff");
        assert!(night.it.living.parish.beat.lies.is_none());
        night.runs(1.);
        println!("{hz} Hz: {:.3?}", night.pains);
        night.is_easy();
    }
}

#[test]
fn he_hears_of_it_when_he_has_stayed_away_or_kept_the_lantern() {
    let watch = Calling::of("watch").unwrap();
    for (out, line) in [(true, "left"), (false, "away")] {
        let mut night = Night::new(FIRST, 30., Vec2::new(-1., -58.));
        if out {
            night.is_out(Vec2::new(2.5, -5.));
        }
        night.it.living.go_on_to(5.5);
        night.draw();
        let parish = &night.it.living.parish;
        assert_eq!((parish.beat.out, parish.beat.kept), (false, out));
        assert!(parish.man.torch.is_none() && parish.man.pack.iter().all(|it| !is_his(it)));
        if out {
            let line = "Henry Rogerson has fetched his lantern and his staff";
            assert_eq!(night.hears(), line);
        }
        // In the evening he is there again.
        night.it.living.go_on_to(19.2);
        night.it.moves(Vec2::new(-1.3, -63.8));
        night.runs(130.);
        night.does(SOUTH[0], "Take the lantern and the staff");
        let said = night.hears();
        assert!(said.ends_with(watch.says(line)), "{said}");
        assert!(!night.it.living.parish.beat.kept);
    }
}
