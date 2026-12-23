//! The watch in the lane and the lord's men at the barn, without a picture.
use super::*;
use crate::parish::{Calling, Date, GUARDS, LORD, from_barn, words as book};

/// Two watchmen, one at each end of a lane without houses.
const LANE: [&str; 2] = [
    r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -20], [0, 20]] }],
    "places": [
    { "id": "bed", "at": [-12, 8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "bunk", "at": [-12, -8], "faces": [1, 0], "does": "sleep", "basis": "C" },
    { "id": "watch-south", "at": [2, -14], "faces": [-1, 0.5], "does": "watch", "basis": "C" },
    { "id": "watch-north", "at": [3, 14], "faces": [0, 1], "does": "watch", "basis": "C" }
] }"#,
    r#"{ "about": "", "days": [
    { "id": "south", "basis": "C", "legs": [
        { "from": 0, "to": "bed" }, { "from": 12.5, "to": "watch-south" }] },
    { "id": "north", "basis": "C", "legs": [
        { "from": 0, "to": "bunk" }, { "from": 12.5, "to": "watch-north" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "south" },
    { "who": "alan", "pace": 1.35, "work": "north" }
] }"#,
];
/// The lord's barn. One of his men stands at its door, the other one goes
/// round it.
const BARN: [&str; 2] = [
    r#"{ "about": "", "lanes": [{ "name": "yard", "points": [[-70, 90], [-60, 118]] }],
    "places": [
    { "id": "manor-door", "at": [-54, 124.8], "faces": [-1, 0.3], "does": "watch",
        "basis": "C" },
    { "id": "manor-round", "at": [-52.1, 112.5], "faces": [-0.5, -0.9], "does": "watch",
        "every": 8, "then": [[[-42, 121], [1, 0]], [[-43, 138], [1, 0]]], "basis": "C" }
] }"#,
    r#"{ "about": "", "days": [
    { "id": "older", "basis": "C", "legs": [
        { "from": 0, "to": "manor-door" }, { "from": 9, "to": "manor-door" }] },
    { "id": "younger", "basis": "C", "legs": [
        { "from": 0, "to": "manor-round" }, { "from": 9, "to": "manor-round" }] }
], "rounds": [
    { "who": "philip-spynk", "pace": 1.2, "work": "older" },
    { "who": "edmund-tuke", "pace": 1.3, "work": "younger" }
] }"#,
];
/// Behind both watchmen, and before the first one.
const HIDDEN: Vec2 = Vec2::new(34., 0.);
const BEFORE_HIM: Vec2 = Vec2::new(-6., -10.);
/// In the yard of the barn, in its doorway, near it, and where nobody minds
/// him.
const YARD: Vec2 = Vec2::new(-59., 126.5);
const DOORWAY: Vec2 = Vec2::new(-51.3, 123.6);
const NEAR: Vec2 = Vec2::new(-65., 126.);
const OUTSIDE: Vec2 = Vec2::new(-74., 118.);

pub(super) fn day(day: i64, hour: f64) -> Moment {
    let (year, month) = (1368, 9);
    Moment::at(Date { year, month, day }, hour)
}

fn burning(kind: &str) -> Thing {
    Thing {
        lit: true,
        ..Thing::new(kind)
    }
}

/// At this moment, with a lantern for both of the others if it is dark.
fn scene(cast: [&str; 3], places: [&str; 2], floor: Footing, when: Moment, eye: Vec2) -> Stage {
    let mut it = Stage::elsewhere(&cast, places, floor, eye);
    let parish = &mut it.living.parish;
    parish.now = when;
    parish.lying.clear();
    if parish.is_dark() {
        for who in &cast[1..] {
            parish.lights.insert((*who).into(), burning("lantern"));
        }
    }
    it.draw(1. / 60.);
    it
}

