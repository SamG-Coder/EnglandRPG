//! Four days in September 1368. The smith has his sword and wants more for it
//! than he gave. He earns the price with the reapers. Each morning he takes
//! one load of dough to the oven himself, and the rest of the day passes in
//! the dark. Days, wages and prices are those of docs/story/work.md. Nothing
//! here knows the scene. It is told what is done and says what comes next.
use crate::weather::Weather;

/// Seconds that the picture takes to go dark or to come back, that a line
/// stays, and that it takes to come and to go.
const FADE: f32 = 0.9;
const LINE: f32 = 4.;
const BREATH: f32 = 0.4;
/// Seconds that a reminder stays.
const REMIND: f32 = 6.;
/// Metres within which the smith speaks to him, and takes his money, and
/// within which a neighbour does.
const SPEAK: f32 = 2.4;
const PAY: f32 = 1.6;
const HAIL: f32 = 3.4;

struct Day {
    weather: Weather,
    /// Both leaves of the gate are shut, as he left them.
    shut: bool,
    /// What stands on the dark picture before it.
    before: &'static [&'static str],
    /// What the smith says while the purse is too light.
    refusal: &'static str,
}

const DAYS: [Day; 4] = [
    Day {
        weather: Weather::Fair,
        shut: false,
        before: &[
            "Tuesday the fifth of September 1368.",
            "The smith gave you tenpence for your sword. Your mother has the money.",
            "He wants fourteen for it now. You have ninepence.",
            "Walter pays his reapers fourpence and food.",
            "You carry for them, and that is twopence and food.",
        ],
        refusal: "He wants fourteen pence for your sword. You have ninepence.",
    },
    Day {
        weather: Weather::Overcast,
        shut: true,
        before: &[
            "You carry bread and ale up to the strips until sunset.",
            "Twopence. You have elevenpence.",
            "Wednesday.",
        ],
        refusal: "He wants fourteen pence for your sword. You have elevenpence.",
    },
    Day {
        weather: Weather::Clearing,
        shut: true,
        before: &[
            "Twopence. You have thirteen pence.",
            "Thursday. It rained all night.",
        ],
        refusal: "He wants fourteen pence for your sword. You have thirteen.",
    },
    Day {
        weather: Weather::Fair,
        shut: true,
        before: &[
            "Twopence. You have fifteen pence.",
            "Friday, Our Lady's birthday. Nobody works.",
        ],
        refusal: "",
    },
];
const FRIDAY: usize = DAYS.len() - 1;
/// What Alan Magotson and Richard Dobson the grave say on each day, and once
/// he has his sword. He came home on Monday without his brother.
pub const WORDS: [[&str; DAYS.len() + 1]; 2] = [
    [
        "Alan Magotson looks past you. He thought Adam was coming behind.",
        "Alan says that Nicholas let him hold your sword.",
        "It is too wet to reap before noon. Alan is waiting for Walter.",
        "Alan has come to see whether you really pay fourteen pence.",
        "Alan says that it looked longer when Nicholas had it.",
    ],
    [
        "Richard Dobson wants both leaves of your gate shut when you go back.",
        "Richard asks whether Hull is as big as they say.",
        "Richard has counted the sheaves that got wet. He counts them again.",
        "Richard is on his way to Mass. He asks after your mother.",
        "Richard says that you cannot take it into the church.",
    ],
];
const SOLD: &[&str] = &[
    "You have your sword and a penny. The penny is for today's food.",
    "You have no scabbard. Go straight home.",
];
const HOME: &[&str] = &["Your mother asks what it cost.", "R   Begin the week again"];

#[derive(Clone, Copy, Debug, PartialEq)]
enum Phase {
    /// The picture goes dark.
    Dusk(f32),
    /// Lines in the dark: which one, and how long it has stood there.
    Night(usize, f32),
    Dawn(f32),
    Day,
}

/// Where Friday has got to.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Trade {
    None,
    Paid,
    Home,
}

/// What has been done, as the scene shows it.
#[derive(Clone, Copy, Default)]
pub struct Seen {
    /// The load stands at the oven, and both leaves of the gate are shut.
    pub delivered: bool,
    pub shut: bool,
    /// Metres between him and the smith.
    pub smith: Option<f32>,
    /// Which neighbour is nearest, and how near.
    pub neighbour: Option<(usize, f32)>,
    /// He stands at his mother's door.
    pub home: bool,
}

