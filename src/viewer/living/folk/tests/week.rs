//! The whole village on the real ground, day after day, without a picture.
use super::*;
use crate::{
    parish::{DAY, Date, PEOPLE},
    weather::Weather,
};
use std::{
    collections::{BTreeMap, HashSet},
    thread,
};

/// The player, and those who have a body in the test.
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

/// The ground and the gate of the real village.
fn village() -> (Footing, gate::Gate) {
    let scene = crate::footing::yard_tests::scene();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    let gate = scene.site.as_ref().unwrap().gate.clone().unwrap();
    (floor, gate)
}

fn on(day: i64, hour: f64) -> Moment {
    let (year, month) = (1368, 9);
    Moment::at(Date { year, month, day }, hour)
}

/// Every way that anybody goes until the middle of October, dry or wet, and the
/// spots that are his at both ends.
#[test]
#[ignore = "requires a prepared Village"]
fn everybody_can_walk_to_all_his_places_on_the_real_ground() {
    walks_everywhere(&village().0, Rounds::all());
}

#[test]
#[ignore = "requires a prepared York"]
fn everybody_in_york_can_walk_to_all_his_places() {
    let name = env::var_os("ENGLANDRPG_YORK").expect("name the scene of York");
    let scene = Scene::load(&PathBuf::from(name)).unwrap();
    let rounds = Rounds::at(crate::parish::Place::York);
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    // Whoever stands before the counter sees who sells behind it.
    let mut hidden = vec![];
    for shop in rounds.places.iter().filter(|it| it.sells.is_some()) {
        let before = shop.id.replace("sells", "shop");
        let buyer = rounds.places.iter().find(|it| it.id == before).unwrap();
        let [from, to] = [buyer, shop].map(|it| it.spot(0)[0]);
        let [low, high] = [from, to].map(|p| floor.ground_height(p));
        let eye = from.extend(low + crate::footing::EYE);
        if (high - low).abs() > 0.4 || !floor.in_sight(eye, to.extend(high + 1.5)) {
            hidden.push(format!("{} {low:.2} {high:.2}", shop.id));
        }
    }
    assert!(hidden.is_empty(), "out of sight: {}", hidden.join(", "));
    walks_everywhere(&floor, rounds);
}

/// York can be fetched at any hour, and whoever lives there has to stand
/// somewhere then.
#[test]
#[ignore = "requires a prepared York"]
fn everybody_in_york_finds_room_at_every_hour() {
    let name = env::var_os("ENGLANDRPG_YORK").expect("name the scene of York");
    let scene = Scene::load(&PathBuf::from(name)).unwrap();
    let rounds = Rounds::at(crate::parish::Place::York);
    let floor = Footing::new(&scene).unwrap();
    let quarter = |quarter: i64| {
        let mut none = vec![];
        let now = on(4 + quarter / 96, (quarter % 96) as f64 / 4.);
        let mut taken = vec![];
        for (who, round) in rounds.rounds.iter().enumerate() {
            let place = rounds.due(who, now, false).place;
            let spot = rounds.spot(who, place)[0];
            match room(&floor, spot, &taken) {
                Some(at) => taken.push(at),
                None => none.push((
                    format!("{} at {} {spot}", round.who, rounds.places[place].id),
                    format!("{now:?}"),
                )),
            }
        }
        none
    };
    let mut none: BTreeMap<String, Vec<String>> = BTreeMap::new();
    std::thread::scope(|all| {
        let days: Vec<_> = (0..14)
            .map(|day| {
                all.spawn(move || {
                    (day * 96..(day + 1) * 96)
                        .flat_map(quarter)
                        .collect::<Vec<_>>()
                })
            })
            .collect();
        for (who, when) in days.into_iter().flat_map(|it| it.join().unwrap()) {
            none.entry(who).or_default().push(when);
        }
    });
    for (who, times) in &none {
        println!("{who}: {} times, first {}", times.len(), times[0]);
    }
    assert!(none.is_empty(), "{} find no room", none.len());
}