fn lane(when: Moment, eye: Vec2) -> Stage {
    let edge = Vec2::splat(80.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
    scene(["william", "nicholas", "alan"], LANE, floor, when, eye)
}

/// The walls of the barn with its five doors open.
pub(super) fn manor(when: Moment, eye: Vec2) -> Stage {
    const DOORS: [[f32; 3]; 5] = [
        [-51.27, 123.57, 1.5],
        [-52.30, 132.86, 1.5],
        [-49.51, 143.41, 0.72],
        [-43.46, 124.43, 1.39],
        [-44.48, 133.73, 1.39],
    ];
    let ground = [Vec2::new(-110., 70.), Vec2::new(10., 190.)];
    let floor = Footing::level(ground, Vec2::new(-100., 80.)).unwrap();
    let points = (0..120).flat_map(|x| (0..160).map(move |y| [x, y]));
    let points = points.map(|[x, y]| Vec2::new(-60. + 0.2 * x as f32, 113. + 0.2 * y as f32));
    let wall = |at: &Vec2| {
        let open = |[x, y, half]: [f32; 3]| at.distance(Vec2::new(x, y)) < half;
        let far = from_barn(*at);
        0. < far && far < 0.3 && !DOORS.into_iter().any(open)
    };
    let block = |at: Vec2| [at.x - 0.1, at.y - 0.1, at.x + 0.1, at.y + 0.1];
    let walls: Vec<_> = points.filter(wall).map(block).collect();
    let cast = ["william", GUARDS[0], GUARDS[1]];
    scene(cast, BARN, floor.with_solids(&walls), when, eye)
}

/// Whether one of these is what he says in this case.
fn is_case(said: &[&str], who: &str, case: &str) -> bool {
    let lines = book::all(case, who).into_iter();
    let mut lines = lines.map(|line| format!("{}: {line}", words::name(who)));
    lines.any(|line| said.contains(&line.replace("{thing}", "sickle").as_str()))
}

/// Everything that is said until one of these says something for this case.
fn hears(it: &mut Stage, hz: f32, who: &[&str], case: &str) -> Vec<&'static str> {
    let mut all = vec![];
    for _ in 0..(120. * hz) as usize {
        let new = listen(it, hz, 1. / hz);
        all.extend(&new);
        if who.iter().any(|who| is_case(&new, who, case)) {
            return all;
        }
    }
    panic!("{who:?} did not say \"{case}\", only {all:?}");
}

/// He goes there in a straight line, so many metres in a second.
fn walks(it: &mut Stage, hz: f32, to: Vec2, pace: f32) -> Vec<&'static str> {
    let mut all = vec![];
    loop {
        let at = it.view.eye.truncate();
        let way = to - at;
        if way.length() < pace / hz {
            it.gets_up();
            return all;
        }
        it.moves(at + way.normalize() * pace / hz);
        // His own legs do not carry him there, and he does not fall over them.
        it.bout.duel.stands_firm();
        all.extend(listen(it, hz, 1. / hz));
    }
}

/// Nobody knows of anything that still has to be settled.
fn settled(it: &Stage) -> bool {
    let known = |deed: &Deed| deed.is_open() && !deed.known.is_empty();
    !it.living.parish.deeds.iter().any(known)
}

fn keeps_watch(place: &'static str) -> (&'static str, Option<Act>, bool) {
    (place, Some(Act::Watch), true)
}

#[test]
fn whoever_is_out_without_a_light_is_asked_and_sent_home() {
    for hz in [30f32, 60., 144.] {
        let mut it = lane(day(5, 22.), HIDDEN);
        it.living.parish.man.sword = None;
        // Nobody minds him where nobody sees him.
        assert!(listen(&mut it, hz, 5.).is_empty());
        assert!(it.living.parish.deeds.iter().all(|it| it.known.is_empty()));
        it.moves(BEFORE_HIM);
        hears(&mut it, hz, &["nicholas"], "who goes there");
        let deed = it.living.parish.deeds.last().unwrap();
        assert_eq!(deed.what, What::Roamed);
        assert!(!deed.known["nicholas"].who && it.living.parish.sought());
        listen(&mut it, hz, 1.);
        let hint = "X   Say who you are       N   Say nothing";
        assert_eq!(it.living.hint(), hint);
        assert!(it.press(K::KeyX));
        hears(&mut it, hz, &["nicholas"], "go home");
        let deed = it.living.parish.deeds.last().unwrap();
        assert!(deed.told.is_some() && deed.knows("nicholas").is_some() && deed.is_open());
        // In his own yard nobody wants anything from him.
        it.moves(Vec2::new(-12., 14.));
        assert!(listen(&mut it, hz, 20.).is_empty());
        assert!(settled(&it) && it.living.parish.errands.is_empty());
        let both = ["watch-south", "watch-north"].map(keeps_watch);
        assert_eq!([it.state(1), it.state(2)], both, "{hz} Hz");
        // If he goes out again in this night they do not ask any more.
        it.moves(BEFORE_HIM);
        hears(&mut it, hz, &["nicholas"], "kept after a warning");
    }
}

