//! The law in York, among its own people and on level ground, without a
//! picture.
use super::{
    hunt::{far, foes, waits},
    *,
};
use crate::{
    combat::tests::mannequins,
    parish::{Place, Sentence, is_officer},
    viewer::input::Act as Blow,
};

/// Somewhere in the middle of the market.
const MARKET: Vec2 = Vec2::new(-215., -345.);

/// Two officers, two who sell or go about, and him.
fn cast() -> Vec<&'static str> {
    let mut all: Vec<_> = PEOPLE.values().collect();
    all.retain(|it| it.id.starts_with("york-") && it.is_man());
    let (keep, others): (Vec<_>, Vec<_>) = all.iter().partition(|it| is_officer(&it.id));
    let name = |it: &&&'static crate::parish::Somebody| it.id.as_str();
    let mut cast = vec!["william"];
    // Whoever sells stays behind his board, and these two go about.
    let goes = |it: &&&&'static crate::parish::Somebody| it.called == "the carter";
    cast.extend(others.iter().filter(goes).map(name).take(2));
    cast.extend(keep.iter().map(name).take(2));
    cast
}

/// He stands in the market at that hour. The others are so far from him, all
/// on one side.
fn york(hour: f64, spots: [Vec2; 4]) -> Stage {
    // As wide as the whole city, for they lodge everywhere in it.
    let edge = [Vec2::new(-944., -1096.), Vec2::new(536., 240.)];
    let floor = Footing::level(edge, Vec2::splat(90.)).unwrap();
    let mut it = Stage::of(
        mannequins().0,
        &cast(),
        Rounds::at(Place::York),
        floor,
        MARKET,
    );
    it.living.systems.place = Place::York;
    it.living.systems.doom.moves(Place::York, &mut it.floor);
    it.living.parish.arrives(Place::York);
    it.living.go_on_to(hour);
    it.stays(&spots.map(|by| MARKET + by));
    it
}

fn near() -> [Vec2; 4] {
    [
        Vec2::new(5., 0.),
        Vec2::new(14., 4.),
        Vec2::new(17., -4.),
        Vec2::new(40., 0.),
    ]
}

/// He strikes the first of them, or worse.
fn does(it: &mut Stage, what: What) {
    let to = it.living.cast[1].clone();
    it.draw(1. / 60.);
    let at = it.at(0).extend(0.);
    it.living.parish.did(what, Some(&to), Some("durham"), at);
    it.view.forward = Vec3::X;
}

pub(super) fn said_by(line: &str, who: &[&str]) -> bool {
    who.iter().any(|who| line.starts_with(who))
}

fn said_by_officer(line: &str) -> bool {
    said_by(line, &["The serjeant: ", "The watchman: "])
}

#[test]
fn an_officer_takes_money_for_a_blow_and_that_is_all() {
    let mut said = vec![];
    for hz in [30f32, 60., 144.] {
        let mut it = york(12., near());
        it.living
            .parish
            .man
            .purse
            .add(crate::parish::money::Purse::of(200));
        let had = it.living.parish.man.purse.sum();
        does(&mut it, What::Struck);
        waits(&mut it, hz, |it| it.living.parish.asked.is_some());
        let asked = it.living.parish.asked.clone().unwrap();
        assert!(is_officer(&asked.who), "{asked:?}");
        assert_eq!(asked.wants, Wants::Fine(36));
        said.push(listen(&mut it, hz, 2.));
        assert_eq!(it.living.hint(), "X   Pay 9d       N   Refuse");
        assert!(it.press(K::KeyX));
        it.run(hz, 1.);
        let parish = &it.living.parish;
        assert_eq!(parish.man.purse.sum(), had - 36);
        assert!(parish.deeds.iter().all(|it| !it.is_open()));
        assert!(parish.bounty() == 0 && parish.cell.is_none());
        listen(&mut it, hz, 20.);
        assert!(it.living.parish.asked.is_none() && foes(&it).is_empty());
    }
    println!("{said:?}");
}

