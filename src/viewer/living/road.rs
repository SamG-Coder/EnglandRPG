//! He leaves by a road. Near the edge of a place he hears where it leads, and
//! when he goes on the picture gets dark. The world stands still then, until
//! the viewer has read the place at the other end (`viewer::road`).
use super::*;
use crate::parish::{Edge, Lock, Road, Travels};

/// Seconds for which the line about the road can be read before the other
/// place is read, in which the picture stands still.
const READS: f32 = 0.6;

#[derive(Default)]
pub(super) struct Ways {
    /// The places for which this start has a scene.
    pub open: Vec<Place>,
    /// He has been far enough from the edge to go over it, and has been told
    /// where the road leads.
    armed: bool,
    told: bool,
    /// The place behind a lock could not be shown. He has to go back into the
    /// lock before it is tried again.
    turned: bool,
    pub trip: Option<Trip>,
}

/// He is on his way to another place.
#[derive(Default)]
pub(super) struct Trip {
    to: Place,
    /// Without one he wakes up there, or has only come out of a lock.
    road: Option<&'static Road>,
    lock: Option<&'static Lock>,
    /// The leg of a journey that begins there.
    leg: Option<Travels>,
    /// The state in which he opens his eyes on a cart that has gone on.
    dreams: Option<Box<Parish>>,
    /// The state with which he wakes up.
    wakes: Option<Box<Parish>>,
    age: f32,
    line: &'static str,
    /// Everything has been found that the other place needs, and what he
    /// leaves is saved.
    ready: bool,
}

impl Trip {
    /// The last picture that he sees of this place has been shown.
    fn is_over(&self) -> bool {
        self.ready && self.age >= FADE + READS
    }
}

/// "The road to York. You are there in about 7 hours on foot".
fn told(road: &Road, rides: bool) -> String {
    let hours = (road.lasts(rides) / 3600.).round();
    let how = if rides { "on horseback" } else { "on foot" };
    let to = road.to.name();
    format!("The road to {to}. It takes about {hours} hours {how}")
}

/// Why nobody sets out now, if he could do something about it.
fn stays(now: &Now) -> Option<&'static str> {
    if now.parish.asked.is_some() {
        return Some("Somebody waits for your answer");
    }
    if now.errand.as_ref().is_some_and(|job| job.busy()) {
        return Some("You cannot take the trough along");
    }
    pack::full(now.parish)
}

impl Ways {
    /// He is on his way for so many seconds more. Returns whether the world
    /// stands still.
    pub fn goes_on(&mut self, dt: f32) -> bool {
        self.trip.iter_mut().for_each(|trip| trip.age += dt);
        self.dark() >= 1.
    }

    pub fn dark(&self) -> f32 {
        let trip = self.trip.as_ref();
        trip.map_or(0., |it| (it.age / FADE).clamp(0., 1.))
    }

    pub fn line(&self) -> Option<(&'static str, f32)> {
        let trip = self.trip.as_ref().filter(|it| !it.line.is_empty())?;
        let alpha = ((trip.age - FADE) / 0.3).clamp(0., 1.);
        (alpha > 0.).then_some((trip.line, alpha))
    }

    /// The state with which he wakes up in another place.
    pub fn wakes(&self) -> Option<&Parish> {
        self.trip.as_ref()?.wakes.as_deref()
    }

    /// Where he is by now.
    pub fn advance(&mut self, now: &mut Now) {
        if self.trip.is_some() {
            return;
        }
        let at = now.view.eye.truncate();
        // Where he can go all the way himself nobody takes him there.
        let whole = self.open.contains(&Place::Way);
        let open = |road: &&Road| self.open.contains(&road.to) && !whole;
        let near = Road::out_of(now.parish.place)
            .filter(open)
            .map(|road| (road, road.edge(at)))
            .find(|(_, edge)| *edge != Edge::Far);
        let Some((road, edge)) = near else {
            (self.armed, self.told) = (true, false);
            return;
        };
        self.armed |= edge == Edge::Near;
        let bound = now.fights() || now.parish.is_held() || now.parish.doom.is_some();
        if bound || now.passage.is_some() {
            return;
        }
        if edge == Edge::Near && !std::mem::replace(&mut self.told, true) {
            now.say(told(road, now.parish.mounted.is_some()));
        }
        if edge == Edge::Over && std::mem::take(&mut self.armed) {
            if let Some(why) = stays(now) {
                now.say(why);
                return;
            }
            self.trip = Some(Trip {
                to: road.to,
                road: Some(road),
                line: legend::kept(format!("The road to {}", road.to.name())),
                ..Trip::default()
            });
        }
    }

