//! He has killed somebody, and the village goes at him, without a picture.
use super::{folk::tests as small, *};
use crate::{
    combat::tests::shells,
    parish::{GUARDS, How, Lock, Place, Sentence, Stage as Way, words as book},
};

/// The smith.
const SMITH: Vec3 = Vec3::new(2., -14., 1.5);

/// He kills Carter, who has no body here, before the eyes of the smith. Alan
/// works at the other end of the lane with his back to it.
fn kills(it: &mut Stage, hz: f32) {
    stands(it, BEFORE, SMITH);
    it.draw(1. / hz);
    let at = BEFORE.extend(0.);
    let parish = &mut it.living.parish;
    parish.did(What::Killed, Some("john-carter"), Some("durham"), at);
    it.draw(1. / hz);
    let deed = &mut it.living.parish.deeds[0];
    assert!(deed.knows("nicholas").is_some() && deed.knows("alan").is_none());
    // Alan turns round too late to see it with his own eyes.
    deed.when = deed.when.after(-60.);
}

/// Whether one of the others has said one of his lines for this case.
pub(super) fn is_case(it: &Stage, said: &str, case: &str) -> bool {
    let fits = |who: &String| {
        let name = words::name(who);
        book::all(case, who).into_iter().any(|line| {
            let line = format!("{name}: {line}");
            // What stands before the name of the dead man, and after it.
            let (a, b) = line.split_once('{').unwrap_or((&line, "}"));
            said.starts_with(a) && said.ends_with(b.split_once('}').unwrap().1)
        })
    };
    it.living.cast.iter().skip(1).any(fits)
}

/// Everything that is said until then.
pub(super) fn hears(it: &mut Stage, hz: f32, case: &str) -> Vec<&'static str> {
    let mut all = vec![];
    for _ in 0..(60. * hz) as usize {
        all.extend(listen(it, hz, 1. / hz));
        if all.last().is_some_and(|last| is_case(it, last, case)) {
            return all;
        }
    }
    panic!("nobody has said \"{case}\", only {all:?}");
}

pub(super) fn foes(it: &Stage) -> Vec<&str> {
    let foes = it.living.parish.fight.foes.iter();
    foes.map(String::as_str).collect()
}

pub(super) fn far(it: &Stage, i: usize) -> f32 {
    it.at(i).distance(it.at(0))
}

/// He goes that way for so many seconds. His legs do not bear it if he is at
/// full speed at once.
pub(super) fn strides(it: &mut Stage, hz: f32, velocity: Vec2, seconds: f32) {
    for k in 0..(seconds * hz) as usize {
        let share = (k as f32 / hz / 0.8).min(1.);
        it.moves(it.view.eye.truncate() + velocity * share / hz);
        it.draw(1. / hz);
        assert!(!it.bout.duel.down(), "he fell after {} s", k as f32 / hz);
    }
}

/// Seconds until this is so.
#[track_caller]
pub(super) fn waits(it: &mut Stage, hz: f32, until: impl Fn(&Stage) -> bool) -> f32 {
    for k in 0..(60. * hz) as usize {
        if until(it) {
            return k as f32 / hz;
        }
        it.draw(1. / hz);
    }
    panic!("it never comes to that");
}

