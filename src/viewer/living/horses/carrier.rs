//! Whoever takes him along on the journey to the north and home again
//! (`parish::journey`): a carter with his cart, a woman with ponies for the
//! hills, a man with a boat. They wait for him where a leg begins. He pays or
//! works for his place, goes to it on his own feet, climbs up, and from then on
//! the way takes them along. He can get down wherever he likes, and they wait.
use super::*;
use crate::viewer::player::Seat;
use crate::{
    parish::{By, Errand, Event, JOURNEY, Leg, Stand, Travels, money::written},
    people::board::{self, Lean, Perch},
    ways::Closed,
};
use boat::Boat;
use cart::Cart;
use events::Happens;
use rest::Approach;
use voice::Voice;

mod boat;
mod cart;
pub(super) mod drove;
mod events;
pub(super) mod ponies;
pub(super) mod route;
mod voice;
pub(super) mod wayside;

/// How far along its line the horse stands before they set out, and how far
/// before the end of the line he stops.
const STANDS: f32 = 3.4;
const STOPS: f32 = 1.6;
/// In so many metres before the end of a leg the next one can take its place.
const END: f32 = 17.;
/// The horse looks for the way so many metres before him, and turns so fast for
/// each radian that he is off it.
const SEES: f32 = 2.4;
const TURNS: f32 = 1.5;
/// Somebody before the horse holds him up: so far before the middle between his
/// hooves, and so far to each side.
const BEFORE_HIM: [f32; 2] = [0.9, 3.4];
const BESIDE_HIM: f32 = 0.85;
/// Whoever goes so far away from them does not mean to come back, in metres.
const LEAVES: f32 = 45.;
/// Seconds after which the driver says so, and until he says it again.
const SAYS_SO: f32 = 1.2;
const AGAIN: f32 = 9.;
/// So near his feet have to be to offer it, in metres.
const NEAR: f32 = 2.6;
/// Metres over the seat to his eyes.
const EYES: f32 = 0.76;
/// And so much more for the lens behind somebody in a boat.
const OVER: f32 = 0.55;
/// The pieces of a rein, as cart-rein.bin has them, and how much longer a rein
/// is than the straight way.
const REIN: &str = "cart-rein";
const PIECE: f32 = 0.25;
const SAGS: f32 = 0.035;
/// Where the reins go through the saddle of the horse, seen from his left.
const RING: Vec3 = Vec3::new(0.105, -0.16, 1.325);
/// Seconds that his eyes take to shut.
const SHUTS: f32 = 2.2;
/// They have waited so long at the end of a leg that the dark is shorter.
const WAITED: f32 = 6.;

/// What he offers.
const FARE: usize = 500;
const WORK: usize = 501;
const CLIMB: usize = 502;
const DOWN: usize = 503;
const YES: usize = 504;
const LIFT: usize = 505;
/// Seconds after which the guide climbs up from wherever he is.
const GOES_UP: f32 = 25.;

/// How somebody is on his way to his place, or in it.
enum Up {
    Away,
    /// He goes to the foot of it.
    Goes(Approach),
    Climbs(f32),
    Sits,
    /// He wants to get down, and it has to stand first.
    Waits,
    Descends(f32),
}

impl Up {
    /// How far up he is, from nothing to one, unless he is on his own feet.
    fn share(&self) -> Option<f32> {
        match self {
            Self::Away | Self::Goes(_) => None,
            Self::Climbs(up) | Self::Descends(up) => Some(*up),
            Self::Sits | Self::Waits => Some(1.),
        }
    }

    fn sits(&self) -> bool {
        matches!(self, Self::Sits)
    }
}

/// What he sits on.
enum What {
    /// Behind the horse with this number.
    Cart(Cart, usize),
    Boat(Boat),
}

impl What {
    fn way(&self) -> Vec2 {
        match self {
            Self::Cart(cart, _) => cart.way(),
            Self::Boat(boat) => boat.way(),
        }
    }

    fn solids(&self) -> [Obstacle; 2] {
        match self {
            Self::Cart(cart, _) => cart.solids(),
            Self::Boat(boat) => boat.solids(),
        }
    }

    /// The place of the guide, or his own.
    fn perch(&self, guide: bool, floor: &Footing) -> Perch {
        let ground = |p| floor.ground_height(p);
        match self {
            Self::Cart(cart, _) => cart.perch(guide, ground),
            Self::Boat(boat) => boat.perch(guide, ground),
        }
    }

