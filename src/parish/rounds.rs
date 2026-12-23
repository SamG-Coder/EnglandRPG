//! Where everybody belongs at every hour. A place is a spot where something is
//! done. A day leads from place to place, and each person has one for work and
//! one for rest. Nobody comes to the minute, and some days take him elsewhere.
//! Places and days are data in `assets/life`. Who lives where is in the story.
use super::{Act, Moment, time::DAY};
use anyhow::{Context, Result, ensure};
use glam::Vec2;
use serde::Deserialize;
use std::{
    collections::{BTreeMap, HashMap},
    f32::consts::TAU,
    sync::LazyLock,
};

const HOUR: f64 = 3600.;
/// Seconds of the village in one second of a walk, and how much longer the
/// way is than the straight line. Whoever has to be somewhere at an hour
/// reckons with them.
pub(super) const CLOCK: f32 = 15.;
const WINDING: f32 = 1.3;
/// Hours by which somebody is always early or late, and by which one day
/// differs from the next. Between two turns there is at least the third one.
const LATE: f64 = 0.12;
const HABIT: f64 = 0.1;
const APART: f64 = 0.05;
/// The hour after sunset at which the watch is at its places. C
const DUSK: f64 = 12.6;
/// So many hours of a day of work, and of a day of rest, the watch of the
/// night before is in bed. C
const SLEEPS: [f64; 2] = [4., 1.5];
/// Metres in a second of children up to thirteen, of the old from sixty on
/// and of everybody else, and how much two people differ in it. R
const CHILD: f32 = 1.1;
const OLD: f32 = 0.95;
const PACE: f32 = 1.3;
const PACES: f32 = 0.08;
/// What a house has: a bed, a table, a hearth and work to do at it, and a
/// yard.
const ROLES: [(&str, Act); 5] = [
    ("bed", Act::Sleep),
    ("table", Act::Eat),
    ("hearth", Act::Rest),
    ("hall", Act::Work),
    ("yard", Act::Work),
];
/// Where they are in a house that is not built.
const ROOMS: [[f32; 2]; 5] = [[-3., 0.], [2., 0.], [2., 0.], [2., 0.], [0., -5.]];

/// The people of the story, as far as a round needs them.
const PEOPLE: &str = include_str!("../../assets/story/residents.json");

#[derive(Debug)]
pub struct Place {
    pub id: String,
    pub does: Act,
    /// The house that it belongs to.
    pub house: Option<String>,
    pub at: Vec2,
    faces: Vec2,
    crowd: Crowd,
}

/// How several people share a place.
#[derive(Debug)]
enum Crowd {
    /// So many in a row, from one to the next and from row to row.
    Rows(usize, [Vec2; 2]),
    /// Round this circle, so that they see each other.
    Ring(f32),
    /// Each has a point of his own, and what he has before him there.
    Spots(Vec<[Vec2; 2]>),
}

impl Place {
    /// Where the nth of those who are there stands, and what he has before
    /// him.
    pub fn spot(&self, n: usize) -> [Vec2; 2] {
        match &self.crowd {
            Crowd::Rows(row, [next, back]) => {
                let at = self.at + *next * (n % row) as f32 + *back * (n / row) as f32;
                [at, self.faces]
            }
            Crowd::Spots(all) => {
                // Whoever finds them all taken stands beside somebody.
                let [at, side] = all[n % all.len()];
                [at + side.perp() * 0.6 * (n / all.len()) as f32, side]
            }
            Crowd::Ring(wide) => {
                // The angle of the golden section never puts two together.
                let way = Vec2::from_angle(n as f32 * 0.381966 * TAU).rotate(self.faces);
                let wide = wide * (1. + 0.15 * (n / 5) as f32);
                [self.at - way * wide, way]
            }
        }
    }
}

/// From this moment on somebody belongs to a place.
struct Turn {
    at: Moment,
    place: usize,
}

/// Where somebody belongs.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Due {
    pub place: usize,
    /// Where he was before, how many seconds ago he set out from there, and
    /// how many are left until he goes on.
    pub before: usize,
    pub since: f64,
    pub left: f64,
}