impl Seen {
    fn at_the_smiths(self) -> bool {
        self.smith.is_some_and(|far| far < PAY)
    }

    /// The smith has him before him.
    fn at_his_word(self) -> bool {
        self.smith.is_some_and(|far| far < SPEAK)
    }

    /// Which neighbour he can hear.
    fn hailed(self) -> Option<usize> {
        let (who, far) = self.neighbour?;
        (far < HAIL).then_some(who)
    }

    /// Somebody has something to say to him.
    pub fn spoken_to(self) -> bool {
        self.at_his_word() || self.hailed().is_some()
    }
}

/// What has to be set up while the picture is dark.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Change {
    /// A new day begins beside the table.
    Morning,
    /// The sword goes from the smith's hand to his.
    Sword,
}

pub struct Week {
    day: usize,
    phase: Phase,
    trade: Trade,
    /// The dark has come and the scene has not been set for what follows.
    due: Option<Change>,
    /// Seconds since the load came to the oven.
    since: f32,
}

fn smooth(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Week {
    /// It begins in the dark.
    pub fn new() -> Self {
        Self {
            day: 0,
            phase: Phase::Night(0, 0.),
            trade: Trade::None,
            due: Some(Change::Morning),
            since: 0.,
        }
    }

    /// From this day on, for somebody who only wants to see that one.
    pub fn from(day: usize) -> Self {
        Self {
            day: day.min(FRIDAY),
            ..Self::new()
        }
    }

    /// This day once more, or the whole week when it is over.
    pub fn again(&mut self) {
        *self = if self.trade == Trade::Home {
            Self::new()
        } else {
            Self {
                day: self.day,
                phase: Phase::Dawn(0.),
                trade: Trade::None,
                due: Some(Change::Morning),
                since: 0.,
            }
        };
    }

    fn lines(&self) -> &'static [&'static str] {
        match self.trade {
            Trade::None => DAYS[self.day].before,
            Trade::Paid => SOLD,
            Trade::Home => HOME,
        }
    }

    pub fn weather(&self) -> Weather {
        DAYS[self.day].weather
    }

    pub fn gate_shut(&self) -> bool {
        DAYS[self.day].shut
    }

    /// The day and whether he has his sword back, while it is light.
    pub fn part(&self) -> Option<(usize, bool)> {
        (self.phase == Phase::Day).then_some((self.day, self.armed()[0]))
    }

    /// The last line has come, and it stays.
    pub fn over(&self) -> bool {
        self.trade == Trade::Home
            && matches!(self.phase, Phase::Night(k, t) if k + 1 == HOME.len() && t >= LINE)
    }

    /// Which of the four days it is, or will be when the picture comes back.
    pub fn day(&self) -> usize {
        self.day
    }

    /// Nobody carries on a feast day.
    pub fn works(&self) -> bool {
        self.day < FRIDAY
    }

    /// Who has a sword, he and the smith.
    pub fn armed(&self) -> [bool; 2] {
        let his = self.trade != Trade::None;
        [his, !his]
    }

    /// The world stands still and nobody sees it.
    pub fn still(&self) -> bool {
        matches!(self.phase, Phase::Night(..))
    }

    /// How dark the picture is, up to one.
    pub fn dark(&self) -> f32 {
        match self.phase {
            Phase::Dusk(t) => smooth(t / FADE),
            Phase::Night(..) => 1.,
            Phase::Dawn(t) => 1. - smooth(t / FADE),
            Phase::Day => 0.,
        }
    }

    /// The line in the dark, and how clearly it stands there.
    pub fn line(&self) -> Option<(&'static str, f32)> {
        let Phase::Night(k, t) = self.phase else {
            return None;
        };
        let stays = self.trade == Trade::Home && k + 1 == HOME.len();
        let out = if stays { 1. } else { (LINE - t) / BREATH };
        Some((self.lines()[k], smooth((t / BREATH).min(out))))
    }

    /// What there is to say beside what the load and the gate say.
    pub fn hint(&self, seen: Seen) -> &'static str {
        if self.phase != Phase::Day {
            return "";
        }
        if self.trade == Trade::None && seen.at_his_word() {
            return if self.works() {
                DAYS[self.day].refusal
            } else if seen.at_the_smiths() {
                "X   Give the smith fourteen pence"
            } else {
                ""
            };
        }
        if let Some(words) = seen.hailed().and_then(|who| WORDS.get(who)) {
            let sold = self.trade != Trade::None;
            return words[if sold { DAYS.len() } else { self.day }];
        }
        if self.works() && seen.delivered && !seen.shut && self.since < REMIND {
            return "Go back and shut the gate";
        }
        ""
    }

    /// He presses the key for whatever is before him. False if that is not a
    /// matter for the week.
    pub fn press(&mut self, seen: Seen) -> bool {
        match self.phase {
            Phase::Night(k, t) => {
                self.phase = Phase::Night(k, t.max(LINE - BREATH));
                true
            }
            Phase::Dusk(_) => true,
            Phase::Day if seen.at_the_smiths() && !self.works() && self.trade == Trade::None => {
                self.trade = Trade::Paid;
                self.phase = Phase::Dusk(0.);
                true
            }
            _ => false,
        }
    }

    /// Go on by `dt` seconds. What it returns has to be set up at once.
    pub fn advance(&mut self, dt: f32, seen: Seen) -> Option<Change> {
        self.since = if seen.delivered { self.since + dt } else { 0. };
        self.phase = match self.phase {
            Phase::Dusk(t) if t + dt < FADE => Phase::Dusk(t + dt),
            Phase::Dusk(_) => {
                self.due = match self.trade {
                    Trade::None => {
                        self.day += 1;
                        Some(Change::Morning)
                    }
                    Trade::Paid => Some(Change::Sword),
                    Trade::Home => None,
                };
                Phase::Night(0, 0.)
            }
            Phase::Night(k, t) => {
                let last = k + 1 == self.lines().len();
                if self.trade == Trade::Home && last {
                    // It stays until he begins again.
                    Phase::Night(k, (t + dt).min(LINE))
                } else if t + dt < LINE {
                    Phase::Night(k, t + dt)
                } else if last {
                    Phase::Dawn(0.)
                } else {
                    Phase::Night(k + 1, 0.)
                }
            }
            Phase::Dawn(t) if t + dt < FADE => Phase::Dawn(t + dt),
            Phase::Dawn(_) => Phase::Day,
            Phase::Day if self.works() && seen.delivered && seen.shut => Phase::Dusk(0.),
            Phase::Day if self.trade == Trade::Paid && seen.home => {
                self.trade = Trade::Home;
                Phase::Dusk(0.)
            }
            Phase::Day => Phase::Day,
        };
        self.due.take()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;

    /// What he owns on the first morning, what a day brings, what the smith
    /// asks and what the last day's food costs, in farthings.
    const PURSE: u32 = 36;
    const WAGE: u32 = 8;
    const PRICE: u32 = 56;
    const FOOD: u32 = 4;

    fn story() -> Value {
        serde_json::from_str(include_str!("../assets/story/work.json")).unwrap()
    }

    /// What he owns now.
    fn purse(week: &Week) -> u32 {
        let earned = PURSE + WAGE * week.day as u32;
        match week.trade {
            Trade::None => earned,
            Trade::Paid => earned - PRICE,
            Trade::Home => earned - PRICE - FOOD,
        }
    }

    /// Farthings as the lines say them.
    fn said(farthings: u32) -> &'static str {
        match farthings {
            4 => "a penny",
            36 => "ninepence",
            44 => "elevenpence",
            52 => "thirteen",
            60 => "fifteen pence",
            other => panic!("nobody says {other}"),
        }
    }

    #[test]
    fn days_and_prices_are_those_of_the_story() {
        let slice = &story()["first_slice"];
        assert_eq!(slice["purse_farthings"], PURSE);
        assert_eq!(slice["price_farthings"], PRICE);
        let jobs = story()["jobs"].clone();
        let mut jobs = jobs.as_array().unwrap().iter();
        let job = jobs.find(|job| job["id"] == slice["job"]).unwrap();
        assert_eq!(job["pay_farthings"], WAGE);
        let days = slice["days"].as_array().unwrap();
        assert_eq!(days.len(), FRIDAY);
        for (told, day) in days.iter().zip(&DAYS) {
            assert_eq!(told[1], serde_json::to_value(day.weather).unwrap());
        }
        assert_eq!(slice["handover"], "1368-09-08");
        // On Thursday evening he has it together, and not a day sooner.
        let after = |days: u32| PURSE + WAGE * days;
        assert!(after(2) < PRICE && after(3) >= PRICE);
    }

    #[test]
    fn every_line_names_what_is_in_the_purse() {
        let mut week = Week::new();
        for (i, day) in DAYS.iter().enumerate() {
            week.day = i;
            let purse = said(purse(&week));
            assert!(day.before.iter().any(|l| l.contains(purse)), "{i}: {purse}");
            assert!(i == FRIDAY || day.refusal.contains(purse), "{i}: {purse}");
        }
        week.trade = Trade::Paid;
        assert!(SOLD[0].contains(said(purse(&week))));
        week.trade = Trade::Home;
        assert_eq!(purse(&week), 0);
    }

    /// Played by somebody who does everything a while after he can.
    #[test]
    fn four_days_end_at_his_mothers_door() {
        const DT: f32 = 1. / 60.;
        let mut week = Week::new();
        let mut changes = vec![];
        let mut said = vec![];
        let mut heard = [false; DAYS.len() + 1];
        let mut seconds = 0.;
        let mut day = 0.;
        while week.trade != Trade::Home || !week.still() {
            seconds += DT;
            assert!(seconds < 200., "the week never ends");
            day = if week.phase == Phase::Day {
                day + DT
            } else {
                0.
            };
            let seen = Seen {
                delivered: week.works() && day > 3.,
                shut: week.gate_shut() && day < 1. || week.works() && day > 5.,
                smith: (!week.works() && day > 2.).then_some(1.2),
                neighbour: (0.5..1.).contains(&day).then_some((1, 1.8)),
                home: week.armed()[0] && day > 4.,
            };
            if seen.neighbour.is_some() {
                let part = week.day() + usize::from(week.armed()[0]);
                assert_eq!(week.hint(seen), WORDS[1][part]);
                heard[part] = true;
            }
            if seen.smith.is_some() && week.trade == Trade::None {
                assert!(week.hint(seen).starts_with("X   Give the smith"));
                assert!(week.press(seen));
            }
            let before = (week.dark(), week.still());
            changes.extend(week.advance(DT, seen));
            assert!((week.dark() - before.0).abs() < 0.05, "the light jumps");
            if let Some((line, _)) = week.line()
                && said.last() != Some(&line)
            {
                said.push(line);
            }
        }
        let mornings = [Change::Morning; 4];
        assert_eq!(changes, [&mornings[..], &[Change::Sword]].concat());
        let all = DAYS.iter().flat_map(|d| d.before).chain(SOLD);
        let all: Vec<_> = all.chain([&HOME[0]]).copied().collect();
        assert_eq!(said, all);
        assert_eq!(heard, [true; DAYS.len() + 1]);
        println!("{seconds:.0} s with next to nothing to do");
    }

    #[test]
    fn a_key_hurries_the_lines_and_a_day_can_be_begun_again() {
        let mut week = Week::new();
        assert_eq!(week.advance(0., Seen::default()), Some(Change::Morning));
        let mut steps = 0;
        while week.still() {
            assert!(week.press(Seen::default()));
            week.advance(0.1, Seen::default());
            steps += 1;
            assert!(steps < 40);
        }
        for _ in 0..20 {
            week.advance(0.1, Seen::default());
        }
        assert_eq!(week.phase, Phase::Day);
        assert!(!week.press(Seen::default()), "the key belongs to the scene");
        week.day = FRIDAY;
        week.trade = Trade::Paid;
        week.again();
        assert_eq!((week.day, week.armed()), (FRIDAY, [false, true]));
        assert_eq!(week.dark(), 1.);
        week.trade = Trade::Home;
        week.again();
        assert_eq!((week.day, week.still()), (0, true));
    }
}
