use super::*;
use crate::parish::{Date, Days, Person, TALK, folk::tests::parish};

/// Numbers that look like chance and are the same each time.
struct Dice(u64);

impl Dice {
    /// From nothing up to this.
    fn to(&mut self, most: f32) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        most * (self.0 >> 40) as f32 / (1u64 << 24) as f32
    }

    fn below(&mut self, n: usize) -> usize {
        self.to(n as f32) as usize
    }
}

/// The whole parish on level ground with the walls of three houses.
fn ground() -> Footing {
    let edge = Vec2::splat(900.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-800.)).unwrap();
    floor.with_solids(&[
        [-14., 9., -7., 16.],
        [-16., 30., -9., 42.],
        [8., -20., 15., -6.],
    ])
}

/// Everybody where his day leads him at this moment.
fn put(it: &mut Parish) {
    let (all, days) = (Rounds::all(), Days::around(it.now));
    let last = std::mem::take(&mut it.folk);
    for (i, round) in all.rounds.iter().enumerate() {
        let (at, does) = all.whereabouts(&days, i, it.now);
        let place = all.due_in(&days, i, it.now, false).place;
        let faces = match (does, last.get(&round.who)) {
            (None, Some(was)) => (at - Vec2::from(was.at)).normalize_or(Vec2::NEG_Y),
            _ => all.spot(i, place)[1],
        };
        let person = Person {
            at: at.to_array(),
            faces: faces.to_array(),
            place: all.places[place].id.clone(),
            does,
            called: None,
        };
        it.folk.insert(round.who.clone(), person);
    }
}

fn at(it: &Parish, who: &str) -> Vec2 {
    it.folk[who].at.into()
}

/// How far news can be carried in this time.
fn walked(from: Moment, to: Moment) -> f32 {
    HURRY * to.since(from) as f32 / CLOCK
}

/// He has a reason to know it now, and everybody before him had one too.
/// `origin` holds for each of them where and when somebody has seen or heard
/// it himself, from whom he has it in the end, and `first` the same for those
/// who knew before.
fn has_a_reason(
    it: &Parish,
    floor: &Footing,
    who: &str,
    before: &BTreeMap<String, Known>,
    first: &BTreeMap<String, ([f32; 2], Moment)>,
    origin: &mut BTreeMap<String, ([f32; 2], Moment)>,
) {
    let deed = &it.deeds[0];
    let news = &deed.known[who];
    let spot = Vec3::from(deed.at).truncate();
    assert!(who != HIM && news.since == it.now && news.at == it.folk[who].at);
    let own = (news.at, news.since);
    match &news.how {
        How::Saw => {
            let all = it.who_sees(floor, spot, 0.);
            let seen = all.iter().find(|seen| seen.who == who).unwrap();
            assert_eq!(news.who, seen.knows);
            assert!(it.awake(who) && (seen.knows || deed.what.is_loud()));
            origin.insert(who.into(), own);
        }
        How::Heard => {
            // Somebody who has seen it cries out, and that carries so far.
            let near = |(by, it): (&String, &Known)| {
                it.how == How::Saw && at_most(self::at_of(news), at_of(it), 240.) && by != who
            };
            assert!(before.iter().any(near) && !news.who);
            origin.insert(who.into(), own);
        }
        How::Told(by) => {
            let known = &before[by];
            assert!(!known.is_vague() && known.who >= news.who && !close(by, HIM));
            assert!(it.awake(by) && it.awake(who));
            assert!(at(it, by).distance(at(it, who)) < EARSHOT);
            let all = it.who_hears(floor, at(it, by), TALK);
            assert!(all.iter().any(|it| it.who == who));
            let first = first[by];
            let far = Vec2::from(first.0).distance(news.at.into());
            assert!(far <= walked(first.1, it.now) + 0.01, "{far}");
            origin.insert(who.into(), first);
        }
        How::Missed | How::Found => unreachable!(),
    }
}

fn at_of(it: &Known) -> Vec2 {
    it.at.into()
}

fn at_most(a: Vec2, b: Vec2, metres: f32) -> bool {
    a.distance(b) <= metres
}

