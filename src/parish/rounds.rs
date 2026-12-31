//! Where everybody belongs at every hour. A place is a spot where something is
//! done. A day leads from place to place, and each person has one for work and
//! one for rest. Nobody comes to the minute, and some days take him elsewhere.
//! Places and days are data in `assets/life`.
use super::{
    Act, HIM, Moment, PEOPLE, Somebody, place,
    route::{ROUTES, Route},
    time::DAY,
};
use anyhow::{Context, Result, ensure};
use glam::Vec2;
use serde::Deserialize;
use std::{
    collections::{BTreeMap, HashMap},
    f32::consts::TAU,
    iter,
    sync::LazyLock,
};

/// The files, as they are written.
mod file;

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
/// The hour at which somebody goes away who was only here for some weeks. C
const LEAVES: f64 = 3.;
/// Metres in a second of children up to thirteen, of the old from sixty on
/// and of everybody else, and how much two people differ in it. R
const CHILD: f32 = 1.1;
const OLD: f32 = 0.95;
const PACE: f32 = 1.3;
const PACES: f32 = 0.08;
/// So far round his place somebody is still behind the board of his shop.
/// Those who buy stand farther away.
const BOARD: f32 = 0.8;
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

#[derive(Debug)]
pub struct Place {
    pub id: String,
    pub does: Act,
    /// The house that it belongs to.
    pub house: Option<String>,
    /// It lies behind the board of a shop of this trade. No street leads
    /// there. Whoever sells there lives in that house and comes from inside.
    pub sells: Option<String>,
    pub at: Vec2,
    faces: Vec2,
    crowd: Crowd,
    /// Here begins a round with so many stops. The others follow in the list,
    /// and he is at each of them for so many seconds of the village.
    stops: Option<(usize, f64)>,
}

/// How several people share a place.
#[derive(Debug)]
enum Crowd {
    /// So many in a row, from one to the next and from row to row, without the
    /// numbers at which something stands in the way.
    Rows(usize, [Vec2; 2], Vec<usize>),
    /// Round this circle, so that they see each other.
    Ring(f32),
    /// Each has a point of his own, and what he has before him there.
    Spots(Vec<[Vec2; 2]>),
}

/// The quarters of York that the name of a place begins with. The first one, by
/// Monk Bar, has none.
const QUARTERS: [&str; 4] = ["minster-", "ousegate-", "foss-", "micklegate-"];

/// The name of a place within its quarter.
pub fn local(id: &str) -> &str {
    let own = QUARTERS.iter().find_map(|it| id.strip_prefix(it));
    own.unwrap_or(id)
}

