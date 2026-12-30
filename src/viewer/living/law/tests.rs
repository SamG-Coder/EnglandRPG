//! What comes of a deed, from the moment when it is seen until it is settled,
//! without a picture.
use super::*;
use crate::parish::{Act, Lying, Thing};
use folk::tests::{CAST, Stage};
use std::collections::BTreeSet;

mod castle;
mod hunt;
mod night;
mod suspects;
mod town;

/// Out of everybody's sight.
const AWAY: Vec2 = Vec2::new(18., -18.);
/// Before the smith, who looks this way from his place.
const BEFORE: Vec2 = Vec2::new(0.3, -13.4);
/// Where his whetstone lies.
const STONE: [f32; 3] = [0.9, -13.1, 0.];

/// Nicholas works at one end of the lane, and Alan at the other one.
fn stage() -> Stage {
    let mut it = Stage::small(AWAY);
    it.living.go_on_to(12.);
    it.put(["stand", "stack"]);
    let parish = &mut it.living.parish;
    parish.lying = vec![Lying {
        thing: Thing {
            whose: Some("nicholas".into()),
            ..Thing::new("whetstone")
        },
        at: STONE,
        turn: 0.,
        since: parish.now,
        lent: false,
    }];
    it
}

/// He goes there and looks at that point.
fn stands(it: &mut Stage, at: Vec2, to: Vec3) {
    it.moves(at);
    it.view.forward = (to - it.view.eye).normalize();
}

/// Everything that is said in so many seconds.
fn listen(it: &mut Stage, hz: f32, seconds: f32) -> Vec<&'static str> {
    let mut all = vec![];
    for _ in 0..(seconds * hz).round() as usize {
        it.draw(1. / hz);
        all.extend(it.living.cue().map(|(line, _)| line));
    }
    all
}

/// The same until this line has been heard.
fn until(it: &mut Stage, hz: f32, line: &str) -> Vec<&'static str> {
    let mut all = vec![];
    for _ in 0..(90. * hz) as usize {
        all.extend(listen(it, hz, 1. / hz));
        if all.last().is_some_and(|last| last.ends_with(line)) {
            return all;
        }
    }
    panic!("nobody said \"{line}\", only {all:?}");
}

/// He takes the whetstone.
fn steals(it: &mut Stage, hz: f32) {
    it.draw(1. / hz);
    assert_eq!(it.living.hint(), "X   Take Nicholas Smyth's whetstone");
    assert!(it.press(K::KeyX));
    assert_eq!(it.living.parish.deeds.len(), 1);
}

fn works(place: &'static str) -> (&'static str, Option<Act>, bool) {
    (place, Some(Act::Work), true)
}

#[test]
fn the_owner_asks_for_his_own_and_giving_it_back_is_the_end_of_it() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        stands(&mut it, BEFORE, STONE.into());
        steals(&mut it, hz);
        // It takes him a moment to see what has happened.
        assert!(listen(&mut it, hz, 0.5).is_empty());
        until(
            &mut it,
            hz,
            "Nicholas: That's my whetstone, Will. Give it back.",
        );
        let asked = it.living.parish.asked.clone().unwrap();
        assert_eq!((asked.who.as_str(), asked.wants), ("nicholas", Wants::Back));
        assert!(it.living.parish.sought());
        listen(&mut it, hz, 1.);
        assert_eq!(it.living.hint(), "X   Give it back       N   Keep it");
        assert!(it.press(K::KeyX));
        until(&mut it, hz, "Good. Then we won't say any more about it.");
        let parish = &it.living.parish;
        assert_eq!(parish.lying[0].at, STONE);
        assert!(!parish.deeds[0].is_open() && parish.man.held.is_none());
        assert!(!parish.sought() && parish.errands.is_empty());
        // Alan has never heard of it.
        assert_eq!(parish.deeds[0].known.len(), 1);
        it.moves(AWAY);
        assert!(listen(&mut it, hz, 20.).is_empty());
        assert_eq!(it.state(1), works("stand"), "{hz} Hz");
    }
}