#[test]
fn with_a_light_and_without_a_sword_he_is_only_greeted() {
    for hz in [30f32, 60.] {
        let mut it = lane(day(5, 22.), HIDDEN);
        let man = &mut it.living.parish.man;
        (man.sword, man.torch) = (None, Some(burning("torch")));
        it.moves(BEFORE_HIM);
        assert!(listen(&mut it, hz, 5.).is_empty());
        it.moves(Vec2::new(-1., -12.));
        assert_eq!(hears(&mut it, hz, &["nicholas"], "good night").len(), 1);
        assert!(listen(&mut it, hz, 30.).is_empty());
        assert!(it.living.parish.deeds.is_empty());
        // Not once more in the same night, but the other one has a word for
        // him too.
        it.moves(HIDDEN);
        listen(&mut it, hz, 2.);
        it.moves(Vec2::new(-1., -12.));
        assert!(listen(&mut it, hz, 5.).is_empty());
        it.moves(Vec2::new(2., 18.));
        hears(&mut it, hz, &["alan"], "good night");
    }
}

#[test]
fn whoever_stays_out_with_a_sword_is_kept_until_it_is_light() {
    for hz in [30f32, 60.] {
        let mut it = lane(day(5, 22.), HIDDEN);
        // A light alone does not help him then.
        it.living.parish.man.torch = Some(burning("torch"));
        it.moves(BEFORE_HIM);
        hears(&mut it, hz, &["nicholas"], "out with a sword");
        listen(&mut it, hz, 1.);
        let hint = "X   Say what you are doing       N   Say nothing";
        assert_eq!(it.living.hint(), hint);
        assert!(it.press(K::KeyX));
        hears(&mut it, hz, &["nicholas"], "take the sword home");
        // He has time to do that.
        assert!(listen(&mut it, hz, 90.).is_empty());
        hears(&mut it, hz, &["nicholas"], "kept after a warning");
        listen(&mut it, hz, 1.);
        assert_eq!(it.living.hint(), "X   Go with him       N   Refuse");
        assert!(it.press(K::KeyX) && it.living.keeps_him());
        until(&mut it, hz, "Now you can go home.");
        let parish = &it.living.parish;
        assert!((parish.now.hour() - parish.now.daylight()[0]).abs() < 0.2);
        // He still has it, and he stands at the end of the lane.
        assert!(parish.man.sword.is_some() && !parish.is_kept());
        assert!(parish.led.is_none() && !it.living.keeps_him() && settled(&it));
        let at = it.view.eye.truncate();
        assert!(at.distance(Vec2::new(-1.6, -63.)) < 0.1, "{at}");
        assert!(it.view.forward.y > 0.8);
    }
}

#[test]
fn no_answer_is_one_too() {
    for hz in [30f32, 60.] {
        let mut it = lane(day(5, 23.), BEFORE_HIM);
        it.living.parish.man.sword = None;
        hears(&mut it, hz, &["nicholas"], "who goes there");
        assert_eq!(hears(&mut it, hz, &["nicholas"], "no answer").len(), 1);
        hears(&mut it, hz, &["nicholas"], "kept without an answer");
        // By now he has come near with his lantern.
        assert!(it.at(1).distance(it.at(0)) < 2.6);
        let deed = it.living.parish.deeds.last().unwrap();
        assert!(deed.knows("nicholas").is_some());
        listen(&mut it, hz, 1.);
        assert!(it.press(K::KeyN));
        until(&mut it, hz, "Nicholas: Hold him.");
        until(&mut it, hz, "Now you can go home.");
        assert!(settled(&it));
    }
}

#[test]
fn whoever_walks_away_from_the_watch_is_looked_for_where_he_was() {
    let mut it = lane(day(5, 23.), BEFORE_HIM);
    it.living.parish.man.sword = None;
    hears(&mut it, 30., &["nicholas"], "who goes there");
    // Down the lane, faster than anybody walks.
    let mut said = walks(&mut it, 30., Vec2::new(-6., -60.), 4.5);
    said.extend(listen(&mut it, 30., 1.));
    assert!(is_case(&said, "nicholas", "stand still"), "{said:?}");
    it.moves(HIDDEN);
    it.gets_up();
    listen(&mut it, 30., 80.);
    // He has not gone after him any farther than he saw him.
    let parish = &it.living.parish;
    assert!(parish.errands.is_empty() && parish.asked.is_none() && !parish.sought());
    assert_eq!(it.state(1), keeps_watch("watch-south"));
    // It is over when the day comes.
    it.living.go_on_to(8.);
    listen(&mut it, 30., 1.);
    assert!(settled(&it));
}