impl Place {
    /// Where the nth of those who are there stands, and what he has before
    /// him.
    pub fn spot(&self, n: usize) -> [Vec2; 2] {
        match &self.crowd {
            Crowd::Rows(row, [next, back], gaps) => {
                let n = (gaps.iter()).fold(n, |n, gap| n + usize::from(*gap <= n));
                let at = self.at + *next * (n % row) as f32 + *back * (n / row) as f32;
                [at, self.faces]
            }
            Crowd::Spots(all) => {
                // Whoever finds them all taken stands beside somebody, or
                // behind him at a door, where the wall is beside them.
                let [at, side] = all[n % all.len()];
                let further = if self.house.is_some() {
                    -0.7 * side
                } else {
                    0.6 * side.perp()
                };
                [at + further * (n / all.len()) as f32, side]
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

/// From this moment on somebody belongs to a place. It is sure if he goes there
/// on every such day.
struct Turn {
    at: Moment,
    place: usize,
    sure: bool,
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
    /// Anybody could say that he is there at this hour of such a day.
    pub sure: bool,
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
    /// The days of the year between which he is here, and where he is on all
    /// others.
    stays: Option<(Vec<[String; 2]>, usize)>,
    work: Vec<Leg>,
    /// His day of work outside the harvest, if it is another one.
    later: Vec<Leg>,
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
    /// Who watches on which night, and where the first of them does, the
    /// second one and so on. The night that is the player's own.
    nights: Vec<Vec<usize>>,
    places: Vec<usize>,
    own: Option<usize>,
}

impl Watch {
    /// The number of the night after this day, if there is a watch in it.
    fn night(&self, day: &Today) -> Option<usize> {
        let night = day.number.rem_euclid(self.nights.len() as i64) as usize;
        between(&self.days, day).then_some(night)
    }

    /// Where the nth of a night watches. All who are left are at the last
    /// place.
    fn place(&self, n: usize) -> usize {
        self.places[n.min(self.places.len() - 1)]
    }
}

pub struct Rounds {
    pub places: Vec<Place>,
    pub lanes: Vec<Vec<Vec2>>,
    pub rounds: Vec<Round>,
    /// The days between which there is a harvest, as month and day.
    harvest: Option<[String; 2]>,
    watch: Option<Watch>,
    /// The numbers of the places and of the rounds, by their names.
    numbers: HashMap<String, usize>,
    people: HashMap<String, usize>,
    /// Where they live, for the sun rises there at an hour of its own.
    home: place::Place,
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
    fn of(now: Moment, home: place::Place) -> Self {
        let midnight = Moment::at(now.date(), 0.);
        let [rise, set] = home.daylight(now);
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
    /// Those in the village.
    #[cfg(test)]
    pub fn around(now: Moment) -> Self {
        Rounds::all().days(now)
    }

    /// Whether they still are the days around this moment.
    pub fn hold(&self, now: Moment) -> bool {
        self.0[1].number == now.day_number()
    }
}

/// Whether a day lies between two others of its year, which are written as
/// month and day.
fn between([from, until]: &[String; 2], day: &Today) -> bool {
    let name = day.name();
    *from <= name && name < *until
}

pub(super) fn seed(name: &str) -> u64 {
    // FNV-1a.
    (name.bytes()).fold(0xcbf2_9ce4_8422_2325, |sum, byte| {
        (sum ^ u64::from(byte)).wrapping_mul(0x100_0000_01b3)
    })
}

/// An even number up to one, always the same for one person, day and matter.
pub(super) fn chance(seed: u64, day: i64, matter: usize) -> f64 {
    let mut x = seed
        ^ (day as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15)
        ^ (matter as u64 + 1).wrapping_mul(0xd1b5_4a32_d192_ed03);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    ((x ^ (x >> 31)) >> 11) as f64 / (1u64 << 53) as f64
}

/// Whoever has no house here lodges in this one.
const ON_THE_ROAD: &str = "road";

/// The name of the place where a carrier is out of the way.
fn away(route: &str) -> String {
    format!("route-{route}")
}

impl Round {
    /// How long he walks from one place to another, more or less.
    fn hours(&self, places: &[Place], [from, to]: [usize; 2]) -> f64 {
        let far = WINDING * places[from].at.distance(places[to].at);
        f64::from(far / self.pace * CLOCK) / HOUR
    }
}

/// The files of a place, with the people of the story who come there from
/// elsewhere.
fn with_story(place: &str, files: [&str; 2]) -> [String; 2] {
    use serde_json::Value;
    let read = |file| serde_json::from_str::<Value>(file).expect("the daily rounds");
    let mut story = read(include_str!("../../assets/story/rounds.json"));
    let [mut places, mut rounds] = files.map(read);
    for name in ["places", "days", "rounds"] {
        let file = if name == "places" {
            &mut places
        } else {
            &mut rounds
        };
        if let (Value::Array(all), Value::Array(more)) = (&mut file[name], &mut story[place][name])
        {
            all.append(more);
        }
    }
    [places, rounds].map(|file| file.to_string())
}

impl Rounds {
    /// Those of the parish.
    pub fn all() -> &'static Self {
        static ALL: LazyLock<Rounds> = LazyLock::new(|| {
            let places = include_str!("../../assets/life/places.json");
            let rounds = include_str!("../../assets/life/rounds.json");
            let [places, rounds] = with_story("village", [places, rounds]);
            file::read(Some([&places, &rounds]), Some(place::Place::Wharram))
                .expect("the daily rounds of the parish")
        });
        &ALL
    }

    /// Those of the people of one of the places that a road joins, and of those
    /// who take him along on the journey (`assets/life/road-places.json`).
    pub fn at(place: place::Place) -> &'static Self {
        use place::Place;
        static ALL: LazyLock<Vec<Rounds>> = LazyLock::new(|| {
            let york = [
                include_str!("../../assets/life/york-places.json"),
                include_str!("../../assets/life/york-rounds.json"),
            ];
            let york = with_story("york", york);
            let urquhart = [
                include_str!("../../assets/life/highlands-places.json"),
                include_str!("../../assets/life/highlands-rounds.json"),
            ];
            let urquhart = with_story("urquhart", urquhart);
            // Nobody lives there but those whom the story brings.
            let camp = [
                r#"{"about":"","lanes":[],"houses":[],"places":[]}"#,
                r#"{"about":"","days":[],"rounds":[]}"#,
            ];
            let camp = with_story("camp", camp);
            let own = |place| match place {
                Place::York => Some(&york),
                Place::Urquhart => Some(&urquhart),
                Place::Camp => Some(&camp),
                _ => None,
            };
            let all = Place::ALL.into_iter().map(|place| {
                file::read(
                    own(place).map(|it| it.each_ref().map(String::as_str)),
                    Some(place),
                )
                .with_context(|| format!("the daily rounds in {}", place.name()))
            });
            (all.collect::<Result<_>>()).expect("the daily rounds of the other places")
        });
        match place {
            Place::Wharram => Self::all(),
            _ => {
                &ALL[Place::ALL
                    .iter()
                    .position(|it| *it == place)
                    .expect("a place")]
            }
        }
    }

    #[cfg(test)]
    pub fn of(places: &str, rounds: &str) -> Result<Self> {
        file::read(Some([places, rounds]), None)
    }

    /// The days around this moment where these people live.
    pub fn days(&self, now: Moment) -> Days {
        Days([-DAY, 0., DAY].map(|by| Today::of(now.after(by), self.home)))
    }

    /// He lives here or beside the road, and does not only come through.
    pub fn lives(&self, who: &str) -> bool {
        let round = self.number(who).map(|it| &self.rounds[it]);
        round.is_some_and(|it| it.home != ON_THE_ROAD)
    }

    /// Where the carrier of this route is while he is somewhere else on it.
    pub fn away(&self, route: &str) -> Option<usize> {
        self.place(&away(route))
    }

    /// The number of a place.
    pub fn place(&self, id: &str) -> Option<usize> {
        self.numbers.get(id).copied()
    }

    /// Whether this point lies behind the board of a shop.
    pub fn inside(&self, at: Vec2) -> bool {
        let shop = |place: &Place| place.sells.is_some() && place.at.distance(at) < BOARD;
        self.places.iter().any(shop)
    }

    /// The place where somebody sleeps.
    pub fn bed(&self, who: usize) -> Option<usize> {
        self.place(&format!("{}-bed", self.rounds[who].home))
    }

    /// The number of somebody's round.
    pub fn number(&self, who: &str) -> Option<usize> {
        self.people.get(who).copied()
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
        let night = &watch.nights[watch.night(day)?];
        (night.iter().position(|n| *n == who)).map(|i| watch.place(i))
    }

    /// Whether the player keeps watch in this night. It belongs to the day
    /// before it.
    pub fn his_night(&self, now: Moment) -> bool {
        let day = Today::of(now.after(-0.5 * DAY), self.home);
        (self.watch.as_ref()).is_some_and(|it| it.own.is_some() && it.night(&day) == it.own)
    }

    /// Where he goes on one day, in order. Before it there is always another.
    fn turns(&self, who: usize, [before, day]: [&Today; 2], wet: bool) -> Vec<Turn> {
        let round = &self.rounds[who];
        let here = |days: &[[String; 2]]| days.iter().any(|days| between(days, day));
        if let Some((_, away)) = round.stays.as_ref().filter(|(days, _)| !here(days)) {
            let at = day.midnight.after(day.hour(LEAVES) * HOUR);
            let (place, sure) = (*away, true);
            return vec![Turn { at, place, sure }];
        }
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
        let harvest = (self.harvest.as_ref()).is_none_or(|days| between(days, day));
        let legs = match day.rest {
            true => &round.rest,
            false if harvest || round.later.is_empty() => &round.work,
            false => &round.later,
        };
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
            let sure = to.len() == 1 || leg.hour < up;
            turns.push(Turn { at, place, sure });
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

    /// At which stop of a round he is some time after his turn has come, and
    /// for how many seconds. Any other place has only the one.
    fn stop(&self, turn: &Turn, now: Moment) -> (usize, f64) {
        let since = now.since(turn.at).max(0.);
        match self.places[turn.place].stops {
            Some((stops, every)) => {
                let n = (since / every) as usize;
                (turn.place + n % stops, since - n as f64 * every)
            }
            None => (turn.place, since),
        }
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
        self.due_in(&self.days(now), who, now, wet)
    }

    pub fn due_in(&self, days: &Days, who: usize, now: Moment, wet: bool) -> Due {
        let [yesterday, today, tomorrow] = &days.0;
        let mut turns = self.turns(who, [yesterday, yesterday], wet);
        turns.extend(self.turns(who, [yesterday, today], wet));
        turns.extend(self.turns(who, [today, tomorrow], wet));
        // Where he stays he has not set out again.
        turns.dedup_by_key(|turn| turn.place);
        let i = (turns.iter().rposition(|turn| turn.at <= now)).unwrap_or(0);
        let turn = &turns[i];
        let left = (turns.get(i + 1)).map_or(DAY, |next| next.at.since(now));
        let (place, since) = self.stop(turn, now);
        // He has come here from the stop before, or from where he was last.
        let every = self.places[turn.place].stops.map(|(_, every)| every);
        let before = match every.filter(|every| now.since(turn.at) >= *every) {
            Some(every) => self.stop(turn, now.after(-every)).0,
            None => self.stop(&turns[i.saturating_sub(1)], turn.at).0,
        };
        Due {
            place,
            before,
            since,
            left: every.map_or(left, |every| left.min(every - since)),
            sure: turn.sure,
        }
    }
}

#[cfg(test)]
mod tests;