#[test]
fn after_a_no_the_owner_fetches_the_constable_and_he_takes_the_thief_along() {
    for hz in [30f32, 60.] {
        let mut it = stage();
        stands(&mut it, BEFORE, STONE.into());
        steals(&mut it, hz);
        until(&mut it, hz, "Give it back.");
        listen(&mut it, hz, 1.);
        assert!(it.press(K::KeyN));
        until(
            &mut it,
            hz,
            "Nicholas: Then the constable's going to ask you about it.",
        );
        assert!(it.living.parish.deeds[0].knows("alan").is_none());
        // Nobody with an office has a body here, so that Alan comes for him.
        let line = "Alan, for the constable: Nicholas wants the whetstone back, so you'd better give it to me.";
        until(&mut it, hz, line);
        let deed = &it.living.parish.deeds[0];
        let known = deed.knows("alan").unwrap();
        assert_eq!(known.how, crate::parish::How::Told("nicholas".into()));
        assert!(deed.complained.is_some());
        // He told him where he works, and not where the thief stands.
        assert!(Vec2::from(known.at).distance(Vec2::new(3., 14.)) < 2.);
        listen(&mut it, hz, 1.);
        assert!(it.press(K::KeyN));
        until(
            &mut it,
            hz,
            "Alan, for the constable: Then you'll have to come with me.",
        );
        listen(&mut it, hz, 1.);
        assert_eq!(it.living.hint(), "X   Go with him       N   Refuse");
        let begin = it.living.parish.now;
        assert!(it.press(K::KeyX) && it.living.keeps_him());
        until(
            &mut it,
            hz,
            "They'll let you go in the morning. Next time it's the whip.",
        );
        let parish = &it.living.parish;
        let [rise, _] = parish.now.daylight();
        assert!((parish.now.hour() - rise).abs() < 0.2);
        assert!(parish.now.since(begin) > 6. * 3600.);
        assert!(!parish.deeds[0].is_open() && parish.asked.is_none());
        // The whetstone is where it belongs, and he keeps his sword.
        assert!(parish.loot(0).is_none() && parish.is_back(0));
        assert!(parish.man.sword.is_some() && !it.living.keeps_him());
    }
}

/// How often this was said.
fn times(said: &[&str], line: &str) -> usize {
    said.iter().filter(|it| it.ends_with(line)).count()
}

#[test]
fn whoever_says_nothing_three_times_has_refused_it() {
    for hz in [30f32, 60.] {
        let mut it = stage();
        stands(&mut it, BEFORE, STONE.into());
        steals(&mut it, hz);
        let refuses = "Nicholas: Then the constable's going to ask you about it.";
        let said = until(&mut it, hz, refuses);
        assert_eq!(times(&said, "Give it back."), 3, "{hz} Hz: {said:?}");
        let deed = &it.living.parish.deeds[0];
        assert!(deed.refused.contains("nicholas") && deed.is_open());
        assert!(it.living.parish.asked.is_none());
    }
}

#[test]
fn whoever_says_nothing_to_the_constable_is_taken_along_without_a_fight() {
    let mut it = stage();
    stands(&mut it, BEFORE, STONE.into());
    steals(&mut it, 30.);
    until(
        &mut it,
        30.,
        "Nicholas: Then the constable's going to ask you about it.",
    );
    let line = "Alan, for the constable: Then you'll have to come with me.";
    let mut said = until(&mut it, 30., "better give it to me.");
    said.extend(until(&mut it, 30., line));
    assert_eq!(times(&said, "give it to me."), 3, "{said:?}");
    let said = until(&mut it, 30., "Alan: Then you'd better come along.");
    assert_eq!(times(&said, line), 2, "{said:?}");
    let parish = &it.living.parish;
    assert!(it.living.keeps_him() && parish.fight.foes.is_empty());
    // He has not refused to go, and he keeps his sword.
    assert!(parish.man.sword.is_some() && !it.bout.duel.on_guard());
    until(&mut it, 30., "Next time it's the whip.");
    assert!(!it.living.parish.deeds[0].is_open() && !it.living.keeps_him());
}