/// He sets out at this hour, or in time to be there by then. He goes to one of
/// these places. Which one changes from day to day, and with none of them he
/// stays where he is.
#[derive(Clone, Debug)]
struct Leg {
    hour: f64,
    there: bool,
    to: Vec<Option<usize>>,
    /// Where he goes instead when the ground is wet. Without any it is all
    /// the same to him.
    wet: Vec<Option<usize>>,
}

#[derive(Debug)]
pub struct Round {
    pub who: String,
    /// Metres in a second.
    pub pace: f32,
    /// The house where he sleeps.
    pub home: String,
    work: Vec<Leg>,
    rest: Vec<Leg>,
    seed: u64,
    /// Which spot is his in each place where he can be.
    spots: HashMap<usize, usize>,
}

/// Neighbours who watch at night by turns.
#[derive(Debug)]
struct Watch {
    /// The days between which there is a watch, as month and day.
    days: [String; 2],
    /// Who watches on which night, and where.
    nights: Vec<Vec<usize>>,
    places: Vec<usize>,
}

pub struct Rounds {
    pub places: Vec<Place>,
    pub lanes: Vec<Vec<Vec2>>,
    pub rounds: Vec<Round>,
    watch: Option<Watch>,
    numbers: HashMap<String, usize>,
}

/// A day of the calendar.
#[derive(Clone, Copy, Debug)]
struct Today {
    midnight: Moment,
    number: i64,
    rise: f64,
    set: f64,
    rest: bool,
}

impl Today {
    fn of(now: Moment) -> Self {
        let midnight = Moment::at(now.date(), 0.);
        let [rise, set] = now.daylight();
        Self {
            midnight,
            number: now.day_number(),
            rise,
            set,
            rest: now.rest_day().is_some(),
        }
    }

    /// People count from sunrise, with the sixth hour at noon and the twelfth
    /// at sunset. Before and after that the hours are as long as ours.
    fn hour(&self, sun: f64) -> f64 {
        let day = sun.clamp(0., 12.);
        self.rise + (self.set - self.rise) * day / 12. + (sun - day)
    }

    /// The month and the day.
    fn name(&self) -> String {
        let date = self.midnight.date();
        format!("{:02}-{:02}", date.month, date.day)
    }
}

/// Yesterday, today and tomorrow, for whoever asks about many people at once.
#[derive(Clone, Copy, Debug)]
pub struct Days([Today; 3]);

impl Days {
    pub fn around(now: Moment) -> Self {
        Self([-DAY, 0., DAY].map(|by| Today::of(now.after(by))))
    }

    /// Whether they still are the days around this moment.
    pub fn hold(&self, now: Moment) -> bool {
        self.0[1].number == now.day_number()
    }
}

fn seed(name: &str) -> u64 {
    // FNV-1a.
    (name.bytes()).fold(0xcbf2_9ce4_8422_2325, |sum, byte| {
        (sum ^ u64::from(byte)).wrapping_mul(0x100_0000_01b3)
    })
}

/// An even number up to one, always the same for one person, day and matter.
fn chance(seed: u64, day: i64, matter: usize) -> f64 {
    let mut x = seed
        ^ (day as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15)
        ^ (matter as u64 + 1).wrapping_mul(0xd1b5_4a32_d192_ed03);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    ((x ^ (x >> 31)) >> 11) as f64 / (1u64 << 53) as f64
}

impl Round {
    /// How long he walks from one place to another, more or less.
    fn hours(&self, places: &[Place], [from, to]: [usize; 2]) -> f64 {
        let far = WINDING * places[from].at.distance(places[to].at);
        f64::from(far / self.pace * CLOCK) / HOUR
    }
}

