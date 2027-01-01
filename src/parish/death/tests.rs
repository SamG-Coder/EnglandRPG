use super::*;
use crate::parish::{
    Calling, Court, Date, Job, Place, REAPERS, Shut, constable, folk::tests::parish,
};

/// A place where nobody has anything to do, and one in the middle of the lane
/// by the smithy.
const NOWHERE: Vec3 = Vec3::new(-420., 380., 0.);
const SMITHY: Vec3 = Vec3::new(-11., 33., 0.);

fn killed(it: &mut Parish, at: Vec3) -> usize {
    it.did(What::Killed, Some("richard"), Some("durham"), at)
}

fn hour(day: i64, hour: f64) -> Moment {
    let (year, month) = (1368, 9);
    Moment::at(Date { year, month, day }, hour)
}

/// He has found the dead man, and has these reasons.
fn thinks(it: &mut Parish, deed: usize, who: &str, why: &[Reason]) {
    let news = Known {
        why: why.iter().copied().collect(),
        ..Known::found(it.now, Vec2::ZERO)
    };
    it.deeds[deed].learn(who, news);
}

#[test]
fn nobody_vanishes_in_silence() {
    // Somebody comes by the smithy within the hour.
    let mut it = parish(9., &[]);
    killed(&mut it, SMITHY);
    it.pass(3600., false);
    assert!(it.deeds[0].found.is_some_and(|at| it.now.since(at) < 3600.));
    // He has called the neighbours.
    assert!(it.deeds[0].known.len() > 5, "{:?}", it.deeds[0].known);
    // Where nobody goes he lies until the next morning.
    for (day, asleep) in [(5, false), (5, true)] {
        let mut it = parish(9., &[]);
        killed(&mut it, NOWHERE);
        it.pass(12. * 3600., asleep);
        assert!(it.deeds[0].is_lost() && it.deeds[0].known.is_empty());
        it.pass(14. * 3600., asleep);
        let deed = &it.deeds[0];
        let found = deed.found.expect("nobody has looked for him");
        assert!(found.date().day == day + 1 && LOOKED.contains(&found.hour()));
        assert!(deed.known.contains_key(constable()), "{:?}", deed.known);
    }
}

#[test]
fn his_own_mother_tells_nobody_whom_she_has_found() {
    let folk = [("margaret", [0., 5.], [0., 1.], "", Some(Act::Work))];
    let mut it = parish(9., &folk);
    killed(&mut it, Vec3::ZERO);
    assert!(it.finds_dead(0, "margaret"));
    assert!(it.deeds[0].is_lost() && !it.is_accused());
    it.pass(24. * 3600., true);
    let found = it.deeds[0].found.expect("nobody else has found him");
    assert!(found > it.now.after(-24. * 3600.));
    assert!(it.deeds[0].known.contains_key(constable()));
}

#[test]
fn whoever_is_not_seen_any_more_has_been_found() {
    let folk = [
        ("alan", [0., 5.], [0., 1.], "", Some(Act::Work)),
        ("nicholas", [0., 9.], [0., 1.], "", Some(Act::Work)),
        ("avice", [0., 1.], [0., 1.], "", Some(Act::Sleep)),
    ];
    let mut it = parish(9., &folk);
    killed(&mut it, Vec3::ZERO);
    it.comes_out("nicholas");
    assert!(it.deeds[0].is_lost(), "he is not the dead one");
    it.comes_out("richard");
    let known: Vec<_> = it.deeds[0].known.keys().collect();
    assert_eq!(known, ["alan"]);
    assert_eq!(it.deeds[0].known["alan"].how, How::Found);
    assert!(!it.is_carried("richard"));
    it.now = it.now.after(CARRIED + 1.);
    assert!(it.is_carried("richard") && !it.is_carried("alan"));
}

/// Everywhere those who keep the peace there are told, and none of them who is
/// dead himself.
#[test]
fn in_york_somebody_of_york_hears_of_it() {
    let mut it = Parish::begin(&crate::parish::Kinds::read().unwrap(), &[]);
    it.arrives(Place::York);
    let officers = || Court::of(Place::York).unwrap().officers();
    let first = officers().next().unwrap().id.clone();
    for who in [None, Some(first.clone())] {
        it.buried.extend(who);
        let deed = killed(&mut it, NOWHERE);
        it.comes_out("richard");
        let known = &it.deeds[deed].known;
        assert!(!known.contains_key(constable()) && it.deeds[deed].found.is_some());
        let knows = known.keys().next().unwrap();
        assert!(officers().any(|it| it.id == *knows) && !it.is_dead(knows));
        it.deeds[deed].over = Some(it.now);
    }
}