#[test]
fn whoever_sees_him_kill_goes_at_him_and_so_does_everybody_who_is_told() {
    let mut all = vec![];
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        let said = hears(&mut it, hz, "murder");
        assert!(said.len() == 1 && said[0].starts_with("Nicholas: "));
        assert!(said[0].contains("Carter"), "{said:?}");
        // Alan has heard no more than the cry.
        assert_eq!(foes(&it), ["nicholas"]);
        let known = &it.living.parish.deeds[0].known["alan"];
        assert_eq!((&known.how, known.who), (&How::Heard, false));
        let began = far(&it, 2);
        let told = waits(&mut it, hz, |it| foes(it) == ["alan", "nicholas"]);
        let known = &it.living.parish.deeds[0].known["alan"];
        assert!(matches!(known.how, How::Told(_)), "{:?}", known.how);
        let comes = told + waits(&mut it, hz, |it| far(it, 2) < 2.2);
        // He runs all the way.
        let pace = (began - 2.2) / comes;
        assert!((2.4..3.2).contains(&pace), "{hz} Hz: {pace} m/s");
        listen(&mut it, hz, 3.);
        for i in [1, 2] {
            assert!((0.6..2.2).contains(&far(&it, i)), "{}", far(&it, i));
        }
        // They ask him for nothing. He can only give up.
        assert_eq!(it.living.hint(), "X   Give up");
        // He goes away from them, and they stay after him.
        strides(&mut it, hz, Vec2::new(-1.85, 0.), 5.);
        for i in [1, 2] {
            assert!(far(&it, i) < 2.6, "{hz} Hz: {}", far(&it, i));
        }
        assert_eq!(foes(&it).len(), 2);
        all.push([told, comes]);
    }
    for other in &all[1..] {
        for (a, b) in all[0].iter().zip(other) {
            assert!((a - b).abs() < 0.9, "{all:?}");
        }
    }
}

/// The small village without its houses, at the end of the lane to York.
fn at_the_edge() -> Stage {
    let to = Vec2::new(-180., 110.);
    let mut places: serde_json::Value = serde_json::from_str(small::PLACES).unwrap();
    let shift = |at: &mut serde_json::Value| {
        for (k, by) in to.to_array().into_iter().enumerate() {
            at[k] = (at[k].as_f64().unwrap() + f64::from(by)).into();
        }
    };
    let lanes = places["lanes"].as_array_mut().unwrap();
    for lane in lanes {
        lane["points"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .for_each(shift);
    }
    for place in places["places"].as_array_mut().unwrap() {
        shift(&mut place["at"]);
    }
    let floor = Footing::level([to - 90., to + 60.], to - 19.).unwrap();
    let places = [&places.to_string(), small::ROUNDS];
    let mut it = Stage::elsewhere(&CAST, places, floor, to + BEFORE);
    it.living.go_on_to(12.);
    it.put(["stand", "stack"]);
    it
}

#[test]
fn whoever_is_after_him_turns_back_where_the_road_leaves_the_place() {
    for hz in [30f32, 60., 144.] {
        let mut it = at_the_edge();
        let begin = it.view.eye.truncate();
        let lock = Lock::between(Place::Wharram, Place::Way).unwrap();
        it.draw(1. / hz);
        let parish = &mut it.living.parish;
        let at = begin.extend(0.);
        parish.did(What::Killed, Some("john-carter"), Some("durham"), at);
        listen(&mut it, hz, 1.);
        for who in ["nicholas", "alan"] {
            let known = it.living.parish.deeds[0].known.get_mut(who).unwrap();
            known.who = true;
        }
        waits(&mut it, hz, |it| foes(it).len() == 2 && far(it, 1) < 6.);
        // He runs away from them as far as the middle of the lock.
        let mut said = vec![];
        let mut nearest = [f32::MAX; 2];
        let mut left = None;
        let way = |at: Vec2| (lock.after(at, 4.) - at).normalize();
        for k in 0..(60. * hz) as usize {
            let at = it.view.eye.truncate();
            if lock.stage(at) == Way::Open {
                break;
            }
            // He looks where he runs.
            it.view.forward = way(at).extend(0.);
            it.moves(at + way(at) * 3.2 * (k as f32 / hz).min(1.) / hz);
            said.extend(listen(&mut it, hz, 1. / hz));
            if Lock::is_away(Place::Wharram, it.view.eye.truncate()) {
                assert!(k == 0 || left.is_none_or(|t| t < k), "{hz} Hz");
                left.get_or_insert(k);
            }
            for i in [1, 2] {
                nearest[i - 1] = nearest[i - 1].min(lock.far(it.at(i)));
            }
        }
        assert!(foes(&it).is_empty() && left.is_some(), "{hz} Hz");
        assert!(it.living.parish.asked.is_none() && !it.bout.duel.on_guard());
        assert!(nearest.iter().all(|far| *far > 25.), "{hz} Hz: {nearest:?}");
        let calls = |line: &&str| is_case(&it, line, "lets him go");
        assert_eq!(
            said.iter().copied().filter(|it| calls(it)).count(),
            1,
            "{said:?}"
        );
        // They go home, and nobody comes after him while he stands there.
        listen(&mut it, hz, 20.);
        assert!(foes(&it).is_empty());
        for i in [1, 2] {
            assert!(lock.far(it.at(i)) > 45., "{hz} Hz: {}", it.at(i));
        }
        // Whoever sees him come back is after him again.
        for side in [Vec2::X, Vec2::Y, Vec2::NEG_X, Vec2::NEG_Y] {
            it.moves(it.at(1) + side * 5.);
            listen(&mut it, hz, 1.);
        }
        assert!(foes(&it).contains(&"nicholas"), "{hz} Hz");
    }
}

#[test]
fn a_cry_of_murder_does_not_wait_until_others_have_spoken() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        stands(&mut it, BEFORE, SMITH);
        it.draw(1. / hz);
        let mut does = |what: What| {
            let parish = &mut it.living.parish;
            let at = BEFORE.extend(0.);
            parish.did(what, Some("john-carter"), Some("durham"), at);
            listen(&mut it, hz, 1.)
        };
        assert_eq!(does(What::Wounded).len(), 1);
        let said = does(What::Killed);
        assert!(
            said.len() == 1 && is_case(&it, said[0], "murder"),
            "{said:?}"
        );
    }
}