fn walks_everywhere(floor: &Footing, rounds: &Rounds) {
    let begun = Instant::now();
    let ways = Ways::new(floor, &rounds.lanes);
    println!(
        "the ground took {:.0} ms",
        begun.elapsed().as_secs_f32() * 1e3
    );
    let (mut legs, mut own) = (BTreeSet::new(), BTreeSet::new());
    for day in 5..45 {
        for who in 0..rounds.rounds.len() {
            for wet in [false, true] {
                let mut now = on(1, 0.).after((day - 1) as f64 * DAY);
                let end = now.after(DAY);
                while now < end {
                    let due = rounds.due(who, now, wet);
                    legs.insert([due.before, due.place]);
                    own.insert([who, due.place]);
                    now = now.after(due.left + 1.);
                }
            }
        }
    }
    let walls: Vec<String> = (own.iter())
        .filter(|[who, place]| !floor.clear(rounds.spot(*who, *place)[0]))
        .map(|[who, place]| {
            format!(
                "{} at {}",
                rounds.rounds[*who].who, rounds.places[*place].id
            )
        })
        .collect();
    assert!(walls.is_empty(), "no room for {}", walls.join(", "));
    let mut took = vec![];
    let mut metres = 0.;
    for [from, to] in &legs {
        let [a, b] = [from, to].map(|i| &rounds.places[*i]);
        // Nobody walks to the board of a shop.
        if a.sells.is_some() || b.sells.is_some() {
            continue;
        }
        let begun = Instant::now();
        let way = ways.find(a.spot(0)[0], b.spot(0)[0]);
        took.push(begun.elapsed().as_secs_f32() * 1e3);
        let Some(way) = way else {
            panic!("no way from {} to {}", a.id, b.id);
        };
        metres += way.length();
        let straight = a.spot(0)[0].distance(b.spot(0)[0]);
        if way.length() > 1.6 * straight + 12. {
            println!(
                "{:5.0} m instead of {straight:.0} from {} to {}",
                way.length(),
                a.id,
                b.id
            );
        }
    }
    took.sort_by(f32::total_cmp);
    println!(
        "{} ways of {:.0} m, {:.1} s in all, the longest search {:.0} ms",
        took.len(),
        metres / took.len() as f32,
        took.iter().sum::<f32>() * 1e-3,
        took[took.len() - 1]
    );
}

/// How far this point is from the nearest wall.
fn wall(floor: &Footing, at: Vec2) -> f32 {
    let far = (floor.solids()).map(|[lo, hi]| at.distance(at.clamp(lo, hi)));
    far.fold(f32::MAX, f32::min)
}

/// The narrowest point on the way from one place to another: the door.
fn door(floor: &Footing, ends: [&str; 2]) -> Vec2 {
    let rounds = Rounds::all();
    let [from, to] = ends.map(|id| rounds.places[rounds.place(id).unwrap()].spot(0)[0]);
    let way = Ways::new(floor, &rounds.lanes).find(from, to).unwrap();
    (4..(way.length() * 4.) as usize - 8)
        .map(|k| way.at(0.25 * k as f32))
        .min_by(|a, b| wall(floor, *a).total_cmp(&wall(floor, *b)))
        .unwrap()
}

/// Somebody on his way: when he set out, how long the way is, the seconds
/// since then, and those that he stood still.
#[derive(Default)]
struct Trip {
    from: Option<Moment>,
    metres: Option<f32>,
    seconds: f32,
    stood: f32,
}

