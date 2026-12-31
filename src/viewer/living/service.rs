//! A trade that he takes up and gives up. The page has every one of them, or
//! his own with what is left to do today. Whoever wants one goes to the master,
//! hears what he offers, and takes it with X. The rules are those of
//! `parish::calling`.
use super::*;
use crate::{
    menu::{PackRow, Picture},
    parish::{Calling, Moment, Never, PEOPLE, Task, Wage, money::written},
};
use legend::kept;

/// He speaks with a master who is so near, in metres.
const NEAR: f32 = 4.;
/// For so many seconds of the village the master waits for his answer.
const WAITS: f64 = 24. * hours::PACE;

/// One row of the page.
#[derive(Clone, Copy)]
enum Line {
    Trade(&'static Calling),
    Task(&'static Task),
}

fn master(calling: &Calling) -> &'static parish::Somebody {
    PEOPLE.get(&calling.master).expect("a master with a name")
}

/// The days of a week.
pub(super) const DAYS: [&str; 7] = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
];

/// The day of `then`, as one says it now.
fn day(then: Moment, now: Moment) -> String {
    match then.day_number() - now.day_number() {
        0 => "today".into(),
        1 => "tomorrow".into(),
        2..7 => format!("on {}", DAYS[then.weekday()]),
        _ => format!("on {}", then.day_name()),
    }
}

/// Why a master does not take him, in one line.
fn never(why: Never, he: &str) -> String {
    match why {
        Never::Dead => format!("{he} is dead."),
        Never::Wronged => format!("{he} does not want you after what you did."),
        Never::Lost(1) => format!("{he} does not take you back before tomorrow."),
        Never::Lost(days) => format!("{he} does not take you back for another {days} days."),
        Never::Season => "There is no such work at this time of the year.".into(),
    }
}

impl Living {
    /// Whether the master is near and listens.
    fn hears(&self, calling: &Calling) -> bool {
        let who = calling.master.as_str();
        let at = self.parish.folk.get(who).filter(|_| self.parish.awake(who));
        let eye = self.systems.pack.stands.map(|(eye, _)| eye.truncate());
        at.zip(eye)
            .is_some_and(|(it, eye)| Vec2::from(it.at).distance(eye) < NEAR)
    }

    fn lines(&self) -> Vec<Line> {
        let own = self.parish.follows();
        let day = own.filter(|_| self.parish.on_duty().is_ok() || self.parish.service.paid);
        let tasks = day.into_iter().flat_map(|it| &it.tasks).map(Line::Task);
        let is_own = |it: &&Calling| own.is_some_and(|own| own.id == it.id);
        let others = Calling::all().iter().filter(|it| !is_own(it));
        (own.into_iter().map(Line::Trade))
            .chain(tasks)
            .chain(others.map(Line::Trade))
            .collect()
    }

    /// What the page shows of all that.
    pub(super) fn trades(&self) -> Vec<PackRow> {
        let row = |line| match line {
            Line::Trade(calling) => self.trade(calling),
            Line::Task(task) => {
                let done = self.parish.done(&task.id);
                PackRow {
                    name: &task.line,
                    place: if done >= task.times { "done" } else { "" },
                    amount: kept(format!("{done} of {}", task.times)),
                    notes: [&task.how, "", ""],
                    picture: Picture::named(&task.id),
                    done: done >= task.times,
                    ..PackRow::default()
                }
            }
        };
        self.lines().into_iter().map(row).collect()
    }

    /// One trade, and what he can do about it here.
    pub(super) fn trade(&self, calling: &'static Calling) -> PackRow {
        let (parish, master) = (&self.parish, master(calling));
        let own = parish.follows().is_some_and(|it| it.id == calling.id);
        let rank = &calling.ranks[parish.rank(calling)];
        let pay = parish.pay(calling, rank);
        let near = self.hears(calling);
        let [first, second] = if own {
            let when = match (parish.on_duty(), parish.next_duty()) {
                (Ok(_), _) => format!("{} needs you now.", master.he()),
                (Err(_), Some(then)) => {
                    let day = day(then, parish.now);
                    format!("{} expects you {day} {}.", master.he(), calling.begins)
                }
                (Err(_), None) => never(Never::Season, master.he()),
            };
            let does = if near {
                "X   Leave his service".into()
            } else {
                format!("Go to {} if you want to leave him.", master.him())
            };
            [when, does]
        } else {
            let does = match parish.refuses(calling) {
                Some(why) => never(why, master.he()),
                None if near => format!("X   Ask {} for it", master.him()),
                None => format!("Go to {} and ask for it.", master.him()),
            };
            [calling.does.clone(), does]
        };
        PackRow {
            name: &calling.name,
            place: if own { &rank.name } else { "" },
            amount: kept(written(pay)),
            notes: [
                kept(format!(
                    "{} a {} with {}, {}.",
                    written(pay),
                    if calling.by_night() { "night" } else { "day" },
                    master.name,
                    calling.at
                )),
                kept(first),
                kept(second),
            ],
            picture: Picture::named(&calling.id),
            coins: Some(pay),
            ..PackRow::default()
        }
    }