/// Whoever sees him take something of his from a board asks for it. If he
/// gives it back, that is all. If he keeps it, the owner catches up with an
/// officer on his round, and that one comes and asks for it.
#[test]
fn whoever_steals_from_a_board_has_to_answer_for_it() {
    for (hz, keeps) in [(30f32, false), (60., true)] {
        let mut it = york(12., near());
        let purse = crate::parish::money::Purse::of(200);
        it.living.parish.man.purse.add(purse);
        let had = it.living.parish.man.purse.sum();
        it.draw(1. / hz);
        let owner = it.living.cast[1].clone();
        let loaf = crate::parish::Thing {
            whose: Some(owner.clone()),
            ..crate::parish::Thing::new("loaf")
        };
        let at = (it.at(0) + 0.6 * Vec2::X).extend(1.);
        it.living.parish.lying.clear();
        it.living.parish.lay(loaf, at.into(), 0.);
        it.living.parish.take(0).unwrap();
        it.view.forward = Vec3::X;
        waits(&mut it, hz, |it| it.living.parish.asked.is_some());
        let asked = it.living.parish.asked.clone().unwrap();
        assert_eq!((&asked.who, asked.wants), (&owner, Wants::Back));
        listen(&mut it, hz, 3.);
        assert_eq!(it.living.hint(), "X   Give it back       N   Keep it");
        assert!(it.press(if keeps { K::KeyN } else { K::KeyX }));
        println!("{:?}", listen(&mut it, hz, 4.));
        if keeps {
            let officer = |it: &Stage| {
                let asks = it.living.parish.asked.as_ref();
                asks.is_some_and(|it| is_officer(&it.who))
            };
            waits(&mut it, hz, officer);
            assert_eq!(it.living.parish.asked.as_ref().unwrap().wants, Wants::Back);
            println!("{:?}", listen(&mut it, hz, 3.));
            assert!(it.press(K::KeyX));
            println!("{:?}", listen(&mut it, hz, 4.));
        }
        let parish = &it.living.parish;
        assert!(parish.deeds.iter().all(|it| !it.is_open()));
        assert!(parish.man.held.is_none() && parish.man.purse.sum() == had);
        assert!(parish.bounty() == 0 && parish.cell.is_none());
        assert!(foes(&it).is_empty());
    }
}

#[test]
fn only_one_of_a_whole_market_tells_him_to_put_it_back() {
    let mut it = york(12., near());
    it.draw(1. / 30.);
    // It belongs to somebody who is not there.
    let loaf = crate::parish::Thing {
        whose: Some("john-carter".into()),
        ..crate::parish::Thing::new("loaf")
    };
    let at = (it.at(0) + 0.6 * Vec2::X).extend(1.);
    it.living.parish.lying.clear();
    it.living.parish.lay(loaf, at.into(), 0.);
    it.living.parish.take(0).unwrap();
    let said = listen(&mut it, 30., 20.);
    assert!(it.living.parish.deeds[0].known.len() > 1);
    let chides = said.iter().filter(|it| it.contains("Put it back"));
    assert_eq!(chides.count(), 1, "{said:?}");
}

/// One blow, and he lowers his fists. The other man would go on, and then he
/// would have to defend himself while the officer waits for his answer.
#[test]
fn an_officer_parts_them_and_leaves_him_the_time_to_answer() {
    for hz in [30f32, 60.] {
        let mut spots = near();
        spots[0] = Vec2::new(1., 0.);
        let mut it = york(12., spots);
        let coins = crate::parish::money::Purse::of(200);
        it.living.parish.man.purse.add(coins);
        it.view.forward = Vec3::X;
        it.run(hz, 0.6);
        for down in [true, false] {
            it.bout.hear(Blow::Strike(down), Default::default(), 0.);
        }
        it.run(hz, 0.5);
        let struck = |it: &Stage| {
            it.living
                .parish
                .deeds
                .iter()
                .any(|it| it.what == What::Struck)
        };
        assert!(struck(&it), "he does not reach him at {hz}");
        assert!(!it.bout.duel.is_calm(1), "he puts up with it at {hz}");
        waits(&mut it, hz, |it| it.living.parish.asked.is_some());
        for _ in 0..12 {
            it.run(hz, 1.);
            let parish = &it.living.parish;
            let asked = parish.asked.as_ref().map(|it| it.wants);
            assert_eq!(asked, Some(Wants::Fine(36)), "{hz}");
            assert!(!parish.is_hunted() && foes(&it).is_empty());
        }
        assert!(it.bout.duel.is_calm(1) && !it.bout.duel.on_guard());
        assert_eq!(it.living.hint(), "X   Pay 9d       N   Refuse");
    }
}

