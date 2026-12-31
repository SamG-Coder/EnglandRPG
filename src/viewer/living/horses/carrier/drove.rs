//! Somebody with ponies on a road of her own (`parish::route`), such as Bethoc
//! on the way over the Mounth. Her ponies stand where her road begins. Whoever
//! has paid gets on his, and then she goes ahead on foot with the other one. She
//! waits for him at every halt and wherever he gets off, and she goes through a
//! lock as soon as he does.
use super::{
    ponies::{Track, Train, goes_to},
    route::{FIRST, WHO, offer},
    *,
};
use crate::{
    parish::{
        Moment,
        route::{Haul, ROUTES, Route},
    },
    viewer::input::Reins,
};

/// Seconds of the village after which everything is where the clock has it.
const LEAPT: f64 = 180.;
/// Metres before the end of a leg at which she stops, and how far behind her he
/// can be when they are there.
const ENDS: f32 = 1.;
const BEHIND_HER: f32 = 14.;
/// So far before him she begins, as in ponies.rs.
const BEFORE_HIM: f32 = 9.8;
/// So far she still goes when she has to stop.
const HALTS: f32 = 0.7;
/// So near she has to be to take the rope, in metres.
const TAKES: f32 = 0.4;

/// A leg of the road, as this place shows it.
#[derive(Clone, Copy)]
struct Piece {
    route: &'static Route,
    leg: usize,
    place: Place,
}

impl Track for Piece {
    fn at(&self, gone: f32) -> [Vec2; 2] {
        let run = self.route.leg(self.leg);
        run.at(self.place, gone).expect("a point of her way")
    }

    fn gone(&self, at: Vec2) -> f32 {
        let run = self.route.leg(self.leg);
        run.gone(self.place, at).expect("her way")
    }

    fn pace(&self) -> f32 {
        self.route.pace
    }

    fn says(&self, span: [f32; 2]) -> Option<&str> {
        self.route.leg(self.leg).says(span)
    }
}

pub(in crate::viewer::living::horses) struct Drover {
    route: &'static Route,
    number: usize,
    place: Place,
    train: Train,
    /// The leg on which they are in this place, if they are.
    here: Option<usize>,
    /// She has her pony by the rope.
    leads: bool,
    shut: f32,
    then: Option<Moment>,
    sent: bool,
    brings: Option<[Vec2; 2]>,
    hides: bool,
}

impl Drover {
    /// Those whose road goes through this place, if the start has bodies for
    /// them and for their ponies.
    pub fn all(place: Place, cast: &[String], all: &[Horse]) -> Vec<Self> {
        let routes = ROUTES.iter().enumerate();
        let routes = routes.filter(|(_, it)| it.by == By::Pony && it.goes_through(place));
        routes
            .filter_map(|(number, route)| {
                let guide = cast.iter().position(|who| *who == route.driver)?;
                let mut both = route
                    .horses()
                    .map(|id| all.iter().position(|it| it.own.id == *id));
                let both = [both.next()??, both.next()??];
                Some(Self {
                    route,
                    number,
                    place,
                    train: Train::new(guide, both, all),
                    here: None,
                    leads: false,
                    shut: 0.,
                    then: None,
                    sent: false,
                    brings: None,
                    hides: false,
                })
            })
            .collect()
    }

