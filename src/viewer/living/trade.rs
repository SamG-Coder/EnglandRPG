//! Buying, selling, mending, and working for others (`parish::trade`,
//! `parish::work`). Whoever sells has to be there, awake and at his trade.
//! The page shows his price before anything changes hands.
use super::*;
use crate::{
    menu::{PackRow, Shelf},
    parish::{
        At, DOUGH, House, Job, Kind, Line, Moment, No, REAPERS, Shut, Visit, Wage, Why,
        money::written, traders,
    },
    people::joint,
};
use legend::kept;
use pack::{PEOPLE, Person, heap, place, state, the};

/// Metres at which he can talk to somebody.
const REACH: f32 = 2.2;
/// Seconds that a smith needs for a penny's work.
const PENNYWORTH: f64 = 3600.;
/// Seconds of the village in which somebody still minds him after they have
/// traded.
const MINDS: f64 = 60.;
/// Metres at which nobody sees who brings the trough home.
const AWAY: f32 = 25.;

/// Somebody he could trade with now.
struct Seller {
    at: Vec3,
    frame: usize,
    house: &'static House,
}

/// Whom he trades with, and which man of the picture that is.
pub(super) struct With {
    pub frame: usize,
    visit: Visit,
}

/// Something that goes on in the dark until this moment.
struct Busy {
    until: Moment,
    job: Option<&'static Job>,
    /// What he hears afterwards.
    line: String,
}

#[derive(Default)]
pub(super) struct Trade {
    sellers: Vec<Seller>,
    pub with: Option<With>,
    /// He wants to see the page.
    pub asked: bool,
    busy: Option<Busy>,
    /// The day on which the trough came to the oven.
    brought: Option<Moment>,
}

/// Offers of this system. Sellers have their place in the list.
const CARRY: usize = usize::MAX;

fn person(id: &str) -> Option<&'static Person> {
    PEOPLE.get(id)
}

fn name(id: &str) -> &'static str {
    person(id).map_or("Somebody", |it| it.name.as_str())
}

fn paid(wage: &Wage, what: &str) -> String {
    format!("{} pays you {} {what}", name(&wage.who), written(wage.sum))
}

impl System for Trade {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let peace = (now.bout.as_ref()).is_none_or(|bout| bout.duel.bare());
        if now.loaded() || now.fights() || !peace {
            return vec![];
        }
        let sellers = self.sellers.iter().enumerate().map(|(id, it)| Offer {
            at: it.at,
            reach: REACH,
            line: kept(format!("Trade with {}", name(&it.house.who))),
            id,
        });
        let reapers = Job::of(REAPERS).filter(|job| now.parish.hires(job).is_ok());
        let oven = now.errand.as_ref().filter(|job| job.delivered());
        let carry = reapers.and(oven).map(|job| Offer {
            at: job.boards()[1],
            reach: REACH,
            line: "Carry for the reapers until sunset",
            id: CARRY,
        });
        sellers.chain(carry).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if id == CARRY && now.is_held_up() {
            return Ok(());
        }
        if let (CARRY, Some(job)) = (id, Job::of(REAPERS)) {
            let seconds = self.work(job, now.parish);
            now.let_pass(seconds, false);
        } else if let Some(it) = self.sellers.get(id) {
            let eyes = now.view.eye.truncate();
            now.parish.call(&it.house.who, eyes, MINDS);
            self.with = Some(With {
                frame: it.frame,
                visit: Visit::new(it.house),
            });
            self.asked = true;
        }
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.sellers.clear();
        for house in traders() {
            let frame = now.cast.iter().position(|who| *who == house.who);
            if let Some(frame) = frame.filter(|_| now.parish.at_work(&house.who))
                && let Some(body) = frames.get(frame)
            {
                let at = body.joint(joint::PELVIS).point(Vec3::Z);
                self.sellers.push(Seller { at, frame, house });
            }
        }
        self.trough(now);
        if let Some(it) = self.busy.take_if(|it| now.parish.now >= it.until) {
            let line = it.job.map_or(it.line, |job| match now.parish.earn(job) {
                Some(wage) => paid(&wage, "for the day"),
                // Something was brought to him meanwhile, and he paid for it.
                None => format!("{} has no money left to pay you", name(&job.who)),
            });
            // It is dark. He hears it when he can see again.
            self.busy = Some(Busy {
                until: now.parish.now,
                job: None,
                line,
            });
        }
        if now.dt > 0.
            && let Some(it) = self.busy.take_if(|it| now.parish.now >= it.until)
        {
            now.say(it.line);
        }
        Ok(())
    }
}

