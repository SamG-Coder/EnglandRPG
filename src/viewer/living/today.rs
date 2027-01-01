//! What waits for him today, for the page of the day (`menu::book::Today`): his
//! work, who takes on a man, what he owes, and whoever wants to speak with him.
//! Whatever else the village knows about a day belongs into this list too.
use super::*;
use crate::{
    menu::book::{Day, Entry, Matter, Today},
    parish::{DAY, DOUGH, House, Job, PEOPLE, REAPERS, goals, traders},
};

/// The strip shows so many days.
const DAYS: i64 = 14;

fn known(who: &str) -> String {
    PEOPLE
        .get(who)
        .map_or_else(String::new, |it| it.name.clone())
}

impl Living {
    /// The day as it is now.
    pub(super) fn today(&self) -> Today {
        let parish = &self.parish;
        let now = parish.now;
        let feast = |at: parish::Moment| at.rest_day().map(str::to_owned);
        let owed = parish.owed();
        let first = parish::Moment::at(now.date(), 12.);
        let days = (0..DAYS).map(|k| {
            let day = first.after(k as f64 * DAY);
            let feast = feast(day);
            let serves = parish.follows();
            let due = |it: &parish::Debt| it.due.after(-1.).day_number() == day.day_number();
            Day {
                weekday: day.weekday(),
                date: day.date().day as u8,
                due: owed.iter().any(|(_, it)| due(it)),
                work: serves.is_some_and(|it| feast.is_none() || it.by_night()),
                promise: false,
                feast,
            }
        });
        let mut entries: Vec<_> = self.duty().into_iter().collect();
        entries.extend(self.hires());
        entries.extend(self.waits());
        entries.extend(self.promises());
        entries.extend(self.due());
        Today {
            hour: now.hour() as f32,
            light: parish.place.daylight(now).map(|hour| hour as f32),
            name: now.day_name(),
            feast: feast(now),
            entries,
            days: days.collect(),
        }
    }

    /// The trade that he follows, if its day is today.
    fn duty(&self) -> Option<Entry> {
        let parish = &self.parish;
        let own = parish.follows()?;
        let today = parish.on_duty().is_ok();
        let paid = parish.service.paid;
        let next = parish.next_duty()?;
        let begins = next.day_number() == parish.now.day_number();
        (today || paid || begins).then(|| {
            let hours = own.hours().map(|hour| hour as f32);
            let task = parish.next_task().filter(|_| today);
            let task = task.map(|it| format!("Next: {}.", pack::low(&it.line)));
            Entry {
                matter: Matter::Work,
                hours: Some(hours),
                what: own.name.clone(),
                with: format!("{}, {}", known(&own.master), own.at),
                sum: Some(parish.pay(own, &own.ranks[parish.rank(own)])),
                picture: own.id.clone(),
                notes: task.into_iter().collect(),
                done: paid,
                late: today && f64::from(hours[0]) + 0.5 < parish.now.hour() && !own.by_night(),
                ..Entry::default()
            }
        })
    }

