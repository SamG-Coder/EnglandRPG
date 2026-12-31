//! What people owe each other. Whoever takes a thing now and pays later does
//! so by a day that both know, the next of the feasts on which people settle
//! (`terms` in `assets/life/stock.json`). Nothing is added to a debt when the
//! day has passed. What follows then is a matter for the law.
use super::{Basis, DAY, Date, HIM, Moment, Parish, money::Purse, trade::MARKET};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// The head of his house. What she owes is a debt of his too.
const MOTHER: &str = "margaret";

/// The feasts on which people settle.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Terms {
    /// By month and day, such as "09-29".
    fixed: BTreeMap<String, String>,
    /// By the number of days after Easter.
    from_easter: BTreeMap<i64, String>,
    /// So many days he has in any case.
    at_least: u32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

impl Moment {
    /// The end of the day on which somebody wants his money for what he gives
    /// away now.
    pub(super) fn term(self) -> Self {
        let ends = |days: u32| Self::at(self.date(), 24.).after(f64::from(days) * DAY);
        let least = MARKET.terms.at_least;
        let mut all = (least..least + 366).map(ends);
        let named = |end: &Self| end.after(-1.).term_name().is_some();
        all.find(named).unwrap_or(ends(least))
    }

    /// The feast on this day, if people settle on it.
    pub fn term_name(self) -> Option<&'static str> {
        let terms = &MARKET.terms;
        self.feast(&terms.fixed, &terms.from_easter)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Debt {
    /// Who has to pay, and whom.
    pub who: String,
    pub to: String,
    pub sum: u32,
    /// The end of the last day on which it is paid in time.
    pub due: Moment,
    /// What it is for: the kind of a thing, or a few words.
    pub of: String,
}

impl Debt {
    /// Whether he has made it himself.
    pub fn own(&self) -> bool {
        self.who == HIM
    }
}

/// The debt with which the story begins. The rent goes through the hands of
/// the grave. What falls due a year later is let off.
pub(super) fn first() -> Vec<Debt> {
    #[derive(Deserialize)]
    struct Entry {
        id: String,
        who: String,
        what: String,
        farthings: u32,
        due: Vec<String>,
    }
    #[derive(Deserialize)]
    struct Story {
        debts: Vec<Entry>,
    }
    let story: Story = serde_json::from_str(super::WORK).expect("the debts of the story");
    let all = story.debts.into_iter().filter(|it| it.id == "arrears");
    all.map(|it| Debt {
        due: Moment::at(Date::read(it.due.last().expect("a day")), 24.),
        who: it.who,
        to: "richard".into(),
        sum: it.farthings,
        of: it.what,
    })
    .collect()
}

impl Parish {
    /// What he and his mother owe, and its place in the list. What has to be
    /// paid first comes first.
    pub fn owed(&self) -> Vec<(usize, &Debt)> {
        let all = self.debts.iter().enumerate();
        let mut all: Vec<_> = all.filter(|(_, it)| it.own() || it.who == MOTHER).collect();
        all.sort_by(|a, b| a.1.due.since(b.1.due).total_cmp(&0.));
        all
    }

    /// Everything that somebody should have paid by now.
    pub fn overdue(&self) -> impl Iterator<Item = &Debt> {
        self.debts.iter().filter(|it| it.due <= self.now)
    }

    /// What he himself owes to somebody.
    pub fn owes(&self, to: &str) -> u32 {
        let own = |it: &&Debt| it.own() && it.to == to;
        self.debts.iter().filter(own).map(|it| it.sum).sum()
    }

    /// He takes something and pays later. What he has had of the same kind
    /// until the same day is one debt.
    pub(super) fn owe(&mut self, to: &str, sum: u32, of: &str, due: Moment) {
        let debt = Debt {
            who: HIM.into(),
            to: to.into(),
            sum,
            due,
            of: of.into(),
        };
        let same = |it: &&mut Debt| {
            (&it.who, &it.to, it.due, &it.of) == (&debt.who, &debt.to, debt.due, &debt.of)
        };
        match self.debts.iter_mut().find(same) {
            Some(it) => it.sum += sum,
            None => self.debts.push(debt),
        }
    }

    /// Somebody owes him this much and takes off it what he has not paid yet,
    /// the oldest debt first. Returns how much that was.
    pub(super) fn count_off(&mut self, from: &str, sum: u32) -> u32 {
        let mut left = sum;
        while left > 0 {
            let all = self.owed();
            let Some(i) =
                (all.iter()).find_map(|(i, it)| (it.own() && it.to == from).then_some(*i))
            else {
                break;
            };
            left -= self.lessen(i, left);
        }
        sum - left
    }