impl Trade {
    /// He works until the end of the day. Returns for how many seconds.
    fn work(&mut self, job: &'static Job, parish: &Parish) -> f64 {
        let seconds = parish.now.next(job.hours[1]).since(parish.now);
        self.busy = Some(Busy {
            until: parish.now.after(seconds - 1.),
            job: Some(job),
            line: String::new(),
        });
        seconds
    }

    /// Whoever has asked for the dough pays for it once a day. In the night
    /// the trough comes home, where nobody sees it.
    fn trough(&mut self, now: &mut Now) {
        let Some(errand) = &mut now.errand else {
            return;
        };
        if !errand.delivered() {
            self.brought = None;
            return;
        }
        let Some(brought) = self.brought else {
            self.brought = Some(now.parish.now);
            let job = Job::of(DOUGH);
            if let Some(wage) = job.and_then(|job| now.parish.earn(job)) {
                now.say(paid(&wage, "for the dough"));
            }
            return;
        };
        let boards = errand.boards();
        let seen = boards.map(|at| at.distance(now.view.eye) < AWAY);
        if now.parish.now.date() != brought.date() && (seen == [false; 2] || now.dt == 0.) {
            errand.reset();
        }
    }
}

/// Why it does not come to a deal. `he` is whoever trades with him.
fn refusal(no: No, he: &str, price: Option<u32>, buys: bool, owner: Option<&str>) -> String {
    let price = price.map(written).unwrap_or_default();
    match no {
        No::Money(has) if buys => format!("{he} asks {price}. You have only {}.", written(has)),
        No::Money(has) => format!("{he} would give {price}, but has only {}.", written(has)),
        No::Strange => format!("{he} has no use for it."),
        No::Theirs => format!(
            "{he} knows that it belongs to {}.",
            pack::owner(owner.unwrap_or_default())
        ),
        No::Bitten => format!("{he} does not want what is left of it."),
        No::Whole => "There is nothing to mend.".into(),
    }
}

/// Why there is no work, in two lines.
fn shut(why: Shut, he: &str) -> [String; 2] {
    let line = match why {
        Shut::Season => "There is no such work at this time of the year.".into(),
        Shut::RestDay("Sunday") => "Nobody works on a Sunday.".into(),
        Shut::RestDay(feast) => {
            return ["Nobody works today.".into(), format!("It is {feast}.")];
        }
        Shut::Done(1) => format!("{he} needs you again tomorrow."),
        Shut::Done(days) => format!("{he} needs you again in {days} days."),
        Shut::Early => "It is too early for that.".into(),
        Shut::Late => "It is too late in the day for that.".into(),
        Shut::Money => format!("{he} has no money to pay you."),
    };
    [String::new(), line]
}

fn why(it: Option<Why>, who: &Person, buys: bool) -> String {
    let (he, him) = (who.he(), who.him());
    match it {
        None => String::new(),
        Some(Why::Back) if buys => {
            format!("You can have it back for what {} gave.", he.to_lowercase())
        }
        Some(Why::Back) => format!("{he} takes it back for what you gave."),
        Some(Why::Friend) => format!("{he} asks less, because you worked for {him}."),
        Some(Why::Again) => format!(
            "{he} gives less, because {} has to sell it again.",
            he.to_lowercase()
        ),
        Some(Why::Season(text)) => text.into(),
    }
}

