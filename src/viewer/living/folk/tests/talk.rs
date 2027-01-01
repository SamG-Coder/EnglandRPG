//! Speaking to people. The rounds are those of the real village, on level
//! ground without houses.
use super::*;
use crate::{
    legend,
    parish::{Date, GUARDS, Thing, traders},
};

const CAST: [&str; 8] = [
    "william",
    "nicholas",
    "alan",
    "john-carter",
    "henry-rogerson",
    "richard",
    "philip-spynk",
    "edmund-tuke",
];

/// He has nothing to sell, and works at the stack.
fn stage(eye: Vec2) -> Stage {
    Stage::with("thomas-rede", eye)
}

/// The player stands before him and looks at his face. Where somebody else is
/// in the way he stands a little to one side.
fn before(stage: &mut Stage, i: usize) {
    let front = (stage.frames[i].facing.unwrap() * Vec3::NEG_Y).truncate();
    let at = stage.at(i);
    for aside in [0., 0.6, -0.6, 1.2, -1.2] {
        let there = at + Vec2::from_angle(aside).rotate(1.4 * front);
        stage.moves(there);
        if stage.view.eye.truncate().distance(there) < 0.1 {
            break;
        }
    }
    stage.view = scene::Camera::new(stage.view.eye, at.extend(1.55), 60.).unwrap();
    stage.draw(1. / 30.);
}

/// What he says first when the player presses X. He turns to him as he does as
/// long as they speak.
fn says(stage: &mut Stage) -> Option<&'static str> {
    use crate::parish::story::{START, Turn};
    assert!(stage.press(K::KeyX), "X does nothing");
    let Some(opens) = stage.living.opens.take() else {
        return stage.living.cue().map(|(line, _)| line);
    };
    let him = stage.view.eye.truncate();
    let parish = &mut stage.living.parish;
    parish.call(&opens.talk.with, him, 90.);
    let name = crate::parish::PEOPLE[&opens.talk.with].known();
    match &opens.talk.parts[START][0] {
        Turn::Says(it) => Some(legend::kept(format!("{name}: {}", it.say))),
        _ => None,
    }
}

#[test]
fn everybody_who_is_awake_has_something_to_say_at_every_hour() {
    let corner = Vec2::new(150., 100.);
    let ground = [Vec2::new(-230., -330.), Vec2::new(200., 150.)];
    let floor = Footing::level(ground, corner).unwrap();
    let mut stage = Stage::new(&CAST, Rounds::all(), floor, corner);
    // All others have nothing to do with it.
    stage.village().all.truncate(CAST.len() - 1);
    let mut asleep = 0;
    let mut all = BTreeSet::new();
    // Tuesday, the feast on Friday and Sunday, each until the next morning.
    for day in [5, 8, 10] {
        let (year, month) = (1368, 9);
        let morning = Moment::at(Date { year, month, day }, 5.);
        for half in 0..48 {
            let then = morning.after(1800. * f64::from(half));
            let parish = &mut stage.living.parish;
            parish.pass(then.since(parish.now), false);
            stage.moves(corner);
            stage.run(30., 0.5);
            // The watch lets him pass with a light and without a sword.
            let light = Thing {
                lit: true,
                ..Thing::new("lantern")
            };
            let parish = &mut stage.living.parish;
            (parish.man.torch, parish.man.sword) = (Some(light), None);
            let time = parish.now.hour_name(parish.place);
            for (i, who) in CAST.iter().enumerate().skip(1) {
                let parish = &stage.living.parish;
                if parish.is_dark() && GUARDS.contains(who) {
                    // After dark they let nobody come so near.
                    continue;
                }
                before(&mut stage, i);
                let person = &stage.living.parish.folk[*who];
                let name = crate::parish::PEOPLE[*who].known();
                if !person.awake() {
                    asleep += 1;
                    assert!(!stage.living.hint.ends_with(name), "{name} sleeps");
                    continue;
                }
                let parish = &stage.living.parish;
                if traders().any(|it| it.seller() == *who && parish.trades(it)) {
                    assert!(stage.living.hint.starts_with("X   Trade with "));
                    continue;
                }
                let mut last = None;
                for _ in 0..3 {
                    // Whoever keeps watch has a word for him first.
                    while stage.living.parish.folk[*who].called.is_some() {
                        stage.draw(1. / 30.);
                    }
                    // Where two walk together the other one can be nearer.
                    let eye = stage.view.eye.truncate();
                    let far = |k: usize| stage.at(k).distance(eye);
                    if (1..CAST.len()).any(|k| k != i && far(k) < far(i)) {
                        break;
                    }
                    let offer = format!("X   Talk to {name}");
                    let him = &stage.living.parish.folk[*who];
                    let eye = stage.view.eye;
                    assert_eq!(stage.living.hint, offer, "{time}, {him:?}, {eye}");
                    let line = says(&mut stage).unwrap_or_else(|| panic!("{name} is silent"));
                    assert!(line.starts_with(&format!("{name}: ")), "{line}");
                    assert_ne!(last.replace(line), Some(line), "{time}");
                    all.insert(line);
                    // While he speaks nobody asks him anything else.
                    stage.draw(1. / 30.);
                    assert_ne!(stage.living.hint, offer);
                    let folk = &mut stage.living.parish.folk;
                    folk.get_mut(*who).unwrap().called = None;
                    before(&mut stage, i);
                }
            }
        }
    }
    assert!(asleep > 100 && all.len() > 150, "{asleep}, {}", all.len());
    // The strip at the foot of the picture has room for each of them.
    if let Some(font) = legend::face() {
        for line in all {
            let wide = legend::length(font, line, 1.);
            assert!(wide < 52., "{wide}: {line}");
        }
    }
}