/// What happens while they live.
#[derive(Default)]
struct Log {
    /// Milliseconds that the systems took for each picture, and its hour.
    took: Vec<(f32, Moment)>,
    was: Vec<(Vec2, Trip)>,
    /// Seconds that they lost on a way, and a line about it.
    trips: Vec<(f32, String)>,
    together: HashSet<[usize; 2]>,
    meetings: Vec<(Moment, [usize; 2], Vec2)>,
    /// How near any two came to each other, and a line about it.
    nearest: Option<(f32, String)>,
    /// How often somebody took hold of the gate.
    gate: usize,
    held: bool,
}

fn time(now: Moment) -> String {
    format!("{} {:.2}", &now.day_name()[..3], now.hour())
}

impl Log {
    fn note(&mut self, stage: &mut Stage, dt: f32) {
        let now = stage.living.parish.now;
        let leap = stage.village().fresh < FRESH;
        let men = stage.frames.len();
        let places: Vec<Vec2> = (0..men).map(|i| stage.at(i)).collect();
        self.was.resize_with(men, Default::default);
        for i in 1..men {
            let left = stage.left(i);
            let who = &stage.living.cast[i];
            let (at, trip) = &mut self.was[i];
            let metres = places[i].distance(*at);
            // He is drawn a little beside his way until somebody sees him.
            assert!(
                leap || metres < 2. * dt + 0.03,
                "{who} jumps {metres} m to {}, {}",
                places[i],
                time(now)
            );
            let clear = wall(&stage.floor, places[i]);
            assert!(
                metres < 1e-4 || clear > 0.18,
                "{who} is {clear} m from a wall at {}, {}",
                places[i],
                time(now)
            );
            *at = places[i];
            let person = &stage.living.parish.folk[who];
            if person.does.is_none() && !leap {
                trip.from = trip.from.or(Some(now));
                trip.metres = trip.metres.or(left);
                trip.seconds += dt;
                trip.stood += if metres < 0.1 * dt { dt } else { 0. };
            } else if let Some(from) = trip.from {
                let round = Rounds::all().number(who).unwrap();
                let pace = Rounds::all().rounds[round].pace;
                let far = trip.metres.unwrap_or(0.);
                let lost = trip.seconds - far / pace;
                let line = format!(
                    "{}, {who} to {}: {far:.0} m, {:.0} s, stood {:.0}",
                    time(from),
                    person.place,
                    trip.seconds,
                    trip.stood
                );
                self.trips.push((lost, line));
                *trip = Trip::default();
            }
            for k in 0..i {
                let far = places[i].distance(places[k]);
                let two = [k, i];
                if self.nearest.as_ref().is_none_or(|it| far < it.0) {
                    let [a, b] = two.map(|n| &stage.living.cast[n]);
                    let line = format!("{a} and {b} at {}, {}", places[i], time(now));
                    self.nearest = Some((far, line));
                }
                let walks = [k, i].map(|n| self.was[n].1.from.is_some());
                if far < 1.4 && walks != [false; 2] {
                    if self.together.insert(two) {
                        self.meetings.push((now, two, places[i]));
                    }
                } else if far > 2.5 {
                    self.together.remove(&two);
                }
            }
        }
        let held = stage.gate.as_ref().is_some_and(|gate| gate.held.is_some());
        self.gate += usize::from(held && !self.held);
        self.held = held;
    }

    /// What these pictures cost, and which of them cost most.
    fn times(&self, of: impl Fn(Moment) -> bool) -> String {
        let mut all = self.took.clone();
        all.retain(|(_, now)| of(*now));
        all.sort_by(|a, b| a.0.total_cmp(&b.0));
        let at = |share: f64| all[((all.len() - 1) as f64 * share) as usize].0;
        let most: Vec<String> = (all.iter().rev().take(6))
            .map(|(took, now)| format!("{took:.3} at {}", time(*now)))
            .collect();
        format!(
            "{} pictures: median {:.4} ms, 99 of 100 {:.4}, 999 of 1000 {:.4}, the longest {}",
            all.len(),
            at(0.5),
            at(0.99),
            at(0.999),
            most.join(", ")
        )
    }
}

