//! What he owes (`parish::debt`): all of it on his own page, and on the page
//! of somebody who trades what he owes there and can pay.
use super::*;
use crate::{
    menu::{PackRow, Picture},
    parish::{Debt, House, Kinds, Moment, Place, money::written},
};
use legend::kept;
use pack::{PEOPLE, the};

/// "Michaelmas", or the day itself. `end` is the end of that day.
pub(super) fn day(end: Moment) -> String {
    let day = end.after(-1.);
    day.term_name().map_or_else(|| day.day_name(), Into::into)
}

/// What the page shows of a debt, with what he can do about it below.
fn row(debt: &Debt, now: Moment, kinds: &Kinds, act: String) -> PackRow {
    let late = debt.due <= now;
    let of = kinds.get(&debt.of);
    let of = of.map_or_else(|| debt.of.clone(), |kind| the(&kind.name));
    let (day, date) = (day(debt.due), debt.due.after(-1.).day_name());
    let date = if day == date {
        date
    } else {
        format!("{day}, {date}")
    };
    let due = if late { "It was due by" } else { "Due by" };
    PackRow {
        name: PEOPLE
            .get(&debt.to)
            .map_or("Somebody", |it| it.name.as_str()),
        place: if late { "overdue" } else { "" },
        amount: kept(written(debt.sum)),
        notes: [format!("For {of}."), format!("{due} {date}."), act].map(kept),
        picture: pack::face(&debt.to),
        coins: Some(debt.sum),
        ..PackRow::default()
    }
}

/// What is on his head in one of the places.
fn price((place, sum): (Place, u32)) -> PackRow {
    let (name, notes) = match place {
        Place::York => (
            "The city of York",
            [
                "They know what you have done there.",
                "Whoever keeps the peace takes you when he sees you.",
                "You pay him, or you sit in the kidcote.",
            ],
        ),
        _ => (
            "Wharram",
            [
                "They know what you have done there.",
                "Henry Rogerson takes you when he sees you.",
                "You answer for it before him.",
            ],
        ),
    };
    PackRow {
        name,
        place: "wanted",
        amount: kept(written(sum)),
        notes,
        picture: Picture::named(if place == Place::York {
            "gate"
        } else {
            "stocks"
        }),
        coins: Some(sum),
        ..PackRow::default()
    }
}

impl Living {
    pub(super) fn debts(&self) -> Vec<PackRow> {
        let act = |debt: &Debt| {
            if debt.own() {
                "You pay it where you took it."
            } else {
                "It is your mother's debt."
            }
        };
        let prices = self.parish.bounties().into_iter().map(price);
        let all = self.parish.owed().into_iter();
        let all = all.map(|(_, it)| row(it, self.parish.now, &self.kinds, act(it).into()));
        prices.chain(all).collect()
    }

    /// What he owes in this house, with its places in the list.
    fn owed(&self, house: &House) -> Vec<(usize, &Debt)> {
        let mut all = self.parish.owed();
        all.retain(|(_, it)| it.to == house.who);
        all
    }

    pub(super) fn debts_to(&self, house: &House) -> Vec<PackRow> {
        let has = self.parish.man.purse.sum();
        let act = |debt: &Debt| match has {
            0 => "You have no money.".into(),
            has if has < debt.sum => format!("X   Pay {} of it", written(has)),
            _ => "X   Pay it".into(),
        };
        let all = self.owed(house).into_iter();
        all.map(|(_, it)| row(it, self.parish.now, &self.kinds, act(it)))
            .collect()
    }

    pub(super) fn repay(&mut self, house: &House, row: usize) {
        if let Some((i, _)) = self.owed(house).get(row).copied() {
            self.parish.repay(i);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{menu::width, parish::traders};

    #[test]
    fn every_line_about_a_debt_fits() {
        let kinds = Kinds::read().unwrap();
        let mut parish = Parish::begin(&kinds, &[]);
        let mut first = parish.debts[0].clone();
        for kind in kinds.iter() {
            first.of.clone_from(&kind.id);
            parish.debts.push(first.clone());
        }
        for days in 0..400 {
            let now = parish.now.after(f64::from(days) * crate::parish::DAY);
            for debt in &mut parish.debts {
                for (name, late) in [("X   Pay 35s 11¾d of it", false), ("", true)] {
                    debt.due = now.after(if late { -86400. } else { 86400. });
                    let row = row(debt, now, &kinds, name.into());
                    for note in row.notes {
                        let wide = width(note, 17.).unwrap_or(0.);
                        assert!(wide < 482., "{note:?} is {wide} wide");
                    }
                }
            }
        }
        assert!(traders().any(|house| house.who != house.seller()));
    }
}