impl Rounds {
    /// Those of the parish.
    pub fn all() -> &'static Self {
        static ALL: LazyLock<Rounds> = LazyLock::new(|| {
            Rounds::of(
                include_str!("../../assets/life/places.json"),
                include_str!("../../assets/life/rounds.json"),
            )
            .expect("the daily rounds of the parish")
        });
        &ALL
    }

    pub fn of(places: &str, rounds: &str) -> Result<Self> {
        file::read(places, rounds)
    }

    /// The number of a place.
    pub fn place(&self, id: &str) -> Option<usize> {
        self.numbers.get(id).copied()
    }

    /// The number of somebody's round.
    pub fn number(&self, who: &str) -> Option<usize> {
        self.rounds.iter().position(|round| round.who == who)
    }

    /// Where he stands in a place, and what he has before him there.
    pub fn spot(&self, who: usize, place: usize) -> [Vec2; 2] {
        let n = self.rounds[who].spots.get(&place).copied();
        self.places[place].spot(n.unwrap_or(0))
    }

    /// The place where he watches in the night after this day, if it is his
    /// turn.
    fn watches(&self, who: usize, day: &Today) -> Option<usize> {
        let watch = self.watch.as_ref()?;
        let [from, until] = &watch.days;
        let night = &watch.nights[day.number.rem_euclid(watch.nights.len() as i64) as usize];
        let i = night.iter().position(|n| *n == who)?;
        let name = day.name();
        (*from <= name && name < *until).then(|| watch.places[i * watch.places.len() / night.len()])
    }

    /// Where he goes on one day, in order. Before it there is always another.
    fn turns(&self, who: usize, [before, day]: [&Today; 2], wet: bool) -> Vec<Turn> {
        let round = &self.rounds[who];
        let odds = |matter| chance(round.seed, day.number, matter);
        let late = LATE * (2. * chance(round.seed, 0, 0) - 1.);
        let bed = round.work.last().and_then(|leg| leg.to[0]);
        let up = (self.watches(who, before)).map_or(f64::MIN, |_| SLEEPS[usize::from(day.rest)]);
        let watch = self.watches(who, day).map(|place| Leg {
            hour: DUSK,
            there: true,
            to: vec![Some(place)],
            wet: vec![],
        });
        let legs = if day.rest { &round.rest } else { &round.work };
        let legs = legs
            .iter()
            .filter(|leg| watch.is_none() || leg.hour < DUSK - 1.);
        let mut turns: Vec<Turn> = vec![];
        let (mut last, mut from) = (f64::MIN, bed);
        for (i, leg) in legs.chain(&watch).enumerate() {
            let shift = late + HABIT * (2. * odds(2 * i) - 1.);
            let to = if wet && !leg.wet.is_empty() {
                &leg.wet
            } else {
                &leg.to
            };
            let goes = to[(odds(2 * i + 1) * to.len() as f64) as usize];
            // After a night on watch he goes home at sunrise and lies down.
            let (goes, sun, there) = if leg.hour < up {
                (bed, leg.hour.max(0.) + shift.abs(), false)
            } else if leg.there {
                (goes, leg.hour - shift.abs(), true)
            } else {
                (goes, leg.hour + shift, false)
            };
            let Some(place) = goes else { continue };
            let walks = from.filter(|_| there);
            let walks = walks.map_or(0., |from| round.hours(&self.places, [from, place]));
            let hour = (day.hour(sun) - walks).max(last + APART);
            (last, from) = (hour, Some(place));
            let at = day.midnight.after(hour * HOUR);
            turns.push(Turn { at, place });
        }
        turns
    }

    /// Whether he should be at his work by this moment, with the way there
    /// behind him. Rain does not keep anybody from it, it only takes him to
    /// another place.
    pub fn works(&self, days: &Days, who: usize, now: Moment) -> bool {
        let due = self.due_in(days, who, now, false);
        let walk = self.rounds[who].hours(&self.places, [due.before, due.place]) * HOUR;
        self.places[due.place].does == Act::Work && due.since >= walk
    }

    /// Where somebody is at an hour that nobody has watched, and what he does
    /// there. On his way he does nothing.
    pub fn whereabouts(&self, days: &Days, who: usize, now: Moment) -> (Vec2, Option<Act>) {
        let due = self.due_in(days, who, now, false);
        let [from, to] = [due.before, due.place].map(|place| self.spot(who, place)[0]);
        let walk = self.rounds[who].hours(&self.places, [due.before, due.place]) * HOUR;
        if due.since < walk {
            return (from.lerp(to, (due.since / walk) as f32), None);
        }
        (to, Some(self.places[due.place].does))
    }

    pub fn due(&self, who: usize, now: Moment, wet: bool) -> Due {
        self.due_in(&Days::around(now), who, now, wet)
    }

    pub fn due_in(&self, days: &Days, who: usize, now: Moment, wet: bool) -> Due {
        let [yesterday, today, tomorrow] = &days.0;
        let mut turns = self.turns(who, [yesterday, yesterday], wet);
        turns.extend(self.turns(who, [yesterday, today], wet));
        turns.extend(self.turns(who, [today, tomorrow], wet));
        // Where he stays he has not set out again.
        turns.dedup_by_key(|turn| turn.place);
        let i = (turns.iter().rposition(|turn| turn.at <= now)).unwrap_or(0);
        Due {
            place: turns[i].place,
            before: turns[i.saturating_sub(1)].place,
            since: now.since(turns[i].at).max(0.),
            left: (turns.get(i + 1)).map_or(DAY, |next| next.at.since(now)),
        }
    }
}