/// The hour of rain on each day of the week from Tuesday on.
fn weather(day: i64, hour: f64) -> Sample {
    let kind = match (day, hour) {
        (6, 9.5..13.) => Weather::Rain,
        (7, _) => Weather::Shower,
        (9, 4.0..17.) => Weather::Downpour,
        (10, _) => Weather::Drizzle,
        _ => Weather::Fair,
    };
    kind.sample((hour * 240.) as f32, true)
}

impl Stage {
    pub(in crate::viewer::living) fn whole(cast: &[&str], eye: Vec2) -> Self {
        let (mut floor, mut gate) = village();
        gate.set(&mut floor, [true; 2]);
        let mut stage = Self::new(cast, Rounds::all(), floor, eye);
        stage.gate = Some(gate);
        stage
    }

    /// Nobody goes anywhere for a while. Somebody goes round the barn every
    /// night, and it is enough to watch him in the first one.
    fn quiet(&mut self) -> bool {
        let first = self.living.parish.now < on(6, 5.);
        let Village {
            all,
            rounds,
            bodies,
            ..
        } = self.village();
        all.iter().enumerate().all(|(i, man)| {
            let round = rounds.places[man.place].id.starts_with("manor-round");
            round && !(first && i < *bodies) || matches!(man.goes, Goes::Nowhere) && man.left > 400.
        })
    }

    fn timed(&mut self, dt: f32, log: &mut Log) {
        self.village().finder.settle();
        self.draw(dt);
        let took = self.took.as_secs_f32() * 1e3;
        log.took.push((took, self.living.parish.now));
    }

    /// Metres that lie before somebody on his way.
    fn left(&mut self, i: usize) -> Option<f32> {
        let course = if i == 1 {
            self.bout.duel.way_of(self.bout.duel.second())
        } else {
            self.village().others.whereabouts(i - 2).2
        };
        course.map(Course::left)
    }
}