#[test]
fn after_a_hundred_deeds_everybody_who_knows_has_a_reason_and_news_goes_on_foot() {
    let floor = ground();
    let mut dice = Dice(0x5eed_1368);
    let all = Rounds::all();
    let (mut saw, mut heard, mut told, mut secret) = (0, 0, 0, 0);
    for _ in 0..100 {
        let mut it = parish(0., &[]);
        let day = 1 + dice.below(28) as i64;
        let hour = 5. + f64::from(dice.to(15.));
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        put(&mut it);
        // Somewhere near somebody, to somebody.
        let near = at(&it, &all.rounds[dice.below(all.rounds.len())].who);
        let spot = near + Vec2::new(dice.to(60.) - 30., dice.to(60.) - 30.);
        let to = all.rounds[dice.below(all.rounds.len())].who.clone();
        let what = [
            What::Took,
            What::Took,
            What::Drew,
            What::Struck,
            What::Wounded,
            What::Killed,
        ][dice.below(6)];
        let deed = it.did(what, Some(&to), None, spot.extend(0.));
        assert_eq!(deed, 0);

        let mut origin = BTreeMap::new();
        for round in &all.rounds {
            if it.witness(deed, &round.who, &floor, spot, 0.) {
                let none = (BTreeMap::new(), BTreeMap::new());
                has_a_reason(&it, &floor, &round.who, &none.0, &none.1, &mut origin);
                saw += 1;
            }
        }
        // The first one who has seen a blade cries out.
        let before = it.deeds[0].known.clone();
        if let Some(who) = before.keys().next().filter(|_| what.is_loud()) {
            for other in it.cry(deed, who, &floor) {
                has_a_reason(&it, &floor, &other, &before, &BTreeMap::new(), &mut origin);
                heard += 1;
            }
        }
        // They go about their day and tell each other.
        for _ in 0..30 {
            it.now = it.now.after(f64::from(5. + dice.to(120.)));
            put(&mut it);
            let (before, first) = (it.deeds[0].known.clone(), origin.clone());
            let mut new = BTreeSet::new();
            for who in before.keys() {
                new.extend(it.tell(deed, who, &floor));
            }
            for (who, known) in &it.deeds[0].known.clone() {
                assert_eq!(before.get(who) != Some(known), new.contains(who));
                if new.contains(who) {
                    has_a_reason(&it, &floor, who, &before, &first, &mut origin);
                    told += 1;
                }
            }
        }
        secret += usize::from(it.deeds[0].known.is_empty());
    }
    let seen = format!("{saw} saw one, {heard} heard, {told} were told, {secret} secret");
    assert!(
        saw > 100 && heard > 100 && told > 100 && secret > 5,
        "{seen}"
    );
}

#[test]
fn hours_that_nobody_watched_carry_news_no_faster_than_people_walk() {
    let mut it = parish(9., &[]);
    put(&mut it);
    let spot = at(&it, "nicholas");
    let deed = it.did(
        What::Took,
        Some("nicholas"),
        Some("whetstone"),
        spot.extend(0.),
    );
    assert!(it.learns(deed, "nicholas", How::Saw, true, spot));
    let begin = it.now;
    it.pass(10. * 3600., false);
    assert!(it.folk.is_empty());
    let all = Rounds::all();
    let known = &it.deeds[deed].known;
    assert!(known.len() > 5, "{}", known.len());
    for (who, news) in known {
        assert!(news.since <= it.now && news.who);
        let far = spot.distance(news.at.into());
        assert!(far <= walked(begin, news.since) + 0.01, "{who} {far}");
        let How::Told(by) = &news.how else {
            assert_eq!(who, "nicholas");
            continue;
        };
        // They were together then, and both of them were up.
        assert!(known[by].since < news.since && !close(by, HIM));
        let days = Days::around(news.since);
        let [one, other] =
            [who, by].map(|who| all.whereabouts(&days, all.number(who).unwrap(), news.since));
        assert!(one.0.distance(other.0) < TOGETHER);
        for (_, does) in [one, other] {
            assert!(!matches!(does, Some(Act::Sleep | Act::Away)));
        }
    }
    // Nobody hears of a deed that nobody knows of.
    let spot = Vec3::new(400., 400., 0.);
    let secret = it.did(What::Took, Some("alan"), None, spot);
    it.pass(30. * 3600., false);
    assert!(it.deeds[secret].known.is_empty());
}

