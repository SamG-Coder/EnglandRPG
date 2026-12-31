//! A carrier on his own road (`parish::route`), such as John Carter with the
//! bay on the way to York. The clock says where he is. In the place that the
//! player sees he is there with cart and horse, goes the whole way through it
//! and has whoever has paid beside him. He goes through a lock like the player,
//! and everything that belongs to him comes along (`takes_over`). He turns his
//! cart round, and brings it away in the evening, while nobody looks.
use super::*;
use crate::parish::{
    Moment,
    route::{Haul, ROUTES, Route},
    words::Words,
};

/// Seconds of the village after which everything is where the clock has it.
const LEAPT: f64 = 180.;
/// Metres before the end of its line in a place in which the cart leaves it.
const EDGE: f32 = 2.;
/// From so far nobody sees a cart come or go, in metres.
const TINY: f32 = 260.;
/// Where the driver waits: metres beside the horse, and before its middle.
const BESIDE: f32 = 1.05;
const AHEAD: f32 = 0.35;
/// Whoever walks ahead has the cart come after him from so far on, and it stops
/// so far behind him, in metres.
const AHEAD_OF: [f32; 2] = [7.5, 5.];
/// From so near he calls to whoever comes by while he waits, once until that one
/// has been so far away, in metres.
const HAILS: [f32; 2] = [5., 25.];
/// The number of the first offer of the first route, and how many each has.
pub(super) const FIRST: usize = 600;
const EACH: usize = 10;
/// Under this name the cart holds its things.
pub(in crate::viewer::living) const WHO: &str = "route";

/// How the cart stands or goes in this place.
pub(super) struct Here {
    leg: usize,
    /// Metres of the leg that the horse has behind him.
    pub(super) gone: f32,
    /// Its number among all horses.
    horse: usize,
    pub(super) cart: Cart,
    speed: f32,
    /// How far up the driver is, and for how long he has been on his way there.
    guide_up: f32,
    climbs: f32,
    /// So far along everything has been said.
    said: f32,
}

/// Seconds until he says once more why they stand.
const LONG: f32 = 60.;

pub(in crate::viewer::living::horses) struct Hauler {
    route: &'static Route,
    number: usize,
    place: Place,
    /// The number of the driver among all people.
    guide: usize,
    here: Option<Here>,
    he: Up,
    shut: f32,
    held: f32,
    says: f32,
    /// What he says comes from `words.json`, each time another line.
    words: Words,
    /// He has called to him already.
    hailed: bool,
    /// When the last picture was.
    then: Option<Moment>,
    solids: usize,
    foot: [Vec2; 2],
    /// Where his seat has looked in the last picture.
    looked: Option<Vec2>,
    aside: Vec3,
    eye: Option<Vec3>,
    /// He goes ahead on his own feet, and they come after him.
    follows: bool,
    /// The driver has to put on a wheel, and he is there.
    works: bool,
    is_at_the_wheel: bool,
    /// The driver has been sent to where he has to stand.
    sent: bool,
    brings: Option<[Vec2; 2]>,
    /// The cart has gone, and he with it.
    hides: bool,
}

/// Which of them it is.
pub(super) fn offer(route: usize, what: usize) -> usize {
    FIRST + EACH * route + what - FARE
}

impl Hauler {
    /// Those whose way goes through this place, if the start has bodies for
    /// them.
    pub fn all(place: Place, cast: &[String], floor: &mut Footing) -> Vec<Self> {
        let all = ROUTES.iter().enumerate();
        let all = all.filter(|(_, it)| it.by == By::Cart && it.goes_through(place));
        all.filter_map(|(number, route)| {
            let guide = cast.iter().position(|who| *who == route.driver)?;
            let solids = floor.moving.len();
            floor.moving.extend([neighbours::NOWHERE; 2]);
            Some(Self {
                route,
                number,
                place,
                guide,
                here: None,
                he: Up::Away,
                shut: 0.,
                held: 0.,
                says: 0.,
                words: Words::default(),
                hailed: false,
                then: None,
                solids,
                foot: [Vec2::ZERO, Vec2::Y],
                looked: None,
                aside: Vec3::ZERO,
                eye: None,
                follows: false,
                works: false,
                is_at_the_wheel: false,
                sent: false,
                brings: None,
                hides: false,
            })
        })
        .collect()
    }