#[test]
fn what_nobody_has_seen_nobody_asks_about() {
    let mut it = stage();
    // Behind the smith, and too far away to be heard.
    it.living.parish.lying[0].at = [7.2, -16.5, 0.];
    stands(&mut it, Vec2::new(8.1, -16.8), Vec3::new(7.2, -16.5, 0.));
    steals(&mut it, 30.);
    it.living.parish.man.put_away();
    it.moves(AWAY);
    assert!(listen(&mut it, 30., 30.).is_empty());
    assert!(it.living.parish.deeds[0].known.is_empty());
    // He can stand before the smith, who sees nothing in his hands.
    stands(&mut it, BEFORE, Vec3::new(2., -14., 1.5));
    assert!(listen(&mut it, 30., 10.).is_empty());
    // Until he takes it out.
    let parish = &mut it.living.parish;
    let Some(At::Pack(i)) = parish.loot(0) else {
        panic!("it is in his pack");
    };
    let thing = parish.man.unpack(i).unwrap();
    parish.man.hold(thing);
    until(&mut it, 30., "That's my whetstone, Will. Give it back.");
}

#[test]
fn whoever_works_close_by_hears_him_and_looks_round() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        it.living.parish.lying[0].at = [3.4, -14.9, 0.];
        stands(&mut it, Vec2::new(4.3, -15.2), Vec3::new(3.4, -14.9, 0.));
        steals(&mut it, hz);
        until(
            &mut it,
            hz,
            "Nicholas: That's my whetstone, Will. Give it back.",
        );
    }
}

#[test]
fn who_sees_that_his_thing_is_gone_asks_who_has_it() {
    let mut it = stage();
    // He walks up to where it was from the other side.
    it.living.parish.lying[0].at = [1.2, -14.4, 0.];
    stands(&mut it, Vec2::new(1.4, -15.2), Vec3::new(1.2, -14.4, 0.));
    it.living.parish.folk.get_mut("nicholas").unwrap().faces = [1., 0.];
    let at = it.living.parish.lying[0].at;
    it.living.parish.take(0).unwrap();
    it.living.parish.man.put_away();
    let deed = &mut it.living.parish.deeds[0];
    // Nobody has looked when he took it.
    deed.when = deed.when.after(-600.);
    let said = until(
        &mut it,
        30.,
        "Nicholas: My whetstone is gone! Who's taken it?",
    );
    assert_eq!(said.len(), 1);
    let deed = &it.living.parish.deeds[0];
    assert!(deed.at == at && deed.knows("nicholas").is_none());
    assert_eq!(deed.known["nicholas"].how, crate::parish::How::Missed);
    listen(&mut it, 30., 5.);
    assert!(it.living.parish.asked.is_none() && it.living.parish.errands.is_empty());
}

#[test]
fn a_blade_in_the_lane_brings_everybody_until_he_puts_it_away() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage();
        stands(&mut it, Vec2::new(0., -6.), Vec3::new(0., 0., 1.6));
        it.draw(1. / hz);
        // Nobody fears a hand on the hilt.
        assert!(it.press(K::KeyZ));
        listen(&mut it, hz, 0.8);
        assert!(it.press(K::KeyZ));
        listen(&mut it, hz, 1.);
        assert!(it.living.parish.deeds.is_empty());
        assert!(it.press(K::KeyZ));
        until(&mut it, hz, "Nicholas: Out, out! Will has drawn his sword!");
        let deed = &it.living.parish.deeds[0];
        assert_eq!((deed.what, deed.over), (What::Drew, None));
        let heard = &deed.known["alan"];
        assert_eq!((&heard.how, heard.who), (&crate::parish::How::Heard, false));
        until(
            &mut it,
            hz,
            "Put it away, Will. There's nobody here who wants to fight you.",
        );
        listen(&mut it, hz, 9.);
        // Both stand round him, and not too near.
        for i in [1, 2] {
            let far = it.at(i).distance(it.at(0));
            assert!((2.4..5.).contains(&far), "{hz} Hz: {far} m");
        }
        assert!(it.living.parish.deeds[0].knows("alan").is_some());
        assert!(it.press(K::KeyZ));
        until(
            &mut it,
            hz,
            "Leave it at your side while you're in the village.",
        );
        assert!(!it.living.parish.deeds[0].is_open());
        it.moves(AWAY);
        listen(&mut it, hz, 30.);
        assert_eq!([it.state(1), it.state(2)], ["stand", "stack"].map(works));
    }
}