    /// He wakes up on a morning in another place, with everything as it was
    /// then.
    pub fn wake(&mut self, parish: Parish) {
        self.trip = Some(Trip {
            to: parish.place,
            wakes: Some(Box::new(parish)),
            age: FADE + READS,
            ..Trip::default()
        });
    }
}

impl Living {
    /// He has shut his eyes beside a carrier, and opens them when they are
    /// nearly there.
    pub(super) fn sleeps_on_the_way(&mut self) {
        if self.ways.trip.is_some() || self.passage.is_some() {
            return;
        }
        let Some((mut then, seconds)) = self.parish.sleeps_on_the_way() else {
            // They have come near while he fell asleep.
            self.parish.paid.iter_mut().for_each(|it| it.sleeps = false);
            return;
        };
        if then.place == self.parish.place {
            self.parish.paid.iter_mut().for_each(|it| it.sleeps = false);
            self.passage = Some(Passage {
                seconds,
                asleep: true,
                age: 0.,
                line: "",
            });
            return;
        }
        torch::burn_down(&mut then, seconds, &self.kinds);
        let dawn = self.parish.now.next(MORNING);
        if dawn.since(then.now) <= 0. {
            then.dawns();
        }
        self.ways.trip = Some(Trip {
            to: then.place,
            dreams: Some(Box::new(then)),
            ..Trip::default()
        });
    }

    /// The place behind this lock was not there in time. The picture is dark
    /// until it is, and no time goes by.
    pub fn goes_over_in_the_dark(&mut self, lock: &'static Lock) {
        let held = self.parish.is_held() || self.parish.doom.is_some();
        if held || self.ways.turned || self.passage.is_some() || self.ways.trip.is_some() {
            return;
        }
        self.ways.trip = Some(Trip {
            to: lock.to,
            lock: Some(lock),
            line: legend::kept(lock.to.name().into()),
            ..Trip::default()
        });
    }

    /// The next leg of his journey is not there, and he has waited for it. The
    /// picture is dark until it is.
    pub fn changes_in_the_dark(&mut self, next: Travels) {
        if self.ways.turned || self.passage.is_some() || self.ways.trip.is_some() {
            return;
        }
        let to = next.here().place;
        self.ways.trip = Some(Trip {
            to,
            leg: Some(next),
            line: legend::kept(to.name().into()),
            ..Trip::default()
        });
    }

    /// He is not behind a lock any more, so he can come out of it once more.
    pub fn is_before_the_locks(&mut self) {
        self.ways.turned = false;
    }

    /// He sets out for this place, and somebody has to see whether it can be
    /// shown.
    pub fn asks_way(&self) -> Option<Place> {
        let trip = self.ways.trip.as_ref().filter(|it| !it.ready)?;
        Some(trip.to)
    }

    /// It can. What he leaves is saved, so that he is still here if the game
    /// ends on the road. Without that he does not go.
    pub fn may_go(&mut self) {
        if let Err(reason) = self.save() {
            eprintln!("The village was not saved: {reason:#}");
            // Whoever wakes up on another morning cannot stay.
            if self.ways.wakes().is_none() {
                self.goes_nowhere("The game could not be saved, so you stay here");
            }
        }
        if let Some(trip) = &mut self.ways.trip {
            trip.ready = true;
        }
    }