    fn lessen(&mut self, i: usize, by: u32) -> u32 {
        let by = by.min(self.debts[i].sum);
        self.debts[i].sum -= by;
        if self.debts[i].sum == 0 {
            let debt = self.debts.remove(i);
            // The court has nothing to say about it any more.
            if debt.who == MOTHER {
                self.story.flags.insert("debt".into(), "paid".into());
            }
        }
        by
    }

    /// He pays one of them, or as much of it as he has. Returns how much.
    pub fn repay(&mut self, i: usize) -> u32 {
        let Some(debt) = self.debts.get(i) else {
            return 0;
        };
        let sum = debt.sum.min(self.man.purse.sum());
        let Some(chest) = self.chests.get_mut(&debt.to) else {
            return 0;
        };
        if !self.man.purse.pay(sum) {
            return 0;
        }
        chest.purse.add(Purse::of(sum));
        self.lessen(i, sum)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{DAY, Kinds};

    fn parish(month: usize, day: i64) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        let year = 1368;
        it.now = Moment::at(Date { year, month, day }, 10.);
        it
    }

    #[test]
    fn he_begins_with_two_years_of_rent_on_his_mothers_land() {
        let it = parish(9, 5);
        let all = it.owed();
        let [(0, debt)] = all[..] else {
            panic!("{all:?}")
        };
        assert_eq!((debt.sum, debt.to.as_str()), (1728, "richard"));
        assert_eq!(
            debt.due.after(-1.).day_name(),
            "Saturday the 11th of November"
        );
        assert!(!debt.own() && it.owes("richard") == 0 && it.overdue().count() == 0);
    }

    #[test]
    fn a_debt_is_due_at_the_next_feast_that_is_two_weeks_away() {
        let due = |month, day| parish(month, day).now.term().after(-1.);
        for (from, to, name) in [
            ((9, 5), "Friday the 29th of September", "Michaelmas"),
            ((9, 15), "Friday the 29th of September", "Michaelmas"),
            ((9, 16), "Wednesday the 1st of November", "All Saints"),
            ((10, 19), "Saturday the 11th of November", "Martinmas"),
            ((11, 1), "Monday the 25th of December", "Christmas"),
            ((12, 20), "Sunday the 1st of April", "Easter"),
        ] {
            let due = due(from.0, from.1);
            assert_eq!((due.day_name().as_str(), due.term_name()), (to, Some(name)));
        }
    }

    #[test]
    fn he_owes_until_he_has_paid_and_a_wage_is_counted_off() {
        let mut it = parish(9, 5);
        for (sum, of) in [(20, "durham"), (6, "whetstone"), (4, "whetstone")] {
            it.owe("nicholas", sum, of, it.now.term());
        }
        assert_eq!((it.owes("nicholas"), it.owed().len()), (30, 3));
        // His own debts are due before the rent.
        assert!(it.owed()[0].1.own() && !it.owed()[2].1.own());
        assert_eq!(it.count_off("nicholas", 22), 22);
        assert_eq!((it.owes("nicholas"), it.owed()[0].1.sum), (8, 8));
        // With less than that he pays what he has.
        let chest = it.chests["nicholas"].purse.sum();
        it.man.purse = Purse::of(5);
        let i = it.owed()[0].0;
        assert_eq!((it.repay(i), it.repay(i), it.owes("nicholas")), (5, 0, 3));
        it.pass(25. * DAY, false);
        assert_eq!(it.overdue().map(|it| it.sum).collect::<Vec<_>>(), [3]);
        it.man.purse = Purse::of(5);
        assert_eq!((it.repay(i), it.man.purse.sum()), (3, 2));
        assert_eq!(it.chests["nicholas"].purse.sum(), chest + 8);
        assert!(it.overdue().count() == 0 && it.count_off("nicholas", 9) == 0);
        // The grave takes some of the rent before its day.
        let rent = |it: &Parish| (it.owed()[0].1.sum, it.chests["richard"].purse.sum());
        assert_eq!((rent(&it), it.repay(1)), ((1728, 240), 0));
        assert_eq!((it.repay(0), rent(&it)), (2, (1726, 242)));
        assert_eq!((it.repay(0), it.owed().len()), (0, 1));
    }
}
