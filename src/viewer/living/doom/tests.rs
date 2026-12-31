//! The whole course of both sentences, without a picture.
use super::*;
use crate::parish::{Judged, Slot, Thing};
use folk::tests::Stage;

/// Nicholas looks on, and Alan comes for the constable.
const FAR: Vec2 = Vec2::new(18., -18.);

const WORN: [(Slot, &str); 5] = [
    (Slot::Braies, "braies"),
    (Slot::Hose, "wool-hose"),
    (Slot::Shirt, "linen-shirt"),
    (Slot::Boots, "laced-boots"),
    (Slot::Girdle, "leather-girdle"),
];

/// They have him there on a morning.
fn stage(sentence: Sentence, what: What) -> Stage {
    let mut it = Stage::small(FAR);
    it.living.go_on_to(9.);
    let parish = &mut it.living.parish;
    parish.man.worn = WORN.map(|(slot, kind)| (slot, Thing::new(kind))).into();
    let when = parish.now;
    parish.judged.push(Judged {
        sentence,
        what,
        when,
        place: Place::Wharram,
    });
    parish.bring_to(sentence);
    it.living.moved = Some(before(Place::Wharram, sentence));
    it
}

/// What is said from now on, and after how many seconds, until this is so.
fn course(it: &mut Stage, hz: f32, until: impl Fn(&Stage) -> bool) -> Vec<(f32, &'static str)> {
    let mut all = vec![];
    for k in 0..(120. * hz) as usize {
        it.draw(1. / hz);
        let at = k as f32 / hz;
        all.extend(it.living.cue().map(|(line, _)| (at, line)));
        if until(it) {
            return all;
        }
    }
    panic!("it never ends: {all:?}");
}

fn part_of(it: &Stage) -> Option<Part> {
    it.living
        .systems
        .doom
        .scene
        .as_ref()
        .map(|scene| scene.part)
}

fn wears(it: &Stage) -> Vec<Slot> {
    it.living.parish.man.worn.keys().copied().collect()
}

#[test]
fn he_is_whipped_stands_until_noon_and_goes_home() {
    let mut courses = vec![];
    let hz = 30f32;
    let mut it = stage(Sentence::Whipped, What::Took);
    let mut said = course(&mut it, hz, |it| part_of(it) == Some(Part::Whipped));
    assert!(it.living.keeps_him() && it.living.parish.is_held());
    assert_eq!(wears(&it), [Slot::Braies, Slot::Hose]);
    // His feet are before the boards, and he does not leave them.
    let at = it.at(0);
    assert!(
        at.distance(before(Place::Wharram, Sentence::Whipped)[0]) < 1e-3,
        "{at}"
    );
    assert_eq!(it.living.hint(), "X   Shut your eyes");
    for key in [K::KeyI, K::KeyT, K::KeyL, K::KeyN, K::KeyZ] {
        assert!(it.press(key));
    }
    assert!(it.living.passage.is_none() && !it.living.parish.man.drawn);
    said.extend(course(&mut it, hz, |it| part_of(it) == Some(Part::Left)));
    let scene = it.living.systems.doom.scene.as_ref().unwrap();
    assert_eq!(scene.strokes, STROKES);
    said.extend(course(&mut it, hz, |it| part_of(it) == Some(Part::Freed)));
    let noon = it.living.parish.now;
    assert!((noon.hour() - 12.).abs() < 0.05, "{}", noon.hour());
    assert!(it.living.systems.doom.open < 0.1);
    said.extend(course(&mut it, hz, |it| !it.living.keeps_him()));
    assert!(!it.living.parish.is_held());
    assert!(it.living.systems.doom.open > 0.99);
    let lines: Vec<_> = said.iter().map(|(_, line)| *line).collect();
    let all = [
        "He took what was not his, and he had been let off once before. He is to have eight strokes.",
        "He is to stand here until noon.",
        "Go home. Next time it'll cost you your head.",
    ];
    let all = all.map(|line| format!("Alan, for the constable: {line}"));
    assert_eq!(lines, all, "{hz} Hz");
    courses.push(said.iter().map(|(at, _)| *at).collect::<Vec<_>>());

    // His clothes lie there, and he puts them on.
    it.run(hz, 2.);
    assert_eq!(it.living.hint(), "X   Put your clothes on");
    assert!(it.press(K::KeyX));
    assert!(it.living.parish.doom.is_none());
    assert_eq!(wears(&it), WORN.map(|(slot, _)| slot));
    // Everybody goes back to his work.
    assert!(it.living.parish.errands.is_empty());
    assert!(it.living.parish.deeds.iter().all(|deed| !deed.is_open()));
    for other in &courses[1..] {
        for (a, b) in courses[0].iter().zip(other) {
            assert!((a - b).abs() < 0.08, "{courses:?}");
        }
    }
}