#[test]
fn whoever_has_heard_a_cry_comes_even_if_it_is_over_by_then() {
    for hz in [30f32, 60.] {
        let mut it = stage();
        stands(&mut it, Vec2::new(0., -6.), Vec3::new(0., 0., 1.6));
        it.draw(1. / hz);
        assert!(it.press(K::KeyZ));
        let line = "Nicholas: Out, out! Will has drawn his sword!";
        until(&mut it, hz, line);
        // He puts it away before anybody else has seen it.
        assert!(it.press(K::KeyZ));
        until(
            &mut it,
            hz,
            "Leave it at your side while you're in the village.",
        );
        let deed = &it.living.parish.deeds[0];
        assert!(!deed.is_open() && deed.knows("alan").is_none());
        until(&mut it, hz, "Nicholas: It's over. He's put it away.");
        let told = crate::parish::How::Told("nicholas".into());
        assert_eq!(it.living.parish.deeds[0].known["alan"].how, told);
        listen(&mut it, hz, 30.);
        assert_eq!([it.state(1), it.state(2)], ["stand", "stack"].map(works));
        assert!(it.living.parish.errands.is_empty());
    }
}

#[test]
fn who_does_not_put_it_away_or_draws_again_gives_up_his_sword() {
    for again in [false, true] {
        let mut it = stage();
        stands(&mut it, Vec2::new(0., -6.), Vec3::new(0., 0., 1.6));
        it.draw(1. / 30.);
        assert!(it.press(K::KeyZ));
        if again {
            until(&mut it, 30., "nobody here who wants to fight you.");
            // Alan has to see him with it.
            listen(&mut it, 30., 6.);
            assert!(it.press(K::KeyZ));
            until(
                &mut it,
                30.,
                "Leave it at your side while you're in the village.",
            );
            assert!(it.press(K::KeyZ));
        }
        let line = "Alan, for the constable: Give me the sword. I'll keep it until somebody answers for you.";
        until(&mut it, 30., line);
        assert_eq!(it.living.parish.deeds.len(), 1 + usize::from(again));
        listen(&mut it, 30., 1.);
        assert_eq!(it.living.hint(), "X   Give up the sword       N   Keep it");
        assert!(it.press(K::KeyX));
        until(
            &mut it,
            30.,
            "Alan: Good. You can come for it when somebody answers for you. Go home now.",
        );
        let parish = &it.living.parish;
        assert!(parish.man.sword.is_none() && !parish.man.drawn);
        let kept = parish.chests["henry-rogerson"].things.last().unwrap();
        assert_eq!(kept.whose.as_deref(), Some(HIM));
        assert!(parish.deeds.iter().all(|deed| !deed.is_open()));
        it.moves(AWAY);
        listen(&mut it, 30., 30.);
        assert_eq!([it.state(1), it.state(2)], ["stand", "stack"].map(works));

        // He gets it back once somebody answers for him.
        stands(&mut it, Vec2::new(3., 15.8), Vec3::new(3., 14., 1.3));
        it.draw(1. / 30.);
        assert_eq!(it.living.hint(), "X   Ask for your sword");
        assert!(it.press(K::KeyX));
        let line = "Somebody you've worked for has got to answer for you first.";
        until(&mut it, 30., line);
        let parish = &mut it.living.parish;
        assert!(parish.is_kept() && parish.man.sword.is_none());
        parish.worked.insert("carry".into(), parish.now);
        assert!(it.press(K::KeyX));
        until(&mut it, 30., "Take it, and leave it at your side.");
        let parish = &it.living.parish;
        assert!(!parish.is_kept() && parish.man.sword.as_ref().unwrap().whose.is_none());
        it.draw(1. / 30.);
        assert!(!it.living.hint().contains("sword"));
    }
}

