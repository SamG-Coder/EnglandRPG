//! Who pays him for which work. Days, hours and pay are those of the story
//! (`assets/story/work.json`, told in `docs/story/work.md`). Whoever asks for
//! work pays for it out of his own chest.
use super::{DAY, Date, Moment, Parish, Skill};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// Taking the trough to the oven in the morning.
pub const DOUGH: &str = "dough";
/// Bread and ale for the reapers until the evening. The dough of that morning
/// is a part of it.
pub const REAPERS: &str = "carry";
/// Hours before and after the beginning in which somebody can still come to
/// work for the day.
const COMES: [f64; 2] = [-1., 4.];

#[derive(Debug)]
pub struct Job {
    pub id: String,
    /// Who asks for it and pays.
    pub who: String,
    /// The days on which there is such work, each from the first midnight to
    /// the last.
    when: Vec<[Moment; 2]>,
    pub hours: [f64; 2],
    pub pay: u32,
    pub food: bool,
    /// It goes from the evening to the morning, on Sundays and feasts too.
    night: bool,
    /// How many days have to lie between two times.
    apart: i64,
}

/// Why nobody pays him for it now.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Shut {
    /// There is no such work at this time of the year.
    Season,
    RestDay(&'static str),
    /// He has done it, and it does not come again before so many days.
    Done(i64),
    Early,
    Late,
    /// Nobody could pay him.
    Money,
    /// Whoever pays for it holds a death against him.
    Blamed,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Wage {
    pub who: String,
    pub sum: u32,
    /// So much of it is taken off what he owes.
    pub off: u32,
}

static JOBS: LazyLock<BTreeMap<String, Job>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct Entry {
        id: String,
        when: Vec<[String; 2]>,
        hires: Vec<String>,
        hours: [String; 2],
        pay_farthings: u32,
        food: bool,
        #[serde(default)]
        night: bool,
        per_week: Option<i64>,
    }
    #[derive(Deserialize)]
    struct Story {
        jobs: Vec<Entry>,
    }
    let hour = |text: &String| {
        let (hour, minute) = text.split_once(':').expect("an hour");
        let [hour, minute] = [hour, minute].map(|n| n.parse::<f64>().expect("an hour"));
        hour + minute / 60.
    };
    let story: Story = serde_json::from_str(super::WORK).expect("the work of the story");
    (story.jobs.into_iter())
        .map(|it| {
            let when = it.when.iter();
            let job = Job {
                id: it.id.clone(),
                who: it.hires[0].clone(),
                when: when
                    .map(|[from, to]| {
                        let day = |text: &str, hour| Moment::at(Date::read(text), hour);
                        [day(from, 0.), day(to, 24.)]
                    })
                    .collect(),
                hours: [0, 1].map(|i| hour(&it.hours[i])),
                pay: it.pay_farthings,
                food: it.food,
                night: it.night,
                apart: it.per_week.map_or(1, |times| 7 / times),
            };
            (it.id, job)
        })
        .collect()
});

impl Job {
    /// One kind of work from the story, by its name there.
    pub fn of(id: &str) -> Option<&'static Self> {
        JOBS.get(id)
    }

    pub(super) fn all() -> impl Iterator<Item = &'static Self> {
        JOBS.values()
    }

    /// The day to which the work of this moment belongs. A night belongs to
    /// its evening.
    fn day(&self, now: Moment) -> Moment {
        let morning = self.night && now.hour() < 12.;
        if morning { now.after(-DAY) } else { now }
    }

    /// Whether anybody needs it on this day.
    pub fn on(&self, now: Moment) -> Result<(), Shut> {
        let day = self.day(now);
        if !(self.when.iter()).any(|[from, to]| (*from..*to).contains(&day)) {
            return Err(Shut::Season);
        }
        let rests = day.rest_day().filter(|_| !self.night);
        rests.map_or(Ok(()), |why| Err(Shut::RestDay(why)))
    }
}

impl Parish {
    /// How many days ago he has last done it.
    fn since(&self, job: &Job) -> Option<i64> {
        let last = self.worked.get(&job.id)?;
        Some(job.day(self.now).day_number() - last.day_number())
    }