    /// He stays where he is, and hears why. True if he was to wake up there: it
    /// is that morning all the same, though in this place.
    pub fn goes_nowhere(&mut self, why: impl Into<String>) -> bool {
        let trip = self.ways.trip.take();
        self.ways.turned = true;
        let wakes = trip.filter(|it| it.wakes.is_some());
        if let Some(trip) = &wakes {
            self.ways.open.retain(|it| *it != trip.to);
        }
        self.cue = Some((legend::kept(why.into()), 2. * SAID));
        wakes.is_some()
    }

    /// The picture is dark, and he can go on in the other place. Returns which
    /// one that is, and the state with which he arrives there.
    pub fn sets_out(&self) -> Option<(Place, Parish)> {
        let trip = self.ways.trip.as_ref().filter(|it| it.is_over())?;
        if let Some(there) = trip.wakes.as_ref().or(trip.dreams.as_ref()) {
            return Some((trip.to, Parish::clone(there)));
        }
        let mut parish = self.parish.clone();
        if let Some(next) = trip.leg {
            parish = parish.waits_on(next);
            let seconds = parish.now.since(self.parish.now);
            torch::burn_down(&mut parish, seconds, &self.kinds);
            parish.dawns();
        }
        if let Some(lock) = trip.lock {
            parish.crosses(lock, &mut self.waits_behind(lock));
        }
        if let Some(road) = trip.road {
            let dawn = parish.now.next(MORNING);
            let seconds = road.lasts(parish.mounted.is_some());
            torch::burn_down(&mut parish, seconds, &self.kinds);
            parish.travels(road);
            if dawn.since(parish.now) <= 0. {
                parish.dawns();
            }
        }
        Some((trip.to, parish))
    }