/// He is on the green on the next morning, and it costs him his head.
pub(super) fn ends_at_the_block(it: &mut Stage, hz: f32, dead: &str) {
    let begin = it.living.parish.now;
    assert!(it.living.keeps_him() && foes(it).is_empty());
    assert!(it.living.parish.man.sword.is_none() && it.living.parish.is_kept());
    until(
        it,
        hz,
        &format!("This man has killed {dead}, and he is to lose his head for it."),
    );
    let parish = &it.living.parish;
    let doom = parish.doom.as_ref().unwrap();
    assert_eq!((doom.sentence, doom.over), (Sentence::Beheaded, false));
    assert!(parish.is_held() && parish.deeds.iter().all(|it| !it.is_open()));
    let days = parish.now.date().day - begin.date().day;
    assert!(days == 1 && (parish.now.hour() - 9.).abs() < 0.1);
    assert!(!it.bout.duel.down() && foes(it).is_empty());
}

#[test]
fn he_gives_up_and_it_ends_at_the_block() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        it.living.parish.man.drawn = true;
        waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
        // A no is no answer to that.
        it.press(K::KeyN);
        listen(&mut it, hz, 1.);
        assert_eq!(it.living.hint(), "X   Give up");
        assert!(it.living.parish.man.drawn && it.press(K::KeyX));
        listen(&mut it, hz, 1.);
        assert!(!it.living.parish.man.drawn && foes(&it).is_empty());
        assert!(!it.living.keeps_him(), "they see his hands first");
        let said = hears(&mut it, hz, "hold him");
        assert!(!said.iter().any(|it| it.ends_with(words::AWAY)), "{said:?}");
        // What else they know is settled by it as well.
        assert!(it.living.parish.deeds.len() > 1);
        ends_at_the_block(&mut it, hz, "John Carter");
    }
}

#[test]
fn he_lies_on_the_ground_and_they_have_him() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        hears(&mut it, hz, "murder");
        it.bout.duel.fells(0, 1, Did::Felled);
        listen(&mut it, hz, 0.5);
        assert!(it.bout.duel.down() && foes(&it).is_empty());
        let line = "You fell     /     R   Let them find you";
        assert_eq!(it.living.fallen(), line);
        hears(&mut it, hz, "hold him");
        // R does nothing any more.
        assert!(it.living.fallen().is_empty() && it.living.is_taken());
        ends_at_the_block(&mut it, hz, "John Carter");
    }
}