    /// The horse before the cart.
    pub fn draws(&self) -> Option<usize> {
        self.here.as_ref().map(|it| it.horse)
    }

    pub fn has_him(&self) -> bool {
        self.he.share().is_some()
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    pub fn eye(&self) -> Option<Vec3> {
        self.eye
    }

    pub fn up(&self) -> f32 {
        let up = self.he.share().unwrap_or(0.);
        up * up * (3. - 2. * up)
    }

    pub fn way(&self) -> Option<Way> {
        let Up::Goes(approach) = &self.he else {
            return None;
        };
        let [at, faces] = self.foot;
        Some(approach.way(at, faces))
    }

    /// He is on nothing that has to end in this place.
    pub fn is_steady(&self) -> bool {
        matches!(self.he, Up::Away | Up::Sits)
    }

    /// Where the cart belongs by the clock, if that is in this place.
    fn wish(&self, parish: &Parish, all: &[Horse]) -> Option<(Haul, usize)> {
        let haul = parish.haul(&self.route.id)?.clone();
        let [from, until] = haul.run().within(self.place)?;
        let horse = all.iter().position(|it| it.own.id == haul.horse)?;
        ((from..until - EDGE).contains(&haul.gone)).then_some((haul, horse))
    }

    /// The cart is in this place no more.
    fn lets_go(&mut self, all: &mut [Horse], floor: &mut Footing) {
        if let Some(here) = self.here.take() {
            all[here.horse].goes_away(floor);
        }
        for solid in &mut floor.moving[self.solids..self.solids + 2] {
            *solid = neighbours::NOWHERE;
        }
        (self.aside, self.eye, self.looked) = (Vec3::ZERO, None, None);
        self.he = Up::Away;
    }

    /// Everything is where the clock has it, while nobody sees it.
    fn settles(&mut self, parish: &Parish, all: &mut [Horse], floor: &mut Footing) {
        self.lets_go(all, floor);
        let Some((haul, number)) = self.wish(parish, all) else {
            return;
        };
        let run = haul.run();
        let gone = haul.gone.max(STANDS);
        let place = run.at(self.place, gone).expect("a point of its way");
        let drives = parish.drives(&self.route.id);
        let horse = &mut all[number];
        // His file names all of that.
        let _ = horse.wear(&self.route.wears);
        horse.stands = None;
        let speed = if drives { self.route.pace } else { 0. };
        sets_down(horse, number as u32, place, speed, floor);
        let looks = ahead(horse.strider.bearing());
        let cart = Cart::behind(horse.at(), looks, |p| floor.ground_height(p));
        let up = parish.sits_with(&self.route.id);
        let guide_up = if haul.goes || up { 1. } else { 0. };
        self.he = if up { Up::Sits } else { Up::Away };
        self.here = Some(Here {
            leg: haul.leg,
            gone,
            horse: number,
            cart,
            speed,
            guide_up,
            climbs: 0.,
            said: gone,
        });
        (self.shut, self.held, self.says) = (0., 0., 0.);
        let waits = guide_up <= 0. && (parish.is_out(&haul) || !self.lives_here());
        self.brings = waits.then(|| self.post(all)).flatten();
    }

    /// The driver has a house in this place, and something to do there while he
    /// waits for a guest.
    fn lives_here(&self) -> bool {
        parish::Rounds::at(self.place).lives(&self.route.driver)
    }

    /// Where the driver stands while they wait.
    fn post(&self, all: &[Horse]) -> Option<[Vec2; 2]> {
        let horse = &all[self.here.as_ref()?.horse];
        let way = ahead(horse.strider.bearing());
        let left = way.perp();
        Some([horse.at() + AHEAD * way + BESIDE * left, -left])
    }

    /// The next picture finds everything where the clock has it.
    pub fn forget(&mut self) {
        self.then = None;
    }

    /// Everything goes on by one picture, before he does. Returns where it has
    /// him then, if it does.
    pub fn carries(
        &mut self,
        parish: &mut Parish,
        (dt, limit, eye): (f32, Option<f32>, Vec3),
        all: &mut [Horse],
        folk: &[Vec2],
        floor: &mut Footing,
    ) -> Option<Carried> {
        let now = parish.now;
        let before = self.then.replace(now);
        if before.is_none_or(|then| now.since(then).abs() > LEAPT) {
            self.settles(parish, all, floor);
        }
        // He is somewhere else now, whoever has brought him there.
        if self.eye.is_some_and(|was| was.distance(eye) > LEAP) {
            self.he = Up::Away;
            parish.paid = None;
        }
        let id = &self.route.id;
        let here = self.here.as_mut()?;
        let next = parish
            .haul(id)
            .filter(|it| it.leg == here.leg + 1 && it.run().on);
        if let Some(it) = next {
            // The next leg goes on from the same halt.
            here.leg = it.leg;
            here.gone = it.run().gone(self.place, all[here.horse].at())?.max(0.);
            here.said = here.gone;
        }
        let run = self.route.leg(here.leg);
        let own = parish.haul(id).is_some_and(|it| it.leg == here.leg);
        let steady = matches!(self.he, Up::Away | Up::Sits);
        let before = run.gone(self.place, eye.truncate())? - here.gone;
        let paid = parish
            .paid
            .as_ref()
            .filter(|it| it.route == *id && it.leg == here.leg);
        let walks = own && paid.is_some_and(|it| !it.up) && matches!(self.he, Up::Away);
        self.follows = walks && before > AHEAD_OF[usize::from(self.follows)];
        if self.follows && here.guide_up >= 1. {
            parish.is_followed(id);
        }
        let goes = parish.drives(id) || self.follows && parish.haul(id).is_some_and(|it| it.goes);
        let ready = own && steady && here.guide_up >= 1. && goes;
        let mut left = (run.long() - here.gone).max(0.);
        if self.follows {
            left = left.min(before - AHEAD_OF[1]);
        }
        let horse = &mut all[here.horse];
        let held = is_held_up(horse, folk);
        self.held = if held { self.held + dt } else { 0. };
        let want = if ready && !held {
            let pace = self.route.pace.min(0.25 + 0.9 * left);
            let [to, _] = run.at(self.place, here.gone + SEES)?;
            let off = ahead(horse.strider.bearing()).angle_to(to - horse.at());
            Want {
                speed: pace.min(limit.unwrap_or(f32::MAX)),
                turn: TURNS * off,
            }
        } else {
            Want::default()
        };
        let ground = |p| floor.ground_height(p);
        horse.strider.advance(dt, want, ground, |_, _| true);
        here.speed = horse.strider.speed();
        here.gone = run.gone(self.place, horse.at())?.max(0.);
        let (place, looks) = horse.strider.place();
        here.cart.follows(place, ahead(looks), ground, dt);
        // Whoever has not turned round yet does not set out again.
        parish.hauled(id, if own { here.gone } else { 0. });
        self.says -= dt;
        self.climb(parish, dt);
        self.seats(floor, dt)
    }

    /// Where he is on his seat, or on the way to it.
    fn seats(&mut self, floor: &Footing, dt: f32) -> Option<Carried> {
        let here = self.here.as_ref()?;
        let perch = here.cart.perch(false, |p| floor.ground_height(p));
        self.foot = [perch.from.truncate(), perch.faces];
        let Some(up) = self.he.share() else {
            (self.aside, self.eye, self.looked) = (Vec3::ZERO, None, None);
            return None;
        };
        let turns = self.looked.replace(perch.ahead);
        let turns = turns.filter(|_| dt > 0.);
        // So small an angle is lost in the cosine that `angle_to` takes.
        let turns = turns.map_or(0., |was| was.perp_dot(perch.ahead).asin() / dt);
        let there = perch.between(up);
        let stands = there.with_z(floor.ground_height(there.truncate()) + EYE);
        self.aside = (there.z + EYES * up + EYE * (1. - up) - stands.z) * Vec3::Z;
        self.eye = Some(stands);
        let way = perch.faces.lerp(perch.ahead, up).normalize_or(perch.ahead);
        let seat = match &self.he {
            // He climbs down backwards, and is seen from the road.
            Up::Descends(_) => Seat {
                ahead: perch.faces,
                comes_round: true,
                turns,
            },
            he => Seat {
                ahead: perch.ahead,
                comes_round: matches!(he, Up::Climbs(_)),
                turns,
            },
        };
        Some(Carried {
            eye: stands,
            yaw: bearing(way),
            seat: Some(seat),
        })
    }

    /// The driver has to be on his seat.
    fn drives(&self, parish: &Parish) -> bool {
        let Some(here) = &self.here else {
            return false;
        };
        let haul = parish.haul(&self.route.id);
        let own = haul.filter(|it| it.leg == here.leg);
        let paid = |it: &parish::route::Paid| it.route == self.route.id && it.leg == here.leg;
        own.is_some_and(|it| it.goes || parish.paid.as_ref().is_some_and(paid))
    }

    /// Both of them get up or down.
    fn climb(&mut self, parish: &mut Parish, dt: f32) {
        let drives = self.drives(parish) && !self.works;
        let Some(here) = &mut self.here else {
            return;
        };
        let stands = here.speed.abs() < 0.03;
        match &mut self.he {
            Up::Climbs(up) => {
                *up += dt / board::UP;
                if *up >= 1. {
                    self.he = Up::Sits;
                    parish.paid.iter_mut().for_each(|it| it.up = true);
                }
            }
            Up::Waits if stands => self.he = Up::Descends(1.),
            Up::Descends(up) => {
                *up -= dt / board::DOWN;
                if *up <= 0. {
                    self.he = Up::Away;
                    // Whoever gets down at the end of the way is there.
                    let haul = parish.haul(&self.route.id);
                    let ends = haul.is_none_or(|it| it.leg != here.leg);
                    parish.paid.take_if(|_| ends);
                }
            }
            _ => {}
        }
        if !drives {
            here.guide_up = (here.guide_up - dt / board::DOWN).max(0.);
            here.climbs = 0.;
        } else if here.guide_up > 0. {
            here.guide_up = (here.guide_up + dt / board::UP).min(1.);
        }
        let sleeps = parish.paid.as_ref().is_some_and(|it| it.sleeps) && self.he.sits();
        let wish = if sleeps { dt / SHUTS } else { -dt / 0.6 };
        self.shut = (self.shut + wish).clamp(0., 1.);
    }

    /// He has shut his eyes, and wants to open them where they are nearly there.
    pub fn is_asleep(&self) -> bool {
        self.he.sits() && self.shut >= 1.
    }

    /// The driver goes to the foot of his seat on his own feet, or waits beside
    /// his horse.
    fn guide_goes(&mut self, now: &mut Now, frames: &[Frame], all: &[Horse]) {
        let who = &self.route.driver;
        let drives = self.drives(now.parish);
        let waits = now
            .parish
            .haul(&self.route.id)
            .is_some_and(|it| now.parish.is_out(it) || !self.lives_here());
        let post = self.post(all).filter(|_| waits);
        let works = self.works.then(|| self.cart().map(events::at_the_wheel));
        let wheel = works.flatten().filter(|_| self.guide_is_down());
        self.is_at_the_wheel = wheel.is_some_and(|it| {
            let at = frames[self.guide].root.truncate();
            at.distance(it.to.into()) < 0.25
        });
        if let Some(wheel) = wheel {
            now.parish.errands.insert(who.clone(), wheel);
            self.sent = true;
            return;
        }
        let Some(here) = &mut self.here else {
            if std::mem::take(&mut self.sent) {
                now.parish.errands.remove(who);
            }
            return;
        };
        let to = if here.guide_up > 0. {
            None
        } else if drives {
            here.climbs += now.dt;
            let perch = here.cart.perch(true, |p| now.floor.ground_height(p));
            let to = perch.from.truncate();
            let at = frames[self.guide].root.truncate();
            if at.distance(to) < 0.12 || here.climbs > GOES_UP {
                here.guide_up = 1e-3;
                None
            } else {
                Some((to, perch.faces, perch.seat))
            }
        } else {
            let horse = &all[here.horse];
            let looks = horse.at().extend(now.floor.ground_height(horse.at()) + 1.2);
            post.map(|[to, faces]| (to, faces, looks))
        };
        match to {
            Some((to, faces, looks)) => {
                let errand = Errand {
                    to: to.into(),
                    near: 0.,
                    pace: 1.25,
                    post: Some(Stand {
                        faces: faces.into(),
                        looks: looks.into(),
                        busy: false,
                        touches: false,
                    }),
                };
                now.parish.errands.insert(who.clone(), errand);
                self.sent = true;
            }
            None if std::mem::take(&mut self.sent) => drop(now.parish.errands.remove(who)),
            None => {}
        }
    }

    /// Whoever sits up there, and where he is.
    pub fn rider(&self, cast: &[String], floor: &Footing) -> Option<(String, [Vec2; 2])> {
        let here = self.here.as_ref().filter(|it| it.guide_up > 0.)?;
        let perch = here.cart.perch(true, |p| floor.ground_height(p));
        let at = perch.between(here.guide_up).truncate();
        Some((cast[self.guide].clone(), [at, perch.ahead]))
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

    pub fn offers(&self, now: &Now) -> Vec<Offer> {
        let Some(here) = &self.here else {
            return vec![];
        };
        let id = |what| offer(self.number, what);
        let haul = now.parish.haul(&self.route.id);
        let own = haul.filter(|it| it.leg == here.leg);
        let paid = now.parish.paid.as_ref();
        let paid = paid.filter(|it| it.route == self.route.id && it.leg == here.leg);
        if self.he.sits() {
            let line = match (paid, own) {
                (Some(paid), _) if paid.sleeps => "Open your eyes",
                (Some(_), Some(_)) => "Get down       T   Sleep",
                _ => "Get down",
            };
            return vec![Offer {
                at: now.view.eye.with_z(now.view.eye.z - 1.5),
                reach: 1.,
                line,
                id: id(DOWN),
            }];
        }
        let (Up::Away, Some(own)) = (&self.he, own) else {
            return vec![];
        };
        let perch = here.cart.perch(false, |p| now.floor.ground_height(p));
        if paid.is_some() {
            return vec![Offer {
                at: perch.seat,
                reach: NEAR,
                line: "Climb up",
                id: id(CLIMB),
            }];
        }
        // On the way he stops for whoever stands before his horse.
        let ready = !own.goes || here.speed.abs() < 0.03;
        let ready = ready && now.parish.awake(&self.route.driver);
        let ready = ready && now.parish.is_open(self.route);
        // Whoever sits on a horse gets off first.
        let bound = now.parish.travels.is_some() || now.parish.mounted.is_some();
        if !ready || bound {
            return vec![];
        }
        let name = parish::PEOPLE.get(&self.route.driver);
        let name = name.map_or("him", |it| it.known());
        let (to, fare) = (self.route.leads_to(own.leg), written(self.route.fare()));
        vec![
            Offer {
                at: perch.seat,
                reach: NEAR,
                line: kept(format!("Ride to {to} with {name} for {fare}")),
                id: id(FARE),
            },
            Offer {
                at: here.cart.side(false, -0.95, 0.62, 1.35),
                reach: NEAR,
                line: kept(format!("Load for {name}, and ride to {to} for that")),
                id: id(WORK),
            },
        ]
    }

    /// The driver says something: one of his lines for this case, or this line
    /// if there is no such case.
    fn tells(&mut self, what: &str, now: &mut Now) {
        let driver = &self.route.driver;
        if let Some(line) = self.words.say(what, driver, now.parish.now, &[]) {
            now.tell(driver, &line);
        } else if what.contains(' ') {
            now.tell(driver, what);
        }
    }

    pub fn take(&mut self, id: usize, now: &mut Now) -> bool {
        let Some(what) = id.checked_sub(offer(self.number, FARE)) else {
            return false;
        };
        let what = what + FARE;
        let paid = now.parish.paid.as_mut();
        match what {
            DOWN => match paid {
                Some(paid) if paid.sleeps => paid.sleeps = false,
                paid => {
                    self.he = Up::Waits;
                    paid.into_iter().for_each(|it| it.up = false);
                    self.hailed = true;
                    if self.is_on_the_way() {
                        self.tells("cart-down", now);
                    }
                }
            },
            CLIMB => self.goes(now),
            FARE | WORK => {
                let works = what == WORK;
                if now.parish.man.drawn {
                    now.say("Put your sword away first");
                } else if now.parish.rope.is_some() {
                    now.say("Your horse cannot come along. Leave it here");
                } else if let Err(why) = now.parish.pays_for_a_seat(self.route, works) {
                    now.say(why);
                    if !works && now.parish.haul(&self.route.id).is_some() {
                        self.tells("cart-poor", now);
                    }
                } else {
                    self.tells(if works { "cart-work" } else { "cart-fare" }, now);
                    self.goes(now);
                }
            }
            _ => return false,
        }
        true
    }

    /// He goes to the foot of his seat, if there is a way.
    fn goes(&mut self, now: &mut Now) {
        let man = &now.parish.man;
        if man.torch.is_some() || man.held.is_some() || !now.at_peace() {
            now.say("Both your hands have to be free");
            return;
        }
        match Approach::find(now.floor, now.view.eye, self.foot[0]) {
            Some(approach) => self.he = Up::Goes(approach),
            None => now.say("There is no way to the seat from here"),
        }
    }

    /// He wants to walk somewhere else.
    pub fn is_left(&mut self) {
        if matches!(self.he, Up::Goes(_)) {
            self.he = Up::Away;
        }
    }

    /// T on the seat: he shuts his eyes until they are nearly there, or opens
    /// them.
    pub fn dozes(&mut self, now: &mut Now) -> bool {
        if !self.he.sits() {
            return self.has_him();
        }
        let near = now.parish.sleeps_on_the_way().is_none();
        let Some(paid) = &mut now.parish.paid else {
            return true;
        };
        if paid.sleeps {
            paid.sleeps = false;
        } else if near {
            now.say("You are nearly there");
        } else {
            paid.sleeps = true;
            now.say("You shut your eyes until you are nearly there");
        }
        true
    }

    /// The cart comes into this place, turns round at its halt, or leaves, if
    /// nobody sees that.
    fn comes_and_goes(&mut self, now: &mut Now, all: &mut [Horse]) {
        if !matches!(self.he, Up::Away) {
            return;
        }
        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        let hidden = |at: Vec2| {
            let at = at.extend(now.floor.ground_height(at));
            let behind = || !now.floor.in_sight(now.lens.eye, at + 1.5 * Vec3::Z);
            !seen_within(TINY, &now.lens, at) || behind()
        };
        let unseen = |[at, way]: [Vec2; 2]| {
            let parts = [1., -cart::HITCH, -1. - cart::HITCH];
            dark || parts.into_iter().all(|by| hidden(at + by * way))
        };
        let wish = self.wish(now.parish, all);
        let there = wish.as_ref().map(|(haul, horse)| {
            let gone = haul.gone.max(STANDS);
            let place = haul.run().at(self.place, gone).expect("a point of its way");
            (place, *horse)
        });
        let Some(here) = &self.here else {
            // His horse has left its stall by then, and so has he his house.
            let free =
                |(place, horse): ([Vec2; 2], usize)| unseen(place) && all[horse].stands.is_none();
            if there.is_some_and(free) {
                self.settles(now.parish, all, now.floor);
            }
            return;
        };
        let own = wish.as_ref().is_some_and(|(haul, _)| haul.leg == here.leg);
        let horse = &all[here.horse];
        let place = [horse.at(), ahead(horse.strider.bearing())];
        if own || here.guide_up > 0. && now.parish.haul(&self.route.id).is_none_or(|it| !it.goes) {
            return;
        }
        // Where its line ends it cannot go on, whoever looks.
        let run = self.route.leg(here.leg);
        let last = run
            .within(self.place)
            .is_some_and(|[_, end]| here.gone > end - 0.3 * EDGE && end < run.long());
        if last || unseen(place) && there.is_none_or(|(place, _)| unseen(place)) {
            self.settles(now.parish, all, now.floor);
            self.hides = self.here.is_none() && now.parish.is_on_the_road(&self.route.driver);
        }
    }

    /// What follows from it once everybody has a pose. `men` is where they are.
    pub fn advance(&mut self, now: &mut Now, frames: &[Frame], all: &mut [Horse], men: &[Vec2]) {
        self.comes_and_goes(now, all);
        self.guide_goes(now, frames, all);
        let Some(here) = &self.here else {
            return;
        };
        if let Up::Goes(approach) = &mut self.he {
            let bound = now.fights() || now.parish.is_held() || now.parish.man.drawn;
            let [to, front] = self.foot;
            match approach.step(to, front, now, &frames[0]) {
                _ if bound => self.he = Up::Away,
                Some(false) => self.he = Up::Away,
                Some(true) => self.he = Up::Climbs(0.),
                None => {}
            }
        }
        if self.he.share().is_some_and(|up| up > 0.55)
            && let Some(bout) = &mut now.bout
        {
            // The sword lies on the packs behind him as long as he sits there.
            now.parish.man.aside = now.parish.man.girt();
            bout.duel.lay_aside(Some(here.cart.sword()));
        }
        if self.has_him() {
            now.parish.stood = Some([now.view.eye, now.view.forward].map(Into::into));
        }
        for (k, mut solid) in here.cart.solids().into_iter().enumerate() {
            let near = men.iter().any(|man| solid.distance(*man) < SOLID);
            if near || k == 1 && self.has_him() {
                solid = neighbours::NOWHERE;
            }
            now.floor.moving[self.solids + k] = solid;
        }
        self.speaks(now);
    }

    /// He has left the one halt and is not at the other one yet.
    fn is_on_the_way(&self) -> bool {
        self.here.as_ref().is_some_and(|it| {
            let long = self.route.leg(it.leg).long();
            (HAILS[1]..long - HAILS[1]).contains(&it.gone)
        })
    }

    /// While he waits he calls to whoever comes to his cart.
    fn hails(&mut self, now: &mut Now) {
        let Some(here) = &self.here else {
            return;
        };
        let far = self.foot[0].distance(now.view.eye.truncate());
        self.hailed &= far < HAILS[1];
        let haul = now.parish.haul(&self.route.id);
        let waits = haul.is_some_and(|it| it.leg == here.leg && !it.goes);
        let free = matches!(self.he, Up::Away) && now.parish.paid.is_none() && now.at_peace();
        let quiet = now.cue.is_none() && now.passage.is_none();
        if self.hailed || far > HAILS[0] || !waits || !free || !quiet {
            return;
        }
        if now.parish.awake(&self.route.driver) {
            self.hailed = true;
            let home = here.leg > 0;
            self.tells(
                if home {
                    "cart-ready-home"
                } else {
                    "cart-ready"
                },
                now,
            );
        }
    }

    /// The driver says something on the way, or to whoever stands in it.
    fn speaks(&mut self, now: &mut Now) {
        self.hails(now);
        let quiet = now.cue.is_none() && now.passage.is_none();
        let Some(here) = &mut self.here else {
            return;
        };
        if self.held > SAYS_SO && self.says <= 0. && here.guide_up >= 1. {
            self.says = AGAIN;
            self.tells("cart-horse", now);
            return;
        }
        if quiet && self.says <= 0. && now.parish.waits_for_light(&self.route.id) {
            self.says = LONG;
            self.tells("cart-dark", now);
            return;
        }
        let before = std::mem::replace(&mut here.said, here.gone);
        if !quiet || !self.he.sits() || self.shut > 0. || before >= here.gone {
            return;
        }
        if let Some(what) = self.route.leg(here.leg).says([before, here.gone]) {
            self.tells(what, now);
        }
    }

    pub fn is_awake(&self) -> bool {
        self.he.sits() && self.shut <= 0.
    }

    pub(super) fn cart(&self) -> Option<&Cart> {
        self.here.as_ref().map(|it| &it.cart)
    }

    fn guide_is_down(&self) -> bool {
        self.here.as_ref().is_some_and(|it| it.guide_up <= 0.)
    }

    /// The driver has to get down and see to a wheel, or need not any more.
    pub fn works(&mut self, works: bool) {
        self.works = works;
    }

    /// It has a wheel off. Returns whether that is over.
    pub(super) fn mends(&mut self, it: &mut Happens, now: &mut Now, frames: &[Frame]) -> bool {
        let ready = self.guide_is_down() && self.is_at_the_wheel;
        let paid = now.parish.paid.as_ref().is_some_and(|it| !it.works);
        let guide = &self.route.driver;
        let here = self.here.as_mut();
        here.is_none_or(|here| it.wheel(&mut here.cart, (guide, ready, paid), now, frames))
    }

    pub fn holds_the_wheel(&self, walks: &[Arc<Walk>], frames: &mut [Frame]) {
        let cart = self.cart().filter(|_| self.is_at_the_wheel);
        if let Some(cart) = cart.filter(|_| self.guide_is_down()) {
            events::holds_the_wheel(cart, &walks[self.guide], &mut frames[self.guide]);
        }
    }

    /// Where somebody stands beside the cart who has something to say, its middle
    /// and the way that it goes.
    pub(super) fn scene(
        &self,
        all: &[Horse],
        floor: &Footing,
    ) -> Option<([events::Post; 4], Vec2, Vec2)> {
        let here = self.here.as_ref()?;
        let ground = |p| floor.ground_height(p);
        let (middle, way) = (here.cart.solids()[0].centre, here.cart.way());
        let head = all[here.horse].at() + 1.75 * way;
        let perches = [false, true].map(|guide| here.cart.perch(guide, ground));
        Some((events::posts(perches, [middle, way, head]), middle, way))
    }

    /// He has to get down now, for he wants to fight.
    pub fn sets_him_down(&mut self, parish: &mut Parish) {
        self.he = Up::Waits;
        parish.paid.iter_mut().for_each(|it| it.up = false);
    }

    /// What somebody has to go round who looks for a way.
    pub fn stands(&self, all: &[Horse]) -> Vec<Closed> {
        let here = self.here.as_ref();
        here.map_or(vec![], |it| closes(&it.cart, &all[it.horse]))
    }

    /// Whoever comes their way minds them while they go.
    pub fn bodies(&self, all: &[Horse]) -> Vec<Body> {
        let here = self.here.as_ref().filter(|it| it.speed.abs() > 0.05);
        here.map_or(vec![], |it| rolls(&it.cart, &all[it.horse], it.speed))
    }

    /// Both of them on their seats, or on the way there.
    pub fn poses(&self, walks: &[Arc<Walk>], frames: &mut [Frame], floor: &Footing) {
        let Some(here) = &self.here else {
            return;
        };
        let ground = |p| floor.ground_height(p);
        let cart = &here.cart;
        if let Some(up) = self.he.share() {
            let perch = cart.perch(false, ground);
            let edge = Some(cart.edge());
            sits(
                &walks[0],
                &mut frames[0],
                (&perch, up),
                cart.lean(),
                (self.shut, edge),
            );
        }
        if here.guide_up > 0. {
            let perch = cart.perch(true, ground);
            let (walk, frame) = (&walks[self.guide], &mut frames[self.guide]);
            walk.boards(frame, &perch, here.guide_up, cart.lean());
            let holds = crate::people::work::part(0.88, 1., here.guide_up);
            if holds > 0. {
                walk.drives(frame, cart.fists(), holds);
            }
        }
    }

    pub fn show(&self, objects: &mut Objects, all: &[Horse]) {
        if let Some(here) = &self.here {
            let first = 100 * self.number as u64;
            shows(
                objects,
                (WHO, first),
                &here.cart,
                &all[here.horse],
                here.guide_up,
            );
        }
    }
}

/// What comes along through a lock.
impl Hauler {
    /// The route of a cart that goes on in that place as soon as he does, and
    /// its driver.
    pub fn goes_along(&self, to: Place) -> Option<&'static Route> {
        let here = self.here.as_ref()?;
        let [from, until] = self.route.leg(here.leg).within(to)?;
        (from..until - EDGE)
            .contains(&here.gone)
            .then_some(self.route)
    }

    pub fn route(&self) -> &'static Route {
        self.route
    }