#[test]
fn every_stroke_comes_down_on_his_back() {
    let mut all = vec![];
    let hz = 30f32;
    let mut it = stage(Sentence::Whipped, What::Took);
    for n in 1..=STROKES {
        course(&mut it, hz, |it| {
            (it.living.systems.doom.scene.as_ref()).is_some_and(|scene| scene.strokes == n)
        });
        let lines = it.living.systems.doom.cords.lines();
        let long = |line: &Vec<Vec3>| line.windows(2).map(|p| p[0].distance(p[1])).sum::<f32>();
        all.push((lines.len(), lines.iter().map(long).sum::<f32>()));
        // Most of it is on his back.
        let points: Vec<_> = lines.iter().flatten().collect();
        let back = points.iter().filter(|p| p.y > 0.05).count();
        assert!(2 * back > points.len(), "{n}: {points:?}");
    }
    for (n, (count, sum)) in all.iter().enumerate() {
        assert!(*count == cords::CORDS && *sum > 0.4, "stroke {n}: {all:?}");
    }
}

/// All that comes down until this part begins, and after how many seconds of
/// the one before. How fast something went through the air at most.
fn hears(it: &mut Stage, hz: f32, until: Part) -> (Vec<(f32, Blow)>, f32) {
    let (mut all, mut fastest) = (vec![], 0f32);
    while part_of(it) != Some(until) {
        it.draw(1. / hz);
        let doom = &mut it.living.systems.doom;
        let (swish, blow) = doom.heard(it.view);
        assert!((0. ..=1.).contains(&swish.near) && swish.side.abs() <= 1.);
        fastest = fastest.max(swish.speed);
        let age = doom.scene.as_ref().unwrap().age();
        all.extend(blow.map(|it| (age, it.blow)));
    }
    (all, fastest)
}

#[test]
fn he_hears_every_cord_and_the_axe_when_they_come_down() {
    let hz = 30f32;
    let mut it = stage(Sentence::Whipped, What::Took);
    assert_eq!(hears(&mut it, hz, Part::Whipped).0, []);
    let (blows, fastest) = hears(&mut it, hz, Part::Left);
    println!("{hz}: {fastest} m/s, {blows:.3?}");
    assert!((15. ..45.).contains(&fastest));
    let mut cords = [0; STROKES as usize];
    for (at, blow) in blows {
        let n = (at / acts::PERIOD).floor();
        let since = at - n * acts::PERIOD - acts::LANDS;
        assert!((-0.06..0.12).contains(&since), "{hz}: {since} s");
        let Blow::Cords(count) = blow else {
            panic!("{blow:?} at {at} s");
        };
        cords[n as usize] += count;
    }
    assert_eq!(cords, [3; STROKES as usize], "{hz}");

    let mut it = stage(Sentence::Beheaded, What::Took);
    let (blows, fastest) = hears(&mut it, hz, Part::Dead);
    println!("{hz}: {fastest} m/s, {blows:.3?}");
    assert!(blows.len() == 1 && blows[0].1 == Blow::Axe);
    assert!((6. ..25.).contains(&fastest));
}