/// Fair weather, rain, showers, a downpour and a drizzle, two days of rest,
/// the gate shut, and the player in the way. What comes back are the log and
/// the map of the first day.
fn week() -> (Stage, Log, serde_json::Value) {
    const DT: f32 = 1. / 30.;
    let lane = Vec2::new(3., 20.);
    let mut stage = Stage::whole(&CAST, lane);
    let [north, south] = [["west-6-table", "smith-stand"], ["west-4-table", "strips"]]
        .map(|ends| door(&stage.floor, ends));
    let gate = Vec2::new(0.6, 9.7);
    // At night he is at home. In the lane the watch would ask him what he does
    // there, and take him along.
    let rounds = Rounds::all();
    let yard = rounds.places[rounds.place("west-5-yard").unwrap()].spot(0)[0];
    // Here he has all the others before him.
    let church = Vec2::new(-54.8, -219.5);
    let stands = [
        (6, 14.8, 16.5, gate),
        (7, 11.4, 13.4, south),
        (9, 17., 19., south),
        (10, 8.9, 10.7, church),
        (11, 5., 7., south),
        (11, 11.4, 13.4, north),
    ];
    let mut log = Log::default();
    let (mut checked, mut tracks) = (0, BTreeMap::<String, Vec<[f32; 3]>>::new());
    let end = on(12, 5.);
    let mut pictures = 0usize;
    while stage.living.parish.now < end {
        let now = stage.living.parish.now;
        let (day, hour) = (now.date().day, now.hour());
        stage.weather = weather(day, hour);
        // He goes there while nobody is near.
        let there = (stands.iter())
            .find(|(on, from, until, _)| *on == day && (*from..*until).contains(&hour))
            .map_or(lane, |stand| stand.3);
        let there = if stage.living.parish.is_dark() {
            yard
        } else {
            there
        };
        let alone = (1..stage.frames.len()).all(|i| stage.at(i).distance(there) > 1.5);
        if alone && stage.view.eye.truncate().distance(there) > 0.5 {
            stage.moves(there);
        }
        let quiet = pictures > 0 && !crowded(now) && stage.quiet();
        stage.haste = if quiet { 300. } else { 1. };
        stage.timed(DT, &mut log);
        log.note(&mut stage, DT);
        pictures += 1;
        if day == 5 && pictures.is_multiple_of(45) {
            for (who, it) in &stage.living.parish.folk {
                let track = tracks.entry(who.clone()).or_default();
                let [x, y] = it.at;
                if track.last().is_none_or(|last| [last[0], last[1]] != it.at) {
                    track.push([x, y, hour as f32]);
                }
            }
        }
        // Once a day and a night everybody is looked at.
        let passes = |at: f64| hour < at && stage.living.parish.now.hour() >= at;
        let folk = &stage.living.parish.folk;
        assert_eq!(folk.len(), 96);
        if passes(2.) {
            // Nobody has left his round or his bed because of the player.
            assert!(stage.living.parish.errands.is_empty());
            for (who, it) in folk {
                let home = stage.living.parish.at_home(who) && it.does == Some(Act::Sleep);
                // Whoever keeps watch walks from one post to the next, and out of
                // the rain.
                let post = &rounds.places[rounds.place(&it.place).unwrap()];
                let watch = post.does == Act::Watch;
                assert!(home || watch, "{who} is at {it:?}, {}", time(now));
            }
            let men = |id: &str| folk.values().filter(|it| it.place.starts_with(id)).count();
            assert!((4..=6).contains(&men("watch-")) && men("manor-") == 2);
            checked += 1;
        }
        if passes(9.) && [8, 10].contains(&day) {
            let late: Vec<_> = (folk.iter())
                .filter(|(_, it)| it.does != Some(Act::Pray))
                .collect();
            // One man stays at the barn.
            assert!(late.len() < 4, "they are late for Mass: {late:?}");
            checked += 1;
        }
        if day == 9 && passes(11.) {
            let out = |it: &&Person| {
                it.does == Some(Act::Work) && ["strips", "stubble"].contains(&it.place.as_str())
            };
            assert_eq!(
                folk.values().filter(out).count(),
                0,
                "they reap in the rain"
            );
            checked += 1;
        }
    }
    assert_eq!(checked, 7 + 2 + 1);
    let map = serde_json::json!({
        "tracks": tracks,
        "lanes": rounds.lanes.iter()
            .map(|lane| lane.iter().map(|p| p.to_array()).collect::<Vec<_>>())
            .collect::<Vec<_>>(),
        "places": rounds.places.iter()
            .map(|place| (place.id.clone(), place.spot(0)[0].to_array(), place.does))
            .collect::<Vec<_>>(),
        "homes": rounds.rounds.iter()
            .map(|round| (round.who.clone(), round.home.clone()))
            .collect::<BTreeMap<_, _>>(),
    });
    (stage, log, map)
}

