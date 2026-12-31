//! The calendar of the parish and what stands in the sky above it. Dates are
//! those of the old calendar. The hour is the sun's own, as on a dial: at
//! noon it stands in the south. Nobody here has a clock.
use super::Place;
use glam::{Mat3, Vec3};
use serde::{Deserialize, Serialize};

const HOUR: f64 = 3600.;
pub const DAY: f64 = 24. * HOUR;
/// The day number of the astronomers for 1 September 1368, a Friday.
const FIRST: i64 = 2_220_964;
/// Degrees north. The church of the village stands at 54° 4'.
pub(super) const HOME: f64 = 54.07;

const DAYS: [&str; 7] = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
];
const MONTHS: [&str; 12] = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
];
/// He gets up at this hour.
pub const MORNING: f64 = 5.;
const NUMBERS: [&str; 13] = [
    "no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
    "twelve",
];

/// "Eleven", or the figures from thirteen on, as a sentence begins.
pub(super) fn count(n: usize) -> String {
    NUMBERS.get(n).map_or_else(
        || n.to_string(),
        |word| word[..1].to_uppercase() + &word[1..],
    )
}

/// Seconds since the midnight before 1 September 1368.
#[derive(Clone, Copy, Debug, PartialEq, PartialOrd, Serialize, Deserialize)]
#[serde(transparent)]
pub struct Moment(f64);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Date {
    pub year: i64,
    /// January is 1.
    pub month: usize,
    pub day: i64,
}

impl Date {
    /// A day in the files, such as "1368-09-29".
    pub(super) fn read(text: &str) -> Self {
        let parts = text.split('-').map(|part| part.parse().ok());
        let parts: Option<Vec<i64>> = parts.collect();
        let Some([year, month, day]) = parts.as_deref() else {
            panic!("{text:?} is not a day");
        };
        Self {
            year: *year,
            month: *month as usize,
            day: *day,
        }
    }
}

/// Where sun and moon stand, as directions from the ground: east, north, up.
#[derive(Clone, Copy, Debug)]
pub struct Heavens {
    pub sun: Vec3,
    pub moon: Vec3,
    /// How much of the moon's face is lit, up to one.
    pub lit: f32,
}

fn number(d: Date) -> i64 {
    let month = d.month as i64;
    let a = (14 - month) / 12;
    let y = d.year + 4800 - a;
    d.day + (153 * (month + 12 * a - 3) + 2) / 5 + 365 * y + y.div_euclid(4) - 32083
}

impl Moment {
    pub fn at(date: Date, hour: f64) -> Self {
        Self((number(date) - FIRST) as f64 * DAY + hour * HOUR)
    }

    pub fn after(self, seconds: f64) -> Self {
        Self(self.0 + seconds)
    }

    pub fn since(self, earlier: Self) -> f64 {
        self.0 - earlier.0
    }

    pub fn is_sound(self) -> bool {
        // A few years on either side of the story.
        self.0.abs() < 4000. * DAY
    }

    pub fn day_number(self) -> i64 {
        FIRST + self.0.div_euclid(DAY) as i64
    }

    /// From nothing at midnight to less than 24.
    pub fn hour(self) -> f64 {
        self.0.rem_euclid(DAY) / HOUR
    }

    /// The next time that the day reaches this hour.
    pub fn next(self, hour: f64) -> Self {
        let ahead = (hour - self.hour()).rem_euclid(24.);
        self.after(if ahead < 1e-6 { 24. } else { ahead } * HOUR)
    }

    pub fn date(self) -> Date {
        let c = self.day_number() + 32082;
        let d = (4 * c + 3) / 1461;
        let e = c - 1461 * d / 4;
        let m = (5 * e + 2) / 153;
        Date {
            year: d - 4800 + m / 10,
            month: (m + 3 - 12 * (m / 10)) as usize,
            day: e - (153 * m + 2) / 5 + 1,
        }
    }

    /// Monday is 0.
    pub fn weekday(self) -> usize {
        self.day_number().rem_euclid(7) as usize
    }