/// How long he works on it, in seconds.
fn mending(price: u32) -> f64 {
    PENNYWORTH * f64::from(price.div_ceil(crate::parish::money::PENNY))
}

fn hours(seconds: f64) -> String {
    match (seconds / 3600.).round() as i64 {
        ..=1 => "an hour".into(),
        n => format!("{n} hours"),
    }
}

fn row<T>(it: &Line<T>, who: &Person, buys: bool, place: &'static str) -> PackRow {
    let price = it.price.map(written).unwrap_or_default();
    let kind: &Kind = it.kind;
    let weight = kind.weight(&crate::parish::Thing {
        count: 1,
        ..it.thing.clone()
    });
    let does = match (it.no, buys) {
        (Some(no), _) => refusal(no, who.he(), it.price, buys, it.thing.whose.as_deref()),
        (None, true) => format!("X   Buy it for {price}"),
        (None, false) => format!("X   Sell it for {price}"),
    };
    let state = format!("{} {weight:.2} kg.", state(it.thing, kind));
    PackRow {
        name: kept(heap(it.thing, kind)),
        place,
        amount: kept(price),
        notes: [state, why(it.why, who, buys), does].map(kept),
    }
}

impl Living {
    /// The rows of somebody's page, and his name in capitals.
    pub(super) fn deals(&self, shelf: Shelf) -> (&'static str, Vec<PackRow>) {
        let Self { parish, kinds, .. } = self;
        let Some(With { visit, .. }) = &self.systems.trade.with else {
            return ("", vec![]);
        };
        let Some(who) = person(&visit.house.who) else {
            return ("", vec![]);
        };
        let rows = match shelf {
            Shelf::Buy => {
                let wares = visit.wares(parish, kinds);
                wares.iter().map(|it| row(it, who, true, "")).collect()
            }
            Shelf::Sell => {
                let offers = visit.offers(parish, kinds);
                let row = |it: &Line<At>| row(it, who, false, place(it.at, &parish.man));
                offers.iter().map(row).collect()
            }
            _ => {
                let job = visit.house.work.as_deref().and_then(Job::of);
                let repairs = visit.repairs(parish, kinds);
                let job = job.map(|job| self.job(job, who));
                job.into_iter()
                    .chain(repairs.iter().map(|it| self.repair(it, who)))
                    .collect()
            }
        };
        (kept(who.name.to_uppercase()), rows)
    }

    fn job(&self, job: &Job, who: &Person) -> PackRow {
        let ends = Moment::at(self.parish.now.date(), job.hours[1]).hour_name();
        let [first, second] = match self.parish.hires(job) {
            Ok(()) => [String::new(), "X   Work for the rest of the day".into()],
            Err(no) => shut(no, who.he()),
        };
        let pay = written(self.parish.pay_for(job));
        PackRow {
            name: "Work the bellows until evening",
            place: "",
            amount: kept(if job.food {
                format!("{pay} and food")
            } else {
                pay
            }),
            notes: [
                format!("It lasts until {}.", ends.to_lowercase()),
                first,
                second,
            ]
            .map(kept),
        }
    }

    fn repair(&self, it: &Line<At>, who: &Person) -> PackRow {
        let price = it.price.unwrap_or(0);
        let takes = mending(price);
        let does = match it.no {
            Some(no) => refusal(no, who.he(), it.price, true, None),
            None if self.parish.finishes(&who.id, takes).is_none() => {
                format!("{} cannot finish it before dark.", who.he())
            }
            None => format!("X   Have it mended for {}", written(price)),
        };
        let feast = self.parish.now.rest_day().filter(|_| it.no.is_none());
        let time = if price > 0 {
            format!("It takes {} {}.", who.him(), hours(takes))
        } else {
            String::new()
        };
        let [time, does] = feast.map_or([time, does], |feast| shut(Shut::RestDay(feast), who.he()));
        PackRow {
            name: kept(format!("Mend {}", the(&it.kind.name))),
            place: place(it.at, &self.parish.man),
            amount: kept(it.price.map(written).unwrap_or_default()),
            notes: [state(it.thing, it.kind).into(), time, does].map(kept),
        }
    }