/// How many people are near the player on a working day, and how many of them
/// he could see from there if he turned to them. In brackets are the men from
/// 15 to 60, for whom a body could be fitted first.
#[test]
#[ignore = "requires a prepared Village"]
fn so_many_are_near_him_on_a_working_day() {
    const NEAR: [f32; 4] = [20., 50., 100., 200.];
    let rounds = Rounds::all();
    let there = |id: &str| rounds.places[rounds.place(id).unwrap()].at;
    let places = [
        ("lane", Vec2::new(2.5, 9.7)),
        ("oven", there("common-oven")),
        ("barn", there("manor-door")),
        ("field", there("strips")),
    ];
    let man = |who: &str| {
        let it = &PEOPLE[who];
        it.is_man() && (15..=60).contains(&it.age)
    };
    let mut stage = Stage::whole(&CAST[..2], Vec2::new(18., -18.));
    let [_, sunset] = on(5, 12.).daylight();
    let mut hours: Vec<f64> = vec![7., 12., 17., sunset];
    hours.extend((66..=228).map(|n| n as f64 / 12.));
    hours.sort_by(f64::total_cmp);
    hours.dedup();
    // For each place and distance: all, and those in sight, each with the men.
    let mut most = [[[[0; 2]; 2]; 4]; 4];
    for hour in hours {
        while stage.living.parish.now < on(5, hour) {
            stage.draw(1. / 30.);
        }
        let floor = &stage.floor;
        let eye = |p: Vec2| p.extend(floor.ground_height(p) + crate::footing::EYE);
        for ((name, at), most) in places.iter().zip(&mut most) {
            let mut now = [[[0; 2]; 2]; 4];
            for (who, it) in &stage.living.parish.folk {
                let far = at.distance(it.at.into());
                let sees = far < NEAR[3] && floor.in_sight(eye(*at), eye(it.at.into()));
                for (count, _) in now.iter_mut().zip(NEAR).filter(|(_, near)| far < *near) {
                    for (count, is) in count.iter_mut().zip([true, sees]) {
                        count[0] += usize::from(is);
                        count[1] += usize::from(is && man(who));
                    }
                }
            }
            for (most, now) in most
                .iter_mut()
                .flatten()
                .flatten()
                .zip(now.iter().flatten().flatten())
            {
                *most = (*most).max(*now);
            }
            if [7., 12., 17., sunset].contains(&hour) {
                println!("{hour:5.2} {name:5}: {}", table(&now));
            }
        }
    }
    for ((name, _), most) in places.iter().zip(&most) {
        println!(" most {name:5}: {}", table(most));
    }
}

/// All within each distance, those of them in sight, and the men.
fn table(counts: &[[[usize; 2]; 2]; 4]) -> String {
    let one = |[[all, men], [seen, them]]: &[[usize; 2]; 2]| {
        format!("{all:3} ({men:2}), in sight {seen:2} ({them:2})")
    };
    counts.iter().map(one).collect::<Vec<_>>().join(" | ")
}

/// The player stands behind the others in the church.
fn crowded(now: Moment) -> bool {
    now.date().day == 10 && (9.2..9.7).contains(&now.hour())
}

#[test]
#[ignore = "requires a prepared Village and a few minutes"]
fn everybody_lives_a_whole_week() {
    // Twice, the second time some seconds behind the first. What takes long in
    // one of them only is the computer's doing.
    let play = |behind| {
        thread::sleep(Duration::from_secs(behind));
        let (stage, log, map) = week();
        assert!(stage.gate.as_ref().unwrap().closed());
        (log, map)
    };
    let [(mut log, map), (other, _)] = thread::scope(|scope| {
        [0, 7]
            .map(|behind| scope.spawn(move || play(behind)))
            .map(|week| week.join().unwrap())
    });
    assert_eq!(log.took.len(), other.took.len());
    assert_eq!(log.nearest, other.nearest);
    for (a, b) in log.took.iter_mut().zip(&other.took) {
        a.0 = a.0.min(b.0);
    }
    fs::write("out/checks/day.json", map.to_string()).unwrap();
    println!("{}", log.times(|_| true));
    println!("with four before him {}", log.times(crowded));
    let (nearest, whom) = log.nearest.clone().unwrap();
    println!("the least between two: {nearest:.2} m, {whom}");
    println!("somebody took hold of the gate {} times", log.gate);
    log.trips.sort_by(|a, b| b.0.total_cmp(&a.0));
    println!("{} walks. The most time was lost here:", log.trips.len());
    for (lost, line) in log.trips.iter().take(16) {
        println!("  {lost:4.0} s: {line}");
    }
    let mut places = BTreeMap::<[i32; 2], Vec<String>>::new();
    for (now, two, at) in &log.meetings {
        let cell = (*at / 6.).round().as_ivec2().to_array();
        let [a, b] = two.map(|i| CAST[i]);
        let line = format!("{a} and {b} {} at {at:.1}", time(*now));
        places.entry(cell).or_default().push(line);
    }
    let mut places: Vec<_> = places.into_iter().collect();
    places.sort_by_key(|(_, all)| std::cmp::Reverse(all.len()));
    println!("{} meetings. The most of them:", log.meetings.len());
    for ([x, y], all) in places.iter().take(8) {
        let first = all[..all.len().min(4)].join(", ");
        println!("  {:3} near ({}, {}): {first}", all.len(), 6 * x, 6 * y);
    }
    // Nobody waits longer than the player stands in his door.
    let (lost, line) = &log.trips[0];
    assert!(*lost < 8. * 60. && nearest > 0.55, "{line}");
    let longest = log
        .took
        .iter()
        .fold(0f32, |most, (took, _)| most.max(*took));
    assert!(longest < 1., "{longest} ms");
}