    pub fn route(&self) -> &'static Route {
        self.route
    }

    /// The number of her among all people.
    pub fn driver(&self) -> usize {
        self.train.guide
    }

    fn id(&self, what: usize) -> usize {
        offer(self.number, what)
    }

    fn track(&self) -> Option<Piece> {
        Some(Piece {
            route: self.route,
            leg: self.here?,
            place: self.place,
        })
    }

    /// The ponies that nobody but her moves.
    pub fn draws(&self, parish: &Parish) -> Vec<usize> {
        if self.here.is_none() {
            return vec![];
        }
        let own = self.route.his.as_deref().unwrap_or_default();
        let taken = parish.left.contains_key(own);
        let his = (!taken).then_some(self.train.his);
        [Some(self.train.first), his]
            .into_iter()
            .flatten()
            .collect()
    }

    /// He has paid for the leg on which she is.
    fn has_paid(&self, parish: &Parish) -> bool {
        let paid = parish.paid.as_ref();
        paid.is_some_and(|it| it.route == self.route.id && Some(it.leg) == self.here)
    }

    /// He sits on her pony, or leads it.
    fn is_with(&self, parish: &Parish) -> bool {
        let own = self.route.his.as_ref();
        own.is_some()
            && [&parish.mounted, &parish.rope]
                .iter()
                .any(|it| it.as_ref() == own)
    }

    /// Where they belong by the clock, if that is in this place.
    fn wish(&self, parish: &Parish) -> Option<Haul> {
        let haul = parish.haul(&self.route.id)?.clone();
        let [from, until] = haul.run().within(self.place)?;
        let last = until - BEFORE_HIM - ENDS;
        (from..last.max(from + 0.1))
            .contains(&haul.gone)
            .then_some(haul)
    }

    /// They are in this place no more.
    fn lets_go(&mut self, parish: &Parish, all: &mut [Horse], floor: &Footing) {
        for who in self.draws(parish) {
            all[who].goes_away(floor);
        }
        (self.here, self.leads) = (None, false);
    }

    /// Everything is where the clock has it, while nobody sees it.
    fn settles(&mut self, parish: &Parish, all: &mut [Horse], floor: &Footing) {
        self.lets_go(parish, all, floor);
        let Some(haul) = self.wish(parish) else {
            return;
        };
        self.here = Some(haul.leg);
        let track = self.track().expect("she is here");
        self.train.stands(&track, haul.gone, all, floor);
        all[self.train.first].stands = None;
        let out = parish.is_out(&haul);
        if parish.mounted.is_some() && self.is_with(parish) && self.has_paid(parish) {
            // He sits on it and has come along, with his eyes shut.
            let there = track.at(self.train.gone[1]);
            let his = self.train.his;
            sets_down(&mut all[his], his as u32, there, 0., floor);
        } else if !parish.left.contains_key(&all[self.train.his].own.id) {
            // It stands there with its saddle on.
            let [at, faces] = track.at(self.train.gone[1]);
            let own = all[self.train.his].own;
            let stands = Stands {
                place: parish::Ground {
                    at,
                    faces,
                    tie: None,
                },
                wears: &own.out,
                loose: false,
            };
            let _ = all[self.train.his].put(self.train.his as u32, stands, floor);
        }
        self.leads = out;
        self.shut = 0.;
        let waits = out || !self.lives_here();
        self.brings = waits.then(|| track.at(self.train.gone[0]));
        // Whoever goes about as on any other day is not put anywhere.
        self.train.put = if waits { self.train.put } else { 0 };
    }

    fn lives_here(&self) -> bool {
        parish::Rounds::at(self.place).lives(&self.route.driver)
    }

    /// The next picture finds everything where the clock has it.
    pub fn forget(&mut self) {
        self.then = None;
    }

    /// Before he goes on: where they are now, and what his pony does.
    pub fn agrees(&mut self, parish: &mut Parish, dt: f32, all: &mut [Horse], floor: &Footing) {
        let now = parish.now;
        let before = self.then.replace(now);
        if before.is_none_or(|then| now.since(then).abs() > LEAPT) {
            self.settles(parish, all, floor);
        }
        let Some(leg) = self.here else {
            return;
        };
        let next = parish.haul(&self.route.id).map(|it| (it.leg, it.run().on));
        if next == Some((leg + 1, true)) {
            // The next leg goes on from the same halt.
            self.here = Some(leg + 1);
        }
        let with = self.is_with(parish);
        if self.has_paid(parish)
            && let Some(paid) = &mut parish.paid
        {
            paid.up = with && self.leads;
        }
        let sleeps = parish.paid.as_ref().is_some_and(|it| it.sleeps);
        let sleeps = sleeps && parish.mounted.is_some() && with;
        let wish = if sleeps { dt / SHUTS } else { -dt / 0.6 };
        self.shut = (self.shut + wish).clamp(0., 1.);
    }

    /// What his pony does if he leaves it to her.
    pub fn reins(&mut self, parish: &Parish, reins: Reins, all: &[Horse]) -> Reins {
        let own = parish.mounted.is_some() && self.is_with(parish) && self.has_paid(parish);
        match self.track().filter(|_| own && self.leads) {
            Some(track) => self.train.reins(&track, reins, all),
            None => reins,
        }
    }

    /// He has shut his eyes, and wants to open them where they are nearly there.
    pub fn is_asleep(&self) -> bool {
        self.shut >= 1.
    }

    /// She has just been put somewhere, and has this side before her.
    pub fn rider(&self, cast: &[String]) -> Option<(String, [Vec2; 2])> {
        self.train.rider(&self.track()?, cast)
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Option<(String, [Vec2; 2])> {
        let there = self.brings.take()?;
        Some((self.route.driver.clone(), there))
    }

    /// Who is gone from the next picture on, once.
    pub fn sends_away(&mut self) -> Option<&'static str> {
        std::mem::take(&mut self.hides).then_some(self.route.driver.as_str())
    }

    pub fn offers(&self, now: &Now, all: &[Horse]) -> Vec<Offer> {
        let haul = now.parish.haul(&self.route.id);
        let Some(own) = haul.filter(|it| Some(it.leg) == self.here && !it.goes) else {
            return vec![];
        };
        let ready = now.parish.awake(&self.route.driver) && now.parish.is_open(self.route);
        let bound = now.parish.paid.is_some() || now.parish.travels.is_some();
        if !ready || bound || now.parish.mounted.is_some() {
            return vec![];
        }
        let name = parish::PEOPLE.get(&self.route.driver);
        let name = name.map_or("her", |it| it.known());
        let (to, fare) = (self.route.leads_to(own.leg), written(self.route.fare()));
        let ride = |at| Offer {
            at,
            reach: NEAR,
            line: kept(format!("Ride to {to} with {name} for {fare}")),
            id: self.id(FARE),
        };
        let load = |at| Offer {
            at,
            reach: NEAR,
            line: kept(format!("Load for {name}, and ride to {to} for that")),
            id: self.id(WORK),
        };
        let his = all[self.train.his].point("seat").map(ride);
        let hers = all[self.train.first].point("seat").map(load);
        [his, hers].into_iter().flatten().collect()
    }

    /// Returns whether it was one of hers, and whether he can get on now.
    pub fn take(&mut self, id: usize, now: &mut Now) -> Option<bool> {
        let what = id.checked_sub(FIRST).map(|_| id);
        let works = match what? {
            it if it == self.id(FARE) => false,
            it if it == self.id(WORK) => true,
            _ => return None,
        };
        if now.parish.man.drawn {
            now.say("Put your sword away first");
        } else if now.parish.rope.is_some() {
            now.say("Your horse cannot come along. Leave it here");
        } else if let Err(why) = now.parish.pays_for_a_seat(self.route, works) {
            now.say(why);
        } else {
            let line = if works {
                "Tie the sacks down well, then, and get on the grey one."
            } else {
                "Get on the grey one. Let her walk behind me, and she will not put a foot wrong."
            };
            now.tell(&self.route.driver, line);
            return Some(true);
        }
        Some(false)
    }

    /// She goes ahead of him now.
    pub fn is_away_with_him(&self) -> bool {
        self.here.is_some() && self.leads && self.shut <= 1.
    }

    /// The number of the pony that he rides.
    pub fn his(&self) -> usize {
        self.train.his
    }

    /// T in the saddle: he shuts his eyes until they are nearly there, or opens
    /// them.
    pub fn dozes(&mut self, now: &mut Now) -> bool {
        let rides = now.parish.mounted.is_some() && self.is_with(now.parish);
        if !rides || !self.has_paid(now.parish) {
            return false;
        }
        let near = now.parish.sleeps_on_the_way().is_none();
        let Some(paid) = &mut now.parish.paid else {
            return false;
        };
        if paid.sleeps {
            paid.sleeps = false;
        } else if near {
            now.say("You are nearly there");
        } else {
            paid.sleeps = true;
            now.say("You doze in the saddle until you are nearly there");
        }
        true
    }

    /// What she does once everybody has a pose. `men` is where they are.
    pub fn advance(&mut self, now: &mut Now, frames: &[Frame], all: &mut [Horse], men: &[Vec2]) {
        self.comes_and_goes(now, all);
        let who = &self.route.driver;
        let Some(track) = self.track() else {
            if std::mem::take(&mut self.sent) {
                now.parish.errands.remove(who);
            }
            return;
        };
        let haul = now.parish.haul(&self.route.id).cloned();
        let own = haul.filter(|it| Some(it.leg) == self.here);
        let out = own.as_ref().is_some_and(|it| now.parish.is_out(it));
        if !out && self.lives_here() {
            if std::mem::take(&mut self.sent) {
                now.parish.errands.remove(who);
            }
            self.leads = false;
            self.ends(now);
            return;
        }
        let (she, high) = {
            let root = frames[self.train.guide].root;
            (root.truncate(), root.z)
        };
        if !self.leads {
            // She comes to her pony first and takes the rope.
            let [to, way] = track.at(track.gone(all[self.train.first].at()) + 2.15);
            self.leads = she.distance(to) < TAKES;
            let errand = goes_to([to, way], high, 1.25);
            now.parish.errands.insert(who.clone(), errand);
            self.sent = true;
            if self.leads {
                now.parish.errands.remove(who);
                let at = all[self.train.first].at();
                let at = at.extend(now.floor.ground_height(at));
                self.train.lead = Lead::new(self.train.first, at, [she, way], false);
            }
            return;
        }
        self.sent = true;
        let drives = now.parish.drives(&self.route.id) && own.is_some();
        // Where she stands she stays.
        let run = self.route.leg(track.leg);
        let last = run.within(self.place).map_or(run.long(), |it| it[1]);
        let end = run.long().min(last) - ENDS;
        if !drives && self.train.put == 0 {
            // A step or two farther on, where she comes to stand.
            let halts = |it: &Errand| she.distance(it.to.into()) < HALTS + 0.5;
            if !now.parish.errands.get(who).is_some_and(halts) {
                let place = track.at(self.train.gone[0].max(0.) + HALTS);
                let errand = goes_to(place, high, self.route.pace);
                now.parish.errands.insert(who.clone(), errand);
            }
        }
        (self.train).goes((&track, who), (end, !drives), now, frames, all, men);
        let [she, he] = self.train.gone;
        if drives {
            let there = she > run.long() - 2. * ENDS && she - he < BEHIND_HER;
            let from = (she - BEFORE_HIM).max(0.);
            now.parish
                .hauled(&self.route.id, if there { run.long() } else { from });
        }
        let up = now.parish.sits_with(&self.route.id) && self.shut <= 0.;
        self.train.speaks((&track, who), up, now);
        self.ends(now);
    }

    /// At the end of the road she takes her pony back.
    fn ends(&mut self, now: &mut Now) {
        let paid = now
            .parish
            .paid
            .as_ref()
            .filter(|it| it.route == self.route.id);
        let haul = now.parish.haul(&self.route.id);
        let there = paid
            .zip(haul)
            .is_some_and(|(paid, haul)| paid.leg != haul.leg);
        if there && now.parish.mounted.is_none() {
            now.parish.paid = None;
            if self.is_with(now.parish) {
                now.parish.rope = None;
                now.tell(
                    &self.route.driver,
                    "Give me the rope. She has earned her hay.",
                );
            }
        }
    }

    /// They come into this place, turn round at the end or leave, if nobody sees
    /// that.
    fn comes_and_goes(&mut self, now: &mut Now, all: &mut [Horse]) {
        if self.is_with(now.parish) {
            return;
        }
        let hidden = |at: Vec2| now.unseen(at.extend(now.floor.ground_height(at)));
        let wish = self.wish(now.parish);
        let there = wish.as_ref().map(|haul| {
            let track = Piece {
                route: self.route,
                leg: haul.leg,
                place: self.place,
            };
            [0., 9.].map(|by| track.at(haul.gone + by)[0])
        });
        let free = there.is_none_or(|both| both.into_iter().all(hidden));
        let same = wish.as_ref().map(|it| it.leg) == self.here;
        let paid = self.has_paid(now.parish);
        if same || paid || !free {
            return;
        }
        let first = all[self.train.first].at();
        if self.here.is_some() && !hidden(first) {
            return;
        }
        if self.here.is_some() {
            // Whatever he has left somewhere she has fetched by now.
            now.parish.left.remove(&all[self.train.his].own.id);
            all[self.train.his].stands = None;
        }
        self.settles(now.parish, all, now.floor);
        self.hides = self.here.is_none() && now.parish.is_on_the_road(&self.route.driver);
    }

    pub fn poses(
        &mut self,
        walks: &[Arc<Walk>],
        frames: &mut [Frame],
        all: &[Horse],
        around: (&Footing, f32),
    ) {
        if self.here.is_some() && self.leads {
            let first = &all[self.train.first];
            self.train.poses(walks, frames, first, around);
        }
        if self.shut > 0. {
            walks[0].dozes(&mut frames[0], self.shut);
        }
    }

    pub fn show(&self, objects: &mut Objects) {
        if self.here.is_some() && self.leads {
            self.train.show(objects, (WHO, 100 * self.number as u64));
        }
    }

    pub fn bodies(&self, all: &[Horse]) -> Vec<Body> {
        let here = self.here.map(|_| self.train.bodies(&all[self.train.first]));
        here.unwrap_or_default()
    }
}

/// What comes along through a lock.
impl Drover {
    /// She goes on in that place as soon as he does.
    pub fn goes_along(&self, to: Place) -> Option<&'static Route> {
        let run = self.route.leg(self.here?);
        let [from, until] = run.within(to)?;
        let she = self.train.gone[0];
        (self.leads && (from + 3. ..until - ENDS).contains(&she)).then_some(self.route)
    }

    /// The train goes on here just as it was in the other place. Returns the
    /// numbers of her pony, there and here.
    pub fn takes_over(
        &mut self,
        from: &mut Self,
        by: Vec3,
        (own, his): (&mut [Horse], &mut [Horse]),
    ) -> Option<[usize; 2]> {
        from.goes_along(self.place)?;
        let numbers = [from.train.first, self.train.first];
        own[numbers[1]].takes_over(&mut his[numbers[0]], by);
        self.train.takes_over(&mut from.train, by);
        (self.here, from.here) = (from.here, None);
        (self.leads, from.leads) = (true, false);
        (self.shut, self.then) = (from.shut, from.then.take());
        (self.sent, from.sent) = (from.sent, false);
        Some(numbers)
    }
}

#[cfg(test)]
mod tests;