#[test]
fn who_shuts_his_eyes_gets_all_of_it_the_same() {
    let mut it = stage(Sentence::Whipped, What::Wounded);
    let said = course(&mut it, 60., |it| part_of(it) == Some(Part::Whipped));
    assert_eq!(
        said[0].1,
        "Alan, for the constable: He has shed a neighbour's blood, and he is to have eight strokes for it."
    );
    it.run(60., 3.);
    assert!(it.press(K::KeyX));
    let scene = it.living.systems.doom.scene.as_ref().unwrap();
    assert_eq!((scene.strokes, scene.part), (STROKES, Part::Left));
    course(&mut it, 60., |it| part_of(it) == Some(Part::Freed));
    assert!((it.living.parish.now.hour() - 12.).abs() < 0.05);
    course(&mut it, 60., |it| !it.living.keeps_him());
    // He walks away without a look at his clothes, and has them all the same.
    let count = it.living.parish.man.things().count();
    let bared = it.living.parish.doom.as_ref().unwrap().bared.len();
    assert!(bared >= 3);
    it.moves(FAR);
    it.run(60., 0.1);
    let parish = &it.living.parish;
    assert!(parish.doom.is_none());
    assert_eq!(parish.man.things().count(), count + bared);
}

#[test]
fn he_lays_his_head_down_or_is_pushed_and_it_is_over() {
    let hz = 30f32;
    for willing in [true, false] {
        let mut it = stage(Sentence::Beheaded, What::Took);
        let said = course(&mut it, hz, |it| part_of(it) == Some(Part::Kneels));
        let line = "He was whipped once, and he has not changed, so he is to lose his head.";
        assert_eq!(said[0].1, format!("Alan, for the constable: {line}"));
        assert_eq!(
            wears(&it),
            [Slot::Braies, Slot::Hose, Slot::Shirt, Slot::Boots]
        );
        assert_eq!(it.living.hint(), "X   Lay your head on the block");
        if willing {
            assert!(it.press(K::KeyX));
            it.draw(1. / hz);
            assert_eq!(part_of(&it), Some(Part::Lies));
        }
        course(&mut it, hz, |it| part_of(it) == Some(Part::Dead));
        assert!(it.living.systems.doom.is_dead() && it.living.dark() == 0.);
        it.run(hz, SEES + DIMS + 0.1);
        assert_eq!(it.living.dark(), 1.);
        // Nothing goes on after that.
        it.run(hz, 5.);
        assert!(it.living.dark() == 1. && it.living.keeps_him());
        assert!(it.living.parish.is_held());
    }
}

#[test]
fn whoever_loses_his_head_goes_back_to_the_last_morning() {
    let mut it = stage(Sentence::Beheaded, What::Took);
    course(&mut it, 60., |it| part_of(it) == Some(Part::Dead));
    // He sees it to its end first.
    it.run(60., 0.5);
    assert_eq!(it.living.fallen(), "");
    it.run(60., SEES + DIMS);
    let line = "You are dead     /     R   Go back to Tuesday the 5th of September";
    assert_eq!(it.living.fallen(), line);
    // The menu says it as well.
    it.living.goes_back();
    let place = it.living.stands(&it.floor);
    it.view = place;
    it.bout.restart(place, &it.floor).unwrap();
    it.run(60., 1.);
    it.living.sees(None, FIRST);
    let living = &it.living;
    assert!(!living.is_dead() && !living.keeps_him() && living.dark() == 0.);
    assert!(living.parish.judged.is_empty() && living.parish.doom.is_none());
    assert!((living.parish.now.hour() - MORNING).abs() < 0.1);
    let doom = &it.living.systems.doom;
    assert!(!it.bout.duel.down() && doom.thing.is_none());
    assert!(doom.pieces.iter().all(Vec::is_empty), "a cord hangs there");
    // The next one takes its place when he is up, and none on which they have
    // him already.
    it.living.go_on_to(4.99);
    it.run(60., 5.);
    let day = |it: &Stage| it.living.parish.morning.as_ref().unwrap().now.date().day;
    assert_eq!(day(&it), 6);
    it.living.go_on_to(4.99);
    it.living.parish.bring_to(Sentence::Whipped);
    it.living.moved = Some(before(Place::Wharram, Sentence::Whipped));
    it.run(60., 5.);
    assert_eq!(day(&it), 6);
}