/// From the last day of the harvest on they have other work, at other places.
#[test]
#[ignore = "requires a prepared Village and a few minutes"]
fn nobody_gets_stuck_in_the_week_after_the_harvest() {
    const DT: f32 = 1. / 30.;
    // In the last night of the watch he is far from the lane, or whoever goes
    // round would stand before him for most of an hour.
    let [lane, church] = [Vec2::new(3., 20.), Vec2::new(-54.8, -219.5)];
    let mut stage = Stage::whole(&CAST, church);
    let (mut log, mut there) = (Log::default(), BTreeMap::new());
    let begins = on(28, 5.);
    stage.living.parish.now = begins;
    while stage.living.parish.now < begins.after(9. * DAY) {
        let now = stage.living.parish.now;
        if now > on(29, 8.) && stage.view.eye.truncate().distance(lane) > 0.5 {
            stage.moves(lane);
        }
        // On the third of October it rains.
        let kind = match now.date().day {
            3 => Weather::Rain,
            _ => Weather::Fair,
        };
        stage.weather = kind.sample((now.hour() * 240.) as f32, true);
        let quiet = !log.took.is_empty() && stage.quiet();
        stage.haste = if quiet { 300. } else { 1. };
        stage.timed(DT, &mut log);
        log.note(&mut stage, DT);
        for (i, who) in CAST.iter().enumerate().skip(1) {
            let it = &stage.living.parish.folk[*who];
            if it.does == Some(Act::Work) && now > begins.after(DAY) {
                let near = stage.at(i).distance(it.at.into()) < 0.1;
                *there.entry((*who, it.place.clone())).or_insert(0) += usize::from(near);
            }
        }
    }
    // He goes round the barn when it is time to leave for good, and the log
    // takes what is left of that round for his whole way.
    log.trips
        .retain(|(_, line)| !line.contains("philip-spynk to malton"));
    log.trips.sort_by(|a, b| b.0.total_cmp(&a.0));
    let (nearest, whom) = log.nearest.clone().unwrap();
    println!("{} walks. The most time was lost here:", log.trips.len());
    for (lost, line) in log.trips.iter().take(8) {
        println!("  {lost:4.0} s: {line}");
    }
    println!("the least between two: {nearest:.2} m, {whom}. They worked at {there:?}");
    assert!(log.trips[0].0 < 60. && nearest > 0.55);
    for (who, place) in [
        ("alan", "barn-door"),
        ("john-carter", "cart"),
        ("henry-rogerson", "stubble"),
        ("richard", "tithe-barn"),
    ] {
        assert!(there[&(who, place.to_owned())] > 100, "{who} at {place}");
    }
}