    /// He chooses a row on somebody's page. True if the page closes, because
    /// what they have agreed on takes its time.
    pub(super) fn deal(&mut self, shelf: Shelf, row: usize) -> bool {
        let Some(With { visit, .. }) = &mut self.systems.trade.with else {
            return true;
        };
        let (parish, kinds) = (&mut self.parish, &self.kinds);
        match shelf {
            Shelf::Buy => {
                visit.buy(parish, kinds, row);
            }
            Shelf::Sell => {
                visit.sell(parish, kinds, row);
            }
            _ => {
                return match visit.house.work.as_deref().and_then(Job::of) {
                    Some(job) if row == 0 => {
                        let begins = parish.hires(job).is_ok();
                        if begins {
                            let seconds = self.systems.trade.work(job, &self.parish);
                            self.wait(seconds);
                        }
                        begins
                    }
                    job => self.mend(row - usize::from(job.is_some())),
                };
            }
        }
        false
    }

    /// He leaves a thing with somebody and gets it back when it is mended.
    fn mend(&mut self, row: usize) -> bool {
        let Some(With { visit, .. }) = &self.systems.trade.with else {
            return true;
        };
        let repairs = visit.repairs(&self.parish, &self.kinds);
        let Some((price, thing)) = repairs.get(row).map(|it| (it.price, the(&it.kind.name))) else {
            return false;
        };
        let who = visit.house.who.as_str();
        let Some(takes) = self.parish.finishes(who, mending(price.unwrap_or(0))) else {
            return false;
        };
        let Some(With { visit, .. }) = &mut self.systems.trade.with else {
            return true;
        };
        if visit.repair(&mut self.parish, &self.kinds, row).is_none() {
            return false;
        }
        let who = name(&visit.house.who);
        self.systems.trade.busy = Some(Busy {
            until: self.parish.now.after(takes - 1.),
            job: None,
            line: format!("{who} gives you {thing} back"),
        });
        self.wait(takes);
        true
    }