#[test]
fn he_can_put_it_down_before_the_owner() {
    let mut it = stage();
    stands(&mut it, BEFORE, STONE.into());
    steals(&mut it, 30.);
    until(&mut it, 30., "Give it back.");
    // On the other side of him, and not where it was.
    let parish = &mut it.living.parish;
    let stone = parish.man.give(At::Hand).unwrap();
    parish.lay(stone, [-1.6, -14.4, 0.], 1.);
    until(&mut it, 30., "Good. Then we won't say any more about it.");
    let parish = &it.living.parish;
    assert!(parish.asked.is_none() && !parish.deeds[0].is_open());
    assert_eq!((parish.lying.len(), parish.lying[0].at), (1, STONE));
}

#[test]
fn nobody_waits_while_somebody_is_after_him() {
    let mut it = stage();
    stands(&mut it, BEFORE, STONE.into());
    it.draw(1. / 30.);
    // He thinks about it, and his question gives way to that of the smith.
    assert!(it.press(K::KeyT));
    it.draw(1. / 30.);
    assert!(it.living.hint().starts_with("X   Wait an hour"));
    it.living.parish.take(0).unwrap();
    until(&mut it, 30., "Give it back.");
    listen(&mut it, 30., 1.);
    let answers = "X   Give it back       N   Keep it";
    assert_eq!(it.living.hint(), answers);
    assert!(it.press(K::KeyT));
    let said = it.living.cue().map(|(line, _)| line);
    assert_eq!(said, Some("Somebody waits for your answer"));
    listen(&mut it, 30., 1.);
    assert!(it.living.passage.is_none() && it.living.hint() == answers);
    assert!(it.press(K::KeyN));
    // The constable is on his way to him.
    let comes = |it: &Stage| it.living.parish.deeds[0].complained.is_some();
    for _ in 0..90 * 30 {
        it.draw(1. / 30.);
        if comes(&it) && it.living.parish.sought() {
            break;
        }
    }
    assert!(comes(&it) && it.living.parish.asked.is_none());
    it.living.cue();
    assert!(it.press(K::KeyT));
    let said = it.living.cue().map(|(line, _)| line);
    assert_eq!(said, Some("You hear somebody coming"));
    it.draw(1. / 30.);
    assert!(!it.living.hint().contains("Wait") && it.living.passage.is_none());
}

#[test]
fn for_somebody_without_a_body_the_constable_asks() {
    let mut it = stage();
    let his = |thing: &mut Thing| thing.whose = Some("john-carter".into());
    his(&mut it.living.parish.lying[0].thing);
    stands(&mut it, BEFORE, STONE.into());
    it.draw(1. / 30.);
    assert!(it.press(K::KeyX));
    let john = words::name("john-carter");
    let line = format!("Nicholas: That's {john}'s whetstone you've got there, Will. Put it back.");
    until(&mut it, 30., &line);
    // Nicholas goes and tells him, he goes to the constable, and the
    // constable comes. None of that is heard here.
    let line = format!(
        "Alan, for the constable: {john} wants the whetstone back, so you'd better give it to me."
    );
    let said = until(&mut it, 30., &line);
    assert_eq!(said.len(), 1, "{said:?}");
    let known = &it.living.parish.deeds[0].known;
    let told = |who: &str| crate::parish::How::Told(who.into());
    assert_eq!(known["john-carter"].how, told("nicholas"));
    assert_eq!(known["alan"].how, told("john-carter"));
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyX));
    until(
        &mut it,
        30.,
        "Alan: Good. I'll take it to him, and that's the end of it.",
    );
    it.moves(AWAY);
    listen(&mut it, 30., 40.);
    assert_eq!([it.state(1), it.state(2)], ["stand", "stack"].map(works));
}