    fn lean(&self, guide: bool) -> Lean {
        match self {
            Self::Cart(cart, _) => cart.lean(),
            Self::Boat(boat) => boat.lean(guide),
        }
    }

    /// Where he takes a hand at the work, if he pays with that.
    fn load(&self) -> Vec3 {
        match self {
            Self::Cart(cart, _) => cart.side(false, -0.95, 0.62, 1.35),
            Self::Boat(boat) => (boat.at() + 1.8 * boat.way()).extend(0.5),
        }
    }
}

pub(super) struct Carrier {
    leg: &'static Leg,
    /// The leg and the way for which they are here.
    travels: Travels,
    /// The number of the guide among all people.
    guide: usize,
    what: What,
    /// The player, and how far up the guide is.
    he: Up,
    guide_up: f32,
    /// Metres of the line that the horse has behind him.
    gone: f32,
    /// How fast it goes, and for how long somebody has been before the horse.
    speed: f32,
    held: f32,
    says: f32,
    /// Seconds that they have stood at the end of this leg.
    waited: f32,
    /// How far his eyes are shut.
    shut: f32,
    /// So far along everything has been said.
    said: f32,
    /// What happens on this leg and after how many metres, and what happens now.
    due: Option<(f32, Event, &'static [String])>,
    happens: Option<Happens>,
    is_at_the_wheel: bool,
    /// Seconds for which the guide has been on his way to his seat.
    climbs: f32,
    /// Where he stands to lift the cart, and what he has before him there.
    lift: [Vec2; 2],
    solids: usize,
    /// Where he stands before he climbs up, and what he has before him there.
    foot: [Vec2; 2],
    aside: Vec3,
    eye: Option<Vec3>,
}

/// Sets a horse down there, in the middle of his walk if he goes.
fn sets_down(horse: &mut Horse, who: u32, [at, way]: [Vec2; 2], speed: f32, floor: &Footing) {
    const FIRST: f32 = 2.5;
    let ground = |p| floor.ground_height(p);
    let from = at - (speed * (FIRST - 0.6)).max(0.) * way;
    horse.strider = Strider::new(&horse.build, from, bearing(way), who, ground);
    if speed > 0. {
        let want = Want { speed, turn: 0. };
        for _ in 0..(FIRST * 60.) as u32 {
            horse.strider.advance(1. / 60., want, ground, |_, _| true);
        }
    }
    horse.last = None;
}

/// Whether somebody stands before the horse.
fn is_held_up(horse: &Horse, folk: &[Vec2]) -> bool {
    let way = ahead(horse.strider.bearing());
    folk.iter().any(|at| {
        let to = *at - horse.at();
        let far = to.dot(way);
        (BEFORE_HIM[0]..BEFORE_HIM[1]).contains(&far) && to.perp_dot(way).abs() < BESIDE_HIM
    })
}

impl Carrier {
    /// Those who wait in this place, or come through it, if it has any and the
    /// start has bodies for them.
    pub fn at(place: Place, cast: &[String], all: &[Horse], floor: &mut Footing) -> Option<Self> {
        let number = JOURNEY.leg(place)?;
        let leg = &JOURNEY.legs[number];
        let guide = cast.iter().position(|who| *who == leg.guide)?;
        let what = match leg.by {
            By::Cart => {
                let own = leg.horse.as_ref()?;
                let horse = all.iter().position(|it| it.own.id == *own)?;
                What::Cart(Cart::behind(Vec2::ZERO, Vec2::Y, |_| 0.), horse)
            }
            By::Boat => What::Boat(Boat::on(Vec2::ZERO, Vec2::Y, 1.)),
            By::Pony => return None,
        };
        let solids = floor.moving.len();
        floor.moving.extend([neighbours::NOWHERE; 2]);
        let travels = JOURNEY.begins(place).unwrap_or(Travels {
            leg: number,
            ..Travels::default()
        });
        Some(Self {
            leg,
            travels,
            guide,
            what,
            he: Up::Away,
            guide_up: 0.,
            gone: -1.,
            speed: 0.,
            held: 0.,
            says: 0.,
            waited: 0.,
            shut: 0.,
            said: 0.,
            due: None,
            happens: None,
            is_at_the_wheel: false,
            climbs: 0.,
            lift: [Vec2::ZERO, Vec2::Y],
            solids,
            foot: [Vec2::ZERO, Vec2::Y],
            aside: Vec3::ZERO,
            eye: None,
        })
    }