#[test]
fn whoever_goes_slowly_passes_behind_them_and_whoever_runs_is_heard() {
    for hz in [30f32, 60., 144.] {
        let pass = |pace: f32| {
            let mut it = lane(day(5, 23.), Vec2::new(14., -30.));
            it.living.parish.man.sword = None;
            let said = walks(&mut it, hz, Vec2::new(12., -8.), pace);
            (it, said)
        };
        // Ten metres from his back.
        let (it, said) = pass(1.3);
        assert!(said.is_empty(), "{hz} Hz: {said:?}");
        assert!(it.living.parish.deeds.iter().all(|it| it.known.is_empty()));
        let (mut it, mut said) = pass(4.);
        said.extend(listen(&mut it, hz, 1.));
        let steps = is_case(&said, "nicholas", "steps in the dark");
        assert!(steps, "{hz} Hz: {said:?}");
        // He has turned round, and now he sees somebody.
        if !is_case(&said, "nicholas", "who goes there") {
            hears(&mut it, hz, &["nicholas"], "who goes there");
        }
    }
}

#[test]
fn on_his_own_night_he_may_be_there_with_his_sword() {
    let mut it = lane(day(7, 22.), HIDDEN);
    it.moves(Vec2::new(-1., -12.));
    assert_eq!(hears(&mut it, 30., &["nicholas"], "your night").len(), 1);
    assert!(listen(&mut it, 30., 30.).is_empty());
    assert!(it.living.parish.deeds.is_empty());
    // A blade in his hand is another matter.
    assert!(it.press(K::KeyZ));
    until(&mut it, 30., "Out, out. Will has drawn his sword.");
}

#[test]
fn the_constables_man_is_greeted_and_never_sent_home() {
    for hz in [30f32, 60., 144.] {
        // Nobody of his own house has a turn in this night. He has his sword,
        // and no light.
        let mut it = lane(day(5, 22.), HIDDEN);
        assert!(!it.living.parish.is_his_night());
        let watch = Calling::of("watch").unwrap();
        assert_eq!(it.living.parish.serve(watch), Some(true));
        it.moves(Vec2::new(-1., -12.));
        assert_eq!(hears(&mut it, hz, &["nicholas"], "your night").len(), 1);
        assert!(listen(&mut it, hz, 30.).is_empty());
        let said = walks(&mut it, hz, Vec2::new(1., 10.), 4.);
        assert!(!is_case(&said, "alan", "who goes there"), "{said:?}");
        assert!(it.living.parish.deeds.is_empty());
    }
}

#[test]
fn by_day_the_lords_men_have_a_word_for_him_and_do_not_let_him_in() {
    for hz in [30f32, 60., 144.] {
        let mut it = manor(day(6, 10.), OUTSIDE);
        assert!(listen(&mut it, hz, 3.).is_empty());
        it.moves(YARD);
        assert_eq!(hears(&mut it, hz, &GUARDS, "barn by day").len(), 1);
        assert!(it.living.parish.deeds.is_empty());
        for _ in 0..2 {
            it.moves(DOORWAY);
            hears(&mut it, hz, &GUARDS, "not in there");
            let deed = it.living.parish.deeds.last().unwrap();
            assert_eq!(deed.what, What::Trespassed);
            assert_eq!(deed.to.as_deref(), Some(LORD));
            // He goes, and that is all.
            it.moves(OUTSIDE);
            listen(&mut it, hz, 10.);
            assert!(settled(&it) && it.living.parish.asked.is_none());
        }
        // The third time they keep him until the constable has been there.
        it.moves(DOORWAY);
        hears(&mut it, hz, &GUARDS, "kept at the barn by day");
        listen(&mut it, hz, 1.);
        let begin = it.living.parish.now;
        assert!(it.press(K::KeyX) && it.living.keeps_him());
        until(&mut it, hz, "has spoken with them. You can go.");
        let hours = it.living.parish.now.since(begin) / 3600.;
        assert!((2.0..2.2).contains(&hours), "{hours}");
        assert!(it.view.eye.truncate().distance(Vec2::new(-60., 118.)) < 0.1);
        assert!(it.living.parish.man.sword.is_some());
    }
}

