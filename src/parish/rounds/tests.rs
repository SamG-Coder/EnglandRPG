use super::*;
use crate::parish::{Date, words};

fn on(day: i64, hour: f64) -> Moment {
    let (year, month) = (1368, 9);
    Moment::at(Date { year, month, day }, hour)
}

/// Everybody's name, his place and what he does there.
fn all(now: Moment, wet: bool) -> Vec<(&'static str, &'static Place)> {
    let rounds = Rounds::all();
    let days = Days::around(now);
    let one = |(i, round): (usize, &'static Round)| {
        let due = rounds.due_in(&days, i, now, wet);
        (round.who.as_str(), &rounds.places[due.place])
    };
    rounds.rounds.iter().enumerate().map(one).collect()
}

/// Two men of the lord. All others live here.
const GUARDS: [&str; 2] = ["philip-spynk", "edmund-tuke"];

#[test]
fn everybody_who_lives_here_but_the_player_has_a_round() {
    let lives = PEOPLE.values().filter(|it| it.house.is_some());
    // Those at Loch Ness have a list of their own.
    let lives = lives.filter(|it| !it.id.starts_with("north-"));
    let names = lives.map(|it| it.id.as_str());
    let rounds = Rounds::all();
    let without: Vec<_> = names.filter(|who| rounds.number(who).is_none()).collect();
    // And the steward, who only comes for the court, and the three who seal the
    // barn on the same day.
    assert_eq!((without, rounds.rounds.len()), (vec!["william"], 100));
}

#[test]
fn they_sleep_at_home_by_night_eat_at_noon_and_pray_on_sunday() {
    for day in 5..=11 {
        for (who, place) in all(on(day, 1.), false) {
            if place.does == Act::Away {
                continue;
            }
            let home = Rounds::all().rounds[Rounds::all().number(who).unwrap()]
                .home
                .clone();
            let sleeps = place.does == Act::Sleep && place.house == Some(home);
            assert!(sleeps || place.does == Act::Watch, "{who} on the {day}th");
        }
    }
    // An hour before noon most are at work, and half an hour after it they
    // have set out to eat.
    let share = |now, act| {
        let all = all(now, false);
        all.iter().filter(|(_, place)| place.does == act).count()
    };
    for day in [5, 6, 7, 9, 11] {
        assert!(share(on(day, 10.5), Act::Work) > 70);
        assert!(
            share(on(day, 12.4), Act::Eat) > 85,
            "{}",
            share(on(day, 12.4), Act::Eat)
        );
        // Only those who have watched all night are still in bed.
        assert!(share(on(day, 10.5), Act::Sleep) <= 6);
    }
    // Sunday, and Our Lady's birthday. One man stays at the barn.
    for day in [8, 10] {
        for (who, place) in all(on(day, 9.), false) {
            if place.does == Act::Away {
                continue;
            }
            let does = if who == GUARDS[0] {
                Act::Watch
            } else {
                Act::Pray
            };
            assert_eq!(place.does, does, "{who} on the {day}th");
        }
    }
}

/// The hour at which he is there, if nothing keeps him.
fn arrives(who: usize, now: Moment) -> Moment {
    let rounds = Rounds::all();
    let due = rounds.due(who, now, false);
    let walks = rounds.rounds[who].hours(&rounds.places, [due.before, due.place]);
    now.after(walks * HOUR - due.since)
}

#[test]
fn nobody_comes_late_to_mass_however_far_he_lives() {
    let rounds = Rounds::all();
    let mass = on(10, 9.);
    let [rise, set] = mass.daylight();
    let begins = Moment::at(mass.date(), rise + (set - rise) * 2.8 / 12.);
    let mut sets_out = vec![];
    // The priest and his clerk have been there for an hour.
    for who in 0..94 {
        let due = rounds.due(who, mass, false);
        if rounds.places[due.place].id != "altar" {
            let late = arrives(who, mass).since(begins);
            let name = &rounds.rounds[who].who;
            assert!((-2400.0..=1.).contains(&late), "{name}: {late}");
            sets_out.push(mass.after(-due.since).hour());
        }
    }
    sets_out.sort_by(f64::total_cmp);
    let [first, last] = [sets_out[0], sets_out[sets_out.len() - 1]];
    assert!(
        sets_out.len() == 92 && last - first > 1.,
        "{first} to {last}"
    );
}