/// With his senses he would be on his feet again after some seconds. One of
/// them is beside him before that, and holds him down.
#[test]
fn he_does_not_get_up_again_with_one_of_them_beside_him() {
    let mut all = vec![];
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        hears(&mut it, hz, "murder");
        waits(&mut it, hz, |it| far(it, 1) < 2.);
        it.bout.duel.fells(0, 1, Did::Felled);
        all.push(waits(&mut it, hz, |it| it.living.parish.led.is_some()));
        assert!(it.bout.duel.down() && !it.bout.duel.helpless());
        ends_at_the_block(&mut it, hz, "John Carter");
    }
    assert!(all.iter().all(|t| (2. ..2.2).contains(t)), "{all:?}");
}

/// Nobody is with him so soon. He gets up, and it goes on as before.
#[test]
fn whoever_gets_up_before_they_are_there_has_them_after_him_again() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        hears(&mut it, hz, "murder");
        it.moves(Vec2::new(22., 0.));
        it.gets_up();
        it.draw(1. / hz);
        it.bout.duel.fells(0, 1, Did::Felled);
        listen(&mut it, hz, 0.5);
        assert!(it.bout.duel.down() && foes(&it).is_empty());
        let up = waits(&mut it, hz, |it| !it.bout.duel.down());
        assert!((2. ..5.).contains(&up) && it.living.parish.led.is_none());
        waits(&mut it, hz, |it| foes(it).contains(&"nicholas"));
        waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
        assert!(it.press(K::KeyX));
        hears(&mut it, hz, "hold him");
        ends_at_the_block(&mut it, hz, "John Carter");
    }
}

#[test]
fn whoever_he_strikes_down_goes_at_him_again_as_soon_as_he_is_up() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        kills(&mut it, hz);
        hears(&mut it, hz, "murder");
        waits(&mut it, hz, |it| foes(it).contains(&"nicholas"));
        it.bout.duel.fells(1, 0, Did::Felled);
        listen(&mut it, hz, 1.);
        assert!(it.bout.duel.lies(1) && !foes(&it).contains(&"nicholas"));
        let up = waits(&mut it, hz, |it| !it.bout.duel.lies(1));
        assert!((1. ..5.).contains(&up), "{up}");
        listen(&mut it, hz, 1.);
        assert!(foes(&it).contains(&"nicholas"));
    }
}

#[test]
fn nobody_carries_him_home_who_is_hunted() {
    let mut it = stage();
    stands(&mut it, BEFORE, SMITH);
    it.draw(1. / 30.);
    it.bout.duel.fells(0, 1, Did::Felled);
    it.run(30., 1.);
    let line = "You fell     /     R   Wake up at home";
    assert_eq!(it.living.fallen(), line);
    assert!(!it.living.is_taken());
    // Nobody is beside him, but they know where he is.
    let mut it = stage();
    kills(&mut it, 30.);
    it.run(30., 0.2);
    it.living.parish.fight.gave_up.insert("nicholas".into());
    it.moves(BEFORE + Vec2::new(0., 9.));
    it.bout.duel.fells(0, 1, Did::Felled);
    it.run(30., 0.2);
    assert!(!it.living.keeps_him() && it.living.is_taken());
    it.run(30., 0.1);
    ends_at_the_block(&mut it, 30., "John Carter");
}

#[test]
fn whoever_dies_at_their_hands_goes_back_to_the_last_morning() {
    for hunted in [false, true] {
        let mut it = stage();
        if hunted {
            kills(&mut it, 30.);
        } else {
            stands(&mut it, BEFORE, SMITH);
        }
        it.run(30., 1.);
        it.bout.duel.fells(0, 1, Did::Killed);
        it.run(30., 1.);
        assert_eq!(it.living.is_dead(), hunted);
        it.run(30., 6.);
        assert_eq!(it.living.dark(), f32::from(u8::from(hunted)));
        assert!(!it.living.keeps_him() && it.living.parish.led.is_none());
        let line = it.living.fallen();
        if !hunted {
            assert_eq!(line, "You fell     /     R   Wake up at home");
            continue;
        }
        assert!(line.starts_with("You are dead     /     R   Go back to "));
        it.living.goes_back();
        assert!(!it.living.is_dead() && it.living.parish.deeds.is_empty());
    }
}