#[test]
fn two_reasons_are_enough_and_a_fresh_wound_is_enough_alone() {
    use Reason::*;
    let sure = |why: &[Reason]| {
        let mut it = parish(9., &[]);
        killed(&mut it, NOWHERE);
        thinks(&mut it, 0, "alan", why);
        assert_eq!(it.blames("alan").is_some(), !why.is_empty());
        assert!(!it.is_hunted());
        let sure = it.is_accused();
        // He does not come along.
        it.convicts(0);
        assert_eq!(it.is_hunted(), sure);
        sure
    };
    assert!(!sure(&[]) && sure(&[Wounded]) && sure(&[Near, Blood]) && sure(&[With, Silent]));
    for one in [Blood, Things, With, Near, Drew, Quarrel, Silent] {
        assert!(!sure(&[one]), "{one:?}");
    }
}

#[test]
fn everybody_thinks_of_what_he_knows_himself() {
    let folk = [
        ("alan", [0., 0.], [0., 1.], "", Some(Act::Work)),
        ("nicholas", [0., 1.], [0., 1.], "", Some(Act::Work)),
        ("margaret", [1., 0.], [0., 1.], "", Some(Act::Work)),
    ];
    // What he had done to the dead man, how long before, and whether that is
    // enough, too little or nothing.
    for (what, before, thinks_so) in [
        (What::Wounded, 0.5 * 3600., Some(true)),
        (What::Wounded, 3. * DAY, Some(false)),
        (What::Wounded, 40. * DAY, None),
        (What::Struck, 3600., Some(false)),
        (What::Took, 3600., Some(false)),
        (What::Drew, 3600., Some(false)),
        (What::Drew, 2. * DAY, None),
        (What::Trespassed, 3600., None),
    ] {
        let mut it = parish(9., &folk);
        let to = (what != What::Drew).then_some("richard");
        let wrong = it.did(what, to, None, Vec3::ZERO);
        it.finds(wrong, "alan", Vec2::ZERO);
        it.finds(wrong, "margaret", Vec2::ZERO);
        // It is settled, but nobody has forgotten it.
        it.deeds[wrong].settled = Some(it.now);
        it.now = it.now.after(before);
        let deed = killed(&mut it, Vec3::ZERO);
        for who in ["alan", "nicholas", "margaret"] {
            assert!(it.finds_dead(deed, who));
        }
        it.suspect();
        let known = &it.deeds[deed].known;
        let thinks = known["alan"].blames().then(|| known["alan"].is_sure());
        assert_eq!(thinks, thinks_so, "{what:?} {before} s before");
        assert!(!known["nicholas"].blames(), "he does not know of it");
        assert!(!known["margaret"].blames() && it.blames("margaret").is_none());
    }
}

#[test]
fn reasons_are_told_and_add_up() {
    let floor = crate::footing::Footing::level([Vec2::splat(-50.), Vec2::splat(50.)], Vec2::ZERO);
    let floor = floor.unwrap();
    let folk = [
        ("alan", [0., 0.], [0., 1.], "", Some(Act::Work)),
        ("nicholas", [0., 2.], [0., 1.], "", Some(Act::Work)),
    ];
    let mut it = parish(9., &folk);
    killed(&mut it, Vec3::ZERO);
    thinks(&mut it, 0, "alan", &[Reason::With]);
    thinks(&mut it, 0, "nicholas", &[Reason::Drew]);
    it.now = it.now.after(60.);
    assert!(!it.is_accused());
    assert_eq!(it.tell(0, "alan", &floor), ["nicholas"]);
    let known = &it.deeds[0].known;
    assert!(known["nicholas"].is_sure() && !known["alan"].is_sure());
    it.now = it.now.after(60.);
    assert_eq!(it.tell(0, "nicholas", &floor), ["alan"]);
    assert!(it.deeds[0].known["alan"].is_sure());
    // Now they have told each other everything.
    it.now = it.now.after(60.);
    assert!(it.tell(0, "alan", &floor).is_empty());
    assert!(it.tell(0, "nicholas", &floor).is_empty());
}