#[test]
fn no_two_days_are_the_same() {
    let rounds = Rounds::all();
    let alan = rounds.number("alan").unwrap();
    let mut mornings = vec![];
    let mut places = vec![];
    for day in [5, 6, 7, 9, 11, 12, 13] {
        let due = rounds.due(alan, on(day, 9.), false);
        mornings.push(9. - due.since / HOUR);
        places.push(rounds.places[due.place].id.as_str());
    }
    let other = |id: &&str| *id != places[0];
    assert!(places.iter().any(other), "{places:?}");
    for (i, hour) in mornings.iter().enumerate() {
        assert!((5.2..6.1).contains(hour), "{hour}");
        assert!(
            !mornings[..i]
                .iter()
                .any(|other| (other - hour).abs() < 1. / 3600.)
        );
    }
    // The same day is the same whenever somebody asks.
    let due = rounds.due(alan, on(6, 9.), false);
    assert_eq!(due, rounds.due(alan, on(6, 9.), false));
}

#[test]
fn a_turn_lasts_until_the_next_one() {
    let rounds = Rounds::all();
    for who in (0..94).step_by(7) {
        let mut now = on(5, 3.);
        let mut turns = 0;
        while now < on(12, 3.) {
            let due = rounds.due(who, now, false);
            assert!(due.left > 0. && due.since >= 0.);
            let next = rounds.due(who, now.after(due.left + 1e-3), false);
            assert_ne!(next.place, due.place);
            assert_eq!(
                next.before,
                due.place,
                "{} at {}",
                rounds.rounds[who].who,
                now.hour()
            );
            assert!(next.since < 0.01);
            now = now.after(due.left + 1e-3);
            // Whoever goes round the lane at night has many stops in one turn.
            let round = rounds.places[due.place].id.starts_with("watch-round");
            turns += usize::from(!round);
        }
        assert!(
            (28..90).contains(&turns),
            "{}: {turns}",
            rounds.rounds[who].who
        );
    }
}

#[test]
fn rain_sends_them_under_a_roof() {
    let out = |wet| {
        let all = all(on(6, 10.), wet);
        let fields = [
            "strips",
            "stubble",
            "headland",
            "baulk",
            "corn-stack",
            "rick",
            "sheaves",
        ];
        (all.iter())
            .filter(|(_, place)| fields.contains(&place.id.as_str()))
            .count()
    };
    assert!(
        out(false) > 25 && out(true) == 0,
        "{} {}",
        out(false),
        out(true)
    );
    let smith = Rounds::all().number("nicholas").unwrap();
    let due = Rounds::all().due(smith, on(6, 10.), true);
    assert_eq!(Rounds::all().places[due.place].id, "smith-door");
}

#[test]
fn neighbours_watch_every_night_until_michaelmas_and_two_go_round_the_lane() {
    let rounds = Rounds::all();
    let watch = |day, hour| -> Vec<_> {
        (all(on(day, hour), false).into_iter())
            .filter(|(_, place)| place.id.starts_with("watch-"))
            .map(|(who, place)| (who, place.id.as_str()))
            .collect()
    };
    let mut nights = vec![];
    for day in 5..29 {
        for hour in [23.9, 24.1, 28.] {
            let on = watch(day, hour);
            assert!((4..=6).contains(&on.len()), "the {day}th, {hour}: {on:?}");
            let men = |place: &str| on.iter().filter(|(_, at)| at.starts_with(place)).count();
            assert_eq!([men("watch-round"), men("watch-south")], [2, 1]);
            // Nobody stands where another one does, or far beside the lane.
            let spots: Vec<_> = (on.iter())
                .map(|(who, at)| {
                    let place = rounds.place(at).unwrap();
                    let spot = rounds.spot(rounds.number(who).unwrap(), place)[0];
                    assert!(spot.distance(rounds.places[place].at) < 3., "{who}");
                    spot
                })
                .collect();
            for (i, a) in spots.iter().enumerate() {
                assert!(spots[..i].iter().all(|b| a.distance(*b) > 0.8), "{on:?}");
            }
        }
        nights.push(watch(day, 24.5));
        // Nobody works after a night without sleep.
        for (who, _) in &nights[nights.len() - 1] {
            let morning = all(on(day + 1, 8.), false);
            let place = morning.iter().find(|(name, _)| name == who).unwrap().1;
            assert!(
                [Act::Sleep, Act::Pray].contains(&place.does),
                "{who} {}",
                place.id
            );
        }
    }
    assert!(nights.windows(2).all(|two| two[0] != two[1]));
    assert!(watch(29, 24.5).is_empty() && watch(5, 12.).is_empty());
    // One night in six is the player's own, from the evening until the morning.
    let his = |day, hour| rounds.his_night(on(day, hour));
    let own: Vec<i64> = (1..29).filter(|day| his(*day, 22.)).collect();
    assert_eq!(own, [1, 7, 13, 19, 25]);
    assert!(his(8, 4.) && !his(7, 4.) && !his(8, 22.));
}