#[test]
fn by_day_too_they_turn_round_for_steps_close_behind_them() {
    for hz in [30f32, 60., 144.] {
        // Onto the threshold, behind the one at the door.
        let pass = |pace: f32| {
            let mut it = manor(day(6, 10.), Vec2::new(-52., 119.));
            let said = walks(&mut it, hz, Vec2::new(-52.6, 123.7), pace);
            (it, said)
        };
        let (mut it, mut said) = pass(1.3);
        said.extend(listen(&mut it, hz, 3.));
        let ordered = is_case(&said, GUARDS[0], "not in there");
        assert!(ordered, "{hz} Hz: {said:?}");
        let (it, _) = pass(0.3);
        assert!(it.living.parish.folk[GUARDS[0]].called.is_none());
    }
}

#[test]
fn one_of_them_comes_into_the_barn_after_him_and_the_other_stays_outside() {
    let mut it = manor(day(6, 10.), YARD);
    hears(&mut it, 30., &GUARDS, "barn by day");
    it.moves(Vec2::new(-48.5, 128.));
    let (mut said, mut inside) = (vec![], 0);
    while it.living.parish.asked.is_none() && said.len() < 9 {
        said.extend(listen(&mut it, 30., 0.5));
        let both = [1, 2].map(|i| from_barn(it.at(i)));
        assert!(both != [0.; 2] && both.iter().all(|far| *far < 25.));
        inside += usize::from(both.contains(&0.));
    }
    let kept = GUARDS.map(|who| is_case(&said, who, "kept at the barn by day"));
    assert!(kept.contains(&true) && inside > 0, "{said:?}");
}

#[test]
fn at_night_they_call_from_afar_and_whoever_goes_away_may_go() {
    for hz in [30f32, 60.] {
        let mut it = manor(day(5, 23.5), OUTSIDE);
        assert!(listen(&mut it, hz, 3.).is_empty());
        it.moves(NEAR);
        hears(&mut it, hz, &GUARDS, "who goes there");
        // Without a word he goes back to where he came from.
        it.moves(OUTSIDE);
        hears(&mut it, hz, &GUARDS, "he goes");
        listen(&mut it, hz, 10.);
        assert!(settled(&it));
        // They have not seen who it was, and ask again.
        it.moves(NEAR);
        hears(&mut it, hz, &GUARDS, "who goes there");
        listen(&mut it, hz, 1.);
        assert!(it.press(K::KeyX));
        hears(&mut it, hz, &GUARDS, "away from the barn");
        it.moves(OUTSIDE);
        listen(&mut it, hz, 10.);
        assert!(settled(&it));
        // Now they know him.
        it.moves(NEAR);
        hears(&mut it, hz, &GUARDS, "kept at the barn at night");
        listen(&mut it, hz, 1.);
        assert!(it.press(K::KeyX));
        until(&mut it, hz, "until it is light. Now you can go.");
        let now = it.living.parish.now;
        assert!((now.hour() - now.daylight()[0]).abs() < 0.2);
    }
}

/// A sickle of the lord lies before his man, and he takes it.
fn takes_the_sickle() -> Stage {
    let mut it = manor(day(6, 10.), YARD);
    hears(&mut it, 30., &GUARDS, "barn by day");
    let sickle = Thing {
        whose: Some(LORD.into()),
        ..Thing::new("sickle")
    };
    it.living.parish.lay(sickle, SICKLE, 0.);
    stands(&mut it, Vec2::new(-56.5, 123.3), SICKLE.into());
    listen(&mut it, 30., 4.);
    assert!(it.press(K::KeyX), "{}", it.living.hint());
    assert_eq!(it.living.parish.deeds.len(), 1);
    hears(&mut it, 30., &GUARDS, "a thing of the lord");
    listen(&mut it, 30., 1.);
    it
}

const SICKLE: [f32; 3] = [-55.6, 123., 0.];

#[test]
fn what_belongs_to_the_lord_his_men_ask_back() {
    for gives in [true, false] {
        let mut it = takes_the_sickle();
        if gives {
            assert!(it.press(K::KeyX));
            until(&mut it, 30., "That is the end of it.");
        } else {
            assert!(it.press(K::KeyN));
            hears(&mut it, 30., &GUARDS, "kept at the barn by day");
            listen(&mut it, 30., 1.);
            assert!(it.press(K::KeyX));
            until(&mut it, 30., "has spoken with them. You can go.");
        }
        let parish = &it.living.parish;
        assert!(!parish.deeds[0].is_open() && parish.man.held.is_none());
        let is = |it: &Lying| it.thing.kind == "sickle" && it.at == SICKLE;
        assert!(parish.lying.iter().any(is));
    }
}