/// The same day at other rates of pictures, and with a clock that goes three
/// times as fast.
#[test]
#[ignore = "requires a prepared Village and a few minutes"]
fn a_day_is_the_same_at_any_rate() {
    let mut days: Vec<Vec<BTreeMap<String, Person>>> = vec![];
    for (hz, haste) in [(30f32, 1f32), (60., 1.), (144., 1.), (60., 3.)] {
        let mut stage = Stage::whole(&CAST[..4], Vec2::new(3., 20.));
        let mut log = Log::default();
        let mut seen = vec![];
        let end = on(5, 19.5);
        while stage.living.parish.now < end {
            let hour = stage.living.parish.now.hour();
            stage.haste = haste;
            if stage.living.parish.now > on(5, 5.1) && stage.quiet() {
                stage.haste = 300.;
            }
            stage.timed(1. / hz, &mut log);
            log.note(&mut stage, 1. / hz);
            if (hour * 2.).floor() < (stage.living.parish.now.hour() * 2.).floor() {
                seen.push(stage.living.parish.folk.clone());
            }
        }
        log.trips.sort_by(|a, b| b.0.total_cmp(&a.0));
        let (lost, line) = &log.trips[0];
        println!(
            "{hz} pictures a second, clock {haste}: {} walks, {} meetings, never nearer than \
             {:.2} m, the most time lost: {lost:.1} s, {line}",
            log.trips.len(),
            log.meetings.len(),
            stage.nearest
        );
        assert!(stage.nearest > 0.55 && *lost < 60.);
        days.push(seen);
    }
    for (n, day) in days.iter().enumerate().skip(1) {
        let (mut same, mut other, mut far) = (0, 0, 0f32);
        for (a, b) in days[0].iter().zip(day) {
            for (who, it) in a {
                let his = &b[who];
                if it.does.is_some() && (it.does, &it.place) == (his.does, &his.place) {
                    same += 1;
                    // The smith goes to and fro between the coals and the anvil.
                    if it.place != "smith-stand" {
                        far = far.max(Vec2::from(it.at).distance(his.at.into()));
                    }
                } else {
                    other += 1;
                }
            }
        }
        println!("day {n}: {same} times the same, {other} times on the way, {far:.2} m apart");
        // With the faster clock they are longer on their way.
        assert!(far < 1.5 && other * 100 < if n < 3 { 12 } else { 36 } * same);
    }
}

/// The constable stands in the yard and the player strikes somebody in the
/// lane. He is there soon, whether the gate is open, shut or half shut.
#[test]
#[ignore = "requires a prepared Village"]
fn the_constable_comes_out_of_the_yard() {
    let lane = Vec2::new(2.25, 3.);
    for (shut, soon) in [([false; 2], 13.), ([true; 2], 21.), ([true, false], 15.)] {
        let mut stage = Stage::whole(&CAST, lane);
        let gate = stage.gate.as_mut().unwrap();
        gate.set(&mut stage.floor, shut);
        stage.living.parish.now = on(5, 12.);
        stage.village().finder.settle();
        stage.draw(1. / 30.);
        for (who, at) in [
            ("richard", [2.25, 1.2]),
            ("nicholas", [4.6, 0.6]),
            ("henry-rogerson", [-0.82, 3.02]),
        ] {
            let place = [at.into(), (lane - Vec2::from(at)).normalize()];
            stage.village().brought.push((who.to_owned(), place, true));
        }
        stage.draw(1. / 30.);
        let at = stage.view.eye - crate::footing::EYE * Vec3::Z;
        let struck = crate::parish::What::Struck;
        stage.living.parish.did(struck, Some("richard"), None, at);
        let constable = stage.living.cast.iter().position(|who| who == CAST[4]);
        let mut seconds = 0.;
        while stage.at(constable.unwrap()).distance(lane) > 2.6 {
            stage.village().finder.settle();
            stage.draw(1. / 30.);
            seconds += 1. / 30.;
            assert!(seconds < 60., "he never comes with the gate {shut:?}");
        }
        let left = stage.gate.as_ref().unwrap().shut();
        println!("{seconds:.1} s with the gate {shut:?}, which then stands at {left:.2?}");
        assert!(seconds < soon, "{seconds} s with the gate {shut:?}");
    }
}
