use super::*;
use crate::parish::Date;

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

#[test]
fn everybody_of_the_story_but_the_player_has_a_round() {
    let story: serde_json::Value = serde_json::from_str(PEOPLE).unwrap();
    let people = story["people"].as_array().unwrap();
    let names = people.iter().map(|p| p["id"].as_str().unwrap());
    let rounds = Rounds::all();
    let without: Vec<_> = names.filter(|who| rounds.number(who).is_none()).collect();
    assert_eq!((without, rounds.rounds.len()), (vec!["william"], 94));
}

#[test]
fn they_sleep_at_home_by_night_eat_at_noon_and_pray_on_sunday() {
    for day in 5..=11 {
        for (who, place) in all(on(day, 1.), false) {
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
        assert!(share(on(day, 10.5), Act::Sleep) <= 4);
    }
    // Sunday, and Our Lady's birthday.
    for day in [8, 10] {
        for (who, place) in all(on(day, 9.), false) {
            assert_eq!(place.does, Act::Pray, "{who} on the {day}th");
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
    assert!(
        places.contains(&"corn-stack") && places.contains(&"strips"),
        "{places:?}"
    );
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
            turns += 1;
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
        let fields = ["strips", "stubble", "headland", "baulk", "corn-stack"];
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
fn four_neighbours_watch_every_night_until_michaelmas() {
    let watch = |day, hour| -> Vec<_> {
        (all(on(day, hour), false).into_iter())
            .filter(|(_, place)| place.does == Act::Watch)
            .map(|(who, place)| (who, place.id.as_str()))
            .collect()
    };
    let mut nights = vec![];
    for day in 5..29 {
        for hour in [23.9, 24.1, 28.] {
            let on = watch(day, hour);
            assert_eq!(
                on.len(),
                4,
                "in the night after the {day}th at {hour}: {on:?}"
            );
            assert_eq!(on.iter().filter(|(_, at)| *at == "watch-south").count(), 2);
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
    assert_eq!(spot("smith-stand"), Vec2::new(-10.9, 31.));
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
    ] {
        let wrong = days.replace(from, to);
        assert!(wrong != days && Rounds::of(places, &wrong).is_err(), "{to}");
    }
}