#[test]
fn one_of_two_men_is_at_the_door_of_the_barn_as_long_as_the_harvest_lies_in_it() {
    let rounds = Rounds::all();
    let men = GUARDS.map(|who| rounds.number(who).unwrap());
    for (wet, door) in [(false, "manor-door"), (true, "manor-porch")] {
        let mut slept = [0.; 2];
        let mut now = on(5, 5.);
        while now < on(28, 5.) {
            let days = Days::around(now);
            let there = men.map(|who| {
                let due = rounds.due_in(&days, who, now, wet);
                let walk = rounds.rounds[who].hours(&rounds.places, [due.before, due.place]);
                (due.since >= walk * HOUR).then(|| &rounds.places[due.place])
            });
            let when = format!("on the {}th at {:.2}", now.date().day, now.hour());
            assert!(
                (there.iter().flatten()).any(|place| place.id == door),
                "nobody is at the {door} {when}"
            );
            if !(2.0..22.).contains(&now.hour()) {
                let awake = |place: &Option<&Place>| place.is_none_or(|it| it.does == Act::Watch);
                assert!(there.iter().all(awake), "one of them sleeps {when}");
            }
            for (sum, place) in slept.iter_mut().zip(there) {
                let sleeps = place.is_some_and(|it| it.does == Act::Sleep);
                *sum += if sleeps { 300. / HOUR / 23. } else { 0. };
            }
            now = now.after(300.);
        }
        assert!(slept.iter().all(|it| (4.5..7.).contains(it)), "{slept:?}");
    }
    // After Michaelmas they go home.
    for (day, at) in [(28, false), (29, true), (30, true)] {
        for (who, place) in all(on(day, 13.), false) {
            let gone = place.id == "malton";
            assert!(!GUARDS.contains(&who) || gone == at, "{who} on the {day}th");
        }
    }
}

#[test]
fn whoever_goes_round_something_is_at_one_point_after_the_other() {
    let rounds = Rounds::all();
    let who = rounds.number(GUARDS[0]).unwrap();
    let mut now = on(5, 23.);
    let mut stops = vec![];
    for _ in 0..12 {
        let due = rounds.due(who, now, false);
        assert!(rounds.places[due.place].id.starts_with("manor-round"));
        assert!(due.left <= 480. && (0.0..480.).contains(&due.since));
        let last = stops.last().copied().unwrap_or(due.before);
        assert_eq!(last, due.before);
        stops.push(due.place);
        now = now.after(due.left + 1e-3);
    }
    assert_eq!(stops[..6], stops[6..]);
    stops.sort_unstable();
    stops.dedup();
    assert_eq!(stops.len(), 6);
}

