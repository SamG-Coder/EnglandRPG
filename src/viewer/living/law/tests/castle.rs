//! The law at Castle Urquhart: the men who guard it, its gatehouse, and nothing
//! worse than that. On level ground and without a picture.
use super::{
    hunt::{foes, waits},
    town::said_by,
    *,
};
use crate::{
    combat::tests::mannequins,
    parish::{Court, How, Known, Place, Sentence, is_officer, money::Purse},
};

/// Somewhere in the lower court.
const COURT: Vec2 = Vec2::new(12., -30.);
const CAST: [&str; 5] = [
    "william",
    "north-finlay",
    "north-donald",
    "north-gillanders",
    "north-fergus",
];

fn castle() -> Stage {
    // As wide as everything that belongs to it.
    let edge = [Vec2::new(-520., -140.), Vec2::new(130., 440.)];
    let floor = Footing::level(edge, Vec2::splat(90.)).unwrap();
    let rounds = Rounds::at(Place::Urquhart);
    let mut it = Stage::of(mannequins().0, &CAST, rounds, floor, COURT);
    it.living.systems.place = Place::Urquhart;
    it.living.parish.arrives(Place::Urquhart);
    it.living.go_on_to(12.);
    let spots = [[5., 0.], [14., 4.], [17., -4.], [40., 0.]];
    it.stays(&spots.map(|by| COURT + Vec2::from(by)));
    it
}

fn does(it: &mut Stage, what: What) {
    it.draw(1. / 60.);
    let at = it.at(0).extend(0.);
    it.living
        .parish
        .did(what, Some("north-finlay"), Some("durham"), at);
    it.view.forward = Vec3::X;
}

fn asked(it: &Stage) -> Option<&Asked> {
    it.living.parish.asked.as_ref()
}

#[test]
fn a_guard_takes_money_for_a_blow() {
    let mut it = castle();
    it.living.parish.man.purse.add(Purse::of(200));
    let had = it.living.parish.man.purse.sum();
    does(&mut it, What::Struck);
    waits(&mut it, 60., |it| asked(it).is_some());
    let of = asked(&it).unwrap().clone();
    assert!(CAST[3..].contains(&of.who.as_str()) && of.wants == Wants::Fine(36));
    let said = listen(&mut it, 60., 2.).join(" ");
    assert!(
        said.contains("the gatehouse") && !said.contains("kidcote"),
        "{said}"
    );
    assert!(said_by(
        &said,
        &["The porter: ", "The guard on the bridge: "]
    ));
    assert!(it.press(K::KeyX));
    it.run(60., 1.);
    assert_eq!(it.living.parish.man.purse.sum(), had - 36);
    assert!(it.living.parish.deeds.iter().all(|it| !it.is_open()));
}

#[test]
fn whoever_steals_there_and_keeps_it_is_asked_by_a_guard() {
    let mut it = castle();
    it.living.parish.man.purse.add(Purse::of(200));
    it.draw(1. / 60.);
    let loaf = crate::parish::Thing {
        whose: Some(CAST[1].into()),
        ..crate::parish::Thing::new("loaf")
    };
    let at = (it.at(0) + 0.6 * Vec2::X).extend(1.);
    it.living.parish.lying.clear();
    it.living.parish.lay(loaf, at.into(), 0.);
    it.living.parish.take(0).unwrap();
    it.view.forward = Vec3::X;
    waits(&mut it, 60., |it| asked(it).is_some());
    assert_eq!(asked(&it).unwrap().who, CAST[1]);
    listen(&mut it, 60., 2.);
    assert!(it.press(K::KeyN));
    waits(&mut it, 60., |it| {
        asked(it).is_some_and(|it| is_officer(&it.who))
    });
}

#[test]
fn whoever_refuses_is_taken_by_force_and_lies_in_the_gatehouse() {
    for (what, days) in [(What::Wounded, 2. ..4.2), (What::Killed, 39. ..41.)] {
        let hz = 60.;
        let mut it = castle();
        it.living.parish.man.purse.add(Purse::of(100));
        it.living.parish.man.sword = Some(Thing::new("durham"));
        does(&mut it, what);
        if what == What::Wounded {
            waits(&mut it, hz, |it| {
                asked(it).is_some_and(|it| it.wants == Wants::Come)
            });
            listen(&mut it, hz, 2.);
            assert!(it.press(K::KeyN));
        } else {
            // The dead man lies there, and two of them have seen it.
            let known = Known {
                how: How::Saw,
                since: it.living.parish.now,
                at: it.at(0).to_array(),
                who: true,
                there: it.at(0).to_array(),
                lost: None,
                why: Default::default(),
            };
            for who in &CAST[3..] {
                let deed = &mut it.living.parish.deeds[0];
                deed.known.insert((*who).into(), known.clone());
            }
        }
        waits(&mut it, hz, |it| !foes(it).is_empty());
        assert!(foes(&it).iter().all(|who| CAST[3..].contains(who)));
        waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
        let began = it.living.parish.now;
        assert!(it.press(K::KeyX));
        waits(&mut it, hz, |it| it.living.parish.led.is_some());
        let mut said = vec![];
        for _ in 0..90 {
            said.extend(listen(&mut it, hz, 1.));
            if it.living.parish.led.is_none() && said.iter().any(|it| it.contains("kept you")) {
                break;
            }
        }
        let last = said.last().unwrap();
        assert!(
            last.starts_with("They have kept you in the gatehouse."),
            "{said:?}"
        );
        let parish = &it.living.parish;
        let long = parish.now.since(began) / 86400.;
        assert!(days.contains(&long), "{what:?} {long}");
        // He stands in the court again with his sword, and nobody whips him.
        let [out, _] = parish
            .spot_of(&Court::of(parish.place).unwrap().out)
            .unwrap();
        assert!(it.at(0).distance(out) < 0.6, "{} {out}", it.at(0));
        assert!(parish.cell.is_none() && parish.doom.is_none());
        assert!(parish.man.sword.is_some() && !parish.is_hunted());
        let judged = parish.judged.last().unwrap();
        assert_eq!(
            (judged.sentence, judged.place),
            (Sentence::Kept, Place::Urquhart)
        );
        assert_eq!(parish.man.purse.sum() == 0, what == What::Killed);
    }
}

#[test]
fn no_line_of_the_castle_belongs_to_another_place() {
    for case in ["murder", "he has killed", "give yourself up", "hold him"] {
        for line in crate::parish::words::all(case, "north-fergus") {
            let line = words::by_place(line, Place::Urquhart);
            for not in ["Will", "village", "lane", "constable", "city", "kidcote"] {
                assert!(!line.contains(not), "{line}");
            }
        }
    }
}