/// It is over at noon, and the game is saved then, before the boards are open.
#[test]
fn whoever_has_had_all_of_it_only_waits_for_the_boards() {
    let mut it = stage(Sentence::Whipped, What::Took);
    it.run(60., 1.);
    it.living.go_on_to(UNTIL);
    let text = serde_json::to_string(&it.living.parish).unwrap();
    let mut again = Stage::small(FAR);
    again.living.parish = serde_json::from_str(&text).unwrap();
    again.living.moved = Some(before(Place::Wharram, Sentence::Whipped));
    course(&mut again, 60., |it| {
        assert_ne!(part_of(it), Some(Part::Whipped));
        !it.living.keeps_him()
    });
    let days = [&again, &it].map(|it| it.living.parish.now.date().day);
    assert!(days[0] == days[1] && again.living.parish.now.hour() < UNTIL + 1.);
}

#[test]
fn everybody_stands_round_him_and_nobody_before_the_lens() {
    for sentence in [Sentence::Whipped, Sentence::Beheaded] {
        let mut it = stage(sentence, What::Took);
        it.run(60., 1.5);
        let him = it.at(0);
        let hand = it.at(2);
        let near = match sentence {
            Sentence::Beheaded => acts::CUTS,
            _ => acts::WHIPS,
        };
        let middle = match sentence {
            Sentence::Beheaded => GREEN.block,
            _ => GREEN.pillory - BACK[0] * GREEN.looks,
        };
        assert!((hand.distance(middle) - near).abs() < 0.05, "{hand}");
        let other = it.at(1);
        assert!((2.5..4.5).contains(&other.distance(him)), "{other}");
        for man in [hand, other] {
            assert!(man.y > him.y - 2.4, "{man} is before the lens");
        }
        // They stay there and look at him.
        let mut most = 0f32;
        for _ in 0..240 {
            it.draw(1. / 60.);
            most = most
                .max(it.at(1).distance(other))
                .max(it.at(2).distance(hand));
        }
        assert!(most < 0.05, "they walk about: {most} m");
        for (i, from) in [(1, other), (2, hand)] {
            let front = it.frames[i].facing.unwrap() * Vec3::NEG_Y;
            let off = front.truncate().angle_to(middle - from).abs().to_degrees();
            assert!(off < 25., "{i}: {off} degrees");
        }
    }
}

#[test]
fn it_begins_again_after_loading() {
    let mut it = stage(Sentence::Whipped, What::Took);
    it.run(60., 9.);
    let text = serde_json::to_string(&it.living.parish).unwrap();
    let mut again = Stage::small(FAR);
    again.living.parish = serde_json::from_str(&text).unwrap();
    again.living.moved = Some(before(Place::Wharram, Sentence::Whipped));
    let bared = again.living.parish.doom.clone();
    let said = course(&mut again, 60., |it| part_of(it) == Some(Part::Whipped));
    assert_eq!(said.len(), 1);
    assert_eq!(again.living.parish.doom, bared);
    let stands = again
        .living
        .stands(&Footing::level([-Vec2::splat(30.), Vec2::splat(30.)], FAR).unwrap());
    let [at, _] = before(Place::Wharram, Sentence::Whipped);
    assert!(stands.eye.truncate().distance(at) < 0.01);
    course(&mut again, 60., |it| !it.living.keeps_him());
    let days = [&again, &it].map(|it| it.living.parish.now.date().day);
    assert_eq!(days[0], days[1]);
}