#[test]
fn his_own_household_says_nothing_and_a_cry_alone_is_no_news() {
    let floor = ground();
    let south = [0., -1.];
    let work = Some(Act::Work);
    let mut it = parish(
        10.,
        &[
            ("margaret", [0., 40.], south, "green", work),
            ("alan", [3., 42.], south, "green", work),
            ("hugh", [0., 160.], south, "green", work),
            ("john-hudson", [2., 160.], south, "green", work),
        ],
    );
    let spot = Vec2::new(0., 20.);
    let deed = it.did(What::Drew, None, Some("durham"), spot.extend(0.));
    // His mother knows him, and so does Alan. Hugh is too far away for that.
    for (who, knows) in [("margaret", true), ("alan", true), ("hugh", false)] {
        assert!(it.witness(deed, who, &floor, spot, 0.));
        assert!(!it.witness(deed, who, &floor, spot, 0.), "it is no news");
        assert_eq!(it.deeds[deed].known[who].who, knows);
    }
    it.deeds[deed].known.remove("alan");
    it.deeds[deed].known.remove("hugh");
    it.now = it.now.after(300.);
    assert!(it.tell(deed, "margaret", &floor).is_empty());
    // Alan hears her cry out. He does not know what about, and nobody hears
    // more from him.
    assert_eq!(
        it.cry(deed, "margaret", &floor),
        ["alan", "hugh", "john-hudson"]
    );
    it.now = it.now.after(300.);
    assert!(it.tell(deed, "hugh", &floor).is_empty());
    assert!(it.deeds[deed].knows("hugh").is_none());
    // Then he sees it himself.
    assert!(it.witness(deed, "alan", &floor, spot, 0.));
    assert_eq!(it.deeds[deed].knows("alan").unwrap().how, How::Saw);
}

#[test]
fn what_he_takes_goes_back_or_is_paid_for() {
    let kinds = Kinds::read().unwrap();
    let mut it = parish(10., &[]);
    it.lying.clear();
    let place = [1., 2., 0.8];
    let stone = |whose: Option<&str>| Thing {
        whose: whose.map(Into::into),
        ..Thing::new("whetstone")
    };
    // What belongs to nobody can be taken, and so can his mother's things.
    for whose in [None, Some("margaret")] {
        it.lay(stone(whose), place, 0.);
        it.take(0).unwrap();
    }
    assert!(it.deeds.is_empty() && !it.sought());
    it.man.held = None;

    it.lay(stone(Some("nicholas")), place, 0.);
    it.take(0).unwrap();
    let deed = &it.deeds[0];
    assert_eq!((deed.what, deed.at), (What::Took, place));
    assert_eq!(deed.to.as_deref(), Some("nicholas"));
    assert_eq!(deed.with.as_deref(), Some("whetstone"));
    assert_eq!(it.loot(0), Some(At::Hand));
    // It is the same theft when he has put it into his pack.
    it.man.put_away();
    assert!(matches!(it.loot(0), Some(At::Pack(_))));
    assert!(it.check(&kinds).is_ok());
    assert!(!it.is_back(0) && it.give_back(0) && it.is_back(0));
    assert!(it.loot(0).is_none() && !it.give_back(0));
    assert_eq!(it.lying[0].at, place);
    assert_eq!(it.deeds[0].over, Some(it.now));

    // The next one lies in his chest when he is asked for it.
    it.take(0).unwrap();
    let hides = it.store(At::Hand);
    assert!(hides && it.loot(1).is_none() && !it.pay_back(1, 1000));
    assert_eq!(it.stored().last(), Some(&stone(Some("nicholas"))));
    let (his, smiths) = (it.man.purse.sum(), it.chests["nicholas"].purse.sum());
    assert!(it.pay_back(1, 6));
    assert_eq!(it.man.purse.sum(), his - 6);
    assert_eq!(it.chests["nicholas"].purse.sum(), smiths + 6);
    assert_eq!(it.stored().last(), Some(&stone(None)));
}

