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
    stays: Option<([String; 2], usize)>,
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
    numbers: HashMap<String, usize>,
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
            let own = |place| match place {
                Place::York => Some(&york),
                Place::Urquhart => Some(&urquhart),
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
        if let Some((_, away)) = round.stays.as_ref().filter(|(days, _)| !between(days, day)) {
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
        /// What a day calls "water" or "corner" is another place for each
        /// house: the one that is nearest to it.
        #[serde(default)]
        near: BTreeMap<String, String>,
        basis: String,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Spot {
        id: String,
        at: [f32; 2],
        faces: [f32; 2],
        does: Act,
        /// Where the others stand, each with his side.
        #[serde(default)]
        others: Vec<[[f32; 2]; 2]>,
        /// He goes on to these, one after the other, and is at each of them for
        /// so many minutes.
        #[serde(default)]
        then: Vec<[[f32; 2]; 2]>,
        every: Option<f64>,
        /// In a row, so many of them, and the next row. A pier or a wall stands
        /// where these numbers would be.
        next: Option<[f32; 2]>,
        row: Option<usize>,
        back: Option<[f32; 2]>,
        #[serde(default)]
        gaps: Vec<usize>,
        /// Or round a circle.
        ring: Option<f32>,
        /// The house that it belongs to.
        house: Option<String>,
        /// The trade of the shop behind whose board it lies.
        sells: Option<String>,
        /// Where it comes from.
        basis: String,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Year {
        #[serde(rename = "about")]
        _about: String,
        harvest: Option<[String; 2]>,
        days: Vec<Day>,
        rounds: Vec<Whose>,
        watch: Option<Nights>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Day {
        id: String,
        basis: String,
        /// Outside the harvest he lives this other day of the list.
        after: Option<String>,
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
        /// He is only here between these days of the year, and in this place on
        /// all others.
        days: Option<[String; 2]>,
        away: Option<String>,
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

    fn side([at, faces]: [[f32; 2]; 2]) -> [Vec2; 2] {
        [at.into(), Vec2::from(faces).normalize_or(Vec2::NEG_Y)]
    }

    fn somebody(who: &str) -> Result<&'static Somebody> {
        PEOPLE.get(who).context("nobody has that name")
    }

    /// Somebody stays where he is.
    const STAY: &str = "stay";
    /// The day of rest of those who have no other.
    const HOLY: &str = "holy";

    /// What the people of the journey need in a place, beside its own.
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Road {
        #[serde(rename = "about")]
        _about: String,
        at: HashMap<String, Halt>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Halt {
        /// Those beside the road where people live.
        #[serde(default)]
        houses: Vec<House>,
        places: Vec<Spot>,
        days: Vec<Day>,
        rounds: Vec<Whose>,
    }

    /// Where a carrier is out of the way as long as he is in none of its
    /// streets. If he does not live there he is nowhere else.
    fn on_the_road(place: place::Place, route: &Route, map: &mut Map, year: &mut Year) {
        let Some([at, faces]) = route.edge(place) else {
            return;
        };
        let id = away(&route.id);
        map.places.push(Spot {
            id: id.clone(),
            at: at.into(),
            faces: faces.into(),
            does: Act::Away,
            others: vec![],
            then: vec![],
            every: None,
            next: None,
            row: None,
            back: None,
            gaps: vec![],
            ring: None,
            house: None,
            sells: None,
            basis: "C, on the road".into(),
        });
        if year.rounds.iter().any(|it| it.who == route.driver) {
            return;
        }
        let leg = |hour| Way {
            from: Some(hour),
            by: None,
            to: Where::One(id.clone()),
            wet: None,
        };
        year.days.push(Day {
            id: id.clone(),
            basis: "C, on the road".into(),
            after: None,
            legs: vec![leg(0.), leg(12.)],
        });
        year.rounds.push(Whose {
            who: route.driver.clone(),
            work: Some(id.clone()),
            rest: Some(id),
            with: None,
            lodges: Some(ON_THE_ROAD.into()),
            pace: None,
            days: None,
            away: None,
        });
    }

    /// From the two files of a place, and what the journey adds to it.
    pub(super) fn read(own: Option<[&str; 2]>, road: Option<place::Place>) -> Result<Rounds> {
        let nothing = [
            r#"{"about":"","lanes":[],"places":[]}"#,
            r#"{"about":"","days":[],"rounds":[]}"#,
        ];
        let [places, rounds] = own.unwrap_or(nothing);
        let mut map: Map = serde_json::from_str(places).context("reading the places")?;
        let mut year: Year = serde_json::from_str(rounds).context("reading the daily rounds")?;
        if let Some(road) = road {
            let text = include_str!("../../assets/life/road-places.json");
            let mut all: Road = serde_json::from_str(text).context("reading the road")?;
            if let Some(halt) = all.at.remove(road.name()) {
                map.houses.extend(halt.houses);
                map.places.extend(halt.places);
                year.days.extend(halt.days);
                year.rounds.extend(halt.rounds);
            }
            for route in ROUTES.iter() {
                on_the_road(road, route, &mut map, &mut year);
            }
        }
        let mut it = Rounds {
            places: vec![],
            lanes: vec![],
            rounds: vec![],
            harvest: year.harvest,
            watch: None,
            numbers: HashMap::new(),
            home: road.unwrap_or_default(),
        };
        for Lane { name, points } in map.lanes {
            ensure!(points.len() > 1, "a lane needs two ends: {name}");
            it.lanes.push(points.into_iter().map(Vec2::from).collect());
        }
        let mut near = HashMap::new();
        for house in map.houses {
            near.insert(house.id.clone(), house.near.clone());
            it.house(house)?;
        }
        for spot in map.places {
            it.outside(spot)?;
        }
        let days: BTreeMap<&str, &Day> = year.days.iter().map(|d| (d.id.as_str(), d)).collect();
        ensure!(
            days.values().all(|day| !day.basis.is_empty()),
            "a day has no basis"
        );
        ensure!(
            it.harvest.is_some() || days.values().all(|day| day.after.is_none()),
            "after which harvest?"
        );
        for whose in &year.rounds {
            it.round(whose, &year.rounds, &days, &near)
                .with_context(|| format!("the round of {}", whose.who))?;
        }
        if let Some(nights) = year.watch {
            let who = |name: &String| it.number(name).with_context(|| format!("who is {name}?"));
            let his = |name: &&String| *name == HIM;
            let night = |names: &Vec<String>| {
                let others = names.iter().filter(|name| !his(name));
                others.map(who).collect::<Result<Vec<_>>>()
            };
            let place = |id: &String| it.place(id).with_context(|| format!("where is {id}?"));
            it.watch = Some(Watch {
                days: nights.days,
                nights: nights.nights.iter().map(night).collect::<Result<_>>()?,
                places: nights.places.iter().map(place).collect::<Result<_>>()?,
                own: (nights.nights.iter()).position(|names| names.iter().any(|it| his(&it))),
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
                    (Some(first), _) => {
                        let [at, faces] = side(*first);
                        let all = own[i].iter().copied().map(side);
                        (at, faces, Crowd::Spots(all.collect()))
                    }
                    (None, Some(at)) => {
                        let next = [Vec2::new(0.7, 0.), Vec2::new(0., -0.7)];
                        let at = Vec2::from(at) + Vec2::from(ROOMS[i]);
                        (at, Vec2::NEG_Y, Crowd::Rows(4, next, vec![]))
                    }
                    _ => anyhow::bail!("{} has no {role}", house.id),
                };
                self.add(Place {
                    id: format!("{}-{role}", house.id),
                    does,
                    house: Some(house.id.clone()),
                    sells: None,
                    at,
                    faces,
                    crowd,
                    stops: None,
                })?;
            }
            Ok(())
        }

        /// A place outside, or in somebody's yard. The stops of a round are
        /// places of their own, with a number behind the name.
        fn outside(&mut self, spot: Spot) -> Result<()> {
            let id = &spot.id;
            ensure!(!spot.basis.is_empty(), "{id} has no basis");
            ensure!(
                spot.every.is_some() != spot.then.is_empty() && spot.every.is_none_or(|t| t > 0.),
                "a round has stops and a time for each: {id}"
            );
            ensure!(spot.gaps.is_sorted(), "the gaps of {id} are not in order");
            let first = [spot.at, spot.faces];
            let [next, back] = [spot.next, spot.back].map(|by| by.unwrap_or_default().into());
            let stops = 1 + spot.then.len();
            for (i, stop) in iter::once(first).chain(spot.then).enumerate() {
                let [at, faces] = side(stop);
                let crowd = match spot.ring {
                    Some(wide) => Crowd::Ring(wide),
                    None if spot.others.is_empty() => {
                        let row = spot.row.unwrap_or(usize::MAX);
                        Crowd::Rows(row, [next, back], spot.gaps.clone())
                    }
                    None => {
                        let all = iter::once(&first).chain(&spot.others);
                        Crowd::Spots(all.copied().map(side).collect())
                    }
                };
                self.add(Place {
                    id: match i {
                        0 => id.clone(),
                        _ => format!("{id}-{}", i + 1),
                    },
                    does: spot.does,
                    house: spot.house.clone(),
                    sells: spot.sells.clone(),
                    at,
                    faces,
                    crowd,
                    stops: (spot.every).filter(|_| i == 0).map(|t| (stops, 60. * t)),
                })?;
            }
            Ok(())
        }

        /// Everybody gets a spot in every place where he can ever be. Whoever
        /// comes first in the list has the first one. Those who are only there
        /// outside the harvest come last.
        fn share_out(&mut self) {
            let mut taken = vec![0; self.places.len()];
            let mut lives = HashMap::new();
            for (who, round) in self.rounds.iter_mut().enumerate() {
                let own = lives.entry(round.home.clone()).or_insert(0);
                let legs = round.work.iter().chain(&round.rest);
                let goes = legs.flat_map(|leg| leg.to.iter().chain(&leg.wet).flatten());
                let away = round.stays.iter().map(|(_, away)| away);
                let stops = |place: &usize| {
                    let n = self.places[*place].stops.map_or(1, |(n, _)| n);
                    *place..*place + n
                };
                let mut places: Vec<usize> = goes.chain(away).flat_map(stops).collect();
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
                // On watch he stands beside those of the same night.
                for (watch, night) in (self.watch.iter())
                    .flat_map(|watch| watch.nights.iter().map(move |night| (watch, night)))
                {
                    if let Some(i) = night.iter().position(|n| *n == who) {
                        let place = watch.place(i);
                        let n = (0..i).filter(|k| watch.place(*k) == place).count();
                        round.spots.extend(stops(&place).map(|stop| (stop, n)));
                    }
                }
                *own += 1;
            }
            for round in &mut self.rounds {
                let bed = round.work.last().and_then(|leg| leg.to[0]);
                let own = bed.map_or(0, |bed| round.spots[&bed]);
                let goes = (round.later.iter()).flat_map(|leg| leg.to.iter().chain(&leg.wet));
                for place in goes.flatten() {
                    let home = self.places[*place].house.as_ref() == Some(&round.home);
                    round.spots.entry(*place).or_insert_with(|| {
                        taken[*place] += usize::from(!home);
                        if home { own } else { taken[*place] - 1 }
                    });
                }
            }
        }

        fn round(
            &mut self,
            whose: &Whose,
            all: &[Whose],
            days: &BTreeMap<&str, &Day>,
            near: &HashMap<String, BTreeMap<String, String>>,
        ) -> Result<()> {
            let who = somebody(&whose.who)?;
            ensure!(self.number(&who.id).is_none(), "it is in the list twice");
            let own = |whose: &Whose| -> Result<String> {
                let own = whose
                    .lodges
                    .as_ref()
                    .or(somebody(&whose.who)?.house.as_ref());
                own.cloned().context("he has no house here")
            };
            let leads = match &whose.with {
                Some(name) => (all.iter().find(|it| it.who == *name)).context("with whom?")?,
                None => whose,
            };
            let home = own(leads)?;
            let legs = |id: &str| -> Result<Vec<Leg>> {
                let day = days.get(id).with_context(|| format!("what is {id}?"))?;
                let place = |name: &String| {
                    let own = near.get(&home).and_then(|it| it.get(name));
                    let name = own.unwrap_or(name);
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
            let later = days.get(work).and_then(|day| day.after.as_deref());
            let holy = days.get(HOLY).map_or(work, |_| HOLY);
            // Whoever goes with somebody else keeps step with him.
            let usual = match somebody(&leads.who)?.age {
                0..=13 => CHILD,
                14..=59 => PACE,
                _ => OLD,
            };
            let differs = PACES * (2. * chance(seed(&leads.who), 1, 1) as f32 - 1.);
            let stays = match (&whose.days, &whose.away) {
                (Some(days), Some(away)) => {
                    let away = self.place(away).context("where is he then?")?;
                    Some((days.clone(), away))
                }
                (None, None) => None,
                _ => anyhow::bail!("either is he here for some days only, or he is not"),
            };
            let round = Round {
                who: who.id.clone(),
                pace: leads.pace.unwrap_or(usual + differs),
                work: legs(work)?,
                later: later.map_or(Ok(vec![]), &legs)?,
                rest: legs(leads.rest.as_deref().unwrap_or(holy))?,
                seed: seed(&leads.who),
                stays,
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