#[test]
fn everybody_has_a_spot_of_his_own() {
    let rounds = Rounds::all();
    let mut taken: HashMap<usize, Vec<Vec2>> = HashMap::new();
    for (who, round) in rounds.rounds.iter().enumerate() {
        for place in round.spots.keys() {
            let [at, faces] = rounds.spot(who, *place);
            assert!((faces.length() - 1.).abs() < 1e-3);
            taken.entry(*place).or_default().push(at);
        }
    }
    for (place, spots) in taken {
        let Place { id, crowd, .. } = &rounds.places[place];
        // On watch only those of the same night are there together.
        if id.starts_with("watch-") {
            continue;
        }
        for (i, at) in spots.iter().enumerate() {
            let near = spots[..i]
                .iter()
                .map(|p| p.distance(*at))
                .fold(f32::MAX, f32::min);
            assert!(
                near > 0.4,
                "{i} stands in somebody at {id}: {near} {crowd:?}"
            );
        }
    }
    // The smith comes first wherever he goes, and has one stool at home.
    let smith = rounds.number("nicholas").unwrap();
    let spot = |id: &str| rounds.spot(smith, rounds.place(id).unwrap())[0];
    assert_eq!(spot("smith-stand"), Vec2::new(-11.64, 29.));
    assert_eq!(spot("west-6-table"), spot("west-6-hearth"));
}

#[test]
fn a_day_that_leads_nowhere_is_refused() {
    let places = include_str!("../../../assets/life/places.json");
    let days = include_str!("../../../assets/life/rounds.json");
    assert!(Rounds::of(places, days).is_ok());
    for (from, to) in [
        (
            "\"by\": 2.8, \"to\": \"church\"",
            "\"by\": 2.8, \"to\": \"inn\"",
        ),
        (
            "\"from\": 0.2, \"to\": \"smith-stand\"",
            "\"to\": \"smith-stand\"",
        ),
        ("\"who\": \"nicholas\"", "\"who\": \"alan\""),
        ("\"with\": \"joan\"", "\"with\": \"nobody\""),
        (
            "\"from\": 14.2, \"to\": \"bed\"",
            "\"from\": 4.2, \"to\": \"bed\"",
        ),
        (", \"away\": \"malton\"", ""),
        ("\"after\": \"dairy\"", "\"after\": \"sleep\""),
        ("\"harvest\": [\"08-01\", \"09-29\"],", ""),
    ] {
        let wrong = days.replace(from, to);
        assert!(wrong != days && Rounds::of(places, &wrong).is_err(), "{to}");
    }
}

/// The same people without anything that they only do outside the harvest.
fn harvest_all_year() -> Rounds {
    let days = include_str!("../../../assets/life/rounds.json");
    let mut days: serde_json::Value = serde_json::from_str(days).unwrap();
    let mut later = 0;
    for day in days["days"].as_array_mut().unwrap() {
        later += usize::from(day.as_object_mut().unwrap().remove("after").is_some());
    }
    assert!(later > 5);
    let places = include_str!("../../../assets/life/places.json");
    Rounds::of(places, &days.to_string()).unwrap()
}

#[test]
fn what_comes_after_the_harvest_moves_nobody_during_it() {
    let (rounds, before) = (Rounds::all(), harvest_all_year());
    for (who, round) in before.rounds.iter().enumerate() {
        for place in round.spots.keys() {
            let name = (&round.who, &before.places[*place].id);
            assert_eq!(
                rounds.spot(who, *place),
                before.spot(who, *place),
                "{name:?}"
            );
        }
    }
    for quarter in 0..4 * 24 * 23 {
        let now = on(5, 0.).after(f64::from(quarter) * 900.);
        let days = Days::around(now);
        for who in 0..before.rounds.len() {
            for wet in [false, true] {
                let [due, was] = [rounds, &before].map(|it| it.due_in(&days, who, now, wet));
                let there = [due.place, due.before] == [was.place, was.before];
                assert!(there && due.since == was.since, "{} {now:?}", round(who));
            }
        }
    }
    fn round(who: usize) -> &'static str {
        &Rounds::all().rounds[who].who
    }
}

/// The first or the last day of a kind of work in the story.
fn work(id: &str, end: usize) -> Date {
    let story: serde_json::Value = serde_json::from_str(crate::parish::WORK).unwrap();
    let mut jobs = story["jobs"].as_array().unwrap().iter();
    let job = jobs.find(|it| it["id"] == id).unwrap();
    Date::read(job["when"][0][end].as_str().unwrap())
}