#[test]
fn the_lords_men_do_not_run_after_him_and_never_both_leave_the_barn() {
    let mut it = takes_the_sickle();
    assert!(it.press(K::KeyN));
    walks(&mut it, 30., Vec2::new(-90., 80.), 5.);
    for _ in 0..60 {
        listen(&mut it, 30., 1.);
        let away = [1, 2].map(|i| from_barn(it.at(i)) > 26.);
        assert!(away != [true; 2], "nobody is left at the barn");
        let him = it.view.eye.truncate();
        let after = |who| {
            let errand = it.living.parish.errands.get(who);
            errand.is_some_and(|it| him.distance(it.to.into()) < 9.)
        };
        assert!(!GUARDS.into_iter().any(after));
    }
}

#[test]
fn a_blade_before_the_barn_is_a_matter_for_the_lords_men() {
    let mut it = manor(day(6, 10.), YARD);
    hears(&mut it, 30., &GUARDS, "barn by day");
    listen(&mut it, 30., 3.);
    assert!(it.press(K::KeyZ));
    hears(&mut it, 30., &GUARDS, "blade at the barn");
    // Nobody cries out, and nobody else comes.
    assert!(it.living.parish.deeds[0].known.values().all(|it| it.who));
    listen(&mut it, 30., 3.);
    assert!(it.press(K::KeyZ));
    hears(&mut it, 30., &GUARDS, "blade put away");
    assert!(settled(&it));
    listen(&mut it, 30., 3.);
    // The second time he loses it.
    assert!(it.press(K::KeyZ));
    hears(&mut it, 30., &GUARDS, "sword at the barn");
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyX));
    listen(&mut it, 30., 2.);
    let parish = &it.living.parish;
    assert!(parish.is_kept() && parish.man.sword.is_none());
}

#[test]
fn whoever_quits_while_they_keep_him_is_still_kept() {
    let mut it = lane(day(5, 23.), BEFORE_HIM);
    it.living.parish.man.sword = None;
    hears(&mut it, 30., &["nicholas"], "who goes there");
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyN));
    hears(&mut it, 30., &["nicholas"], "kept without an answer");
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyX));
    // Before it goes dark, and while it is.
    for seconds in [0.5, 2.] {
        listen(&mut it, 30., seconds);
        let text = serde_json::to_string(&it.living.parish).unwrap();
        let mut again = lane(day(5, 23.), BEFORE_HIM);
        again.living.parish = serde_json::from_str(&text).unwrap();
        assert!(again.living.parish.led.is_some());
        until(&mut again, 30., "Now you can go home.");
        let now = again.living.parish.now;
        assert_eq!(now.date().day, 6);
        assert!((now.hour() - now.daylight()[0]).abs() < 0.2);
        let at = again.view.eye.truncate();
        assert!(at.distance(Vec2::new(-1.6, -63.)) < 0.1, "{at}");
        assert!(again.living.parish.led.is_none());
    }
}

/// Everybody has at least two lines for whatever he could have to say, and all
/// of them fit.
#[test]
fn the_watch_always_has_something_to_say() {
    let both = [
        "who goes there",
        "steps in the dark",
        "no answer",
        "stand still",
    ];
    let lane = [
        "out without a light",
        "out with a sword",
        "go home",
        "take the sword home",
        "kept without an answer",
        "kept after a warning",
        "good night",
        "your night",
    ];
    let barn = [
        "barn by day",
        "not in there",
        "barn at night",
        "away from the barn",
        "he goes",
        "kept at the barn by day",
        "kept at the barn at night",
        "blade at the barn",
        "blade put away",
        "sword at the barn",
        "a thing of the lord",
        "a thing of the lord is gone",
    ];
    let watch = ["nicholas", "alan", "henry-rogerson", "william-perkynson"];
    let says = |who: &'static str, cases: &[&str]| {
        for case in both.iter().chain(cases) {
            let lines = book::all(case, who);
            assert!(lines.len() > 1, "{who}: {case}");
            for line in lines {
                let line = format!("{}: {line}", words::name(who));
                let line = line.replace("{thing}", "whetstone");
                assert!(line.len() <= 96, "{} {line}", line.len());
            }
        }
    };
    watch.into_iter().for_each(|who| says(who, &lane));
    GUARDS.into_iter().for_each(|who| says(who, &barn));
}