#[test]
fn whoever_holds_a_death_against_him_neither_hires_nor_talks_to_him() {
    let mut it = parish(5.5, &[]);
    let (job, smith) = (Job::of(REAPERS).unwrap(), &Calling::all()[0]);
    assert_eq!(it.hires(job), Ok(()));
    assert_eq!(it.refuses(smith), None);
    killed(&mut it, NOWHERE);
    let mut words = Words::default();
    let mut says = |it: &Parish, who: &str| it.turns_away(who, &mut words);
    let all = [job.who.as_str(), "nicholas"];
    for who in all {
        thinks(&mut it, 0, who, &[]);
        assert_eq!(says(&it, who), None);
    }
    for who in all {
        thinks(&mut it, 0, who, &[Reason::Near]);
        let line = says(&it, who).unwrap();
        assert!(line.contains("Richard"), "{line}");
    }
    // After some weeks they have forgotten it, but not if they are sure.
    let day = it.now;
    it.now = day.after(29. * DAY);
    assert_eq!(says(&it, "nicholas"), None);
    thinks(&mut it, 0, job.who.as_str(), &[Reason::With]);
    assert!(says(&it, job.who.as_str()).is_some());
    it.now = day;
    assert_eq!(it.hires(job), Err(Shut::Blamed));
    assert_eq!(it.refuses(smith), Some(crate::parish::Never::Wronged));
    // It is over.
    it.deeds[0].settled = Some(it.now);
    assert!(it.hires(job).is_ok() && it.refuses(smith).is_none());
    assert_eq!(says(&it, "nicholas"), None);
}

#[test]
fn whoever_is_believed_to_have_killed_has_no_rest() {
    let mut it = parish(22., &[]);
    killed(&mut it, NOWHERE);
    thinks(&mut it, 0, "alan", &[Reason::Near]);
    assert!(!it.sought() && !it.has_hope());
    thinks(&mut it, 0, "margaret", &[Reason::Near, Reason::Blood]);
    assert!(!it.sought(), "his mother says nothing");
    thinks(&mut it, 0, "alan", &[Reason::Blood]);
    assert!(it.sought());
}

/// An older file knows nothing of the dead being found: he has wounded a man
/// before others and killed him where nobody saw it, and he has only paid for
/// the wound.
#[test]
fn in_an_older_village_it_comes_out_on_the_next_morning() {
    let mut it = parish(9.5, &[]);
    let wound = it.did(What::Wounded, Some("richard"), None, SMITHY);
    for who in ["alan", "nicholas", constable()] {
        let news = Known {
            how: How::Saw,
            who: true,
            ..Known::found(it.now, Vec2::ZERO)
        };
        it.deeds[wound].learn(who, news);
    }
    it.deeds[wound].settled = Some(it.now);
    it.now = it.now.after(600.);
    killed(&mut it, NOWHERE);
    it.bury("richard");
    it.now = hour(11, 14.);
    let text = serde_json::to_string(&it.deeds).unwrap();
    for new in ["found", "missed", "hints", "answered", "why"] {
        assert!(!text.contains(&format!("\"{new}\"")), "{new}");
    }
    let text = serde_json::to_string(&it).unwrap();
    let mut it: Parish = serde_json::from_str(&text).unwrap();
    it.pass(5. * 3600., false);
    assert!(it.deeds[1].is_lost() && !it.is_accused());
    it.pass(13. * 3600., true);
    let found = it.deeds[1].found.unwrap();
    assert_eq!((found.date().day, it.now.hour() as u32), (12, 8));
    assert!(it.deeds[1].known[constable()].is_sure() && it.is_accused());
    // The same when he sits through that morning.
    let mut it: Parish = serde_json::from_str(&text).unwrap();
    it.now = hour(12, 6.9);
    it.asks_after(1);
    assert!(it.deeds[1].is_lost());
    it.now = hour(12, 7.1);
    it.asks_after(1);
    it.suspect();
    assert!(it.deeds[1].known[constable()].is_sure() && it.is_accused());
}

#[test]
fn people_speak_of_him_once_he_is_buried_and_for_two_weeks() {
    let mut it = parish(9., &[]);
    killed(&mut it, SMITHY);
    assert!(it.lately_buried().is_none());
    it.pass(1800., false);
    assert!(it.lately_buried().is_none(), "he has hardly been found");
    it.pass(3. * 3600., false);
    assert_eq!(it.lately_buried().unwrap().id, "richard");
    it.now = it.now.after(15. * DAY);
    assert!(it.lately_buried().is_none());
    assert!(crate::parish::words::has("buried", "alan"));
}