    /// So many seconds go by in the dark.
    fn wait(&mut self, seconds: f64) {
        self.passage.get_or_insert(Passage {
            seconds,
            asleep: false,
            age: 0.,
            line: "",
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        menu::width,
        parish::{Date, Thing, money::Purse},
    };
    use glam::Vec2;

    /// He stands before the smith on this day of September.
    fn smithy(day: i64, hour: f64) -> Living {
        let men = ["william", "nicholas"].map(str::to_owned);
        let mut it = Living::new(men.to_vec(), &["short-linen".into()], None).unwrap();
        let (year, month) = (1368, 9);
        it.parish.now = Moment::at(Date { year, month, day }, hour);
        it.parish.man.sword = None;
        let house = traders().find(|house| house.who == "nicholas").unwrap();
        it.systems.trade.with = Some(With {
            frame: 1,
            visit: Visit::new(house),
        });
        it
    }

    fn find(it: &Living, shelf: Shelf, name: &str) -> (usize, PackRow) {
        let (who, rows) = it.deals(shelf);
        assert_eq!(who, "NICHOLAS SMYTH");
        let row = rows.iter().position(|row| row.name == name);
        let row = row.unwrap_or_else(|| panic!("no {name}"));
        (row, rows[row])
    }

    /// What he hears when the dark is over.
    fn hears(it: &mut Living) -> &'static str {
        for _ in 0..90 {
            it.pass(1. / 60.);
        }
        let mut floor = Footing::level([Vec2::splat(-4.), Vec2::splat(4.)], Vec2::ZERO).unwrap();
        let view = scene::Camera::new(Vec3::ZERO, Vec3::X, 60.).unwrap();
        let mut now = Now {
            parish: &mut it.parish,
            kinds: &it.kinds,
            cast: &it.cast,
            floor: &mut floor,
            objects: &it.objects,
            bout: None,
            errand: None,
            gate: None,
            view,
            lens: view,
            weather: Default::default(),
            dt: 0.01,
            passed: 0.,
            cue: &mut it.cue,
            passage: &mut it.passage,
        };
        it.systems.trade.advance(&mut now, &mut vec![]).unwrap();
        it.cue.map_or("", |(line, _)| line)
    }

    #[test]
    fn the_page_says_the_price_and_why_somebody_refuses() {
        let mut it = smithy(5, 9.);
        let blade = "The short blade from Durham";
        let (row, line) = find(&it, Shelf::Buy, blade);
        assert_eq!((line.amount, line.place), ("5d", ""));
        assert_eq!(
            line.notes,
            ["In poor repair. 0.80 kg.", "", "X   Buy it for 5d"]
        );
        assert!(!it.deal(Shelf::Buy, row));
        assert_eq!(it.parish.man.purse.sum(), 16);
        let (_, line) = find(&it, Shelf::Buy, "Scabbard");
        assert_eq!(line.notes[2], "He asks 6d. You have only 4d.");
        // It is his now, and could go back.
        let (row, line) = find(&it, Shelf::Sell, blade);
        let back = "He takes it back for what you gave.";
        assert_eq!(line.notes[1..], [back, "X   Sell it for 5d"]);
        // The bellows come first among the work.
        let (at, line) = find(&it, Shelf::Work, "Mend the short blade from Durham");
        assert_eq!((at, line.amount), (1, "4d"));
        assert_eq!(
            line.notes[1..],
            ["It takes him 4 hours.", "X   Have it mended for 4d"]
        );
        assert!(!it.deal(Shelf::Sell, row));
        assert_eq!(it.parish.man.purse.sum(), 36);

        let man = &mut it.parish.man;
        man.carry(Thing::new("loaf"));
        man.carry(Thing {
            whose: Some("walter".into()),
            ..Thing::new("sickle")
        });
        let (_, bread) = find(&it, Shelf::Sell, "Loaf of whole wheat");
        assert_eq!(
            (bread.amount, bread.notes[2]),
            ("", "He has no use for it.")
        );
        let (_, theirs) = find(&it, Shelf::Sell, "Sickle");
        assert_eq!(
            theirs.notes[2],
            "He knows that it belongs to Walter Colynson."
        );
    }

    #[test]
    fn a_day_at_the_bellows_is_paid_once_when_it_is_over() {
        let mut it = smithy(6, 8.);
        let (row, line) = find(&it, Shelf::Work, "Work the bellows until evening");
        assert_eq!((row, line.amount), (0, "2d and food"));
        assert_eq!(line.notes[2], "X   Work for the rest of the day");
        assert!(it.deal(Shelf::Work, row));
        let busy = it.systems.trade.busy.as_ref().unwrap();
        assert_eq!(busy.job.unwrap().id, "smith");
        assert_eq!(it.passage.unwrap().seconds, 9. * 3600.);
        assert_eq!(hears(&mut it), "Nicholas Smyth pays you 2d for the day");
        assert!((17. ..17.1).contains(&it.parish.now.hour()));
        assert_eq!(it.parish.man.purse.sum(), 44);
        assert!(it.systems.trade.busy.is_none());
        // His purse can be empty by then.
        let mut poor = smithy(6, 8.);
        assert!(poor.deal(Shelf::Work, row));
        poor.parish.chests.get_mut("nicholas").unwrap().purse = Purse::of(7);
        let line = "Nicholas Smyth has no money left to pay you";
        assert_eq!((hears(&mut poor), poor.parish.man.purse.sum()), (line, 36));
        let line = |it: &Living| find(it, Shelf::Work, "Work the bellows until evening").1;
        assert_eq!(line(&it).notes[2], "He needs you again in 7 days.");
        let feast = ["Nobody works today.", "It is Our Lady's birthday."];
        assert_eq!(line(&smithy(8, 8.)).notes[1..], feast);
        assert_eq!(line(&smithy(10, 8.)).notes[2], "Nobody works on a Sunday.");
        let mut late = smithy(6, 13.);
        assert_eq!(line(&late).notes[2], "It is too late in the day for that.");
        assert!(!late.deal(Shelf::Work, 0) && late.passage.is_none());
    }

    #[test]
    fn mending_takes_its_hours_and_is_done_by_daylight() {
        let dark = ["It takes him 4 hours.", "He cannot finish it before dark."];
        let feast = ["Nobody works today.", "It is Our Lady's birthday."];
        for (day, hour, refuses) in [(6, 9., None), (6, 16., Some(dark)), (8, 9., Some(feast))] {
            let mut it = smithy(day, hour);
            it.parish.man.sword = Some(Thing {
                worn: 0.6,
                ..Thing::new("castile")
            });
            let (row, line) = find(&it, Shelf::Work, "Mend the sword from Castile");
            assert_eq!(it.deal(Shelf::Work, row), refuses.is_none(), "{line:?}");
            let sword = it.parish.man.sword.as_ref().unwrap();
            if let Some(why) = refuses {
                assert_eq!(line.notes[1..], why);
                assert!(sword.worn == 0.6 && it.passage.is_none());
                // He still sells on that day.
                assert!(find(&it, Shelf::Buy, "Whetstone × 2").1.notes[2].starts_with('X'));
            } else {
                assert_eq!((sword.worn, it.parish.man.purse.sum()), (0., 20));
                // He eats at noon.
                let hours = it.passage.unwrap().seconds / 3600.;
                assert!((4.8..5.4).contains(&hours), "{hours}");
                let line = "Nicholas Smyth gives you the sword from Castile back";
                assert_eq!(hears(&mut it), line);
            }
        }
    }

    #[test]
    fn no_line_about_a_trade_is_too_long_for_the_page() {
        let Some(_) = width("", 17.) else {
            return;
        };
        let fits = |text: &str, wide: f32| {
            let long = width(text, 17.).unwrap();
            assert!(long < wide, "{text:?} is {long} wide");
        };
        let much = Some(3839);
        for who in PEOPLE.values() {
            for no in [
                No::Money(3838),
                No::Strange,
                No::Theirs,
                No::Bitten,
                No::Whole,
            ] {
                for buys in [false, true] {
                    let owner = Some(who.id.as_str());
                    fits(&refusal(no, who.he(), much, buys, owner), 482.);
                }
            }
            for it in [Why::Back, Why::Friend, Why::Again] {
                for buys in [false, true] {
                    fits(&why(Some(it), who, buys), 482.);
                }
            }
        }
        for no in [
            Shut::Season,
            Shut::RestDay("Martinmas, the day of the church's own saint"),
            Shut::Done(6),
            Shut::Early,
            Shut::Late,
            Shut::Money,
        ] {
            shut(no, "She").iter().for_each(|line| fits(line, 482.));
        }
        let mut it = smithy(5, 9.);
        it.parish.man.purse = Purse::of(163);
        let all: Vec<_> = it.kinds.iter().map(|kind| kind.id.clone()).collect();
        for id in all {
            it.parish.man.carry(Thing {
                worn: 0.6,
                ..Thing::new(&id)
            });
        }
        for shelf in Shelf::TRADE {
            for row in it.deals(shelf).1 {
                let middle = width(row.name, 18.).unwrap() + width(row.place, 16.).unwrap();
                assert!(middle < 385., "{} runs into its price", row.name);
                row.notes.iter().for_each(|note| fits(note, 482.));
            }
        }
        assert_eq!(hours(mending(1)), "an hour");
    }
}