    /// "Tuesday the 5th of September"
    pub fn day_name(self) -> String {
        let Date { month, day, .. } = self.date();
        let nth = match (day % 10, day / 10) {
            (1, 0 | 2 | 3) => "st",
            (2, 0 | 2) => "nd",
            (3, 0 | 2) => "rd",
            _ => "th",
        };
        let name = DAYS[self.weekday()];
        format!("{name} the {day}{nth} of {}", MONTHS[month - 1])
    }

    /// "Two hours before noon", told by what the sky shows.
    pub fn hour_name(self, place: Place) -> String {
        let [rise, set] = place.daylight(self);
        let hour = self.hour();
        let marks = [
            (set - 24., "sunset"),
            (0., "midnight"),
            (rise, "sunrise"),
            (12., "noon"),
            (set, "sunset"),
            (24., "midnight"),
        ];
        let near = |m: &&(f64, &str)| (hour - m.0).abs();
        let &(at, mark) = (marks.iter())
            .min_by(|a, b| near(a).total_cmp(&near(b)))
            .expect("the day has marks");
        let away = (hour - at).abs();
        let side = if hour < at { "before" } else { "after" };
        match (away * 2.).round() as usize {
            0 if mark == "noon" || mark == "midnight" => {
                format!("{}{}", mark[..1].to_uppercase(), &mark[1..])
            }
            0 => format!("At {mark}"),
            1 => format!("Half an hour {side} {mark}"),
            2 => format!("An hour {side} {mark}"),
            halves => {
                let whole = NUMBERS[halves / 2];
                let half = if halves % 2 == 1 { " and a half" } else { "" };
                let first = whole[..1].to_uppercase();
                format!("{first}{}{half} hours {side} {mark}", &whole[1..])
            }
        }
    }

    /// The hours of sunrise and sunset on this day in the village.
    pub fn daylight(self) -> [f64; 2] {
        self.daylight_at(HOME)
    }

    /// The same so many degrees north.
    pub(super) fn daylight_at(self, north: f64) -> [f64; 2] {
        let noon = Self(self.0.div_euclid(DAY) * DAY + 12. * HOUR);
        let [_, fall] = noon.sun();
        // The upper edge shows when the middle is still 50' below.
        let (sin, cos) = north.to_radians().sin_cos();
        let low = (-50f64 / 60.).to_radians().sin();
        let turn = ((low - sin * fall.sin()) / (cos * fall.cos())).clamp(-1., 1.);
        let half = turn.acos().to_degrees() / 15.;
        [12. - half, 12. + half]
    }

    /// Centuries since the first day of the year 2000.
    fn century(self) -> f64 {
        // Midnight is half a day before the number of the day.
        (self.0 / DAY + FIRST as f64 - 0.5 - 2_451_545.) / 36525.
    }

    /// The sun's place along the sky's equator from the spring point, and
    /// north of it. Radians. Good to a hundredth of a degree in our time and
    /// a few of them in that of the game.
    fn sun(self) -> [f64; 2] {
        let t = self.century();
        let m = (357.52911 + t * (35999.05029 - t * 0.0001537)).to_radians();
        let middle = (1.914602 - 0.004817 * t) * m.sin()
            + (0.019993 - 0.000101 * t) * (2. * m).sin()
            + 0.000289 * (3. * m).sin();
        let along = 280.46646 + t * (36000.76983 + t * 0.0003032) + middle;
        tilted(along.to_radians(), 0., t)
    }

    /// The same for the moon, good to about a degree.
    fn moon(self) -> [f64; 2] {
        let t = self.century();
        let sin = |a: f64, b: f64| (a + b * t).to_radians().sin();
        // Slow terms that the usual short form leaves out near our own time.
        let slow = t * t;
        let own = 134.963 + 477198.867 * t + 0.0087 * slow;
        let own = |shift: f64, by: f64| (own + shift + by * t).to_radians().sin();
        let along = 218.316 + 481267.881 * t - 0.0016 * slow
            + 6.289 * own(0., 0.)
            + 1.274 * sin(100.74, 413335.36)
            + 0.658 * sin(235.70, 890534.22)
            + 0.214 * own(134.963, 477198.867)
            - 0.186 * sin(357.53, 35999.05)
            - 0.114 * sin(186.54, 966404.03);
        let across = 5.128 * (93.27 + 483202.02 * t - 0.0037 * slow).to_radians().sin()
            + 0.281 * sin(228.2, 960400.89)
            - 0.278 * sin(318.3, 6003.15)
            - 0.173 * sin(217.6, -407332.21);
        tilted(along.to_radians(), across.to_radians(), t)
    }