/// The files, as they are written.
mod file {
    use super::*;

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Map {
        #[serde(rename = "about")]
        _about: String,
        lanes: Vec<Lane>,
        #[serde(default)]
        houses: Vec<House>,
        places: Vec<Spot>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Lane {
        name: String,
        points: Vec<[f32; 2]>,
    }

    /// One that stands has spots of its own at the beds, at the table and in
    /// the yard, each with the side that one has before him there. Of the
    /// others there is only the plot.
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct House {
        id: String,
        at: Option<[f32; 2]>,
        #[serde(default)]
        bed: Vec<[[f32; 2]; 2]>,
        #[serde(default)]
        table: Vec<[[f32; 2]; 2]>,
        #[serde(default)]
        yard: Vec<[[f32; 2]; 2]>,
        basis: String,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Spot {
        id: String,
        at: [f32; 2],
        faces: [f32; 2],
        does: Act,
        /// In a row, so many of them, and the next row.
        next: Option<[f32; 2]>,
        row: Option<usize>,
        back: Option<[f32; 2]>,
        /// Or round a circle.
        ring: Option<f32>,
        /// The house that it belongs to.
        house: Option<String>,
        /// Where it comes from.
        basis: String,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Year {
        #[serde(rename = "about")]
        _about: String,
        days: Vec<Day>,
        rounds: Vec<Whose>,
        watch: Option<Nights>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Day {
        id: String,
        basis: String,
        legs: Vec<Way>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Way {
        from: Option<f64>,
        by: Option<f64>,
        to: Where,
        wet: Option<Where>,
    }

    #[derive(Deserialize)]
    #[serde(untagged)]
    enum Where {
        One(String),
        Any(Vec<String>),
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Whose {
        who: String,
        work: Option<String>,
        rest: Option<String>,
        /// He goes wherever this one goes.
        with: Option<String>,
        /// He sleeps in this house and not in his own.
        lodges: Option<String>,
        pace: Option<f32>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Nights {
        #[serde(rename = "basis")]
        _basis: String,
        days: [String; 2],
        places: Vec<String>,
        nights: Vec<Vec<String>>,
    }

    #[derive(Deserialize)]
    struct Story {
        people: Vec<Resident>,
    }

    #[derive(Deserialize)]
    struct Resident {
        id: String,
        house: String,
        age: u32,
    }

    /// Somebody stays where he is.
    const STAY: &str = "stay";
    /// The day of rest of those who have no other.
    const HOLY: &str = "holy";

    pub(super) fn read(places: &str, rounds: &str) -> Result<Rounds> {
        let map: Map = serde_json::from_str(places).context("reading the places")?;
        let year: Year = serde_json::from_str(rounds).context("reading the daily rounds")?;
        let story: Story = serde_json::from_str(PEOPLE).context("reading the people")?;
        let mut it = Rounds {
            places: vec![],
            lanes: vec![],
            rounds: vec![],
            watch: None,
            numbers: HashMap::new(),
        };
        for Lane { name, points } in map.lanes {
            ensure!(points.len() > 1, "a lane needs two ends: {name}");
            it.lanes.push(points.into_iter().map(Vec2::from).collect());
        }
        for house in map.houses {
            it.house(house)?;
        }
        for spot in map.places {
            let zero = [0.; 2];
            let crowd = match spot.ring {
                Some(wide) => Crowd::Ring(wide),
                None => {
                    let next = spot.next.unwrap_or(zero).into();
                    let back = spot.back.unwrap_or(zero).into();
                    Crowd::Rows(spot.row.unwrap_or(usize::MAX), [next, back])
                }
            };
            ensure!(!spot.basis.is_empty(), "{} has no basis", spot.id);
            it.add(Place {
                id: spot.id,
                does: spot.does,
                house: spot.house,
                at: spot.at.into(),
                faces: Vec2::from(spot.faces).normalize_or(Vec2::NEG_Y),
                crowd,
            })?;
        }
        let days: BTreeMap<&str, &Day> = year.days.iter().map(|d| (d.id.as_str(), d)).collect();
        ensure!(
            days.values().all(|day| !day.basis.is_empty()),
            "a day has no basis"
        );
        let people: BTreeMap<&str, &Resident> =
            story.people.iter().map(|p| (p.id.as_str(), p)).collect();
        for whose in &year.rounds {
            it.round(whose, &year.rounds, &days, &people)
                .with_context(|| format!("the round of {}", whose.who))?;
        }
        if let Some(nights) = year.watch {
            let who = |name: &String| it.number(name).with_context(|| format!("who is {name}?"));
            let night = |names: &Vec<String>| names.iter().map(who).collect::<Result<Vec<_>>>();
            let place = |id: &String| it.place(id).with_context(|| format!("where is {id}?"));
            it.watch = Some(Watch {
                days: nights.days,
                nights: nights.nights.iter().map(night).collect::<Result<_>>()?,
                places: nights.places.iter().map(place).collect::<Result<_>>()?,
            });
        }
        it.share_out();
        Ok(it)
    }

    impl Rounds {
        fn add(&mut self, place: Place) -> Result<()> {
            let number = self.places.len();
            let before = self.numbers.insert(place.id.clone(), number);
            ensure!(before.is_none(), "{} is in the list twice", place.id);
            self.places.push(place);
            Ok(())
        }

        fn house(&mut self, house: House) -> Result<()> {
            ensure!(!house.basis.is_empty(), "{} has no basis", house.id);
            let House {
                bed, table, yard, ..
            } = &house;
            let own = [bed, table, table, table, yard];
            for (i, (role, does)) in ROLES.into_iter().enumerate() {
                let (at, faces, crowd) = match (own[i].first(), house.at) {
                    (Some([at, faces]), _) => {
                        let all = own[i].iter();
                        let all = all.map(|[at, faces]| {
                            [(*at).into(), Vec2::from(*faces).normalize_or(Vec2::NEG_Y)]
                        });
                        ((*at).into(), (*faces).into(), Crowd::Spots(all.collect()))
                    }
                    (None, Some(at)) => {
                        let next = [Vec2::new(0.7, 0.), Vec2::new(0., -0.7)];
                        let at = Vec2::from(at) + Vec2::from(ROOMS[i]);
                        (at, Vec2::NEG_Y, Crowd::Rows(4, next))
                    }
                    _ => anyhow::bail!("{} has no {role}", house.id),
                };
                self.add(Place {
                    id: format!("{}-{role}", house.id),
                    does,
                    house: Some(house.id.clone()),
                    at,
                    faces,
                    crowd,
                })?;
            }
            Ok(())
        }

        /// Everybody gets a spot in every place where he can ever be. Whoever
        /// comes first in the list has the first one.
        fn share_out(&mut self) {
            let mut taken = vec![0; self.places.len()];
            let mut lives = HashMap::new();
            for (who, round) in self.rounds.iter_mut().enumerate() {
                let own = lives.entry(round.home.clone()).or_insert(0);
                let legs = round.work.iter().chain(&round.rest);
                let mut places: Vec<usize> = legs
                    .flat_map(|leg| leg.to.iter().chain(&leg.wet).flatten())
                    .copied()
                    .collect();
                let watch = self.watch.as_ref();
                if watch.is_some_and(|watch| watch.nights.iter().flatten().any(|n| *n == who)) {
                    places.extend(watch.iter().flat_map(|watch| &watch.places));
                }
                places.sort_unstable();
                places.dedup();
                for place in places {
                    // At home he has the same one at the table and at the
                    // hearth.
                    let home = self.places[place].house.as_ref() == Some(&round.home);
                    let n = if home { &mut *own } else { &mut taken[place] };
                    round.spots.insert(place, *n);
                    *n += usize::from(!home);
                }
                *own += 1;
            }
        }

        fn round(
            &mut self,
            whose: &Whose,
            all: &[Whose],
            days: &BTreeMap<&str, &Day>,
            people: &BTreeMap<&str, &Resident>,
        ) -> Result<()> {
            let who = people
                .get(whose.who.as_str())
                .context("nobody has that name")?;
            ensure!(self.number(&who.id).is_none(), "it is in the list twice");
            let own = |whose: &Whose| -> Result<String> {
                let who = people
                    .get(whose.who.as_str())
                    .context("nobody has that name")?;
                Ok(whose.lodges.clone().unwrap_or(who.house.clone()))
            };
            let leads = match &whose.with {
                Some(name) => (all.iter().find(|it| it.who == *name)).context("with whom?")?,
                None => whose,
            };
            let home = own(leads)?;
            let legs = |id: &str| -> Result<Vec<Leg>> {
                let day = days.get(id).with_context(|| format!("what is {id}?"))?;
                let place = |name: &String| {
                    let role = format!("{home}-{name}");
                    (self.place(name).or_else(|| self.place(&role)))
                        .with_context(|| format!("where is {name}?"))
                };
                let some = |names: &Where| -> Result<Vec<Option<usize>>> {
                    let names = match names {
                        Where::One(name) => std::slice::from_ref(name),
                        Where::Any(names) => names,
                    };
                    let goes = |name: &String| (name != STAY).then(|| place(name)).transpose();
                    names.iter().map(goes).collect()
                };
                let leg = |way: &Way| -> Result<Leg> {
                    let (hour, there) = match (way.from, way.by) {
                        (Some(hour), None) => (hour, false),
                        (None, Some(hour)) => (hour, true),
                        _ => anyhow::bail!("either from or by, on the day {id}"),
                    };
                    Ok(Leg {
                        hour,
                        there,
                        to: some(&way.to)?,
                        wet: way.wet.as_ref().map_or(Ok(vec![]), some)?,
                    })
                };
                let legs = day.legs.iter().map(leg).collect::<Result<Vec<_>>>()?;
                ensure!(
                    legs.len() > 1
                        && legs.is_sorted_by(|a, b| a.hour < b.hour)
                        && legs.iter().all(|leg| (-4.0..17.).contains(&leg.hour))
                        && legs[legs.len() - 1].to[0].is_some(),
                    "the day {id} does not add up"
                );
                Ok(legs)
            };
            let work = leads.work.as_deref().context("he has no work")?;
            let holy = days.get(HOLY).map_or(work, |_| HOLY);
            // Whoever goes with somebody else keeps step with him.
            let first = people
                .get(leads.who.as_str())
                .context("nobody has that name")?;
            let usual = match first.age {
                0..=13 => CHILD,
                14..=59 => PACE,
                _ => OLD,
            };
            let differs = PACES * (2. * chance(seed(&leads.who), 1, 1) as f32 - 1.);
            let round = Round {
                who: who.id.clone(),
                pace: leads.pace.unwrap_or(usual + differs),
                work: legs(work)?,
                rest: legs(leads.rest.as_deref().unwrap_or(holy))?,
                seed: seed(&leads.who),
                home,
                spots: HashMap::new(),
            };
            ensure!((0.5..2.).contains(&round.pace), "nobody walks like that");
            self.rounds.push(round);
            Ok(())
        }
    }
}

#[cfg(test)]
mod tests;