    /// Whoever takes on a man for the day.
    fn hires(&self) -> Vec<Entry> {
        let parish = &self.parish;
        let asks = |house: &'static House| {
            let job = house.work.as_deref().and_then(Job::of)?;
            let serves = parish::Calling::under(house.seller());
            let own = serves.zip(parish.follows());
            (own.is_none_or(|(a, b)| a.id != b.id)).then_some((job, "Work for the day"))
        };
        let carries = [
            (DOUGH, "Dough to the oven"),
            (REAPERS, "Carry for the reapers"),
        ];
        let carries = carries
            .into_iter()
            .filter_map(|(id, what)| Some((Job::of(id)?, what)));
        (traders().filter_map(asks).chain(carries))
            .filter(|(job, _)| parish.hires(job).is_ok())
            .map(|(job, what)| Entry {
                matter: Matter::Hire,
                hours: Some(job.hours.map(|hour| hour as f32)),
                what: what.into(),
                with: known(&job.who),
                sum: Some(parish.pay_for(job)),
                more: if job.food { "and food" } else { "" }.into(),
                picture: job.id.clone(),
                ..Entry::default()
            })
            .collect()
    }

    /// Those who want to speak with him, and what he has promised.
    fn waits(&self) -> impl Iterator<Item = Entry> {
        use goals::{Aim, Kind};
        let all = self.parish.goals().into_iter();
        // What he has promised stands there with what it needs (`promises`).
        let own = |kind| !matches!(kind, Kind::Work | Kind::Law | Kind::Home);
        all.filter(move |it| it.id.is_some() && own(it.kind))
            .map(|it| {
                let (who, picture) = match &it.aim {
                    Aim::Who(id) => (known(id), pack::face_name(id)),
                    Aim::At(_) => (String::new(), "promise"),
                };
                let speaks = who.starts_with(&it.name);
                Entry {
                    matter: if speaks {
                        Matter::Word
                    } else {
                        Matter::Promise
                    },
                    what: if speaks {
                        format!("Speak with {}", it.name)
                    } else {
                        it.name
                    },
                    with: if speaks { String::new() } else { who },
                    picture: picture.into(),
                    ..Entry::default()
                }
            })
    }

    /// What he has told people that he would do, and what they say to it.
    fn promises(&self) -> impl Iterator<Item = Entry> {
        self.parish.promised().into_iter().map(|it| Entry {
            matter: Matter::Promise,
            what: it.what,
            with: it.who,
            sum: Some(it.farthings).filter(|sum| *sum > 0),
            picture: it.picture,
            notes: vec![it.says],
            ..Entry::default()
        })
    }

    /// What has to be paid by tonight, or should have been before.
    fn due(&self) -> impl Iterator<Item = Entry> {
        let now = self.parish.now;
        let all = self.parish.owed().into_iter();
        let today = all.filter(move |(_, it)| it.due.day_number() <= now.day_number() + 1);
        today.map(move |(_, it)| Entry {
            matter: Matter::Due,
            what: format!("Pay {}", known(&it.to)),
            with: String::new(),
            sum: Some(it.sum),
            picture: "tally".into(),
            late: it.due <= now,
            ..Entry::default()
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        menu::{PackView, Shelf},
        parish::{Date, Moment},
    };

    fn page(it: &Living) -> crate::menu::Stock {
        let shelf = Shelf::Today;
        it.stock(PackView { shelf, first: 0 }, None)
    }

    #[test]
    fn what_he_has_promised_stands_there_with_what_they_say_to_it() {
        let mut it = Living::new(vec!["william".into()], &[], None).unwrap();
        for (id, who) in [
            ("faggots", "maud"),
            ("yard", "alice-hudson"),
            ("ash", "ralph-webster"),
        ] {
            let new = parish::favour::Promise {
                who: who.into(),
                since: it.parish.now,
                step: 0,
                done: 0,
                ways: vec![],
            };
            it.parish.favours.taken.insert(id.into(), new);
        }
        let all = it.today().entries;
        for name in [
            "Bring Maud 2 faggots",
            "Sweep the yard",
            "Speak with Walter",
        ] {
            let own = |it: &&Entry| it.matter == Matter::Promise && it.what == name;
            let entry = all.iter().find(own);
            let entry = entry.unwrap_or_else(|| panic!("{name}: {all:?}"));
            assert!(crate::menu::book::Sign::of(&entry.picture).is_some());
            assert!(!entry.notes[0].is_empty());
        }
    }

    #[test]
    fn the_day_says_who_hires_until_when_and_which_days_are_feasts() {
        let mut it = Living::new(vec!["william".into()], &[], None).unwrap();
        let date = |day| Date {
            year: 1368,
            month: 9,
            day,
        };
        it.parish.now = Moment::at(date(6), 7.);
        let stock = page(&it);
        let rows: Vec<_> = stock.rows.into_iter().flatten().collect();
        let smith = rows
            .iter()
            .find(|row| row.with == "Nicholas Smyth")
            .unwrap();
        assert_eq!(
            (smith.amount, smith.place, smith.notes[0]),
            ("2d and food", "for hire", "From seven to five")
        );
        let day = stock.day.unwrap();
        assert_eq!(day.name, "Wednesday the 6th of September");
        let red = |k: usize| day.days[k].unwrap().red;
        // Our Lady's birthday on the 8th, and the Sunday after it.
        assert_eq!([0, 1, 2, 3, 4].map(red), [false, false, true, false, true]);
        // On the feast nobody takes on anybody.
        it.parish.now = Moment::at(date(8), 7.);
        let stock = page(&it);
        assert!(
            stock
                .rows
                .iter()
                .flatten()
                .all(|row| row.place != "for hire")
        );
        assert_eq!(stock.day.unwrap().feast, Some("Our Lady's birthday"));
    }
}