    /// The number of the one who takes him along, among all people.
    pub fn guide(&self) -> usize {
        self.guide
    }

    /// The number of the horse before the cart.
    pub fn draws(&self) -> Option<usize> {
        match self.what {
            What::Cart(_, horse) => Some(horse),
            What::Boat(_) => None,
        }
    }

    /// How far from the beginning and from the end of its line it stands.
    fn ends(&self) -> [f32; 2] {
        match self.what {
            What::Cart(..) => [STANDS, STOPS],
            What::Boat(_) => [0.; 2],
        }
    }

    /// Everything is where the parish has it, after a leap or at the beginning.
    fn agrees(&mut self, parish: &Parish, all: &mut [Horse], floor: &Footing) {
        let place = parish.place;
        let own = parish.travels.filter(|it| it.here().place == place);
        let idle = JOURNEY.begins(place).unwrap_or(self.travels);
        let wish = own.unwrap_or(idle);
        let same = (wish.leg, wish.home) == (self.travels.leg, self.travels.home);
        let sits = own.is_some_and(|it| it.up) && matches!(self.he, Up::Away);
        let first = self.ends()[0];
        let far = |it: Travels| (it.gone.max(first) - self.gone).abs() > 3.;
        let leapt = sits || own.is_some_and(far);
        // Whoever has come from the other end waits there until nobody looks.
        if self.gone >= 0. && !leapt && (same || own.is_none()) {
            return;
        }
        self.travels = wish;
        self.leg = wish.here();
        self.gone = wish.gone.max(self.ends()[0]);
        let up = own.is_some_and(|it| it.up);
        self.speed = if up { self.leg.pace } else { 0. };
        let place = self.leg.at(self.gone, wish.home);
        match &mut self.what {
            What::Cart(cart, horse) => {
                let number = *horse as u32;
                let horse = &mut all[*horse];
                // His file names all of that, or a review has said so.
                let _ = horse.wear(&horse.own.out);
                sets_down(horse, number, place, self.speed, floor);
                *cart = Cart::behind(horse.at(), ahead(horse.strider.bearing()), |p| {
                    floor.ground_height(p)
                });
            }
            What::Boat(boat) => {
                // Northward he comes to the shore on his right hand.
                *boat = Boat::on(place[0], place[1], if wish.home { 1. } else { -1. });
                if up {
                    boat.is_under_way();
                }
            }
        }
        self.he = if up { Up::Sits } else { Up::Away };
        self.guide_up = if own.is_some() { 1. } else { 0. };
        (self.said, self.waited, self.shut) = (self.gone, 0., 0.);
        let begins = own.filter(|it| it.past == 0);
        let day = parish.now.day_number();
        self.due = begins
            .and_then(|it| self.leg.happens(it.home, day))
            .map(|(after, it)| (after, it.what, &it.who[..]));
        self.happens = None;
        (self.held, self.says, self.eye) = (0., 0., None);
    }

    /// He sits up there, or is on the way up or down.
    pub fn has_him(&self) -> bool {
        self.he.share().is_some()
    }