    /// He chooses a row of that page. True if the page closes, for then
    /// somebody has something to say.
    pub(super) fn choose_trade(&mut self, row: usize) -> bool {
        match self.lines().get(row) {
            Some(&Line::Trade(calling)) => self.ask_for(calling),
            _ => false,
        }
    }

    pub(super) fn ask_for(&mut self, calling: &'static Calling) -> bool {
        if !self.hears(calling) {
            return false;
        }
        let parish = &mut self.parish;
        if parish.follows().is_some_and(|it| it.id == calling.id) {
            let wage = parish.quits();
            let lasts = self.tells(calling, "leaves");
            self.systems.service.later = wage.map(|it| (it, lasts));
            return true;
        }
        let line = match parish.refuses(calling) {
            None => "terms",
            Some(Never::Wronged) => "wronged",
            Some(Never::Lost(_)) => "lost",
            Some(Never::Dead | Never::Season) => return false,
        };
        if line == "terms" {
            parish.offered = Some((calling.id.clone(), parish.now));
        }
        self.tells(calling, line);
        true
    }

    /// The master says this, and turns to him.
    fn tells(&mut self, calling: &Calling, what: &str) -> f32 {
        let line = format!("{}: {}", master(calling).known(), calling.says(what));
        let lasts = LINE + LETTER * line.chars().count() as f32;
        if let Some((eye, _)) = self.systems.pack.stands {
            let seconds = f64::from(lasts) * hours::PACE;
            self.parish.call(&calling.master, eye.truncate(), seconds);
        }
        self.cue = Some((kept(line), lasts));
        lasts
    }
}

/// Somebody has told him what he offers, and waits for his answer.
#[derive(Default)]
pub(super) struct Service {
    /// The money that he gets when the line before that is over.
    later: Option<(Wage, f32)>,
}

impl Service {
    fn offered(now: &Now) -> Option<&'static Calling> {
        let (id, then) = now.parish.offered.as_ref()?;
        let calling = Calling::of(id)?;
        let at = now.parish.folk.get(&calling.master)?.at;
        let near = Vec2::from(at).distance(now.view.eye.truncate()) < NEAR;
        (near && now.parish.now.since(*then) < WAITS).then_some(calling)
    }
}