#[test]
fn nobody_reaps_or_speaks_of_it_when_the_harvest_is_over() {
    const FIELD: [&str; 6] = [
        "strips",
        "corn-stack",
        "baulk",
        "headland",
        "rick",
        "sheaves",
    ];
    const HARVEST: [&str; 6] = ["reap", "harvest", "shea", "wheat", "barley", "stack"];
    let out = |now| {
        let field = |it: &(&str, &Place)| FIELD.contains(&it.1.id.as_str());
        all(now, false).into_iter().filter(field).count()
    };
    // The last sheaves are bound on the one day, and next year they reap again
    // from the other one on.
    let [last, next] = [work("bind", 1), work("reap-1369", 0)].map(|day| Moment::at(day, 0.));
    assert!(out(last.after(9. * HOUR)) > 15 && out(next.after(9. * HOUR)) > 15);
    let mut now = last.after(DAY);
    let mut there = BTreeMap::new();
    while now < next {
        for wet in [false, true] {
            for (who, place) in all(now, wet) {
                *there.entry((who, place.id.as_str())).or_insert(0) += 1;
                let own = words::case(&place.id, place.does, who);
                let any = ["soon", "way", "rain", "early", "late", "long for sale"];
                assert!(!FIELD.contains(&place.id.as_str()), "{who} {now:?}");
                // The two guards leave on this morning. They speak of the corn
                // that lies in the barn.
                if there[&(who, place.id.as_str())] > 1 || GUARDS.contains(&who) {
                    continue;
                }
                for line in (any.into_iter().chain([own])).flat_map(|it| words::all(it, who)) {
                    let low = line.to_lowercase();
                    let mut words = low.split(|c: char| !c.is_alphabetic());
                    let of_it =
                        |it: &str| it == "corn" || HARVEST.iter().any(|h| it.starts_with(h));
                    assert!(!words.any(of_it), "{who}: {line}");
                }
            }
        }
        now = now.after(1.9 * HOUR);
    }
    for at in [
        ("alan", "barn-door"),
        ("henry-rogerson", "stubble"),
        ("richard", "tithe-barn"),
        ("walter", "stubble"),
    ] {
        assert!(there[&at] > 100, "{at:?} {}", there[&at]);
    }
}

/// How many grown people somebody sees who stands in the middle of the lane,
/// out of doors and near enough, hour by hour on the working days of a week. It
/// reads the files as they are now, without another build.
#[test]
#[ignore = "prints how full the lane is"]
fn count_the_lane() {
    let read = |name: &str| std::fs::read_to_string(format!("assets/life/{name}.json")).unwrap();
    let rounds = Rounds::of(&read("places"), &read("rounds")).unwrap();
    const LANE: Vec2 = Vec2::new(4., 14.);
    const SEES: f32 = 48.;
    let grown = |who: &str| PEOPLE[who].age > 14;
    let outside = |place: &Place| {
        let inside = ["bed", "table", "hearth", "hall"].iter();
        !inside.into_iter().any(|role| place.id.ends_with(role)) && place.does != Act::Away
    };
    for quarter in 22..80 {
        let hour = f64::from(quarter) / 4.;
        let mut sum = [0; 2];
        let mut least = usize::MAX;
        for day in [5, 6, 7, 9, 11, 12, 13, 15] {
            let now = on(day, hour);
            let days = Days::around(now);
            let mut here = [0; 2];
            for (i, round) in rounds.rounds.iter().enumerate() {
                let due = rounds.due_in(&days, i, now, false);
                let (at, does) = rounds.whereabouts(&days, i, now);
                let sees = at.distance(LANE) < SEES && grown(&round.who);
                let seen = sees && (does.is_none() || outside(&rounds.places[due.place]));
                here[usize::from(does.is_none())] += usize::from(seen);
            }
            least = least.min(here[0] + here[1]);
            sum = [sum[0] + here[0], sum[1] + here[1]];
        }
        let [stay, walk] = sum.map(|n| f64::from(n as u32) / 8.);
        println!("{hour:5.2}  there {stay:4.1}  on the way {walk:4.1}  at least {least}");
    }
}