    /// Who pays for it today. While there are reapers the dough is for them.
    fn payer(&self, job: &Job) -> &'static str {
        let own = &JOBS[&job.id];
        let reapers = &JOBS[REAPERS];
        if job.id == DOUGH && reapers.on(self.now).is_ok() {
            &reapers.who
        } else {
            &own.who
        }
    }

    /// What he gets for it. The reapers' day is paid once, so what he has got
    /// for the dough goes off it.
    pub fn pay_for(&self, job: &Job) -> u32 {
        let dough = &JOBS[DOUGH];
        let had = job.id == REAPERS && self.since(dough) == Some(0);
        job.pay - if had { dough.pay } else { 0 }
    }

    /// Whether he could begin with it now.
    pub fn hires(&self, job: &Job) -> Result<(), Shut> {
        job.on(self.now)?;
        if let Some(gone) = self.since(job).filter(|gone| *gone < job.apart) {
            return Err(Shut::Done(job.apart - gone));
        }
        let day = Moment::at(job.day(self.now).date(), 0.);
        let hour = self.now.since(day) / 3600. - job.hours[0];
        if hour < COMES[0] {
            return Err(Shut::Early);
        } else if hour > COMES[1] {
            return Err(Shut::Late);
        }
        let payer = self.payer(job);
        if self.is_dead(payer) {
            return Err(Shut::Season);
        }
        if self.blames(payer).is_some() || self.blames(&job.who).is_some() {
            return Err(Shut::Blamed);
        }
        let chest = self.chests.get(payer).map_or(0, |chest| chest.purse.sum());
        if chest + self.owes(payer) >= self.pay_for(job) {
            Ok(())
        } else {
            Err(Shut::Money)
        }
    }

    /// He has done it, and whoever asked for it pays. Nothing if he had his
    /// money today or if there is no such work.
    pub fn earn(&mut self, job: &Job) -> Option<Wage> {
        if job.on(self.now).is_err() || self.since(job) == Some(0) {
            return None;
        }
        let (who, sum) = (self.payer(job), self.pay_for(job));
        if self.is_dead(who) {
            return None;
        }
        let off = self.gives(who, sum)?;
        self.worked.insert(job.id.clone(), job.day(self.now));
        if job.food {
            self.man.body.eat(1.);
        }
        Some(Wage {
            who: who.into(),
            sum,
            off,
        })
    }

    /// He has worked for somebody for so many seconds while the time went by.
    /// Whoever does it with his own hands learns twice as much.
    pub fn has_worked(&mut self, job: &Job, seconds: f64) {
        let teaches: &[(Skill, f32)] = match job.id.as_str() {
            "smith" => &[(Skill::Smithing, 0.5), (Skill::Strength, 0.25)],
            REAPERS => &[(Skill::Strength, 0.25)],
            _ => &[],
        };
        self.trains(teaches, seconds);
    }

    /// Whether he has worked for somebody in the last four weeks.
    pub fn worked_for(&self, who: &str) -> bool {
        (self.worked.iter()).any(|(id, last)| {
            Job::of(id).is_some_and(|job| job.who == who)
                && self.now.day_number() - last.day_number() < 28
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_day_at_the_bellows_teaches_him_even_if_it_is_skipped() {
        let mut it = crate::parish::folk::tests::parish(7., &[]);
        (it.man.body.hunger, it.man.body.tired) = (0., 0.);
        let way =
            |it: &Parish| [Skill::Smithing, Skill::Strength].map(|skill| it.man.skills.way(skill));
        let new = way(&it);
        it.has_worked(Job::of(DOUGH).unwrap(), 3600.);
        assert_eq!(way(&it), new);
        it.has_worked(Job::of("smith").unwrap(), 2. * 3600.);
        let after = way(&it);
        assert!(after[0] > new[0] && after[1] > new[1], "{after:?}");
    }
    use crate::parish::{Kinds, money::Purse};

    fn parish(month: usize, day: i64, hour: f64) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        let year = 1368;
        it.now = Moment::at(Date { year, month, day }, hour);
        it
    }

    #[test]
    fn the_dough_and_the_reapers_bring_twopence_a_day_together() {
        let mut it = parish(9, 5, 8.);
        let [dough, reapers] = [DOUGH, REAPERS].map(|id| Job::of(id).unwrap());
        let chest = |it: &Parish| it.chests["walter"].purse.sum();
        let (had, his) = (it.man.purse.sum(), chest(&it));
        assert_eq!(
            it.earn(dough).unwrap(),
            Wage {
                who: "walter".into(),
                sum: 1,
                off: 0,
            }
        );
        assert_eq!(it.earn(dough), None);
        it.man.body.hunger = 0.9;
        assert_eq!(it.hires(reapers), Ok(()));
        it.pass(10. * 3600., false);
        assert_eq!(it.earn(reapers).unwrap().sum, 7);
        assert_eq!((it.man.purse.sum(), chest(&it)), (had + 8, his - 8));
        assert!(it.man.body.hunger < 0.01 && it.earn(reapers).is_none());
        assert!(it.worked_for("walter") && !it.worked_for("nicholas"));
        // Without the dough the day is worth as much.
        it.pass(14. * 3600., true);
        assert_eq!(
            (it.hires(reapers), it.earn(reapers).unwrap().sum),
            (Ok(()), 8)
        );
    }

    #[test]
    fn the_dead_neither_hire_nor_pay() {
        let mut it = parish(9, 5, 7.);
        for id in [REAPERS, DOUGH] {
            assert_eq!(it.hires(&JOBS[id]), Ok(()), "{id}");
        }
        it.buried.insert(JOBS[REAPERS].who.clone());
        for id in [REAPERS, DOUGH] {
            assert_eq!(it.hires(&JOBS[id]), Err(Shut::Season), "{id}");
            assert_eq!(it.earn(&JOBS[id]), None);
        }
    }

    #[test]
    fn there_is_work_only_on_its_days_and_in_time() {
        let [dough, reapers, bellows] = [DOUGH, REAPERS, "smith"].map(|id| Job::of(id).unwrap());
        // Our Lady's birthday, a Sunday, after the reaping.
        let feast = Err(Shut::RestDay("Our Lady's birthday"));
        assert_eq!(parish(9, 8, 8.).hires(reapers), feast);
        assert!(parish(9, 8, 8.).earn(dough).is_none());
        assert_eq!(
            parish(9, 10, 8.).hires(bellows),
            Err(Shut::RestDay("Sunday"))
        );
        assert_eq!(parish(9, 18, 8.).hires(reapers), Err(Shut::Season));
        // Then the dough is his mother's again.
        assert_eq!(parish(9, 18, 8.).earn(dough).unwrap().who, "margaret");
        assert_eq!(parish(9, 6, 4.).hires(bellows), Err(Shut::Early));
        assert_eq!(parish(9, 6, 12.).hires(bellows), Err(Shut::Late));
        let mut it = parish(9, 6, 7.);
        it.chests.get_mut("nicholas").unwrap().purse = Purse::of(7);
        assert_eq!(it.hires(bellows), Err(Shut::Money));
        assert!(it.earn(bellows).is_none());
        it.chests.get_mut("nicholas").unwrap().purse = Purse::of(8);
        assert_eq!(it.earn(bellows).unwrap().sum, 8);
        it.chests.get_mut("nicholas").unwrap().purse = Purse::of(8);
        // One day a week, with a Friday and a Sunday on which nobody works.
        for left in (1..7).rev() {
            it.pass(DAY, false);
            if it.now.rest_day().is_none() {
                assert_eq!(it.hires(bellows), Err(Shut::Done(left)));
            }
        }
        it.pass(DAY, false);
        assert_eq!(it.hires(bellows), Ok(()));
    }

    #[test]
    fn a_night_at_the_barn_belongs_to_its_evening_and_sundays_are_nights_too() {
        let guard = Job::of("guard").unwrap();
        // From Saturday evening to Sunday morning.
        let mut it = parish(9, 9, 17.);
        assert_eq!(it.hires(guard), Err(Shut::Early));
        it.pass(2.5 * 3600., false);
        let had = it.man.purse.sum();
        assert_eq!(it.hires(guard), Ok(()));
        it.pass(9.5 * 3600., false);
        assert_eq!(it.now.rest_day(), Some("Sunday"));
        assert_eq!(it.earn(guard).unwrap().sum, 12);
        assert_eq!((it.earn(guard), it.man.purse.sum()), (None, had + 12));
        // The next night is another one. After midnight nobody is hired.
        it.pass(15. * 3600., false);
        assert_eq!(it.hires(guard), Ok(()));
        it.pass(6. * 3600., false);
        assert_eq!(it.hires(guard), Err(Shut::Late));
        // The last one ends on the day after the last evening.
        assert_eq!(parish(10, 29, 3.).hires(guard), Err(Shut::Late));
        assert_eq!(parish(10, 29, 20.).hires(guard), Err(Shut::Season));
    }
}