impl System for Service {
    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let free = now.at_peace() && now.parish.asked.is_none();
        let Some(calling) = Self::offered(now).filter(|_| free) else {
            return vec![];
        };
        // Wherever he looks.
        vec![Offer {
            at: now.view.eye + 0.02 * now.view.forward,
            reach: 1.,
            line: kept(format!("Take service with {}", master(calling).known())),
            id: 0,
        }]
    }

    fn take(&mut self, _id: usize, now: &mut Now) -> Result<()> {
        let calling = Self::offered(now);
        now.parish.offered = None;
        if let Some(calling) = calling
            && let Some(today) = now.parish.serve(calling)
        {
            let what = if today { "takes" } else { "tomorrow" };
            if today {
                now.parish.greeted = Some(now.parish.now.day_number());
            }
            now.tell(&calling.master, calling.says(what));
        }
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        if now.parish.offered.is_some() && Self::offered(now).is_none() {
            now.parish.offered = None;
        }
        if let Some((_, left)) = &mut self.later {
            *left -= now.dt;
        }
        if let Some((wage, _)) = self.later.take_if(|(_, left)| *left <= 0.) {
            now.say(trade::paid(&wage, "for what you did"));
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        menu::{PackView, Shelf, width},
        parish::{Act, Date},
    };

    /// He stands before a master at this hour of a day of September.
    fn before(calling: &Calling, day: i64, hour: f64) -> Living {
        let men = ["william".to_owned(), calling.master.clone()];
        let mut it = Living::new(men.into(), &["short-linen".into()], None).unwrap();
        let (year, month) = (1368, 9);
        it.parish.now = Moment::at(Date { year, month, day }, hour);
        let him = parish::Person {
            at: [1., 0.],
            faces: [-1., 0.],
            place: String::new(),
            does: Some(Act::Work),
            called: None,
        };
        it.parish.folk.insert(calling.master.clone(), him);
        it.systems.pack.stands = Some((Vec3::Z * 1.6, 0.));
        it
    }

    fn rows(it: &Living) -> Vec<PackRow> {
        let view = PackView {
            shelf: Shelf::Service,
            first: 0,
        };
        it.stock(view, None).rows.into_iter().flatten().collect()
    }

    #[test]
    fn he_asks_a_master_hears_what_he_offers_and_leaves_him_again() {
        for calling in Calling::all() {
            let hour = calling.hours()[0] + 0.5;
            // The tithe is carted later than the first corn is cut.
            let open = |day: &i64| {
                before(calling, *day, hour)
                    .parish
                    .refuses(calling)
                    .is_none()
            };
            let day = (5..20).find(open).expect("a day for it");
            let mut it = before(calling, day, hour);
            let at = |it: &Living| {
                (rows(it).iter())
                    .position(|r| r.name == calling.name)
                    .unwrap()
            };
            let row = at(&it);
            assert!(rows(&it)[row].notes[2].starts_with("X   Ask "));
            assert!(it.choose_trade(row));
            let name = master(calling).known();
            assert_eq!(
                it.cue.unwrap().0,
                format!("{name}: {}", calling.says("terms"))
            );
            // It is only an offer.
            assert!(it.parish.follows().is_none());
            assert_eq!(it.parish.offered.take().unwrap().0, calling.id);
            assert_eq!(it.parish.serve(calling), Some(true));
            let all = rows(&it);
            assert_eq!(
                (all[0].name, all[0].place),
                (&*calling.name, &*calling.ranks[0].name)
            );
            let tasks = &all[1..=calling.tasks.len()];
            assert!(
                tasks.iter().all(|it| it.amount.starts_with("0 of ")),
                "{tasks:?}"
            );
            assert!(!it.choose_trade(1), "a task is not done on the page");
            it.parish.did_task(&calling.tasks[0].id);
            assert!(it.choose_trade(0) && it.parish.follows().is_none());
            assert!(it.systems.service.later.is_some());
            // Nobody hears him from far away.
            it.systems.pack.stands = Some((Vec3::new(-9., 0., 1.6), 0.));
            assert!(!it.choose_trade(row) && it.parish.offered.is_none());
            assert!(rows(&it)[row].notes[2].starts_with("Go to "));
        }
    }

    #[test]
    fn every_line_about_a_trade_fits() {
        let Some(_) = width("", 17.) else {
            return;
        };
        let fits = |text: &str, size, most| {
            let wide = width(text, size).unwrap();
            assert!(wide < most, "{text:?} is {wide} wide");
        };
        for calling in Calling::all() {
            for (day, hour) in [(5, 0.), (5, 9.), (7, 21.), (10, 9.), (16, 12.)] {
                for (near, serves, days) in [(true, false, 0), (true, true, 3), (false, true, 20)] {
                    let mut it = before(calling, day, hour);
                    if serves {
                        it.parish.serve(calling);
                        it.parish.service.days.insert(calling.id.clone(), days);
                    }
                    if !near {
                        it.systems.pack.stands = None;
                    }
                    for row in rows(&it) {
                        row.notes.iter().for_each(|note| fits(note, 17., 482.));
                        let [name, place] = [(row.name, 18.), (row.place, 16.)]
                            .map(|(text, size)| width(text, size).unwrap());
                        let amount = width(row.amount, 17.).unwrap();
                        assert!(name + place < 392. && amount < 74., "{row:?}");
                    }
                }
            }
            let he = master(calling).he();
            let why = [
                Never::Dead,
                Never::Wronged,
                Never::Lost(1),
                Never::Lost(7),
                Never::Season,
            ];
            why.iter().for_each(|it| fits(&never(*it, he), 17., 482.));
        }
    }

    #[test]
    fn a_day_has_the_name_that_one_gives_it() {
        let now = Moment::at(
            Date {
                year: 1368,
                month: 9,
                day: 5,
            },
            18.,
        );
        let names =
            [0.5, 13., 40., 24. * 6. + 1., 24. * 8.].map(|h| day(now.after(3600. * h), now));
        let far = "on Wednesday the 13th of September";
        assert_eq!(
            names,
            ["today", "tomorrow", "on Thursday", "on Monday", far]
        );
    }
}