/// The village as it is after quitting and going on.
fn goes_on(it: &Stage, name: &str) -> Living {
    let folder = std::env::temp_dir().join(format!("england-{name}-{}", std::process::id()));
    let file = folder.join("001.json");
    it.living.parish.save(&file).unwrap();
    let cast = it.living.cast.clone();
    let again = Living::new(cast, &["short-linen".into()], Some(file)).unwrap();
    std::fs::remove_dir_all(&folder).unwrap();
    again
}

#[test]
fn whoever_quits_when_he_is_dead_goes_on_from_the_last_morning() {
    let mut it = stage();
    kills(&mut it, 30.);
    it.run(30., 1.);
    assert!(goes_on(&it, "alive").parish.is_hunted());
    it.bout.duel.fells(0, 1, Did::Killed);
    it.run(30., 1.);
    assert!(it.living.is_dead());
    let again = goes_on(&it, "dead");
    // Just as after "Go back to".
    it.living.goes_back();
    assert_eq!(again.parish, it.living.parish);
    assert!(!again.is_dead() && again.parish.deeds.is_empty());
}

#[test]
fn whoever_quits_when_he_lies_there_wakes_up_at_home_in_the_morning() {
    let mut it = stage();
    stands(&mut it, BEFORE, SMITH);
    it.run(30., 1.);
    let stood = it.living.parish.stood;
    assert!(stood.is_some() && goes_on(&it, "stands").parish.stood == stood);
    it.bout.duel.fells(0, 1, Did::Killed);
    it.run(30., 1.);
    assert!(it.bout.duel.helpless() && !it.living.is_dead());
    let again = goes_on(&it, "fell").parish;
    it.living.carried_home();
    let home = &it.living.parish;
    assert_eq!((again.now, &again.man), (home.now, &home.man));
    assert_eq!(
        (again.now.hour(), again.stood, again.fell),
        (5., None, None)
    );
}

#[test]
fn whoever_is_hunted_and_quits_when_he_lies_there_is_found_there() {
    let mut it = stage();
    kills(&mut it, 30.);
    hears(&mut it, 30., "murder");
    it.living.parish.fell = Some(parish::Fell::Struck);
    let left = goes_on(&it, "found");
    let mut again = stage();
    again.view = it.view;
    (again.living.parish, again.living.systems.law) = (left.parish, left.systems.law);
    again.run(30., 0.1);
    assert!(again.living.parish.fell.is_none());
    ends_at_the_block(&mut again, 30., "John Carter");
}

#[test]
fn whoever_finds_him_with_a_bare_blade_beside_the_dead_man_knows_enough() {
    for drawn in [false, true] {
        let mut it = stage();
        stands(&mut it, BEFORE, SMITH);
        it.draw(1. / 30.);
        // This time it is the smith himself.
        it.bout.duel.fells(1, 0, Did::Killed);
        it.run(30., 5.);
        let parish = &mut it.living.parish;
        assert_eq!(
            (parish.deeds.len(), parish.deeds[0].what),
            (1, What::Killed)
        );
        assert!(parish.deeds[0].known.is_empty() && !parish.is_hunted());
        // Another blow makes it no worse.
        it.bout.duel.fells(1, 0, Did::Felled);
        it.run(30., 0.1);
        let parish = &mut it.living.parish;
        assert_eq!(parish.deeds.len(), 1);
        parish.man.drawn = drawn;
        // Alan turns round to him.
        parish.call("alan", BEFORE, 300.);
        if !drawn {
            it.run(30., 10.);
            assert!(it.living.parish.deeds[0].known.is_empty());
            assert!(foes(&it).is_empty());
            continue;
        }
        waits(&mut it, 30., |it| foes(it) == ["alan"]);
        let known = &it.living.parish.deeds[0].known["alan"];
        assert_eq!((&known.how, known.who), (&How::Saw, true));
        waits(&mut it, 30., |it| far(it, 2) < 2.2);
    }
}