    /// Turns a direction among the stars into one from the ground. The first
    /// axis is the spring point of that year, the third the pole.
    fn stars(self, north: f64) -> Mat3 {
        // The sun is south at noon.
        let turned = (self.hour() - 12.) * std::f64::consts::TAU / 24. + self.sun()[0];
        turn_of_the_sky(turned, north)
    }

    /// What stands over the village.
    pub fn heavens(self) -> Heavens {
        self.heavens_at(HOME)
    }

    pub(super) fn heavens_at(self, north: f64) -> Heavens {
        let (sun, moon, stars) = (self.sun(), self.moon(), self.stars(north));
        let [s, m] = [sun, moon].map(|[a, d]| {
            let v = [a.cos() * d.cos(), a.sin() * d.cos(), d.sin()];
            Vec3::from(v.map(|x| x as f32))
        });
        Heavens {
            sun: (stars * s).normalize(),
            moon: (stars * m).normalize(),
            lit: 0.5 * (1. - s.dot(m)),
        }
    }
}

/// From the path of the sun to the equator of the sky.
fn tilted(along: f64, across: f64, t: f64) -> [f64; 2] {
    let tilt = (23.439291 - 0.0130042 * t).to_radians();
    let up = across.sin() * tilt.cos() + across.cos() * tilt.sin() * along.sin();
    let y = along.sin() * tilt.cos() - across.tan() * tilt.sin();
    [y.atan2(along.cos()), up.asin()]
}