#[test]
fn some_speak_of_the_sword_that_the_carter_sells() {
    let corner = Vec2::new(150., 100.);
    let ground = [Vec2::new(-230., -330.), Vec2::new(200., 150.)];
    let floor = Footing::level(ground, corner).unwrap();
    let mut stage = Stage::new(&CAST, Rounds::all(), floor, corner);
    stage.village().all.truncate(CAST.len() - 1);
    let (year, month) = (1368, 9);
    let mut said = BTreeSet::new();
    // On Tuesday the sword is still in Malton, on Thursday it is not. On
    // Saturday he has it at his side.
    for (day, wears) in [(12, false), (14, false), (16, true)] {
        let morning = Moment::at(Date { year, month, day }, 7.);
        for half in 0..24 {
            let then = morning.after(1800. * f64::from(half));
            let parish = &mut stage.living.parish;
            parish.pass(then.since(parish.now), false);
            if wears {
                let sword = parish.chests.get_mut("john-carter").unwrap();
                sword.things.retain(|thing| thing.kind != "long");
            }
            parish.man.sword = wears.then(|| Thing::new("long"));
            stage.moves(corner);
            stage.run(30., 0.5);
            for (i, who) in CAST.iter().enumerate().skip(1) {
                before(&mut stage, i);
                let name = crate::parish::PEOPLE[*who].known();
                for _ in 0..4 {
                    stage.living.parish.folk.get_mut(*who).unwrap().called = None;
                    before(&mut stage, i);
                    if stage.living.hint != format!("X   Talk to {name}") {
                        break;
                    }
                    let line = says(&mut stage).unwrap_or_default();
                    if line.contains("long sword") || line.contains("sword for a war") {
                        said.insert((day, *who, line));
                    }
                }
            }
        }
    }
    let who = |day| (said.iter().filter(move |it| it.0 == day)).map(|it| it.1);
    assert_eq!(who(12).count(), 0);
    let all = BTreeSet::from(["alan", "john-carter", "nicholas"]);
    assert_eq!(who(14).collect::<BTreeSet<_>>(), all);
    assert!(who(16).eq(["henry-rogerson"]));
}