#[test]
fn whoever_cannot_pay_sits_in_the_kidcote_and_is_let_out_with_his_sword() {
    let hz = 60.;
    let mut it = york(12., near());
    let purse = it.living.parish.man.purse.sum();
    assert!(it.living.parish.man.purse.pay(purse));
    it.living.parish.man.sword = Some(Thing::new("durham"));
    does(&mut it, What::Struck);
    waits(&mut it, hz, |it| it.living.parish.asked.is_some());
    assert_eq!(it.living.parish.asked.as_ref().unwrap().wants, Wants::Come);
    listen(&mut it, hz, 2.);
    assert_eq!(it.living.hint(), "X   Go with him       N   Refuse");
    let began = it.living.parish.now;
    assert!(it.press(K::KeyX));
    waits(&mut it, hz, |it| it.living.parish.led.is_none());
    let [cell, _] = it.living.parish.spot_of("cell").unwrap();
    assert!(it.at(0).distance(cell) < 0.5, "{} {cell}", it.at(0));
    let parish = &it.living.parish;
    assert!(parish.now.since(began) < 3600. && parish.cell.is_some());
    assert!(parish.man.sword.is_none() && parish.is_kept());
    // He can go about in there, and nobody asks him for anything.
    let line = listen(&mut it, hz, 3.);
    assert!(line.iter().all(|line| !said_by_officer(line)), "{line:?}");
    // The game goes on from there when it is loaded.
    let text = serde_json::to_string(&it.living.parish).unwrap();
    let again: Parish = serde_json::from_str(&text).unwrap();
    assert_eq!(again.cell, it.living.parish.cell);
    assert_eq!(it.living.hint(), "X   Wait until they let you out");
    assert!(it.press(K::KeyX));
    waits(&mut it, hz, |it| {
        it.living.parish.cell.is_none() && it.living.parish.led.is_none()
    });
    let [out, _] = it.living.parish.spot_of("cell-door").unwrap();
    assert!(it.at(0).distance(out) < 0.5);
    let parish = &it.living.parish;
    let days = parish.now.since(began) / 86400.;
    assert!((0.5..1.2).contains(&days), "{days}");
    assert!(parish.man.sword.is_some() && parish.bounty() == 0);
    assert_eq!(parish.judged.last().unwrap().sentence, Sentence::Kept);
    assert_eq!(parish.judged.last().unwrap().place, Place::York);
}

/// Everybody can see it before it gets dark: the officer takes hold of his
/// wrists behind his back, ties them, and leads him off.
#[test]
fn an_officer_ties_his_hands_and_leads_him_off() {
    for hz in [30f32, 60., 144.] {
        let mut it = york(12., near());
        let purse = it.living.parish.man.purse.sum();
        assert!(it.living.parish.man.purse.pay(purse));
        does(&mut it, What::Struck);
        waits(&mut it, hz, |it| it.living.parish.asked.is_some());
        listen(&mut it, hz, 2.);
        let who = it.living.parish.asked.clone().unwrap().who;
        let i = it.living.cast.iter().position(|it| *it == who).unwrap();
        assert!(it.press(K::KeyX));
        let from = it.at(0);
        let walks = [0, i].map(|i| it.bout.duel.walk(i.min(1)));
        let (mut held, mut behind, mut far) = (0., f32::MAX, 0f32);
        let (mut lasts, mut nearest) = (0., f32::MAX);
        while it.living.dark() <= 0. {
            it.draw(1. / hz);
            lasts += 1. / hz;
            assert!(lasts < 20., "it never gets dark");
            let [his, other] = [0, i].map(|i| &it.frames[i]);
            let palms = |walk: &Walk, frame| [0, 1].map(|i| walk.palm(frame, i)[0]);
            let (tied, ties) = (palms(&walks[0], his), palms(&walks[1], other));
            let front = (his.facing.unwrap() * Vec3::NEG_Y).truncate();
            let back = tied.map(|p| front.dot(p.truncate() - his.root.truncate()));
            let middle = 0.5 * (tied[0] + tied[1]);
            let off = ties.map(|p| p.distance(middle));
            nearest = nearest.min(off[0].max(off[1]));
            if off.iter().all(|off| *off < 0.25) {
                held += 1. / hz;
            }
            if lasts > 6. {
                behind = behind.min(-back[0].max(back[1]));
            }
            far = far.max(it.at(0).distance(from));
        }
        println!(
            "{lasts:.1} s, {nearest:.2} m from them, held for {held:.1} s, {behind:.2} m behind him, {far:.1} m"
        );
        assert!(held > 1. && behind > 0.05 && far > 4.);
        waits(&mut it, hz, |it| it.living.parish.led.is_none());
        assert!(it.living.parish.cell.is_some());
    }
}

#[test]
fn whoever_does_not_come_along_is_taken_by_force() {
    let hz = 60.;
    let mut it = york(12., near());
    does(&mut it, What::Wounded);
    waits(&mut it, hz, |it| {
        (it.living.parish.asked.as_ref()).is_some_and(|it| it.wants == Wants::Come)
    });
    listen(&mut it, hz, 2.);
    assert!(it.press(K::KeyN));
    waits(&mut it, hz, |it| !foes(it).is_empty());
    assert!(foes(&it).iter().all(|who| is_officer(who)));
    assert!(it.living.parish.is_hunted());
    // He can still give up, and then they lock him in.
    waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
    assert!(it.press(K::KeyX));
    waits(&mut it, hz, |it| it.living.parish.cell.is_some());
    assert!(!it.living.parish.is_hunted());
    waits(&mut it, hz, |it| it.living.parish.led.is_none());
    assert!(foes(&it).is_empty());
}