    /// He cannot walk now, for he has his hands at the cart.
    pub fn keeps_him(&self) -> bool {
        self.has_him() || self.happens.as_ref().is_some_and(Happens::holds_him)
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    pub fn eye(&self) -> Option<Vec3> {
        self.eye
    }

    /// For the lens: how far up he is.
    pub fn up(&self) -> f32 {
        let up = self.he.share().unwrap_or(0.);
        up * up * (3. - 2. * up)
    }

    pub fn way(&self) -> Option<Way> {
        if let Some(way) = self.goes_to_lift() {
            return Some(way);
        }
        let Up::Goes(approach) = &self.he else {
            return None;
        };
        let [at, faces] = self.foot;
        Some(approach.way(at, faces))
    }

    fn perch(&self, guide: bool, floor: &Footing) -> Perch {
        self.what.perch(guide, floor)
    }

    fn sleeps(&self) -> bool {
        self.travels.sleeps && self.he.sits()
    }

    /// He has seen enough of this leg.
    pub fn ends_leg(&self) -> bool {
        let far = self.gone > self.leg.long() - END;
        self.travels.next().is_some()
            && self.he.sits()
            && self.happens.is_none()
            && (far && !self.sleeps() || self.sleeps() && self.shut >= 1.)
    }

    pub fn has_waited(&self) -> bool {
        self.waited > WAITED
    }

    /// Everything goes on by one picture, before he does. Returns where it has
    /// him then, if it does.
    pub fn carries(
        &mut self,
        parish: &mut Parish,
        dt: f32,
        all: &mut [Horse],
        folk: &[Vec2],
        floor: &mut Footing,
    ) -> Option<Carried> {
        self.agrees(parish, all, floor);
        let end = self.leg.long() - self.ends()[1];
        let left = (end - self.gone).max(0.);
        let ready = self.he.sits()
            && self.guide_up >= 1.
            && parish.travels.is_some()
            && self.happens.is_none();
        let pace = self.leg.pace.min(0.25 + 0.9 * left);
        let home = self.travels.home;
        match &mut self.what {
            What::Cart(cart, horse) => {
                let horse = &mut all[*horse];
                let held = is_held_up(horse, folk);
                self.held = if held { self.held + dt } else { 0. };
                let goes = ready && !held && self.gone < end;
                let [to, _] = self.leg.at(self.gone + SEES, home);
                let off = ahead(horse.strider.bearing()).angle_to(to - horse.at());
                let want = if goes {
                    Want {
                        speed: pace,
                        turn: TURNS * off,
                    }
                } else {
                    Want::default()
                };
                let ground = |p| floor.ground_height(p);
                horse.strider.advance(dt, want, ground, |_, _| true);
                self.speed = horse.strider.speed();
                self.gone = self.leg.gone(horse.at(), home)[0].max(0.);
                let (place, looks) = horse.strider.place();
                cart.follows(place, ahead(looks), ground, dt);
            }
            What::Boat(boat) => {
                let wish = if ready && left > 0.05 { pace } else { 0. };
                self.speed += (wish - self.speed).clamp(-0.45 * dt, 0.30 * dt);
                self.gone = (self.gone + self.speed * boat.runs() * dt).min(end);
                let [at, _] = self.leg.at(self.gone, home);
                let [_, way] = self.leg.at(self.gone + 2.2, home);
                let works = if wish > 0.6 { 1. } else { 0. };
                boat.goes(at, way, works, dt);
                if left <= 0.05 {
                    self.speed = 0.;
                }
            }
        }
        self.says -= dt;
        self.waited = if self.gone > end - 0.6 && self.speed.abs() < 0.03 {
            self.waited + dt
        } else {
            0.
        };

        self.climb(parish, dt);
        let wish = if self.sleeps() { dt / SHUTS } else { -dt / 0.6 };
        self.shut = (self.shut + wish).clamp(0., 1.);
        if let Some(it) = &mut parish.travels {
            it.gone = self.gone;
        }
        let perch = self.perch(false, floor);
        self.foot = [perch.from.truncate(), perch.faces];
        let Some(up) = self.he.share() else {
            (self.aside, self.eye) = (Vec3::ZERO, None);
            return None;
        };
        let there = perch.between(up);
        // Below a boat there is no ground on which he could stand.
        let low = match self.what {
            What::Cart(..) => floor.ground_height(there.truncate()),
            What::Boat(_) => perch.from.z + (perch.board.z - perch.from.z) * up,
        };
        let stands = there.with_z(low + EYE);
        // The lens has to see over the side of a boat.
        let eyes = match self.what {
            What::Cart(..) => EYES,
            What::Boat(_) => EYES + OVER,
        };
        self.aside = (there.z + eyes * up + EYE * (1. - up) - stands.z) * Vec3::Z;
        self.eye = Some(stands);
        let way = perch.faces.lerp(perch.ahead, up).normalize_or(perch.ahead);
        let seat = |ahead: Vec2, comes_round: bool| Seat {
            ahead,
            comes_round,
            turns: 0.,
        };
        Some(Carried {
            eye: stands,
            yaw: bearing(way),
            seat: match (&self.what, &self.he) {
                // He climbs down backwards, and is seen from the road.
                (_, Up::Descends(_)) => Some(seat(perch.faces, true)),
                (What::Cart(..), Up::Climbs(_)) => Some(seat(perch.ahead, true)),
                (What::Cart(..), _) => Some(seat(perch.ahead, false)),
                _ => None,
            },
        })
    }

    /// Both of them get up or down.
    fn climb(&mut self, parish: &mut Parish, dt: f32) {
        let stands = self.speed.abs() < 0.03;
        match &mut self.he {
            Up::Climbs(up) => {
                *up += dt / board::UP;
                if *up >= 1. {
                    self.he = Up::Sits;
                    parish.travels.iter_mut().for_each(|it| it.up = true);
                }
            }
            Up::Waits if stands => self.he = Up::Descends(1.),
            Up::Descends(up) => {
                *up -= dt / board::DOWN;
                if *up <= 0. {
                    self.he = Up::Away;
                    // Whoever gets down at the end of the way is there.
                    parish
                        .travels
                        .take_if(|it| it.next().is_none() && self.waited > 0.);
                }
            }
            _ => {}
        }
        // The guide sits up there as long as they are on their way, unless he has
        // to put on a wheel.
        let works = self.happens.as_ref().is_some_and(Happens::needs_the_driver);
        let goes = parish.travels.is_some() && !works;
        if !goes {
            self.guide_up = (self.guide_up - dt / board::DOWN).max(0.);
            self.climbs = 0.;
        } else if self.guide_up > 0. {
            self.guide_up = (self.guide_up + dt / board::UP).min(1.);
        }
        if let Some(it) = parish.travels {
            self.travels = it;
        }
    }

    /// The guide goes to the foot of his seat, or to the wheel, on his own feet.
    fn guide_goes(&mut self, now: &mut Now, frames: &[Frame]) {
        let who = &self.leg.guide;
        let wheel = self.at_the_wheel().filter(|_| self.guide_up <= 0.);
        self.is_at_the_wheel = wheel.is_some_and(|it| {
            let at = frames[self.guide].root.truncate();
            at.distance(it.to.into()) < 0.25
        });
        let goes = now.parish.travels.is_some() && self.guide_up <= 0. && wheel.is_none();
        if let Some(wheel) = wheel {
            now.parish.errands.insert(who.clone(), wheel);
        } else if goes {
            self.climbs += now.dt;
            let perch = self.perch(true, now.floor);
            let to = perch.from.truncate();
            let at = frames[self.guide].root.truncate();
            if at.distance(to) < 0.12 || self.climbs > GOES_UP {
                now.parish.errands.remove(who);
                self.guide_up = 1e-3;
                return;
            }
            let errand = Errand {
                to: to.into(),
                near: 0.,
                pace: 1.25,
                post: Some(Stand {
                    faces: perch.faces.into(),
                    looks: perch.seat.into(),
                    busy: false,
                    touches: false,
                    sits: false,
                }),
            };
            now.parish.errands.insert(who.clone(), errand);
        } else if self.guide_up >= 1. {
            now.parish.errands.remove(who);
        }
    }

    /// Whoever sits up there with him, or drives alone, and where he is.
    pub fn rider(&self, cast: &[String], floor: &Footing) -> Option<(String, [Vec2; 2])> {
        let perch = self.perch(true, floor);
        (self.guide_up > 0.).then(|| {
            let at = perch.between(self.guide_up).truncate();
            (cast[self.guide].clone(), [at, perch.ahead])
        })
    }

    pub fn offers(&self, now: &Now) -> Vec<Offer> {
        let happens = self.event_offers(now);
        if !happens.is_empty() {
            return happens;
        }
        let eye = now.view.eye;
        let perch = self.perch(false, now.floor);
        let feet = eye.with_z(eye.z - 1.5);
        let guide = parish::PEOPLE.get(&self.leg.guide);
        let name = guide.map_or("him", |it| it.known());
        // Nobody steps out where there is no ground.
        let afloat = matches!(self.what, What::Boat(_));
        let [first, last] = [self.gone, self.leg.long() - self.gone];
        if self.he.sits() && afloat && first.min(last) > 0.3 {
            return vec![];
        }
        if self.he.sits() {
            let line = if self.travels.sleeps {
                "Open your eyes"
            } else if afloat {
                "Step ashore"
            } else if self.travels.next().is_none() {
                "Get down"
            } else {
                "Get down       T   Sleep"
            };
            let off = Offer {
                at: feet,
                reach: 1.,
                line,
                id: DOWN,
            };
            return vec![off];
        }
        if !matches!(self.he, Up::Away) {
            return vec![];
        }
        if now.parish.travels.is_some() {
            return vec![Offer {
                at: perch.seat,
                reach: NEAR,
                line: if matches!(self.what, What::Boat(_)) {
                    "Step in"
                } else {
                    "Climb up"
                },
                id: CLIMB,
            }];
        }
        // Whoever has just brought him here turns round first.
        let begins = JOURNEY.begins(now.parish.place);
        let ready = begins.is_some_and(|it| it.home == self.travels.home);
        let ready = ready && now.parish.awake(&self.leg.guide);
        let Some((_, fare)) = now.parish.may_set_out().filter(|_| ready) else {
            return vec![];
        };
        let to = if self.travels.home { "south" } else { "north" };
        let goes = if matches!(self.what, What::Boat(_)) {
            "Go"
        } else {
            "Ride"
        };
        let fare = kept(format!("{goes} {to} with {name} for {}", written(fare)));
        let work = match self.what {
            What::Cart(..) => format!("Load for {name}, and ride {to} for that"),
            What::Boat(_) => format!("Help {name} at the oars, and go {to} for that"),
        };
        let work = kept(work);
        vec![
            Offer {
                at: perch.seat,
                reach: NEAR,
                line: fare,
                id: FARE,
            },
            Offer {
                at: self.what.load(),
                reach: NEAR,
                line: work,
                id: WORK,
            },
        ]
    }

    pub fn take(&mut self, id: usize, now: &mut Now) -> bool {
        match id {
            YES => drop(self.is_answered(true, now)),
            LIFT => self.begins_to_lift(now),
            DOWN if self.travels.sleeps => {
                now.parish
                    .travels
                    .iter_mut()
                    .for_each(|it| it.sleeps = false);
            }
            DOWN => {
                self.he = Up::Waits;
                now.parish.travels.iter_mut().for_each(|it| it.up = false);
            }
            CLIMB => self.goes(now),
            FARE | WORK => {
                if now.parish.man.drawn {
                    now.say("Put your sword away first");
                } else if now.parish.rope.is_some() {
                    now.say("Your horse cannot come along. Leave it here");
                } else if let Err(why) = now.parish.rides_along(id == WORK) {
                    now.say(why);
                } else {
                    let line = match (&self.what, id == WORK) {
                        (What::Cart(..), true) => {
                            "Tie down the last sack for me, and then get up here, because we're late already."
                        }
                        (What::Cart(..), false) => {
                            "That'll take you as far as I'm going, so get up here beside me."
                        }
                        (What::Boat(_), true) => {
                            "Then you can take the oars for a while when I get tired. Come on, step in."
                        }
                        (What::Boat(_), false) => {
                            "Step in and sit down at the back, and I'll push us off."
                        }
                    };
                    now.tell(&self.leg.guide, line);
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
        let to = self.perch(false, now.floor).from.truncate();
        match Approach::find(now.floor, now.view.eye, to) {
            Some(approach) => self.he = Up::Goes(approach),
            None => now.say("There is no way to the seat from here"),
        }
    }

    /// He wants to walk somewhere else.
    pub fn is_left(&mut self) {
        if matches!(self.he, Up::Goes(_)) {
            self.he = Up::Away;
        }
        self.lets_it_lie();
    }

    /// N to whoever wants something from him.
    pub fn says_no(&mut self, now: &mut Now) -> bool {
        self.is_answered(false, now)
    }

    /// T on the seat: he shuts his eyes until the next leg, or opens them.
    pub fn dozes(&mut self, now: &mut Now) -> bool {
        if !self.he.sits() || self.travels.next().is_none() {
            return self.has_him();
        }
        if let Some(it) = &mut now.parish.travels {
            it.sleeps = !it.sleeps;
            if it.sleeps {
                now.say("You shut your eyes until they stop for the night");
            }
        }
        true
    }

    /// What follows from it once everybody has a pose. `men` is where they are.
    pub fn advance(&mut self, now: &mut Now, frames: &[Frame], all: &[Horse], men: &[Vec2]) {
        self.guide_goes(now, frames);
        self.happens(now, frames, all);
        self.lift = self.lifting();
        if let Up::Goes(approach) = &mut self.he {
            let perch = self.what.perch(false, now.floor);
            let bound = now.fights() || now.parish.is_held() || now.parish.man.drawn;
            let (to, front) = (perch.from.truncate(), perch.faces);
            match approach.step(to, front, now, &frames[0]) {
                _ if bound => self.he = Up::Away,
                Some(false) => self.he = Up::Away,
                Some(true) => self.he = Up::Climbs(0.),
                None => {}
            }
        }
        if let What::Cart(cart, _) = &self.what
            && self.he.share().is_some_and(|up| up > 0.55)
            && let Some(bout) = &mut now.bout
        {
            // The sword lies on the packs behind him as long as he sits there.
            now.parish.man.aside = now.parish.man.girt();
            bout.duel.lay_aside(Some(cart.sword()));
        }
        if self.has_him() {
            now.parish.stood = Some([now.view.eye, now.view.forward].map(Into::into));
        }
        // Where he can stay nobody waits for him for ever. Whoever goes away from
        // there has arrived, or has changed his mind.
        let place = now.parish.place;
        let middle = self.what.solids()[0].centre;
        let far = now.view.eye.truncate().distance(middle);
        if far > LEAVES && matches!(self.he, Up::Away) && !JOURNEY.is_only_seen(place) {
            now.parish.travels = None;
        }
        // Whoever has come to the end of the way turns round while nobody looks,
        // and whoever has set out alone comes back.
        let begins = JOURNEY.begins(place).map(|it| it.home);
        let turned = begins.is_some_and(|home| home != self.travels.home);
        let turned = turned || self.gone > self.ends()[0] + 1.;
        let left = now.parish.travels.is_none() && matches!(self.he, Up::Away);
        if turned && left && self.guide_up <= 0. && now.unseen(middle.extend(now.view.eye.z - EYE))
        {
            self.gone = -1.;
        }
        self.speaks(now);
        let mut solids = self.what.solids();
        for (k, solid) in solids.iter_mut().enumerate() {
            let near = men.iter().any(|man| solid.distance(*man) < SOLID);
            let him = k == 1 && self.has_him();
            if near || him {
                *solid = neighbours::NOWHERE;
            }
            now.floor.moving[self.solids + k] = *solid;
        }
    }

    /// What somebody has to go round who looks for a way.
    pub fn stands(&self, all: &[Horse]) -> Vec<Closed> {
        match &self.what {
            What::Cart(cart, horse) => closes(cart, &all[*horse]),
            What::Boat(boat) => parts(boat.solids()[0].centre, boat.way()).into(),
        }
    }

    /// Whoever comes their way minds them while they go.
    pub fn bodies(&self, all: &[Horse]) -> Vec<Body> {
        match &self.what {
            What::Cart(cart, horse) if self.speed.abs() > 0.05 => {
                rolls(cart, &all[*horse], self.speed)
            }
            _ => vec![],
        }
    }

    /// The driver says something on the way, or to whoever stands in it.
    fn speaks(&mut self, now: &mut Now) {
        let quiet = now.cue.is_none() && now.passage.is_none();
        if self.held > SAYS_SO && self.says <= 0. && self.he.sits() {
            self.says = AGAIN;
            now.tell(
                &self.leg.guide,
                "Mind the horse, because she can't go round you.",
            );
            return;
        }
        let before = std::mem::replace(&mut self.said, self.gone);
        let quiet = quiet && self.happens.is_none();
        if !quiet || !self.he.sits() || self.sleeps() || before >= self.gone {
            return;
        }
        if let Some(line) = self.leg.says([before, self.gone], self.travels.home) {
            now.tell(&self.leg.guide, line);
        }
    }

    /// Both of them on their seats, or on the way there.
    pub fn poses(&self, walks: &[Arc<Walk>], frames: &mut [Frame], floor: &Footing) {
        let lean = self.what.lean(false);
        if let Some(up) = self.he.share() {
            let perch = self.perch(false, floor);
            let edge = match &self.what {
                What::Cart(cart, _) => Some(cart.edge()),
                What::Boat(_) => None,
            };
            let own = (&perch, up);
            sits(&walks[0], &mut frames[0], own, lean, (self.shut, edge));
        }
        self.helps(walks, frames);
        if self.guide_up > 0. {
            let perch = self.perch(true, floor);
            let (walk, frame) = (&walks[self.guide], &mut frames[self.guide]);
            walk.boards(frame, &perch, self.guide_up, self.what.lean(true));
            let holds = crate::people::work::part(0.88, 1., self.guide_up);
            if holds > 0. {
                match &self.what {
                    What::Cart(cart, _) => drop(walk.drives(frame, cart.fists(), holds)),
                    What::Boat(boat) => walk.rows(frame, boat.fists(), holds),
                }
            }
        }
    }

    pub fn show(&self, objects: &mut Objects, all: &[Horse]) {
        const WHO: &str = "carrier";
        match &self.what {
            What::Boat(boat) => {
                objects.put(boat::BODY, (WHO, 0), boat.pose());
                for (k, at) in boat.oars().into_iter().enumerate() {
                    objects.put(boat::OAR, (WHO, 1 + k as u64), at);
                }
            }
            What::Cart(cart, horse) => {
                shows(objects, (WHO, 0), cart, &all[*horse], self.guide_up);
            }
        }
    }
}

/// How he sits or gets up there, and how he holds on to the edge of the seat if
/// there is one. `shut` is how far his eyes are shut.
fn sits(
    walk: &Walk,
    frame: &mut Frame,
    (perch, up): (&Perch, f32),
    lean: Lean,
    (shut, edge): (f32, Option<[Vec3; 2]>),
) {
    let shut = shut * shut * (3. - 2. * shut);
    let nods = Lean {
        ahead: lean.ahead + 0.34 * shut,
        left: lean.left + 0.05 * shut,
    };
    walk.boards(frame, perch, up, nods);
    let holds = crate::people::work::part(0.86, 1., up) * (1. - shut);
    if let Some(edge) = edge.filter(|_| holds > 0.) {
        walk.holds_on(frame, 0, edge, holds);
    }
    walk.dozes(frame, shut);
}

/// What a load on wheels or on the water closes to whoever looks for a way.
fn parts(middle: Vec2, way: Vec2) -> [Closed; 3] {
    [(0., 1.05), (0.9, 0.85), (1.45, 0.75)].map(|(ahead, wide)| Closed {
        at: middle + ahead * way,
        wide,
    })
}

/// The same for a cart with its horse.
fn closes(cart: &Cart, horse: &Horse) -> Vec<Closed> {
    let way = ahead(horse.strider.bearing());
    let horse = PARTS.map(|part| Closed {
        at: horse.at() + part * way,
        wide: 0.6,
    });
    let cart = parts(cart.solids()[0].centre, cart.way());
    cart.into_iter().chain(horse).collect()
}

/// What comes towards somebody when a cart does.
fn rolls(cart: &Cart, horse: &Horse, speed: f32) -> Vec<Body> {
    let way = ahead(horse.strider.bearing());
    let before = PARTS.map(|part| horse.at() + part * way);
    let middle = cart.solids()[0].centre;
    let behind = [1.2, 0.3, -0.7].map(|part| middle + part * cart.way());
    let all = before.into_iter().chain(behind);
    all.map(|at| Body {
        at,
        velocity: speed * way,
    })
    .collect()
}

/// The cart with its load, its wheels and the harness, and the reins. They go
/// from the bit through the saddle to the driver, who is so far up, or lie over
/// the front of the cart while nobody has them.
fn shows(
    objects: &mut Objects,
    (who, first): objects::Holder,
    cart: &Cart,
    horse: &Horse,
    up: f32,
) {
    objects.put(cart::BODY, (who, first), cart.pose());
    objects.put(cart::LOAD, (who, first + 1), cart.pose());
    for (k, at) in cart.wheels().into_iter().enumerate() {
        objects.put(cart::WHEEL, (who, first + 2 + k as u64), at);
    }
    let Some(frame) = horse.last.as_ref().filter(|_| horse.dress != GONE) else {
        return;
    };
    let trunk = Build::carries(frame, crate::beasts::TRUNK);
    objects.put(cart::HARNESS, (who, first + 4), trunk.matrix());
    let bits = horse.build.rings(frame);
    let fists = cart.fists();
    let holds = crate::people::work::part(0.88, 1., up);
    let mut number = first + 5;
    for (i, side) in [-1., 1.].into_iter().enumerate() {
        let ring = trunk.point(RING * Vec3::new(side, 1., 1.));
        let lies = cart.side(side > 0., 1.40, 0.16, 1.225);
        let hand = lies.lerp(fists[i], holds);
        for ends in [[bits[i], ring], [ring, hand]] {
            for at in strap(ends) {
                objects.put(REIN, (who, number), at);
                number += 1;
            }
        }
    }
}

/// A strap between two places, which hangs a little.
fn strap([a, b]: [Vec3; 2]) -> impl Iterator<Item = glam::Mat4> {
    let far = a.distance(b);
    let count = (far / PIECE).ceil().max(1.);
    let point = move |k: f32| {
        let t = k / count;
        a.lerp(b, t) - Vec3::Z * (4. * SAGS * far * t * (1. - t))
    };
    (0..count as u32).map(move |k| {
        let [from, to] = [k as f32, k as f32 + 1.].map(point);
        let way = to - from;
        let size = Vec3::new(1., 1., way.length() / PIECE);
        let turn = crate::people::work::facing(way, Vec3::Z.cross(way).cross(way));
        glam::Mat4::from_scale_rotation_translation(size, turn, from)
    })
}