#[test]
fn a_wound_costs_him_his_sword_and_the_skin_of_his_back() {
    // Of all that he does to one man only the worst counts, and what others
    // do is not his deed.
    let news = |all: &[(&str, &str, Did)]| -> Vec<News> {
        let one = |&(by, to, did): &(&str, &str, Did)| News {
            by: by.into(),
            to: to.into(),
            did,
        };
        all.iter().map(one).collect()
    };
    let all = [
        (HIM, "nicholas", Did::Struck),
        (HIM, "nicholas", Did::Wounded),
        (HIM, "nicholas", Did::Felled),
        ("nicholas", HIM, Did::Killed),
        (HIM, "alan", Did::Disarmed),
        ("alan", HIM, Did::GaveUp),
    ];
    let wounded = || BTreeMap::from([("nicholas".to_owned(), What::Wounded)]);
    assert_eq!(done(&news(&all)), wounded());
    assert_eq!(done(&news(&all[..1]))["nicholas"], What::Struck);
    let killed = (HIM, "alan", Did::Killed);
    assert_eq!(done(&news(&[killed, all[1]])).len(), 2);
    assert_eq!(done(&[]), BTreeMap::new());

    let mut it = stage();
    stands(&mut it, BEFORE, Vec3::new(2., -14., 1.5));
    it.draw(1. / 30.);
    let at = BEFORE.extend(0.);
    let parish = &mut it.living.parish;
    parish.did(What::Wounded, Some("nicholas"), Some("durham"), at);
    until(&mut it, 30., "Nicholas: Out, out! Help me!");
    let line = "Alan, for the constable: Give me that sword. There's blood on it.";
    until(&mut it, 30., line);
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyX));
    let line = "You've shed blood, and you'll be whipped for it at the pillory.";
    until(&mut it, 30., line);
    let begin = it.living.parish.now;
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyX));
    until(
        &mut it,
        30.,
        "He has shed a neighbour's blood, and he is to have eight strokes for it.",
    );
    let parish = &it.living.parish;
    // On the next day, before the village goes to work.
    let days = parish.now.date().day - begin.date().day;
    assert_eq!((days, parish.deeds[0].is_open()), (1, false));
    assert!((parish.now.hour() - 9.).abs() < 0.1);
    assert!(parish.is_held() && it.living.keeps_him());
    assert!(parish.man.sword.is_none() && parish.is_kept());
}

/// He keeps what he has taken until somebody leads him away for it.
fn is_led(it: &mut Stage, hz: f32) {
    for _ in 0..(200. * hz) as usize {
        it.draw(1. / hz);
        let hint = it.living.hint();
        if hint.contains("Go with him") {
            assert!(it.press(K::KeyX));
            return;
        }
        if hint.contains("Keep it") {
            assert!(it.press(K::KeyN));
        }
    }
    panic!("nobody has come for him");
}

#[test]
fn every_theft_costs_him_more_than_the_one_before() {
    use crate::parish::Sentence::*;
    let mut it = stage();
    let mut clothes = None;
    for (n, sentence) in [Kept, Whipped, Beheaded].into_iter().enumerate() {
        stands(&mut it, BEFORE, STONE.into());
        it.draw(1. / 30.);
        assert!(it.press(K::KeyX));
        assert_eq!(it.living.parish.deeds.len(), n + 1);
        let begin = it.living.parish.now;
        is_led(&mut it, 30.);
        // Somebody who loads it now gets the same.
        let text = serde_json::to_string(&it.living.parish).unwrap();
        it.living.parish = serde_json::from_str(&text).unwrap();
        let mut held = false;
        for _ in 0..(90. * 30.) as usize {
            it.draw(1. / 30.);
            held |= it.living.parish.is_held();
            if !it.living.keeps_him() && !it.living.parish.is_kept() || it.living.is_dead() {
                break;
            }
        }
        let parish = &mut it.living.parish;
        let last = parish.judged.last().unwrap();
        assert_eq!((last.sentence, last.what), (sentence, What::Took));
        assert_eq!((parish.judged.len(), held), (n + 1, sentence != Kept));
        assert!(parish.now.since(begin) > 6. * 3600. && !parish.deeds[n].is_open());
        assert_eq!(it.living.is_dead(), sentence == Beheaded);
        // He dresses, and the next day he does it again.
        let parish = &mut it.living.parish;
        parish.puts_on();
        let worn = clothes.get_or_insert_with(|| parish.man.worn.clone());
        assert!(sentence == Beheaded || *worn == parish.man.worn);
        it.moves(AWAY);
        it.living.go_on_to(12.);
        it.put(["stand", "stack"]);
    }
}