    /// He is there now, and hears where that is and how late it is.
    pub fn is_there(&mut self) {
        let (place, now) = (self.parish.place, self.parish.now);
        let hour = now.hour_name(place);
        let line = format!("{}. {}. {hour}", place.name(), now.day_name());
        self.cue = Some((legend::kept(line), 2. * SAID));
        self.keep();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::viewer::living::folk::tests::Stage;

    const PLACES: &str = r#"{ "about": "",
        "lanes": [{ "name": "lane", "points": [[-170, 60], [-150, 60]] }],
        "places": [
        { "id": "barn", "at": [-150, 60], "faces": [-1, 0], "does": "work", "basis": "C" }
    ] }"#;
    const ROUNDS: &str = r#"{ "about": "", "days": [
        { "id": "out", "basis": "C", "legs": [
            { "from": 0.2, "to": "barn" }, { "from": 12, "to": "barn" }] }
    ], "rounds": [
        { "who": "alan", "pace": 1.35, "work": "out" }
    ] }"#;

    /// He stands on the road to York, so many metres before the edge.
    fn on_the_road(before: f32) -> Stage {
        let eye = Vec2::new(-160., 90.);
        let ends = [Vec2::new(-220., 40.), Vec2::new(-120., 140.)];
        let floor = Footing::level(ends, eye).unwrap();
        let mut it = Stage::elsewhere(&["william", "alan"], [PLACES, ROUNDS], floor, eye);
        it.living.may_reach(vec![Place::York]);
        goes(&mut it, before);
        it.draw(0.);
        it
    }

    fn goes(it: &mut Stage, before: f32) {
        let road = Road::between(Place::Wharram, Place::York).unwrap();
        it.moves(road.before(before));
    }

    #[test]
    fn he_goes_to_york_when_he_goes_on_over_the_edge() {
        for hz in [30., 60., 144.] {
            let mut it = on_the_road(20.);
            it.run(hz, 0.5);
            assert!(it.living.cue().is_none() && it.living.asks_way().is_none());
            goes(&mut it, 8.);
            it.run(hz, 0.5);
            let said = it.living.cue().unwrap().0;
            assert_eq!(said, "The road to York. It takes about 7 hours on foot");
            assert!(it.living.asks_way().is_none());
            goes(&mut it, -0.3);
            it.run(hz, 0.1);
            assert_eq!(it.living.asks_way(), Some(Place::York));
            assert!(it.living.dark() > 0. && !it.living.still());
            // He does not set out before it is known that he can.
            it.run(hz, 3.);
            let before = it.living.parish.now;
            assert!(it.living.still() && it.living.sets_out().is_none());
            it.living.may_go();
            assert!(it.living.asks_way().is_none());
            it.run(hz, 1.);
            // The clock stands still while the picture is dark.
            assert_eq!(it.living.parish.now, before);
            let (line, light) = it.living.line().unwrap();
            assert!(line == "The road to York" && light == 1.);
            let (to, parish) = it.living.sets_out().unwrap();
            assert!(to == Place::York && parish.place == Place::York);
            let hours = parish.now.since(it.living.parish.now) / 3600.;
            assert!((7. ..7.5).contains(&hours), "{hours}");
            assert_eq!(it.living.parish.place, Place::Wharram);
        }
    }

    #[test]
    fn a_game_that_begins_at_the_edge_does_not_leave() {
        let mut it = on_the_road(-0.5);
        it.run(60., 1.);
        assert!(it.living.asks_way().is_none());
        goes(&mut it, 1.);
        it.run(60., 1.);
        goes(&mut it, -0.5);
        it.run(60., 1.);
        assert!(it.living.asks_way().is_none());
        // Once he has come away from it he can.
        goes(&mut it, 3.);
        it.run(60., 0.1);
        goes(&mut it, -0.5);
        it.run(60., 0.1);
        assert!(it.living.asks_way().is_some());
    }

    #[test]
    fn whoever_cannot_go_stays_and_hears_why() {
        let mut it = on_the_road(5.);
        goes(&mut it, -0.5);
        it.run(60., 1.);
        assert!(it.living.dark() >= 1.);
        assert!(!it.living.goes_nowhere("York cannot be shown"));
        assert!(it.living.dark() == 0. && it.living.sets_out().is_none());
        assert_eq!(it.living.cue().unwrap().0, "York cannot be shown");
        it.run(60., 1.);
        assert!(it.living.asks_way().is_none());
        // Without a scene for York the edge is only an edge.
        it.living.may_reach(vec![]);
        goes(&mut it, 5.);
        it.run(60., 6.);
        goes(&mut it, -0.5);
        it.run(60., 1.);
        assert!(it.living.asks_way().is_none() && it.living.cue().is_none());
    }

    #[test]
    fn whoever_has_turned_back_behind_a_lock_is_not_taken_there_again() {
        let mut it = on_the_road(20.);
        let lock = Lock::between(Place::Wharram, Place::Way).unwrap();
        it.living.goes_over_in_the_dark(lock);
        assert_eq!(it.living.asks_way(), Some(Place::Way));
        it.living.goes_nowhere("Way cannot be shown");
        it.living.goes_over_in_the_dark(lock);
        assert!(it.living.asks_way().is_none());
        // He goes back into the lock and comes out of it again.
        it.living.is_before_the_locks();
        it.living.goes_over_in_the_dark(lock);
        assert_eq!(it.living.asks_way(), Some(Place::Way));
    }

    #[test]
    fn whoever_dies_goes_back_to_the_place_of_that_morning() {
        let mut it = on_the_road(20.);
        let living = &mut it.living;
        let mut morning = living.parish.clone();
        morning.arrives(Place::York);
        morning.morning = None;
        living.parish.morning = Some(Box::new(morning));
        living.parish.fell = Some(Fell::Dead);
        assert_eq!(living.parish.goes_on_in(), Place::York);
        living.goes_back();
        assert_eq!(living.asks_way(), Some(Place::York));
        living.may_go();
        let (to, parish) = living.sets_out().unwrap();
        assert!(to == Place::York && parish.place == Place::York);
        assert!(parish.fell.is_none() && parish.now == living.parish.now);
        // If that place cannot be shown it is that morning in the village.
        living.goes_back();
        assert!(living.goes_nowhere("York cannot be shown"));
        living.goes_back();
        assert!(living.asks_way().is_none() && living.parish.place == Place::Wharram);
    }
}
