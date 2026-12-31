//! A trade that he follows. He takes service with a master, comes on every
//! working day and does with his own hands what the day needs.
//! assets/life/callings.json has the trades. Their days and hours are those of
//! the work in the story (`work.rs`).
use super::{DAY, Job, Moment, Parish, Shut, Skill, Wage, money::Purse};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::LazyLock};

/// So many working days in a row the master waits for him, and so many days
/// have to go by before he takes him back.
const PATIENCE: u32 = 3;
const SULKS: i64 = 7;
/// He can begin so many hours before the others. Whoever is taken on so long
/// after the beginning starts on the next day.
const EARLY: f64 = 1.;
const LATE: f64 = 5.;
/// The best has so much more for his day than the rank alone would bring. C
const MORE: f32 = 0.5;

/// One of the things that every day needs, and how it is done.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Task {
    pub id: String,
    pub line: String,
    pub how: String,
    pub times: u32,
    /// He does it with his own hands beside the others.
    #[serde(default)]
    pub work: Option<Work>,
}

/// Work with a tool: the movement (`assets/life/crafts.json`), how often it is
/// done for one time of the task, and where he can stand for it, each with what
/// he has before him then.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Work {
    pub craft: String,
    pub rounds: u32,
    pub spots: Vec<[[f32; 2]; 2]>,
}

/// What he is after so many days, and his farthings for one of them.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rank {
    pub days: u32,
    pub name: String,
    pub pay: u32,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Calling {
    pub id: String,
    pub name: String,
    pub master: String,
    /// The work of the story that has its days and hours.
    job: String,
    /// Where the master is found and at which hour it begins, as one says it,
    /// and what there is to do.
    pub at: String,
    pub begins: String,
    pub does: String,
    /// In the order in which the master asks for them.
    pub tasks: Vec<Task>,
    pub ranks: Vec<Rank>,
    /// Whoever is better at this has more for his day.
    #[serde(default)]
    skill: Option<Skill>,
    /// Farthings that a whole day of it brings into the master's house.
    brings: u32,
    says: BTreeMap<String, String>,
    #[allow(dead_code)]
    basis: String,
}

static CALLINGS: LazyLock<Vec<Calling>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/callings.json");
    serde_json::from_str(text).expect("assets/life/callings.json")
});

/// Whom he serves, and what he has done there.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Service {
    pub with: Option<String>,
    /// The days that he has worked in each trade.
    pub days: BTreeMap<String, u32>,
    /// The first midnight of the day that is under way, how often he has done
    /// each task on it, and whether he has had his money.
    pub day: Option<Moment>,
    pub done: BTreeMap<String, u32>,
    pub paid: bool,
    /// Working days in a row without him.
    pub missed: u32,
    /// Farthings for a day that he left before the end.
    pub owed: u32,
    /// Who has given up on him, and when.
    pub lost: BTreeMap<String, Moment>,
}

/// Why a master does not take him.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Never {
    Dead,
    /// He has done him wrong, and he knows of it, or holds a death against him.
    Wronged,
    /// He did not come for days, and has to wait for so many now.
    Lost(i64),
    /// There is no such work at this time of the year.
    Season,
}

impl Calling {
    pub fn all() -> &'static [Self] {
        &CALLINGS
    }

    pub fn of(id: &str) -> Option<&'static Self> {
        CALLINGS.iter().find(|it| it.id == id)
    }

    /// The trade in which somebody is the master.
    pub fn under(master: &str) -> Option<&'static Self> {
        CALLINGS.iter().find(|it| it.master == master)
    }

    fn job(&self) -> &'static Job {
        Job::of(&self.job).expect("a trade with its work")
    }

    pub fn hours(&self) -> [f64; 2] {
        self.job().hours
    }

    pub fn by_night(&self) -> bool {
        self.hours()[1] < self.hours()[0]
    }

    /// What the master says at some moment.
    pub fn says(&self, what: &str) -> &str {
        self.says.get(what).map_or("", String::as_str)
    }

    /// When the work of this day is over.
    fn over(&self, day: Moment) -> Moment {
        let night = if self.by_night() { 24. } else { 0. };
        day.after(3600. * (self.hours()[1] + night))
    }

    /// Whether there is work on this day.
    fn on(&self, day: Moment) -> Result<(), Shut> {
        self.job().on(day.after(0.5 * DAY))
    }

    /// The day whose work is under way or comes next.
    fn day(&self, now: Moment) -> Moment {
        let midnight = Moment::at(now.date(), 0.);
        let before = midnight.after(-DAY);
        if self.over(before) > now {
            before
        } else {
            midnight
        }
    }

    pub fn rank(&self, days: u32) -> usize {
        (self.ranks.iter().filter(|it| it.days <= days).count()).max(1) - 1
    }

    /// How much there is to do on one day.
    fn all_tasks(&self) -> u32 {
        self.tasks.iter().map(|it| it.times).sum()
    }
}