    /// The number of the driver among all people.
    pub fn driver(&self) -> usize {
        self.guide
    }

    /// The cart goes on here just as it was in the other place, whose measures
    /// lie so far from these. Returns the numbers of the horse, there and here.
    pub fn takes_over(
        &mut self,
        from: &mut Self,
        by: Vec3,
        (own, his): (&mut [Horse], &mut [Horse]),
        floor: &mut Footing,
    ) -> Option<[usize; 2]> {
        from.goes_along(self.place)?;
        self.lets_go(own, floor);
        let there = from.here.take()?;
        let id = &his[there.horse].own.id;
        let number = own.iter().position(|it| it.own.id == *id)?;
        let numbers = [there.horse, number];
        own[number].takes_over(&mut his[there.horse], by);
        let mut here = Here {
            horse: number,
            ..there
        };
        here.cart.shift(by);
        self.here = Some(here);
        self.he = std::mem::replace(&mut from.he, Up::Away);
        (self.shut, self.held, self.says) = (from.shut, from.held, from.says);
        (self.foot, self.aside) = (from.foot, from.aside);
        self.foot[0] += by.truncate();
        self.looked = from.looked.take();
        self.eye = from.eye.map(|at| at + by);
        (self.then, self.sent) = (from.then.take(), from.sent);
        (from.sent, from.aside, from.eye) = (false, Vec3::ZERO, None);
        Some(numbers)
    }
}

#[cfg(test)]
pub(in crate::viewer::living::horses) mod tests;