#[test]
fn whoever_cuts_a_man_down_has_those_near_against_him_until_he_puts_it_away() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        stands(&mut it, BEFORE, SMITH);
        it.living.parish.man.drawn = true;
        it.draw(1. / hz);
        // A blow with the fist is only a quarrel.
        let does = |it: &mut Stage, what: What| {
            let at = BEFORE.extend(0.);
            (it.living.parish).did(what, Some("john-carter"), Some("durham"), at);
            listen(it, hz, 1.);
        };
        does(&mut it, What::Struck);
        assert!(foes(&it).is_empty());
        does(&mut it, What::Wounded);
        assert_eq!(foes(&it), ["nicholas"]);
        waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
        // Alan has heard it and comes.
        waits(&mut it, hz, |it| foes(it) == ["alan", "nicholas"]);
        assert!(it.press(K::KeyX));
        listen(&mut it, hz, 1.);
        assert!(!it.living.parish.man.drawn && foes(&it).is_empty());
        // The constable sees to the rest.
        until(&mut it, hz, "Give me that sword. There's blood on it.");
        assert!(foes(&it).is_empty() && !it.living.keeps_him());
        assert!(!it.living.parish.is_hunted());
    }
}

#[test]
fn neither_his_mother_nor_an_old_man_goes_at_him() {
    for who in ["margaret", "john-wrightson"] {
        let mut it = Stage::with(who, AWAY);
        it.living.go_on_to(12.);
        it.put(["stand", "stack"]);
        kills(&mut it, 30.);
        let from = it.at(2);
        it.run(30., 15.);
        let parish = &it.living.parish;
        assert!(parish.deeds[0].known.contains_key(who));
        assert!(!parish.errands.contains_key(who));
        assert_eq!(foes(&it), ["nicholas"]);
        assert!(it.at(2).distance(from) < 1.);
    }
}

#[test]
fn the_lords_men_leave_the_barn_for_a_killer_whom_they_see() {
    let yard = Vec2::new(-59., 126.5);
    let mut it = night::manor(night::day(5, 15.), yard);
    it.view.forward = Vec3::new(0.9, -0.3, 0.).normalize();
    let parish = &mut it.living.parish;
    parish.did(What::Killed, Some("john-carter"), None, yard.extend(0.));
    waits(&mut it, 30., |it| foes(it).contains(&GUARDS[0]));
    waits(&mut it, 30., |it| far(it, 1) < 2.2);
    assert_eq!(it.living.hint(), "X   Give up");
    // They go farther after him than after anybody else.
    strides(&mut it, 30., Vec2::new(-1.85, 0.), 15.);
    assert!(foes(&it).contains(&GUARDS[0]));
    assert!(far(&it, 1) < 2.6, "{}", far(&it, 1));
}