impl Parish {
    /// The trade that he follows now.
    pub fn follows(&self) -> Option<&'static Calling> {
        Calling::of(self.service.with.as_deref()?)
    }

    /// How far he has come in it: nothing for a new one.
    pub fn rank(&self, calling: &Calling) -> usize {
        let days = self.service.days.get(&calling.id);
        calling.rank(days.copied().unwrap_or(0))
    }

    pub fn refuses(&self, calling: &Calling) -> Option<Never> {
        let master = calling.master.as_str();
        if self.is_dead(master) {
            return Some(Never::Dead);
        }
        let wrong = (self.deeds.iter()).any(|it| {
            it.to.as_deref() == Some(master) && it.is_open() && it.knows(master).is_some()
        });
        if wrong || self.blames(master).is_some() {
            return Some(Never::Wronged);
        }
        let gone = |since: &Moment| self.now.day_number() - since.day_number();
        let lost = self.service.lost.get(&calling.id).map(gone);
        if let Some(gone) = lost.filter(|gone| *gone < SULKS) {
            return Some(Never::Lost(SULKS - gone));
        }
        let season = calling.on(calling.day(self.now)) == Err(Shut::Season);
        season.then_some(Never::Season)
    }

    /// He takes service there, and leaves whomever he has served until now.
    /// Returns whether he can begin on this day.
    pub fn serve(&mut self, calling: &Calling) -> Option<bool> {
        if self.refuses(calling).is_some() {
            return None;
        }
        self.leave_service();
        let day = calling.day(self.now);
        let hour = self.now.since(day) / 3600. - calling.hours()[0];
        // Nobody has his money twice for one day.
        let last = self.worked.get(&calling.job);
        let worked = last.is_some_and(|last| last.day_number() == day.day_number());
        let today = hour < LATE && !worked && calling.on(day).is_ok();
        self.service.with = Some(calling.id.clone());
        self.service.day = Some(if today { day } else { day.after(DAY) });
        self.service.lost.remove(&calling.id);
        Some(today)
    }

    /// He does not come any more. What he had not been paid is lost.
    pub fn leave_service(&mut self) {
        let it = &mut self.service;
        (it.with, it.day, it.paid, it.missed, it.owed) = (None, None, false, 0, 0);
        it.done.clear();
    }

    /// He tells the master that he goes, and has what he has earned until
    /// then.
    pub fn quits(&mut self) -> Option<Wage> {
        let calling = self.follows()?;
        let mut sum = self.service.owed;
        if !self.service.paid && !self.service.done.is_empty() {
            sum += self.worth(calling);
            self.sells(calling);
            let day = self.service.day.unwrap_or(self.now);
            self.worked.insert(calling.job.clone(), day);
        }
        self.leave_service();
        self.pays(calling, sum)
    }

    /// Whoever has less than that gives him what he has, and owes him the rest
    /// for as long as he works there.
    fn pays(&mut self, calling: &Calling, whole: u32) -> Option<Wage> {
        let master = &calling.master;
        let purse = self.chests.get(master).map_or(0, |it| it.purse.sum());
        let sum = whole.min(purse + self.owes(master));
        if self.service.with.is_some() {
            self.service.owed = whole - sum;
        }
        if sum == 0 {
            return None;
        }
        let off = self.gives(&calling.master, sum)?;
        Some(Wage {
            who: calling.master.clone(),
            sum,
            off,
        })
    }

    /// When he has to be there again.
    pub fn next_duty(&self) -> Option<Moment> {
        let calling = self.follows()?;
        let day = self.service.day?;
        let first = u32::from(self.service.paid);
        (first..400)
            .map(|k| day.after(f64::from(k) * DAY))
            .find(|day| calling.on(*day).is_ok())
            .map(|day| day.after(3600. * calling.hours()[0]))
    }

    /// How often he has done this today.
    pub fn done(&self, task: &str) -> u32 {
        self.service.done.get(task).copied().unwrap_or(0)
    }

    /// Whether there is work for him now, and why not.
    pub fn on_duty(&self) -> Result<&'static Calling, Shut> {
        let calling = self.follows().ok_or(Shut::Season)?;
        let day = self.service.day.ok_or(Shut::Season)?;
        let hour = self.now.since(day) / 3600. - calling.hours()[0];
        if hour < -EARLY {
            return Err(Shut::Early);
        }
        calling.on(day)?;
        if self.service.paid {
            return Err(Shut::Done(1));
        }
        Ok(calling)
    }

    /// What the master asks for next.
    pub fn next_task(&self) -> Option<&'static Task> {
        let mut tasks = self.on_duty().ok()?.tasks.iter();
        tasks.find(|it| self.done(&it.id) < it.times)
    }

    /// He has done one of the tasks once more. After the last one he gets his
    /// money.
    pub fn did_task(&mut self, task: &str) -> Option<Wage> {
        let calling = self.on_duty().ok()?;
        let of = calling.tasks.iter().find(|it| it.id == task)?;
        let done = self.service.done.entry(task.into()).or_default();
        *done = (*done + 1).min(of.times);
        if self.next_task().is_some() {
            return None;
        }
        let sum = self.worth(calling) + std::mem::take(&mut self.service.owed);
        self.sells(calling);
        let day = self.service.day.unwrap_or(self.now);
        self.worked.insert(calling.job.clone(), day);
        *self.service.days.entry(calling.id.clone()).or_default() += 1;
        (self.service.paid, self.service.missed) = (true, 0);
        if calling.job().food {
            self.man.body.eat(1.);
        }
        self.pays(calling, sum)
    }

    /// Farthings for a day at this rank, by what he can do.
    pub fn pay(&self, calling: &Calling, rank: &Rank) -> u32 {
        let grown = |skill| self.man.skills.grown(skill);
        (rank.pay as f32 * (1. + MORE * calling.skill.map_or(0., grown))).round() as u32
    }

    /// Farthings for what he has done today.
    fn worth(&self, calling: &Calling) -> u32 {
        let pay = self.pay(calling, &calling.ranks[self.rank(calling)]);
        pay * self.service.done.values().sum::<u32>() / calling.all_tasks()
    }

    /// The master has what his work of today has brought.
    fn sells(&mut self, calling: &Calling) {
        let done = self.service.done.values().sum::<u32>();
        let brings = calling.brings * done / calling.all_tasks();
        if let Some(chest) = self.chests.get_mut(&calling.master) {
            chest.purse.add(Purse::of(brings));
        }
    }

    /// Time has gone by. Whoever does not come loses his place, and so does
    /// whoever has no master any more.
    pub(super) fn serves_on(&mut self) {
        if (self.follows()).is_some_and(|it| self.is_dead(&it.master)) {
            self.leave_service();
        }
        while let Some(calling) = self.follows()
            && let Some(day) = self.service.day
            && calling.over(day) <= self.now
        {
            match calling.on(day) {
                Err(Shut::Season) => {
                    self.leave_service();
                    return;
                }
                Ok(()) if !self.service.paid => {
                    if self.service.done.is_empty() {
                        self.service.missed += 1;
                    } else {
                        self.service.owed += self.worth(calling);
                        self.sells(calling);
                        self.service.missed = 0;
                    }
                }
                _ => {}
            }
            let next = day.after(DAY);
            self.service.done.clear();
            (self.service.paid, self.service.day) = (false, Some(next));
            if self.service.missed >= PATIENCE {
                self.service.lost.insert(calling.id.clone(), self.now);
                self.leave_service();
            } else if calling.on(next) == Err(Shut::Season) {
                // That was the last one of the year. He has what he is owed.
                self.quits();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Kinds, PEOPLE};

    fn parish(day: i64, hour: f64) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        it
    }

    fn smith() -> &'static Calling {
        Calling::of("smith").unwrap()
    }

    /// He does everything that is asked of him. Returns what he gets for it.
    fn whole_day(it: &mut Parish) -> Option<Wage> {
        let mut wage = None;
        while let Some(task) = it.next_task() {
            wage = it.did_task(&task.id);
        }
        wage
    }

    #[test]
    fn every_trade_has_a_master_with_a_body_and_the_pay_of_the_story() {
        let cast = [
            "nicholas",
            "alan",
            "henry-rogerson",
            "richard",
            "john-carter",
            "walter",
            "thomas",
        ];
        for it in Calling::all() {
            assert!(PEOPLE.get(&it.master).is_some() && cast.contains(&it.master.as_str()));
            assert_eq!(it.ranks[0].pay, it.job().pay, "{}", it.id);
            assert!(it.ranks[0].days == 0 && it.ranks.is_sorted_by(|a, b| a.days < b.days));
            assert!(it.ranks.is_sorted_by(|a, b| a.pay <= b.pay));
            let best = it.ranks.last().unwrap().pay as f32;
            let best = best * if it.skill.is_some() { 1. + MORE } else { 1. };
            assert!(it.brings as f32 >= best && !it.tasks.is_empty());
            let every = "terms takes tomorrow first paid grown leaves lost wronged";
            let own = match it.id.as_str() {
                "smith" => "coal fired blow hammer strike cold enough back again",
                "watch" => "again quick sent passed gate left away",
                _ if it.tasks.iter().all(|task| task.work.is_some()) => "again next",
                id => panic!("{id} has lines that nobody knows of"),
            };
            let all: Vec<_> = every.split(' ').chain(own.split(' ')).collect();
            for line in &all {
                assert!(
                    !it.says(line).is_empty(),
                    "{} has no line for {line}",
                    it.id
                );
            }
            assert_eq!(it.says.len(), all.len(), "{} says something else", it.id);
        }
    }

    #[test]
    fn a_whole_day_is_paid_once_when_the_last_task_is_done() {
        let mut it = parish(5, 8.);
        let had = it.man.purse.sum();
        assert_eq!(it.serve(smith()), Some(true));
        assert_eq!(it.next_task().unwrap().id, "coal");
        for (task, left) in [("coal", 3), ("piece", 2), ("coal", 1)] {
            assert_eq!(it.did_task(task), None, "{left} left");
        }
        // One too much of something does not count for something else.
        assert_eq!(it.did_task("coal"), None);
        it.man.body.hunger = 0.8;
        let wage = it.did_task("piece").unwrap();
        assert_eq!((wage.who.as_str(), wage.sum), ("nicholas", 8));
        assert_eq!(it.man.purse.sum() + wage.off, had + 8);
        assert!(it.man.body.hunger < 0.1 && it.worked_for("nicholas"));
        assert_eq!(it.on_duty().unwrap_err(), Shut::Done(1));
        assert!(it.did_task("piece").is_none() && it.next_task().is_none());
        // The bellows by the day are not paid on top of it.
        assert!(it.hires(Job::of("smith").unwrap()).is_err());
        it.pass(DAY, false);
        assert_eq!(it.next_task().unwrap().id, "coal");
        assert_eq!(it.service.days["smith"], 1);
    }

    #[test]
    fn what_he_has_done_of_a_day_is_paid_with_the_next_one() {
        let mut it = parish(5, 8.);
        it.serve(smith());
        it.did_task("coal");
        it.did_task("coal");
        it.pass(DAY, false);
        // Half of eight farthings.
        assert_eq!((it.service.owed, it.service.missed), (4, 0));
        assert_eq!(whole_day(&mut it).unwrap().sum, 12);
        assert_eq!((it.service.owed, it.service.days["smith"]), (0, 1));
    }

    #[test]
    fn a_master_with_too_little_money_pays_the_rest_later() {
        let mut it = parish(5, 8.);
        it.serve(smith());
        let chest = |it: &mut Parish, sum| {
            it.chests.get_mut("nicholas").unwrap().purse = Purse::of(sum);
        };
        // The day itself brings him something.
        chest(&mut it, 0);
        it.service.owed = 100;
        let had = it.man.purse.sum();
        let first = whole_day(&mut it).unwrap();
        assert!(first.sum < 108 && it.service.owed == 108 - first.sum);
        assert_eq!(it.man.purse.sum() + first.off, had + first.sum);
        chest(&mut it, 1000);
        it.pass(DAY, false);
        let rest = it.service.owed;
        assert_eq!(whole_day(&mut it).unwrap().sum, 8 + rest);
        assert_eq!(it.service.owed, 0);
    }

    #[test]
    fn whoever_leaves_has_what_he_has_earned_and_no_second_day() {
        let mut it = parish(5, 8.);
        it.serve(smith());
        it.did_task("coal");
        assert_eq!(it.quits().unwrap().sum, 2);
        assert!(it.follows().is_none() && it.quits().is_none());
        // He comes back at noon, and begins on the next day.
        it.pass(4. * 3600., false);
        assert_eq!(it.serve(smith()), Some(false));
        assert_eq!(it.next_duty(), Some(it.now.next(7.)));
        it.pass(DAY, false);
        whole_day(&mut it);
        // The day after tomorrow is a feast.
        assert_eq!(it.next_duty(), Some(it.now.next(7.)));
        it.pass(DAY, false);
        whole_day(&mut it);
        assert_eq!(it.next_duty(), Some(it.now.next(7.).after(DAY)));
        // Nothing is left to be paid, and he has walked out of it.
        assert!(it.quits().is_none() && it.follows().is_none());
        let had = it.man.purse.sum();
        it.serve(smith());
        it.leave_service();
        assert_eq!(it.man.purse.sum(), had);
    }

    #[test]
    fn whoever_stays_away_for_three_working_days_loses_his_place() {
        let mut it = parish(5, 8.);
        it.serve(smith());
        whole_day(&mut it);
        // Wednesday and Thursday. Friday is a feast, and nobody works on it.
        it.pass(3. * DAY, false);
        assert_eq!((it.service.missed, it.follows().is_some()), (2, true));
        assert!(matches!(it.on_duty(), Err(Shut::RestDay(_))));
        it.pass(DAY, false);
        assert!(it.follows().is_some());
        it.pass(DAY, false);
        assert!(it.follows().is_none());
        assert_eq!(it.refuses(smith()), Some(Never::Lost(SULKS)));
        assert_eq!(it.serve(smith()), None);
        it.pass((SULKS - 1) as f64 * DAY, false);
        assert_eq!(it.refuses(smith()), Some(Never::Lost(1)));
        // On a Sunday he can ask again, and begins the day after.
        it.pass(DAY, false);
        assert_eq!(
            (it.refuses(smith()), it.serve(smith())),
            (None, Some(false))
        );
        it.pass(DAY, false);
        assert!(it.on_duty().is_ok());
        // What he had learnt is not forgotten.
        assert_eq!(it.service.days["smith"], 1);
    }

    #[test]
    fn whoever_comes_late_begins_on_the_next_day() {
        let mut it = parish(5, 14.);
        assert_eq!(it.serve(smith()), Some(false));
        assert_eq!(it.on_duty().unwrap_err(), Shut::Early);
        it.pass(16.5 * 3600., true);
        assert_eq!(it.now.hour(), 6.5);
        assert!(it.next_task().is_some() && it.service.missed == 0);
        // A Sunday is no day to begin.
        let mut it = parish(10, 9.);
        assert_eq!(it.serve(smith()), Some(false));
    }

    #[test]
    fn he_earns_more_with_the_days_and_the_smith_can_always_pay() {
        let mut it = parish(5, 7.);
        it.debts.clear();
        it.serve(smith());
        let mut pay = vec![];
        for _ in 0..40 {
            pay.extend(whole_day(&mut it).map(|wage| wage.sum));
            it.pass(DAY, false);
        }
        assert!(pay.is_sorted() && pay.len() > 25, "{pay:?}");
        assert_eq!((pay[0], pay[3], pay[10]), (8, 10, 12));
        assert_eq!(it.rank(smith()), 2);
        assert!(it.follows().is_some());
    }

    #[test]
    fn whoever_knows_the_work_has_more_for_his_day() {
        let mut it = parish(5, 7.);
        it.serve(smith());
        let new = it.pay(smith(), &smith().ranks[0]);
        it.practise(Skill::Smithing, 60.);
        let more = it.pay(smith(), &smith().ranks[0]);
        assert!(new == 8 && more > new, "{more}");
        assert_eq!(whole_day(&mut it).unwrap().sum, more);
        // Even the best brings the smith more than he costs.
        it.practise(Skill::Smithing, 9000.);
        assert!(it.pay(smith(), &smith().ranks[2]) <= smith().brings);
        // The watch asks for no skill.
        assert_eq!(it.pay(watch(), &watch().ranks[0]), watch().ranks[0].pay);
    }

    fn watch() -> &'static Calling {
        Calling::of("watch").unwrap()
    }

    #[test]
    fn a_night_belongs_to_the_day_on_which_it_begins() {
        let mut it = parish(5, 19.5);
        let had = it.man.purse.sum();
        assert_eq!(it.serve(watch()), Some(true));
        let night = it.service.day.unwrap();
        assert_eq!(it.next_duty(), Some(it.now.next(20.)));
        it.pass(3. * 3600., false);
        assert_eq!(it.did_task("round"), None);
        // Midnight goes by, and it is still the same night.
        it.pass(3. * 3600., false);
        assert_eq!((it.now.hour(), it.service.day), (1.5, Some(night)));
        assert_eq!((it.done("round"), it.next_task().is_some()), (1, true));
        let wage = it.did_task("round").unwrap();
        assert_eq!((wage.who.as_str(), wage.sum), ("henry-rogerson", 4));
        assert_eq!(it.man.purse.sum() + wage.off, had + 4);
        // He is paid once for it, and nobody takes him for the same night.
        for hours in [0., 1., 1.4] {
            it.pass(hours * 3600., false);
            assert_eq!(it.on_duty().unwrap_err(), Shut::Done(1));
            assert!(it.did_task("round").is_none());
            assert_eq!(it.next_duty(), Some(it.now.next(20.)));
        }
        it.quits();
        assert_eq!(it.serve(watch()), Some(false));
        assert_eq!(it.next_duty(), Some(it.now.next(20.)));
        // In the evening the next one begins.
        it.pass(0.2 * 3600., false);
        assert_eq!(it.service.day, Some(night.after(DAY)));
        assert_eq!(it.on_duty().unwrap_err(), Shut::Early);
        it.pass(16. * 3600., false);
        assert_eq!((it.next_task().is_some(), it.service.missed), (true, 0));
        assert_eq!(it.service.days["watch"], 1);
    }

    #[test]
    fn whoever_is_taken_on_soon_after_midnight_still_has_that_night() {
        let mut it = parish(6, 0.5);
        assert_eq!(it.serve(watch()), Some(true));
        assert_eq!(it.service.day, Some(it.now.after(-24.5 * 3600.)));
        assert!(it.next_task().is_some());
        let mut it = parish(6, 1.5);
        assert_eq!(it.serve(watch()), Some(false));
        assert_eq!(it.on_duty().unwrap_err(), Shut::Early);
        assert_eq!(it.next_duty(), Some(it.now.next(20.)));
    }

    #[test]
    fn one_round_is_half_a_night_and_three_nights_without_him_are_too_many() {
        let mut it = parish(6, 21.);
        it.serve(watch());
        it.did_task("round");
        it.pass(8. * 3600., false);
        assert_eq!((it.now.hour(), it.done("round")), (5., 0));
        assert_eq!((it.service.owed, it.service.missed), (2, 0));
        it.pass(16. * 3600., false);
        assert_eq!(whole_day(&mut it).unwrap().sum, 6);
        // A feast and a Sunday are nights like any other.
        for missed in [0, 0, 1] {
            assert_eq!((it.service.missed, it.now.hour()), (missed, 21.));
            it.pass(DAY, false);
        }
        it.pass(6.9 * 3600., false);
        assert!(it.follows().is_some(), "the third night is not over");
        assert_eq!(it.service.missed, 2);
        it.pass(0.2 * 3600., false);
        assert!(it.follows().is_none());
        assert_eq!(it.refuses(watch()), Some(Never::Lost(SULKS)));
    }

    #[test]
    fn the_watch_of_the_year_ends_at_michaelmas_and_he_is_paid_until_then() {
        let mut it = parish(27, 21.);
        it.serve(watch());
        assert_eq!(whole_day(&mut it).unwrap().sum, 4);
        it.pass(DAY, false);
        it.did_task("round");
        let had = it.man.purse.sum();
        it.pass(6.9 * 3600., false);
        assert!(it.follows().is_some());
        it.pass(0.2 * 3600., false);
        assert!(it.follows().is_none() && it.service.lost.is_empty());
        assert_eq!(it.man.purse.sum(), had + 2);
        assert_eq!(it.refuses(watch()), Some(Never::Season));
    }

    #[test]
    fn nobody_takes_a_man_who_has_stolen_from_him() {
        use crate::parish::{Act, Person, What};
        let mut it = parish(5, 8.);
        let at = glam::Vec3::ZERO;
        let his = Person {
            at: [0.; 2],
            faces: [0., -1.],
            place: "smith-stand".into(),
            does: Some(Act::Work),
            called: None,
        };
        it.folk.insert("nicholas".into(), his);
        let deed = it.did(What::Took, Some("nicholas"), None, at);
        // It is gone, but who has it?
        it.misses(deed, "nicholas");
        assert_eq!(it.refuses(smith()), None);
        it.finds(deed, "nicholas", at.truncate());
        assert_eq!(it.refuses(smith()), Some(Never::Wronged));
    }
}
