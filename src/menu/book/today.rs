//! What a day brings him: a plain list that whoever knows the village fills,
//! and how the page shows it. Nothing here asks the village for anything.
use super::{Picture, Sign};
use crate::{legend::kept, menu::PackRow, parish::money::written};

/// One day, as it is known when the page is opened.
#[derive(Clone, Debug, Default)]
pub struct Today {
    /// The hour now, and those at which the sun comes up and goes down.
    pub hour: f32,
    pub light: [f32; 2],
    /// "Tuesday the 5th of September", and why nobody works, if so.
    pub name: String,
    pub feast: Option<String>,
    /// In any order. The page has those with an hour by the sun, and the
    /// others after them.
    pub entries: Vec<Entry>,
    /// This day and those that follow, as many as are known. The strip has
    /// room for two weeks.
    pub days: Vec<Day>,
}

/// What kind of thing it is. The page marks each in its own way.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Matter {
    /// He has given his word.
    Promise,
    /// He has to pay it.
    Due,
    /// The work that he has taken on.
    Work,
    /// Somebody takes on a man for the day.
    Hire,
    /// Somebody has something to say to him.
    Word,
    /// It happens, whether he comes or not: mass, a market, a meal.
    #[default]
    Event,
}

/// One line of the day.
#[derive(Clone, Debug, Default)]
pub struct Entry {
    pub matter: Matter,
    /// From when to when, in hours. Without them it is the whole day.
    pub hours: Option<[f32; 2]>,
    /// "Carry for the reapers"
    pub what: String,
    /// "Alan Magotson, at the strips"
    pub with: String,
    /// What he gets for it or has to pay, in farthings, and what comes with
    /// it, such as "and food".
    pub sum: Option<u32>,
    pub more: String,
    /// The name of a picture or of one of the signs (assets/book/signs.json).
    /// One that nobody has drawn becomes a sack.
    pub picture: String,
    /// What else there is to know, at most two lines.
    pub notes: Vec<String>,
    /// It is over and settled, or he should have been there already.
    pub done: bool,
    pub late: bool,
}

/// One square of the strip.
#[derive(Clone, Debug, Default)]
pub struct Day {
    /// Monday is 0.
    pub weekday: usize,
    pub date: u8,
    /// Why nobody works, if so. The square is red then.
    pub feast: Option<String>,
    pub due: bool,
    pub work: bool,
    pub promise: bool,
}

/// How many days the strip has.
pub const DAYS: usize = 14;

/// The same as the page keeps it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Square {
    pub weekday: u8,
    pub date: u8,
    pub red: bool,
    pub due: bool,
    pub work: bool,
    pub promise: bool,
}

/// What stands over and below the list of a page that knows the day. The hours
/// are in minutes from midnight.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Heading {
    pub name: &'static str,
    pub feast: Option<&'static str>,
    pub now: u16,
    pub light: [u16; 2],
    pub days: [Option<Square>; DAYS],
    /// The hour and the picture of each line that has one.
    pub hours: [Option<(u16, Picture)>; 8],
}

fn minutes(hour: f32) -> u16 {
    (60. * hour.clamp(0., 24.)) as u16
}

/// "At nine", or by the sun if nobody could say the hour more exactly.
fn hour(hour: f32, light: [f32; 2]) -> String {
    const HOURS: [&str; 13] = [
        "midnight", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
        "eleven", "noon",
    ];
    let near = |mark: f32| (hour - mark).abs() < 0.35;
    if near(light[0]) {
        return "sunrise".into();
    } else if near(light[1]) {
        return "sunset".into();
    }
    let whole = hour.round() as usize % 24;
    HOURS[if whole > 12 { whole - 12 } else { whole }].into()
}

impl Entry {
    /// From when to when, as the page says it.
    fn when(&self, light: [f32; 2]) -> String {
        let Some([from, to]) = self.hours else {
            return String::new();
        };
        let [first, last] = [from, to].map(|it| hour(it, light));
        if (to - from).abs() < 0.2 || first == last {
            format!("At {first}")
        } else {
            format!("From {first} to {last}")
        }
    }

    fn picture(&self) -> Picture {
        let own = Sign::of(&self.picture);
        let matter = match self.matter {
            Matter::Promise => "promise",
            Matter::Due => "tally",
            Matter::Work | Matter::Hire => "anvil",
            Matter::Word => "man-hood",
            Matter::Event => "bell",
        };
        Picture::plain(own.or_else(|| Sign::of(matter)).unwrap_or_else(Sign::sack))
    }

    fn row(&self, light: [f32; 2]) -> PackRow {
        let when = self.when(light);
        let place = match (self.done, self.late, self.matter) {
            (true, ..) => "done",
            (_, true, Matter::Due) => "overdue",
            (_, true, _) => "late",
            (.., Matter::Promise) => "promised",
            (.., Matter::Due) => "due",
            (.., Matter::Work) => "your work",
            (.., Matter::Hire) => "for hire",
            (.., Matter::Word) => "waits for you",
            _ => "",
        };
        let mut pay = self.sum.map(written).unwrap_or_default();
        if !self.more.is_empty() {
            pay = format!("{pay} {}", self.more);
        }
        let mut notes = self.notes.iter().map(|note| kept(note.clone()));
        PackRow {
            name: kept(self.what.clone()),
            place,
            amount: kept(pay.trim().into()),
            notes: [
                kept(when),
                notes.next().unwrap_or_default(),
                notes.next().unwrap_or_default(),
            ],
            with: kept(self.with.clone()),
            picture: self.picture(),
            coins: self.sum,
            done: self.done,
            ..PackRow::default()
        }
    }
}

impl Today {
    /// Those with an hour come first, by the sun.
    fn sorted(&self) -> Vec<&Entry> {
        let mut all: Vec<_> = self.entries.iter().collect();
        let begins = |it: &Entry| it.hours.map_or(99., |[from, _]| from);
        all.sort_by(|a, b| (a.done.cmp(&b.done)).then(begins(a).total_cmp(&begins(b))));
        all
    }

    /// The lines of the list.
    pub fn rows(&self) -> Vec<PackRow> {
        (self.sorted().into_iter())
            .map(|it| it.row(self.light))
            .collect()
    }

    /// What the page has besides them.
    pub fn heading(&self) -> Heading {
        let mut days = [None; DAYS];
        for (slot, day) in days.iter_mut().zip(&self.days) {
            *slot = Some(Square {
                weekday: day.weekday as u8,
                date: day.date,
                red: day.feast.is_some(),
                due: day.due,
                work: day.work,
                promise: day.promise,
            });
        }
        let mut hours = [None; 8];
        let there = self.sorted().into_iter().filter(|it| !it.done);
        let there = there.filter_map(|it| Some((minutes(it.hours?[0]), it.picture())));
        for (slot, it) in hours.iter_mut().zip(there) {
            *slot = Some(it);
        }
        Heading {
            name: kept(self.name.clone()),
            feast: self.feast.clone().map(kept),
            now: minutes(self.hour),
            light: self.light.map(minutes),
            days,
            hours,
        }
    }
}