/// Nicholas stands before him, Alan and the constable a little way off.
const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -20], [0, 20]] }],
    "places": [
    { "id": "one", "at": [0, 2], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "two", "at": [1, 15], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "three", "at": [-1, -12], "faces": [0, 1], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "one", "basis": "C", "legs": [
        { "from": 0, "to": "one" }, { "from": 13, "to": "one" }] },
    { "id": "two", "basis": "C", "legs": [
        { "from": 0, "to": "two" }, { "from": 13, "to": "two" }] },
    { "id": "three", "basis": "C", "legs": [
        { "from": 0, "to": "three" }, { "from": 13, "to": "three" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "one" },
    { "who": "alan", "pace": 1.35, "work": "two" },
    { "who": "henry-rogerson", "pace": 1.3, "work": "three" }
] }"#;

fn lane() -> Stage {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let rounds = Box::leak(Box::new(Rounds::of(PLACES, ROUNDS).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06, 0.02]).0;
    let cast = ["william", "nicholas", "alan", "henry-rogerson"];
    let mut it = Stage::of(duel, &cast, rounds, floor, Vec2::ZERO);
    it.living.go_on_to(10.);
    it.view.forward = Vec3::Y;
    it.run(60., 1.);
    it
}

#[test]
fn the_constable_comes_with_the_sword_and_spares_nobody_who_fights_on() {
    for hz in [30f32, 60., 144.] {
        let mut it = lane();
        it.bout.duel.fells(1, 0, Did::Killed);
        waits(&mut it, hz, |it| foes(it) == ["alan", "henry-rogerson"]);
        let second = |it: &Stage| it.bout.duel.second() == 3 && it.bout.duel.stance().1;
        waits(&mut it, hz, second);
        // His own sword is at his side.
        assert!(!it.living.parish.man.drawn);
        let struck = |it: &Stage| it.bout.duel.tally()[1].0 > 0;
        let after = waits(&mut it, hz, struck);
        assert!(it.bout.duel.sword(3).1, "{hz} Hz: {after} s");
        // He gives up, and the other one lets the blade sink.
        if !it.bout.duel.down() {
            assert_eq!(it.living.hint(), "X   Give up");
            assert!(it.press(K::KeyX));
            let swings = it.bout.duel.tally()[1].0;
            hears(&mut it, hz, "hold him");
            assert!(it.bout.duel.tally()[1].0 <= swings + 1, "{hz} Hz");
        }
    }
}

#[test]
fn nobody_wants_to_fight_him_when_the_blade_is_away_again() {
    for hz in [30f32, 60., 144.] {
        let mut it = lane();
        it.living.parish.man.drawn = true;
        it.draw(1. / hz);
        let at = Vec3::new(0., 2., 0.);
        (it.living.parish).did(What::Wounded, Some("nicholas"), None, at);
        let wants = |it: &Stage| it.living.parish.fight.wants.clone();
        waits(&mut it, hz, |it| {
            wants(it).as_deref() == Some("henry-rogerson")
        });
        assert_eq!(foes(&it), ["henry-rogerson"]);
        it.living.parish.man.drawn = false;
        listen(&mut it, hz, 1.);
        assert!(wants(&it).is_none() && foes(&it).is_empty());
    }
}

#[test]
fn it_goes_on_after_loading() {
    let mut it = stage();
    kills(&mut it, 30.);
    waits(&mut it, 30., |it| foes(it).len() == 2);
    let text = serde_json::to_string(&it.living.parish).unwrap();
    let view = it.view;
    let mut again = Stage::small(AWAY);
    again.living.parish = serde_json::from_str(&text).unwrap();
    again.view = view;
    waits(&mut again, 30., |it| it.living.hint() == "X   Give up");
    assert_eq!(foes(&again).len(), 2);
    assert!(again.press(K::KeyX));
    hears(&mut again, 30., "hold him");
    ends_at_the_block(&mut again, 30., "John Carter");
}

/// With everybody who lives there. He does it before the eyes of the smith, and
/// nobody has a sword, so that they stand round him for as long as it takes.
#[test]
#[ignore = "requires a prepared Village"]
fn the_whole_village_comes_for_him() {
    let cast = ["william", "nicholas", "alan", "henry-rogerson"];
    let smithy = Vec2::new(-10.75, 32.25);
    let mut it = Stage::whole(&cast, smithy);
    it.living.go_on_to(14.);
    it.living.parish.swords.clear();
    it.draw(1. / 60.);
    let smith = it.at(1).extend(it.view.eye.z);
    stands(&mut it, smithy, smith);
    costs(&mut it, "nothing has happened", None);
    // He looks up from his work.
    it.living.parish.call("nicholas", smithy, 60.);
    listen(&mut it, 60., 2.);
    let at = it.view.eye - EYE * Vec3::Z;
    let parish = &mut it.living.parish;
    parish.did(What::Killed, Some("john-carter"), Some("durham"), at);
    costs(&mut it, "they come for him", None);
    let known = it.living.parish.deeds[0].known.len();
    println!("{known} know of it, at him go {:?}", foes(&it));
    assert_eq!(foes(&it).len(), 3);
}