#[test]
fn nobody_talks_to_a_drawn_sword() {
    let mut stage = stage(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.put(["stand", "stack"]);
    before(&mut stage, 2);
    assert_eq!(stage.living.hint, "X   Talk to Thomas Rede");
    // He has to look at him for it.
    stage.view.forward = -stage.view.forward;
    stage.draw(1. / 30.);
    assert_eq!(stage.living.hint, "");
    before(&mut stage, 2);
    assert!(stage.press(K::KeyZ));
    stage.run(30., 1.);
    assert_eq!(stage.living.hint, "");
}

#[test]
fn soles_when_he_turns_to_talk_and_back() {
    let mut it = stage(FAR_AWAY);
    it.living.go_on_to(12.);
    it.put(["stand", "stack"]);
    it.moves(it.at(2) - Vec2::Y * 1.4);
    it.view.forward = Vec3::Y;
    it.run(30., 1.);
    assert!(says(&mut it).is_some());
    let mut feet = soles::Soles::new(&it, 2);
    feet.run(&mut it, 90);
    assert!((it.frames[2].facing.unwrap() * Vec3::NEG_Y).y < -0.97);
    feet.run(&mut it, 210);
    assert!(it.state(2).2);
    feet.check(&mut it, "talk", [[4.4, 30.], [2.6, 9.]]);
}

#[test]
fn who_is_spoken_to_turns_round_and_then_goes_on_with_his_work() {
    let hz = 30.;
    let mut stage = stage(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.put(["stand", "stack"]);
    let at = stage.at(2) - Vec2::Y * 1.4;
    stage.moves(at);
    stage.view.forward = Vec3::Y;
    stage.run(hz, 1.);
    let front = |stage: &Stage| (stage.frames[2].facing.unwrap() * Vec3::NEG_Y).truncate();
    assert!(front(&stage).y > 0.97, "{hz} Hz");
    assert!(says(&mut stage).is_some());
    stage.run(hz, 3.);
    assert!(front(&stage).y < -0.97, "{hz} Hz: {}", front(&stage));
    stage.run(hz, 7.);
    assert_eq!(stage.state(2), ("stack", Some(Act::Work), true));
}

/// There is no other way in, and he does not say it all the time.
#[test]
fn who_finds_the_player_in_his_only_way_says_so() {
    let door = Vec2::new(-8.45, 4.1);
    let hz = 30.;
    let mut stage = stage(door);
    stage.living.go_on_to(12.);
    stage.put(["stand", "stack"]);
    stage.belongs(2, "bed", 0.);
    let mut said = vec![];
    for _ in 0..120 {
        stage.run(hz, 0.5);
        said.extend(stage.living.cue().map(|(line, _)| line));
    }
    assert!((2..5).contains(&said.len()), "{hz} Hz: {said:?}");
    assert!(said.iter().all(|line| line.starts_with("Thomas Rede: ")));
    assert!(said.windows(2).all(|two| two[0] != two[1]), "{said:?}");
    stage.moves(FAR_AWAY);
    stage.run(hz, 40.);
    assert_eq!(stage.state(2), ("bed", Some(Act::Sleep), true), "{hz} Hz");
    assert!(stage.living.cue().is_none());
}

/// Alan and Nicholas trade while they work. What the story has them say comes
/// first, and afterwards they trade as before.
#[test]
fn who_has_something_to_say_does_not_only_sell() {
    let corner = Vec2::new(150., 100.);
    let ground = [Vec2::new(-230., -330.), Vec2::new(200., 150.)];
    let floor = Footing::level(ground, corner).unwrap();
    let mut stage = Stage::new(&CAST, Rounds::all(), floor, corner);
    stage.village().all.truncate(CAST.len() - 1);
    let (year, month, day) = (1368, 9, 6);
    let then = Moment::at(Date { year, month, day }, 10.5);
    let parish = &mut stage.living.parish;
    parish.pass(then.since(parish.now), false);
    stage.moves(corner);
    stage.run(30., 0.5);
    let nicholas = 1;
    before(&mut stage, nicholas);
    assert_eq!(stage.living.hint, "X   Trade with Nicholas Smyth");
    stage.living.parish.story.had.remove("first-sword");
    before(&mut stage, nicholas);
    assert_eq!(stage.living.hint, "X   Talk to Nicholas");
    let line = says(&mut stage).unwrap();
    assert!(
        line.starts_with("Nicholas: That's twice you've gone past me"),
        "{line}"
    );
}

/// In the rain too, wherever he goes just then.
#[test]
fn alan_can_be_asked_in_the_rain() {
    let corner = Vec2::new(150., 100.);
    let ground = [Vec2::new(-230., -330.), Vec2::new(200., 150.)];
    let floor = Footing::level(ground, corner).unwrap();
    let mut stage = Stage::new(&CAST, Rounds::all(), floor, corner);
    stage.village().all.truncate(CAST.len() - 1);
    let (year, month, day) = (1368, 9, 5);
    let then = Moment::at(Date { year, month, day }, 15.);
    let parish = &mut stage.living.parish;
    parish.pass(then.since(parish.now), false);
    parish.story.had.remove("first-fight");
    stage.moves(corner);
    stage.weather.rate = 0.5;
    stage.run(2.5, 1. / 30.);
    let at = [corner + Vec2::new(-0.4, -1.4), corner];
    stage.living.systems.folk.bring("alan", at);
    for _ in 0..14 {
        stage.view = scene::Camera::new(stage.view.eye, at[0].extend(1.55), 60.).unwrap();
        stage.draw(1. / 30.);
    }
    assert_eq!(stage.living.hint, "X   Talk to Alan");
}

#[test]
fn nobody_talks_to_the_dead_or_hears_where_they_are() {
    let mut stage = stage(FAR_AWAY);
    stage.living.go_on_to(12.);
    stage.put(["stand", "stack"]);
    before(&mut stage, 2);
    assert_eq!(stage.living.hint, "X   Talk to Thomas Rede");
    let at = stage.frames[2].root;
    let parish = &mut stage.living.parish;
    parish.did(parish::What::Killed, Some("thomas-rede"), None, at);
    stage.draw(1. / 30.);
    assert!(!stage.living.hint.contains("Talk to"));
}

#[test]
fn without_his_mother_the_day_ends_and_begins_again() {
    let mut stage = stage(Vec2::new(4., 4.));
    stage.run(30., 2.);
    let morning = stage.living.parish.morning.as_ref().unwrap().now;
    assert!(!stage.living.ends_here());
    let parish = &mut stage.living.parish;
    parish.did(parish::What::Killed, Some("margaret"), None, Vec3::ZERO);
    stage.run(30., 1.);
    assert!(stage.living.ends_here() && stage.living.is_dead());
    // He sees first what he has done.
    assert!(stage.living.dark() < 0.1);
    stage.run(30., 5.);
    assert_eq!(stage.living.dark(), 1.);
    let line = stage.living.fallen();
    assert!(line.starts_with("Your mother is dead") && line.contains("R   Go back to"));
    stage.living.goes_back();
    assert!(!stage.living.ends_here());
    assert!(!stage.living.parish.is_dead("margaret") && stage.living.parish.now == morning);
    // Of the others nobody ends it.
    stage.run(30., 1.);
    let parish = &mut stage.living.parish;
    parish.did(parish::What::Killed, Some("walter"), None, Vec3::ZERO);
    stage.run(30., 2.);
    assert!(!stage.living.ends_here());
}