#[test]
fn the_dead_tell_nobody() {
    let mut it = stage();
    stands(&mut it, BEFORE, Vec3::new(2., -14., 1.5));
    it.draw(1. / 30.);
    it.bout.duel.fells(1, 0, Did::Killed);
    // Alan stands with his back to it, a long way off.
    assert!(listen(&mut it, 30., 20.).is_empty());
    let parish = &mut it.living.parish;
    assert!(parish.deeds[0].known.is_empty() && parish.errands.is_empty());
    parish.pass(20. * 3600., false);
    // They have found him, but nobody knows who it was.
    let known = &parish.deeds[0].known;
    assert!(!known.is_empty() && known.values().all(|it| !it.blames()));
    // His own days are over.
    it.run(30., 1.);
    let parish = &it.living.parish;
    assert!(parish.is_dead("nicholas") && !parish.folk.contains_key("nicholas"));
    assert!(parish.folk.contains_key("alan"));
}

#[test]
fn it_all_goes_on_after_loading() {
    let mut it = stage();
    stands(&mut it, BEFORE, STONE.into());
    steals(&mut it, 30.);
    until(&mut it, 30., "Give it back.");
    listen(&mut it, 30., 1.);
    assert!(it.press(K::KeyN));
    listen(&mut it, 30., 4.);
    // He is on his way to the constable.
    let parish = it.living.parish.clone();
    assert!(parish.errands.contains_key("nicholas"));
    let text = serde_json::to_string(&parish).unwrap();
    let (at, view) = (it.at(1), it.view);
    let mut again = Stage::small(AWAY);
    again.living.parish = serde_json::from_str(&text).unwrap();
    again.view = view;
    again.draw(1. / 30.);
    assert!(again.at(1).distance(at) < 0.2);
    let line = "Nicholas wants the whetstone back, so you'd better give it to me.";
    until(&mut again, 30., line);
    // Whoever stood before him asks again.
    listen(&mut again, 30., 1.);
    let mut third = Stage::small(AWAY);
    third.living.parish = again.living.parish.clone();
    third.view = again.view;
    until(&mut third, 30., line);
    listen(&mut third, 30., 1.);
    assert!(third.press(K::KeyX) && !third.living.parish.deeds[0].is_open());
}

/// How long it takes until somebody says this, and what the systems need for
/// a picture meanwhile.
fn costs(it: &mut Stage, what: &str, line: Option<&str>) {
    const HZ: f32 = 60.;
    let mut took = vec![];
    loop {
        it.draw(1. / HZ);
        took.push(it.took.as_secs_f32() * 1e3);
        let said = it.living.cue().map(|(said, _)| said);
        if line.is_some_and(|line| said.is_some_and(|said| said.ends_with(line))) {
            break;
        }
        if took.len() as f32 > 150. * HZ {
            assert!(line.is_none(), "nobody said {line:?}");
            break;
        }
    }
    let seconds = took.len() as f32 / HZ;
    took.sort_by(f32::total_cmp);
    let at = |share: f32| took[((took.len() - 1) as f32 * share) as usize];
    println!(
        "{what}: {seconds:.1} s, median {:.4} ms, 99 of 100 {:.4}, the longest {:.4}",
        at(0.5),
        at(0.99),
        at(1.)
    );
}

/// With everybody who lives there. The constable is in his own yard.
#[test]
#[ignore = "requires a prepared Village"]
fn the_constable_comes_to_the_smithy_and_to_the_lane() {
    let cast = ["william", "nicholas", "alan", "henry-rogerson"];
    let mut it = Stage::whole(&cast, Vec2::new(-10.75, 32.25));
    it.living.go_on_to(14.5);
    it.living.go_on_to(14.);
    let mut lying = it.living.parish.lying.iter();
    let stone = lying.find(|it| it.thing.kind == "whetstone").unwrap().at;
    stands(&mut it, Vec2::new(-10.75, 32.25), stone.into());
    costs(&mut it, "nothing has happened", None);
    assert!(it.press(K::KeyX));
    costs(&mut it, "the owner asks", Some("Give it back."));
    listen(&mut it, 60., 1.);
    assert!(it.press(K::KeyN));
    let line = "Henry Rogerson: Nicholas wants the whetstone back, so you'd better give it to me.";
    costs(&mut it, "the constable asks", Some(line));
    listen(&mut it, 60., 1.);
    assert!(it.press(K::KeyX));
    costs(&mut it, "it goes back", Some("that's the end of it."));
    listen(&mut it, 60., 60.);

    stands(&mut it, Vec2::new(2.4, 24.), Vec3::new(-11.6, 29., 2.1));
    listen(&mut it, 60., 1.);
    assert!(it.press(K::KeyZ));
    costs(&mut it, "they cry out", Some("Will has drawn his sword."));
    costs(&mut it, "they warn him", Some("wants to fight you."));
    assert!(it.press(K::KeyZ));
    costs(&mut it, "he puts it away", Some("in the village."));
    costs(&mut it, "somebody comes", Some("He has put it away."));
    listen(&mut it, 60., 60.);
    assert!(it.press(K::KeyZ));
    let line = "Henry Rogerson: Give me the sword. I'll keep it until somebody answers for you.";
    costs(&mut it, "the constable wants it", Some(line));
    let known = it.living.parish.deeds.iter().map(|deed| deed.known.len());
    println!("so many know of it: {:?}", known.collect::<Vec<_>>());
}