#[test]
fn the_constable_keeps_the_sword_and_it_stays_his() {
    let kinds = Kinds::read().unwrap();
    let mut it = parish(10., &[]);
    assert_eq!(constable(), "henry-rogerson");
    let sword = it.man.sword.clone().unwrap();
    assert!(it.hand_over() && it.man.sword.is_none() && !it.man.drawn);
    assert!(!it.hand_over());
    let kept = it.chests["henry-rogerson"].things.last().unwrap();
    assert_eq!(
        (&kept.kind, kept.whose.as_deref()),
        (&sword.kind, Some(HIM))
    );
    assert!(it.is_kept() && it.check(&kinds).is_ok());
    assert!(it.hand_back() && !it.is_kept() && !it.hand_back());
    assert_eq!(it.man.sword, Some(sword.clone()));
    // If he has found another one meanwhile it goes into his pack.
    it.hand_over();
    it.man.sword = Some(Thing::new("castile"));
    assert!(it.hand_back() && it.man.pack.contains(&sword));
    assert_eq!(it.man.sword.unwrap().kind, "castile");
}

#[test]
fn whoever_he_has_worked_for_answers_for_him() {
    let mut it = parish(10., &[]);
    assert!(it.vouches().is_empty());
    let job = Job::of("dough").unwrap();
    let who = job.who.as_str();
    it.worked.insert(job.id.clone(), it.now);
    assert_eq!(
        it.vouches(),
        if who == "margaret" { vec![] } else { vec![who] }
    );
    // Not after he has taken something from her.
    it.did(What::Took, Some(who), None, Vec3::ZERO);
    assert!(it.vouches().is_empty());
}

#[test]
fn nobody_answers_for_him_of_whom_nobody_knows_who_he_is() {
    let mut it = parish(10., &[]);
    let job = Job::of("watch").unwrap();
    assert!(!PEOPLE.contains_key(&job.who), "{}", job.who);
    it.worked.insert(job.id.clone(), it.now);
    assert!(it.worked_for(&job.who) && it.vouches().is_empty());
}

#[test]
fn what_he_has_paid_for_is_his_wherever_it_lies() {
    let mut it = parish(10., &[]);
    it.lying.clear();
    let stone = |whose: Option<&str>| Thing {
        whose: whose.map(Into::into),
        ..Thing::new("whetstone")
    };
    it.lay(stone(Some("nicholas")), [1., 2., 0.8], 0.);
    it.take(0).unwrap();
    let hides = it.man.give(At::Hand).unwrap();
    let place = [9., 9., 0.];
    it.puts_down(hides, place, 0.5);
    assert!(it.loot(0).is_none() && it.pay_back(0, 6));
    assert_eq!((&it.lying[0].thing, it.lying[0].at), (&stone(None), place));
    it.take(0).unwrap();
    assert_eq!((it.deeds.len(), it.lying.len()), (1, 0));
}

#[test]
fn everything_is_still_there_after_saving() {
    let kinds = Kinds::read().unwrap();
    let mut it = parish(9., &[]);
    put(&mut it);
    let spot = at(&it, "nicholas");
    let deed = it.did(What::Drew, None, Some("durham"), spot.extend(0.));
    let seen = |who| known(&it, who, How::Saw);
    let told = known(&it, "joan", How::Told("alan".into()));
    let all = [("alan", seen("alan")), ("joan", told)];
    it.deeds[deed].known = all.map(|(who, known)| (who.to_owned(), known)).into();
    it.deeds[deed].refused.insert("nicholas".into());
    it.asked = Some(Asked {
        who: "nicholas".into(),
        deed,
        wants: Wants::Pay(6),
    });
    let errand = crate::parish::Errand {
        to: [1., 2.],
        near: 1.5,
        pace: 1.8,
        post: None,
    };
    it.errands.insert("nicholas".into(), errand);
    it.deeds[deed].complained = Some(it.now);
    assert!(it.check(&kinds).is_ok());
    let text = serde_json::to_string(&it).unwrap();
    assert_eq!(serde_json::from_str::<Parish>(&text).unwrap(), it);
    // Whoever asks has to ask about something.
    it.asked.as_mut().unwrap().deed = 7;
    assert!(it.check(&kinds).is_err());
}

fn known(it: &Parish, who: &str, how: How) -> Known {
    Known {
        how,
        since: it.now,
        at: it.folk[who].at,
        who: true,
        there: [1., 2.],
        lost: None,
        why: Default::default(),
    }
}
