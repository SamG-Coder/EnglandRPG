//! Days that go by at once. He gets up, works for whoever has hired him or
//! needs a man for the day, eats, sleeps, and has at the end what he would have
//! if he had lived through each of them.
use super::{Job, MORNING, Moment, PEOPLE, Parish, Purse, REAPERS, Shut, Wage, money::PENNY};

/// In the evening he is at home. C
const EVENING: f64 = 19.5;
/// What he lays on his mother's table on a day on which nobody else feeds him.
/// C, half a day's food at the prices of the story.
const KEEP: u32 = PENNY;
const HOME: &str = "margaret";
/// Work that asks for more than two hands and a few hours.
const NOT: [&str; 6] = ["guard", "watch", "drove", "carter", "graves", "fold"];

/// What came of it.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Spent {
    pub days: u32,
    /// Those on which he has worked, and for whom.
    pub worked: u32,
    pub with: Vec<String>,
    /// Farthings.
    pub earned: u32,
    pub gave: u32,
}

impl Spent {
    fn has(&mut self, wage: &Wage) {
        self.earned += wage.sum;
        if !self.with.contains(&wage.who) {
            self.with.push(wage.who.clone());
        }
    }

    /// "Eleven days. You worked for Walter Colynson and earned 3s 4d."
    pub fn told(&self) -> String {
        let days = match self.days {
            1 => "One day".into(),
            n => format!("{} days", super::time::count(n as usize)),
        };
        let mut told = format!("{days} went by.");
        let names: Vec<_> = (self.with.iter())
            .filter_map(|who| Some(PEOPLE.get(who)?.name.as_str()))
            .collect();
        let names = match names.as_slice() {
            [] => return told,
            [one] => (*one).to_owned(),
            [one, two] => format!("{one} and {two}"),
            _ => "several neighbours".into(),
        };
        told += &format!(
            " You worked for {names} and earned {}.",
            super::money::written(self.earned)
        );
        told
    }
}

impl Parish {
    /// Until this morning. Whatever happens in between happens as if he had
    /// slept every night in his own bed.
    pub fn spends(&mut self, until: Moment) -> Spent {
        let mut spent = Spent::default();
        while until.since(self.now) > 1. {
            let evening = Moment::at(self.now.date(), EVENING);
            if self.now < evening && evening < until {
                let (earned, fed) = self.works_a_day(&mut spent);
                self.pass(evening.since(self.now).max(0.), false);
                self.man.body.eat(1.);
                if !earned && !fed && self.man.purse.pay(KEEP) {
                    spent.gave += KEEP;
                    if let Some(chest) = self.chests.get_mut(HOME) {
                        chest.purse.add(Purse::of(KEEP));
                    }
                }
                spent.days += 1;
            }
            let night = self.now.next(MORNING).since(self.now);
            self.pass(night.min(until.since(self.now)), true);
        }
        self.man.body.eat(1.);
        spent
    }

    /// Whether he has worked, and whether he was fed there.
    fn works_a_day(&mut self, spent: &mut Spent) -> (bool, bool) {
        if let Some(calling) = self.follows() {
            let hour = calling.hours()[0];
            if calling.by_night() || self.on_day_of(calling).is_err() {
                return (false, false);
            }
            self.pass_to(hour);
            let mut worked = false;
            while let Some(task) = self.next_task() {
                worked = true;
                if let Some(wage) = self.did_task(&task.id) {
                    spent.has(&wage);
                }
            }
            spent.worked += u32::from(worked);
            return (worked, worked);
        }
        let Some(job) = self.work_for_the_day() else {
            return (false, false);
        };
        self.pass_to(job.hours[0]);
        self.has_worked(job, 3600. * (job.hours[1] - job.hours[0]).max(0.));
        let wage = self.earn(job);
        if let Some(wage) = &wage {
            spent.has(wage);
            spent.worked += 1;
        }
        (wage.is_some(), job.food)
    }

    fn pass_to(&mut self, hour: f64) {
        let then = Moment::at(self.now.date(), hour);
        self.pass(then.since(self.now).max(0.), false);
    }

    fn on_day_of(&self, calling: &super::Calling) -> Result<(), Shut> {
        let next = self.next_duty().ok_or(Shut::Season)?;
        let today = next.day_number() == self.now.day_number();
        (today && !self.service.paid && self.now < next.after(4. * 3600.))
            .then_some(())
            .ok_or(Shut::Done(1))
            .and_then(|()| self.refuses(calling).map_or(Ok(()), |_| Err(Shut::Blamed)))
    }

    /// The best paid work that somebody has for a man today.
    fn work_for_the_day(&mut self) -> Option<&'static Job> {
        let now = self.now;
        let all = Job::all().filter(|it| !NOT.contains(&it.id.as_str()) && it.id != REAPERS);
        let mut all: Vec<_> = all.collect();
        all.sort_by_key(|job| std::cmp::Reverse(job.pay));
        let found = all.into_iter().find(|job| {
            self.now = Moment::at(now.date(), job.hours[0] + 0.1);
            self.now >= now && self.hires(job).is_ok()
        });
        self.now = now;
        found
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Calling, DAY, Date, Kinds};

    fn parish(day: i64) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.now = Moment::at(
            Date {
                year: 1368,
                month: 9,
                day,
            },
            5.,
        );
        it
    }

    #[test]
    fn eleven_days_of_harvest_bring_a_wage_and_leave_him_rested() {
        let mut it = parish(5);
        let had = it.man.purse.sum();
        let until = it.now.after(11. * DAY);
        let spent = it.spends(until);
        assert_eq!((spent.days, it.now), (11, until));
        assert!(
            spent.worked >= 7 && spent.earned >= 7 * 2 * PENNY,
            "{spent:?}"
        );
        assert_eq!(it.man.purse.sum(), had + spent.earned - spent.gave);
        assert!(it.man.body.tired < 0.1 && it.man.body.hunger < 0.2);
        assert!(
            spent
                .told()
                .starts_with("Eleven days went by. You worked for ")
        );
    }

    #[test]
    fn whoever_serves_a_master_goes_on_serving_him() {
        let mut it = parish(5);
        it.serve(Calling::of("smith").unwrap()).unwrap();
        let spent = it.spends(it.now.after(7. * DAY));
        assert_eq!(spent.with, ["nicholas"]);
        assert_eq!(it.service.days["smith"], spent.worked);
        assert!(it.follows().is_some() && spent.worked >= 5, "{spent:?}");
    }

    /// Nobody pays more than he has, and no money comes out of the air.
    #[test]
    fn the_money_comes_out_of_the_chests() {
        let mut it = parish(5);
        let all = |it: &Parish| {
            it.man.purse.sum() + it.chests.values().map(|it| it.purse.sum()).sum::<u32>()
        };
        let had = all(&it);
        let spent = it.spends(it.now.after(3. * DAY));
        assert!(spent.earned > 0);
        assert!(all(&it).abs_diff(had) < 40 * PENNY, "{had} {}", all(&it));
    }
}