#[test]
fn the_lane_is_the_village_and_his_own_yard_is_not() {
    let village = |x: f32, y: f32| is_lane(Vec2::new(x, y));
    // The lane, the smithy, the oven, the churchyard.
    assert!(village(2.5, 20.) && village(-11.6, 29.) && village(9., -54.));
    assert!(village(-60., -243.) && village(0.5, 9.7));
    // Behind his gate, at his table, and out in the strips.
    assert!(!village(-9., 11.) && !village(-12.1, 15.5) && !village(-188., -6.));
}

/// Every line fits and begins as a sentence does.
#[test]
fn all_lines_are_short_and_plain() {
    let it = Living::new(vec!["william".into()], &[], None).unwrap();
    let (kinds, mut parish) = (&it.kinds, it.parish.clone());
    let mut all: Vec<String> = (0..3).map(words::warns).collect();
    all.extend([words::AWAY, words::ALONG].map(Into::into));
    all.extend([None, Some("john-adamson")].map(words::keeps));
    all.extend([None, Some("juliana"), Some("joan")].map(words::free));
    let people = ["nicholas", "joan", "alan", "john-adamson", "gilbert"];
    for who in people {
        for what in [
            What::Took,
            What::Drew,
            What::Struck,
            What::Wounded,
            What::Killed,
        ] {
            let with = Some("whetstone").filter(|_| what == What::Took);
            let d = parish.did(what, Some(who), with, Vec3::ZERO);
            let deed = &parish.deeds[d];
            for asks in [who, "henry-rogerson"] {
                all.extend([words::cries(deed, asks), words::over(deed)]);
                for wants in [
                    Wants::Word,
                    Wants::Back,
                    Wants::Pay(7),
                    Wants::Sword,
                    Wants::Come,
                    Wants::Yield,
                    Wants::Account,
                ] {
                    let asked = Asked {
                        who: asks.into(),
                        deed: d,
                        wants,
                    };
                    for sentence in [Sentence::Kept, Sentence::Whipped, Sentence::Beheaded] {
                        for worst in [What::Took, What::Wounded, What::Killed] {
                            let line = words::asks(&asked, deed, (sentence, worst), kinds);
                            all.push(format!("{}: {line}", words::speaker("alan", true)));
                        }
                    }
                    let replies = [true, false].map(|yes| words::replies(&asked, deed, yes));
                    all.extend(replies.into_iter().flatten());
                    all.push(words::answers(&asked, deed));
                }
            }
            if what == What::Took {
                all.push(words::not_yours(deed, kinds));
                for other in [who, "philip-spynk"] {
                    all.push(words::gone(deed, other, kinds));
                    all.push(words::tells(deed, other, kinds));
                    all.push(words::complains(deed, other, kinds));
                }
            }
        }
    }
    let long = |line: &&String| line.chars().count() > 96;
    let long: BTreeSet<_> = all.iter().filter(long).collect();
    assert!(long.is_empty(), "{long:#?}");
    for line in all {
        assert!(!line.contains(" - "), "{line}");
        assert!(line.starts_with(char::is_uppercase), "{line}");
    }
}
