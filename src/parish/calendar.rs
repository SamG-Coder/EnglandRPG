//! The days on which nobody works: Sundays and the great feasts. The list is
//! the one of the story (`assets/story/work.json`).
use super::{Date, Moment, time::DAY};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

#[derive(Deserialize)]
struct Calendar {
    /// By month and day, such as "09-29".
    fixed: BTreeMap<String, String>,
    /// By the number of days after Easter.
    from_easter: BTreeMap<i64, String>,
    /// From one day to another, over the turn of the year.
    closed: Vec<[String; 3]>,
}

static CALENDAR: LazyLock<Calendar> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct Story {
        calendar: Calendar,
    }
    let story: Story = serde_json::from_str(super::WORK).expect("the calendar of the story");
    story.calendar
});

/// Easter Sunday of the old calendar.
fn easter(year: i64) -> Date {
    let moon = (19 * (year % 19) + 15) % 30;
    let ahead = (2 * (year % 4) + 4 * (year % 7) - moon + 34) % 7;
    let day = moon + ahead + 114;
    Date {
        year,
        month: (day / 31) as usize,
        day: day % 31 + 1,
    }
}

impl Moment {
    /// Month and day, such as "09-29".
    fn in_the_year(self) -> String {
        let date = self.date();
        format!("{:02}-{:02}", date.month, date.day)
    }

    /// The feast on this day, out of those with a date of their own and those
    /// that go with Easter.
    pub(super) fn feast<'a>(
        self,
        fixed: &'a BTreeMap<String, String>,
        from_easter: &'a BTreeMap<i64, String>,
    ) -> Option<&'a str> {
        let date = self.date();
        let since = Self::at(date, 0.).since(Self::at(easter(date.year), 0.));
        (fixed.get(&self.in_the_year()))
            .or_else(|| from_easter.get(&((since / DAY).round() as i64)))
            .map(String::as_str)
    }

    /// Why nobody works on this day, if so.
    pub fn rest_day(self) -> Option<&'static str> {
        let all = &*CALENDAR;
        let day = self.in_the_year();
        let closed = |[from, to, _]: &&[String; 3]| day >= *from || day <= *to;
        (self.feast(&all.fixed, &all.from_easter))
            .or_else(|| Some(all.closed.iter().find(closed)?[2].as_str()))
            .or((self.weekday() == 6).then_some("Sunday"))
    }

    /// Whether the mills grind now: by daylight, and on no day of rest.
    pub fn grinds(self) -> bool {
        let [up, down] = self.daylight();
        (up..down).contains(&self.hour()) && self.rest_day().is_none()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nobody_works_on_sundays_and_on_the_feasts_of_the_story() {
        let on = |year, month, day| Moment::at(Date { year, month, day }, 9.).rest_day();
        assert_eq!(on(1368, 9, 5), None);
        assert_eq!(on(1368, 9, 8), Some("Our Lady's birthday"));
        assert_eq!(on(1368, 9, 10), Some("Sunday"));
        assert_eq!(on(1368, 9, 29), Some("Michaelmas"));
        let easter = easter(1369);
        assert_eq!((easter.month, easter.day), (4, 1));
        assert_eq!(on(1369, 3, 30), Some("Good Friday"));
        assert_eq!(on(1369, 4, 1), Some("Sunday"));
        assert_eq!(on(1369, 4, 2), Some("Easter Monday"));
        assert_eq!(on(1369, 5, 10), Some("Ascension Day"));
        assert!(on(1368, 12, 28).is_some() && on(1369, 1, 5).is_some());
        assert_eq!(on(1369, 1, 9), None);
        // Every Sunday, and about forty other days in a year.
        let days = (0..365).filter(|&n| {
            let day = Moment::at(
                Date {
                    year: 1368,
                    month: 9,
                    day: 1,
                },
                12.,
            );
            day.after(f64::from(n) * DAY).rest_day().is_some()
        });
        assert!((85..100).contains(&days.count()));
    }
}