#[test]
fn people_run_away_from_blood_and_somebody_fetches_an_officer() {
    let hz = 60.;
    // No officer is where he could see or hear it.
    let mut it = york(
        12.,
        [
            Vec2::new(4., 0.),
            Vec2::new(12., 3.),
            Vec2::new(70., 0.),
            Vec2::new(75., 4.),
        ],
    );
    does(&mut it, What::Wounded);
    let cries = listen(&mut it, hz, 4.);
    assert!(!cries.is_empty(), "nobody has said anything");
    let away = waits(&mut it, hz, |it| far(it, 1) > 12.);
    println!("away after {away:.1} s more");
    assert!(away < 6., "he is slow to run: {away}");
    let officers: Vec<String> = it.living.cast[3..].to_vec();
    let knows = |it: &Stage| {
        officers
            .iter()
            .any(|who| it.living.parish.deeds[0].knows(who).is_some())
    };
    let told = waits(&mut it, hz, knows);
    let comes = waits(&mut it, hz, |it| far(it, 3).min(far(it, 4)) < 3.);
    println!("told after {told:.1} s, there after {comes:.1} s more");
}

#[test]
fn whoever_gets_away_is_known_when_he_comes_back() {
    let hz = 60.;
    let mut it = york(12., near());
    let kill = What::Wounded;
    does(&mut it, kill);
    waits(&mut it, hz, |it| it.living.parish.asked.is_some());
    let price = it.living.parish.bounty();
    assert!(price > 0);
    it.living.parish.arrives(Place::Way);
    let more = it.living.parish.bounties();
    assert_eq!(more, [(Place::York, price + price / 2)]);
    let parish = it.living.parish.clone();
    let mut it = york(12., near());
    it.living.parish = parish;
    it.living.parish.arrives(Place::York);
    it.stays(&near().map(|by| MARKET + by));
    it.view.forward = Vec3::X;
    waits(&mut it, hz, |it| it.living.parish.asked.is_some());
    let said = listen(&mut it, hz, 1.);
    let asked = it.living.parish.asked.clone().unwrap();
    assert!(is_officer(&asked.who));
    println!("{asked:?} {said:?}");
}

#[test]
fn a_killing_costs_him_his_head_in_york_too() {
    let hz = 60.;
    let mut it = york(12., near());
    does(&mut it, What::Killed);
    it.living.parish.man.sword = Some(Thing::new("durham"));
    waits(&mut it, hz, |it| !foes(it).is_empty());
    waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
    assert!(it.press(K::KeyX));
    waits(&mut it, hz, |it| it.living.parish.cell.is_some());
    let cell = it.living.parish.cell.clone().unwrap();
    assert_eq!(cell.then, Some(Sentence::Beheaded));
    waits(&mut it, hz, |it| it.living.parish.led.is_none());
    assert!(it.press(K::KeyX));
    waits(&mut it, hz, |it| it.living.parish.doom.is_some());
    let [there, _] = doom::before(Place::York, Sentence::Beheaded);
    it.run(hz, 1.);
    assert!(it.at(0).distance(there) < 0.5, "{}", it.at(0));
}

#[test]
fn whoever_is_struck_down_in_york_wakes_up_in_the_inn() {
    let mut it = york(15., near());
    assert_eq!(
        it.living.fallen(),
        "You fell     /     R   Wake up in the inn"
    );
    it.living.carried_home();
    assert!(it.living.is_away());
    let [inn, _] = it.living.parish.spot_of("inn-hall").unwrap();
    let stands = it.living.stands(&it.floor);
    assert!(stands.eye.truncate().distance(inn) < 0.1, "{}", stands.eye);
    assert_eq!(it.living.parish.now.hour(), 5.);
}

#[test]
fn no_line_of_york_names_him_or_the_village() {
    for case in ["murder", "he has killed", "give yourself up", "hold him"] {
        for line in book_lines(case) {
            let line = words::by_place(&line, Place::York);
            for not in ["Will", "village", "lane", "constable"] {
                assert!(!line.contains(not), "{line}");
            }
        }
    }
}

fn book_lines(case: &str) -> Vec<String> {
    let all = crate::parish::words::all(case, "york-peter-drax");
    all.into_iter().map(Into::into).collect()
}