fn turn_of_the_sky(turned: f64, north: f64) -> Mat3 {
    let (sin, cos) = turned.sin_cos();
    let (high, wide) = north.to_radians().sin_cos();
    // The spring point, the point a quarter turn east of it, and the pole.
    let column = |v: [f64; 3]| Vec3::from(v.map(|x| x as f32));
    Mat3::from_cols(
        column([-sin, -cos * high, cos * wide]),
        column([cos, -sin * high, sin * wide]),
        column([0., wide, high]),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn on(year: i64, month: usize, day: i64, hour: f64) -> Moment {
        Moment::at(Date { year, month, day }, hour)
    }

    #[test]
    fn the_story_begins_on_a_tuesday_and_the_calendar_keeps_its_days() {
        let start = on(1368, 9, 5, 6.);
        assert_eq!(start.day_name(), "Tuesday the 5th of September");
        assert_eq!(on(1368, 9, 1, 0.), Moment(0.));
        // The feasts and days that the story names.
        for ((y, m, d), day) in [
            ((1368, 9, 8), "Friday"),
            ((1368, 9, 29), "Friday"),
            ((1368, 12, 25), "Monday"),
            ((1369, 4, 1), "Sunday"),
            ((1369, 11, 11), "Sunday"),
        ] {
            let at = on(y, m, d, 12.);
            assert_eq!(DAYS[at.weekday()], day, "{y}-{m}-{d}");
        }
        // Every day follows the one before, over a leap year.
        let mut last = on(1367, 12, 31, 12.);
        for _ in 0..800 {
            let next = last.after(DAY);
            let (a, b) = (last.date(), next.date());
            assert_eq!(Moment::at(b, 12.), next);
            assert_eq!(next.weekday(), (last.weekday() + 1) % 7);
            assert!(b.day == a.day + 1 || b.day == 1);
            last = next;
        }
        assert_eq!(on(1368, 2, 28, 12.).after(DAY).date().day, 29);
    }

    #[test]
    fn a_winter_day_is_shorter_at_loch_ness() {
        let day = on(1369, 12, 13, 12.);
        let long = |place: Place| {
            let [rise, set] = place.daylight(day);
            set - rise
        };
        // About seven and a quarter hours at York and an hour less there.
        assert!(
            (7.2..7.6).contains(&long(Place::York)),
            "{}",
            long(Place::York)
        );
        assert!((6.4..6.8).contains(&long(Place::Urquhart)));
        let high = |place: Place| place.heavens(day).sun.z.asin().to_degrees();
        let lower = high(Place::York) - high(Place::Urquhart);
        assert!((3.2..3.5).contains(&lower), "{lower}");
        // Nobody sees the sun leap where he goes from one place into the next.
        for lock in Place::ALL.into_iter().flat_map(crate::parish::Lock::out_of) {
            assert!((lock.from.latitude() - lock.to.latitude()).abs() < 1.);
        }
    }

    #[test]
    fn hours_are_told_by_the_sky() {
        let [rise, set] = on(1368, 9, 5, 0.).daylight();
        // About a week before day and night are equal.
        assert!((5.4..5.6).contains(&rise) && (18.4..18.6).contains(&set));
        let name = |hour: f64| on(1368, 9, 5, hour).hour_name(Place::Wharram);
        assert_eq!(name(12.1), "Noon");
        assert_eq!(name(10.), "Two hours before noon");
        assert_eq!(name(13.5), "One and a half hours after noon");
        assert_eq!(name(rise), "At sunrise");
        assert_eq!(name(set + 0.5), "Half an hour after sunset");
        assert_eq!(name(23.8), "Midnight");
        assert_eq!(name(0.9), "An hour after midnight");
        let evening = on(1368, 9, 5, 21.);
        assert_eq!(evening.next(6.).since(evening), 9. * HOUR);
        assert_eq!(evening.next(21.).since(evening), DAY);
    }

    #[test]
    fn the_sun_goes_from_east_through_south_to_west() {
        let at = |hour: f64| on(1368, 9, 5, hour).heavens().sun;
        let noon = at(12.);
        assert!(noon.x.abs() < 1e-3 && noon.y < 0.);
        // The new calendar calls this the 13th of September.
        assert!((noon.z.asin().to_degrees() - 39.8).abs() < 0.5);
        assert!(at(6.).x > 0.9 && at(18.).x < -0.9);
        assert!(at(0.).z < -0.4);
        // Midsummer and midwinter, eight days earlier than today.
        let high = |m, d| on(1368, m, d, 12.).heavens().sun.z.asin().to_degrees();
        assert!((high(6, 13) - 59.4).abs() < 0.2, "{}", high(6, 13));
        assert!((high(12, 13) - 12.4).abs() < 0.2, "{}", high(12, 13));
    }

    #[test]
    fn the_moon_keeps_its_known_dates() {
        // The old calendar was 13 days behind in 1999 and 2000. New moon on
        // 6 January 2000 at 18:14, full on 21 January at 04:41, and the sun
        // darkened over Cornwall on 11 August 1999 at 11:10 of London time.
        let lit = |y, m, d, hour: f64| {
            let at = on(y, m, d, hour);
            at.heavens().lit
        };
        assert!(lit(1999, 12, 24, 18.) < 0.004);
        assert!(lit(2000, 1, 8, 5.) > 0.996);
        let dark = on(1999, 7, 29, 11.).heavens();
        assert!(dark.sun.angle_between(dark.moon).to_degrees() < 1.5);
        // From one new moon to the next in the year of the story.
        let mut turns = vec![];
        let mut last = [1., 1.];
        for h in 0..24 * 120 {
            let now = on(1368, 9, 1, 0.).after(f64::from(h) * HOUR).heavens().lit;
            if last[1] < last[0] && last[1] <= now {
                turns.push(h);
            }
            last = [last[1], now];
        }
        for pair in turns.windows(2) {
            let days = f64::from(pair[1] - pair[0]) / 24.;
            assert!((29.2..29.9).contains(&days), "{days}");
        }
        assert!(turns.len() >= 3);
    }

    #[test]
    fn the_stars_turn_round_the_pole() {
        let at = |hour: f64| on(1368, 9, 5, hour).stars(HOME);
        let pole = at(3.) * Vec3::Z;
        assert!((pole.z.asin().to_degrees() - 54.07).abs() < 0.01 && pole.y > 0.);
        for hour in [0., 7., 19.] {
            let m = at(hour);
            assert!((m * m.transpose()).abs_diff_eq(Mat3::IDENTITY, 1e-6));
            assert!(m.determinant() > 0.9);
            assert!((m * Vec3::Z).abs_diff_eq(pole, 1e-5));
        }
    }
}
