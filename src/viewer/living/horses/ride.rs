//! He rides. He gets on from the left, says with the keys where she is to go,
//! and gets down on the same side with her rope in his hand. She takes her own
//! time to go faster, to turn and to stop, and finds her way round whatever is
//! before her, or stands. She goes first in every picture, so that he and the
//! lens are where she has him by then.
use super::*;
use crate::{
    people::ride::{Asks, DOWN, Rider, UP},
    viewer::{input::Reins, player::Carried, player::Way},
};
use glam::Quat;
use rest::Approach;

/// How fast she walks, trots and gallops with him. Her keeper says that she is
/// a quick one. C
const PACES: [f32; 3] = [1.5, 3.4, 7.5];
/// Whoever keeps the key down for so many seconds wants her to stop, and does
/// not only take her back by one gait.
const HOLDS: f32 = 0.35;
/// After so many seconds before something that she cannot pass she has
/// forgotten that she was in a hurry.
const CALMS: f32 = 0.5;
/// Which way the road leaves York from the middle of Monk Bar, and how many
/// metres from there the houses and the walls are behind him.
const OUT: Vec2 = Vec2::new(0.6, 0.8);
const OUTSIDE: f32 = 20.;
/// How fast she steps back, and the seconds that she stands before she does.
const BACKS: f32 = -0.55;
const WAITS: f32 = 0.35;
const STILL: f32 = 0.03;
/// How fast she falls back into a slower gait, and how much sooner from a
/// faster one, in metres a second for a second.
const EASES: f32 = 1.4;
const SOONER: f32 = 0.25;
/// How hard she turns to where he wants her, by each radian. She keeps to one
/// side if that is almost behind her. From the first of these on she goes
/// slower in a bend, and at the second one she only walks.
const TURNS: f32 = 2.2;
const BEHIND: f32 = 2.6;
const BENDS: [f32; 2] = [0.30, 1.25];
const ROUND: f32 = 1.2;
/// She looks so many seconds ahead, before she would have to stop.
const AHEAD: f32 = 0.9;
/// What she can do instead: how fast she goes, so far off the way that he
/// wants, and how she turns about where there is no room ahead.
const SPEEDS: [f32; 5] = [7., 4.8, 3., 1.5, 0.7];
const ASIDE: [f32; 9] = [0., 0.3, -0.3, 0.65, -0.65, 1.1, -1.1, 0.12, -0.12];
const ABOUT: [Want; 5] = [
    Want {
        speed: 0.,
        turn: 0.9,
    },
    Want {
        speed: 0.,
        turn: -0.9,
    },
    Want {
        speed: -0.5,
        turn: 0.9,
    },
    Want {
        speed: -0.5,
        turn: -0.9,
    },
    Want {
        speed: -0.5,
        turn: 0.,
    },
];
/// The same as in the last picture is worth so many metres, and so is another
/// radian towards where he wants to go. Below the last of these it is not
/// worth moving at all.
const SAME: f32 = 0.12;
const RADIAN: f32 = 0.5;
const WORTH: f32 = 0.1;
/// She steps back by herself only if he wants her to go so far off.
const AWRY: f32 = 0.6;
/// Past something in her way she looks for a lane beside her that is free for
/// so many metres, in so long steps ahead and to the side, and no farther aside
/// than the last.
/// It has to be so much longer than the way before her, and counts for so many
/// metres more than the other side. A gap in which she would have to go just
/// so counts for that much less.
const LANE: f32 = 4.;
const STEPS: [f32; 2] = [0.5, 0.25];
const BESIDE: f32 = 2.4;
const LONGER: f32 = 0.7;
const EASIER: f32 = 0.6;
const TIGHT: f32 = 2.;

/// Where the last houses of Bootham are behind him, on the road north.
const HEDGES: [f32; 2] = [-562., 100.];

/// The fastest gait in which somebody rides there. Between the houses of a city
/// it is a walk, and on the road before its gate a trot. C
fn gaits(place: Place, at: Vec2) -> usize {
    match place {
        Place::York if at.x < HEDGES[0] && at.y > HEDGES[1] => 3,
        Place::York => 1 + usize::from(at.dot(OUT) > OUTSIDE),
        _ => 3,
    }
}

/// Half of what both of them need to the side, with his legs, and how fast she
/// takes that room when she comes out of a narrower place.
const WIDE: f32 = 0.42;
const SPREADS: f32 = 0.3;
/// Where his head is above the ground, and how large it is with some room
/// round it.
const HEAD: f32 = 2.2;
const SKULL: f32 = 0.2;

/// How much higher his eyes are than those of a man on foot.
const HIGHER: f32 = 0.48;
/// He takes the reins in the last part of the way up.
const REINS: f32 = 0.9;
/// So near his feet have to be to the saddle.
const REACH: f32 = 1.4;

/// Which way the sword hangs from his belt, as the horse sees it, how the belt
/// and its weight bring it back there, how it comes to rest, and how far below
/// the belt its weight is.
const HANGS: Vec3 = Vec3::new(0.18, 0.58, -0.79);
const BACK: f32 = 60.;
const SLOWER: f32 = 7.;
const DEEP: f32 = 0.65;
const FINE: f32 = 1. / 240.;

/// What the keys do, told when he first sits on a horse, and for how long.
const KEYS: (&str, f32) = (
    "W   Walk on     /     Shift   Faster, one gait each time     /     S   Slower, hold it to \
     stop     /     X   Get off",
    7.,
);

/// What he offers.
const ON: usize = 200;
const SADDLE: usize = 300;
const OFF: usize = 400;
/// Seconds to put a saddle and a bridle on a horse. E
const SADDLES: f64 = 600.;

enum Part {
    /// He goes to her side.
    Goes(Approach),
    Up,
    Rides,
    /// He wants to get down, and she has to stand first.
    Stops,
    Down,
}

/// The sword at the side of somebody who sits on a horse.
struct Swing {
    way: Vec3,
    rate: Vec3,
    /// Where the belt was, and how fast it went.
    belt: Option<[Vec3; 2]>,
}

impl Swing {
    fn step(&mut self, belt: Vec3, turn: Quat, dt: f32) {
        if dt <= 0. {
            return;
        }
        let was = self.belt.filter(|it| it[0].distance(belt) < LEAP);
        let speed = was.map_or(Vec3::ZERO, |it| (belt - it[0]) / dt);
        let push = was.map_or(Vec3::ZERO, |it| (it[1] - speed) / dt);
        let push = turn.conjugate() * push.clamp_length_max(20.) / DEEP;
        let steps = (dt / FINE).ceil();
        let h = dt / steps;
        for _ in 0..steps as usize {
            let pull = BACK * (HANGS.normalize() - self.way) - SLOWER * self.rate + push;
            self.rate += pull * h;
            let way = (self.way + self.rate * h).normalize();
            (self.rate, self.way) = ((way - self.way) / h, way);
        }
        self.belt = Some([belt, speed]);
    }
}

pub(super) struct Ride {
    pub who: usize,
    /// Where he took her, and whether anything has come of that.
    from: Vec3,
    told: bool,
    part: Part,
    /// How far up he is, from the ground at nothing to the saddle at one.
    up: f32,
    rider: Rider,
    sword: Swing,
    /// Which of the ways round something she has taken, by its number.
    round: Option<usize>,
    /// The gait that she keeps until he wants another one, from one on, or
    /// nothing if she is to stand. How often he had pressed the keys for that
    /// when she last heard him, and for how long he has held her back.
    gait: usize,
    heard: Option<[u32; 2]>,
    held: f32,
    /// How fast she is to go now, for how long she has stood, for how long
    /// something has been in her way, and the side to which she turns.
    asked: f32,
    stood: f32,
    stuck: f32,
    side: f32,
    /// The side of her on which there is room to pass something.
    lane: f32,
    wide: f32,
    /// Where his eyes were in the last picture, and how far his body is from
    /// where he would stand.
    eye: Option<Vec3>,
    aside: Vec3,
}

/// The most that she goes while she has to turn so far.
fn slows(off: f32) -> f32 {
    let bend = ((off.abs() - BENDS[0]) / (BENDS[1] - BENDS[0])).clamp(0., 1.);
    PACES[2] + (ROUND - PACES[2]) * bend
}

/// On which side of her something can be passed, one for the left and minus one
/// for the right, or nothing if the way before her is free. Beside somebody at a
/// wall there is often no more than a gap in which she would get stuck. `last`
/// is the side that she has begun with.
fn lane(at: Vec2, way: Vec2, last: f32, room: impl Fn(Vec2, f32) -> bool) -> f32 {
    let runs = |aside: f32| {
        let from = at + aside * way.perp();
        let feelers = (1..=(LANE / STEPS[0]) as u32).map(|i| i as f32 * STEPS[0]);
        let free = feelers.take_while(|far| room(from + *far * way, bearing(way)));
        free.count() as f32 * STEPS[0]
    };
    let before = runs(0.) + LONGER;
    if before > LANE {
        return 0.;
    }
    let [left, right] = [1., -1.].map(|side| {
        let beside = |i: u32| (i as f32 * STEPS[1], runs(side * i as f32 * STEPS[1]));
        // Two more, to see how wide the last ones are.
        let lanes: Vec<_> = (1..=(BESIDE / STEPS[1]) as u32 + 2).map(beside).collect();
        let same = LONGER * f32::from(side == last);
        let worth = lanes.windows(3).filter(|it| it[0].1 > before).map(|it| {
            let tight = it[1..].iter().any(|next| next.1 < it[0].1);
            it[0].1 - it[0].0 + same - TIGHT * f32::from(tight)
        });
        worth.fold(f32::MIN, f32::max)
    });
    if left.max(right) == f32::MIN {
        0.
    } else {
        f32::from(left >= right) * 2. - 1.
    }
}

impl Ride {
    pub fn shift(&mut self, by: Vec3) {
        self.from += by;
        self.eye = self.eye.map(|at| at + by);
        self.rider.shift(by);
        self.sword.belt = self.sword.belt.map(|[at, speed]| [at + by, speed]);
    }

    /// He sits up there, and nothing else is on its way.
    pub fn is_steady(&self) -> bool {
        matches!(self.part, Part::Rides)
    }

    fn new(who: usize, from: Vec3, told: bool, part: Part) -> Self {
        let up = if matches!(part, Part::Rides) { 1. } else { 0. };
        Self {
            who,
            from,
            told,
            part,
            up,
            rider: Rider::new(),
            sword: Swing {
                way: HANGS.normalize(),
                rate: Vec3::ZERO,
                belt: None,
            },
            round: None,
            gait: 0,
            heard: None,
            held: 0.,
            asked: 0.,
            stood: 0.,
            stuck: 0.,
            side: 0.,
            lane: 0.,
            wide: HALF.y,
            eye: None,
            aside: Vec3::ZERO,
        }
    }

    /// He gets off as soon as she stands.
    pub fn gets_off(&mut self) {
        if self.is_steady() {
            self.part = Part::Stops;
        }
    }

    /// He is on her, or on the way up or down.
    pub fn is_on(&self) -> bool {
        !matches!(self.part, Part::Goes(_))
    }

    /// Every press takes her one gait on or back, and she keeps that one with
    /// no key down. Here nobody rides faster than in the gait `most`. Returns
    /// the way that she is to go, if any.
    fn hears(&mut self, reins: Reins, most: usize, dt: f32) -> Option<Vec2> {
        let heard = self.heard.replace(reins.presses).unwrap_or(reins.presses);
        let [on, back] = [0, 1].map(|k| reins.presses[k].wrapping_sub(heard[k]) as usize);
        self.held = if reins.back { self.held + dt } else { 0. };
        self.gait = (self.gait + on).min(most).saturating_sub(back);
        if self.held > HOLDS {
            self.gait = 0;
        } else if self.gait == 0 && reins.way.is_some() {
            self.gait = 1;
        }
        // She goes where he looks as long as no key says otherwise.
        let way = reins.way.or(reins.front.try_normalize());
        way.filter(|_| self.gait > 0)
    }

    /// What she would do if nothing were in her way.
    fn wish(&mut self, horse: &Strider, (reins, way): (Reins, Option<Vec2>), dt: f32) -> Want {
        let speed = horse.speed();
        let stands = reins.back && speed < STILL;
        self.stood = if stands { self.stood + dt } else { 0. };
        let Some(way) = way else {
            self.asked = 0.;
            self.side = 0.;
            let speed = if self.stood > WAITS { BACKS } else { 0. };
            return Want { speed, turn: 0. };
        };
        let mut off = ahead(horse.bearing()).angle_to(way);
        if off.abs() > BEHIND && self.side != 0. {
            off = off.abs() * self.side;
        }
        self.side = off.signum();
        let pace = PACES[self.gait - 1].min(slows(off));
        let pace = pace.min(reins.limit.unwrap_or(f32::MAX));
        // She falls back into a slower gait as she comes to a stand.
        let least = self.asked.min(speed) - (EASES + SOONER * speed.max(0.)) * dt;
        self.asked = pace.max(least);
        Want {
            speed: self.asked,
            turn: TURNS * off,
        }
    }

    /// What she does with as much room as there is.
    fn wants(
        &mut self,
        horse: &Strider,
        (reins, most): (Reins, usize),
        room: impl Fn(Vec2, f32) -> bool,
        dt: f32,
    ) -> Want {
        let way = self.hears(reins, most, dt);
        let wish = self.wish(horse, (reins, way), dt);
        let Some(way) = way else {
            self.round = None;
            let free = wish.speed >= 0. || horse.fits(wish, 0.2, room).is_some();
            return if free { wish } else { Want::default() };
        };
        // The bend is over once she looks where she is to go.
        let toward = |speed: f32, aside: f32| {
            let way = Vec2::from_angle(aside).rotate(way);
            let side = self.side;
            move |bearing: f32| {
                let off = ahead(bearing).angle_to(way);
                let behind = off.abs() > BEHIND;
                let off = if behind { off.abs() * side } else { off };
                Want {
                    speed: speed.min(slows(off)),
                    turn: TURNS * off,
                }
            }
        };
        let fits = horse.fits_by(toward(wish.speed, 0.), AHEAD, &room);
        let (at, bearing) = (horse.at(), horse.bearing());
        // She sees it long before she would have to stop. Close to a wall she
        // could not turn away from it any more.
        self.lane = lane(at, way, self.lane, &room);
        if fits.is_some() && self.lane == 0. {
            self.round = None;
            return wish;
        }
        let off = |bearing| ahead(bearing).angle_to(way).abs();
        // How much better than here that would be.
        let gains =
            |(to, looks): (Vec2, f32)| (to - at).dot(way) + RADIAN * (off(bearing) - off(looks));
        let limit = reins
            .limit
            .map_or(SPEEDS[2], |it| it.clamp(SPEEDS[4], SPEEDS[2]));
        let most = wish.speed.max(limit);
        let ahead = SPEEDS
            .iter()
            .flat_map(|speed| ASIDE.map(|aside| (*speed, aside)));
        let ahead = ahead.enumerate().filter(|(_, (speed, _))| *speed <= most);
        let ahead = ahead.filter_map(|(i, (speed, aside))| {
            let goes = toward(speed, aside);
            let end = horse.fits_by(goes, AHEAD, &room)?;
            Some((i, goes(bearing), gains(end)))
        });
        let about = ABOUT.iter().enumerate().filter_map(|(i, want)| {
            let end = horse.fits(*want, AHEAD, &room)?;
            Some((100 + i, *want, gains(end)))
        });
        let about = about.filter(|_| off(bearing) > AWRY);
        let free = |i: usize| ASIDE.get(i % ASIDE.len()).filter(|_| i < 100);
        let free = |i| free(i).is_some_and(|aside| aside * self.lane > 0.);
        let worth = |it: &(usize, Want, f32)| {
            let same = SAME * f32::from(self.round == Some(it.0));
            it.2 + same + EASIER * f32::from(free(it.0))
        };
        let best = ahead.chain(about).filter(|it| worth(it) > WORTH);
        let best = best.max_by(|a, b| worth(a).total_cmp(&worth(b)));
        self.round = best.map(|it| it.0);
        // Nobody wants her to leap off when there is room again.
        let stands = best.is_none() && horse.speed().abs() < STILL;
        self.stuck = if stands { self.stuck + dt } else { 0. };
        if self.stuck > CALMS {
            self.gait = self.gait.min(1);
        }
        best.map_or(Want::default(), |it| it.1)
    }

    /// How hard he has to hold her back now, up to one.
    fn pulls(&self, speed: f32) -> f32 {
        let least = match self.part {
            Part::Rides if self.gait > 0 => PACES[self.gait - 1],
            Part::Rides | Part::Stops => 0.,
            _ => return 0.,
        };
        // To go back he draws a little as well.
        let back = if speed < -STILL { 0.4 } else { 0. };
        ((speed - least - 0.25) / 1.2).clamp(back, 1.)
    }

    /// One step from where he sits to the ground, where nothing is at zero.
    fn glides(&self) -> f32 {
        self.up * self.up * (3. - 2. * self.up)
    }
}

/// Whether there is nothing at the height of his head on the way from one place
/// to the other.
fn headroom(floor: &Footing, from: Vec2, to: Vec2) -> bool {
    let head = |at: Vec2| at.extend(floor.ground_height(at) + HEAD);
    let (from, to) = (head(from), head(to));
    floor.camera_distance(from, to, SKULL) >= from.distance(to) - 1e-3
}

impl Horses {
    /// She goes on by one picture, before he does. Returns where she has him
    /// then, if he cannot stand anywhere by himself.
    pub fn rides(
        &mut self,
        parish: &mut Parish,
        (dt, reins): (f32, Reins),
        eye: Vec3,
        floor: &mut Footing,
    ) -> Option<Carried> {
        if let Some(carrier) = &mut self.carrier {
            let carried = carrier.carries(parish, dt, &mut self.all, &self.folk, floor);
            if carried.is_some() {
                return carried;
            }
        }
        let mut reins = reins;
        if self.wayside.stops(self.hauls.iter().any(Hauler::has_him)) {
            // Her head stays where it is, wherever he looks meanwhile.
            (reins.way, reins.front, reins.limit) = (None, Vec2::ZERO, Some(0.));
        }
        let mut carried = None;
        for haul in &mut self.hauls {
            let going = (dt, reins.limit, eye);
            // The others go on too while one of them has him.
            let own = haul.carries(parish, going, &mut self.all, &self.folk, floor);
            carried = carried.or(own);
        }
        if carried.is_some() {
            return carried;
        }
        if let Some(ponies) = &mut self.ponies {
            ponies.agrees(parish, &mut self.all, floor);
            if self.ride.as_ref().is_some_and(Ride::is_steady) {
                reins = ponies.reins(reins, &self.all);
            }
        }
        for drove in &mut self.droves {
            drove.agrees(parish, dt, &mut self.all, floor);
            if self.ride.as_ref().is_some_and(Ride::is_steady) {
                reins = drove.reins(parish, reins, &self.all);
            }
        }
        let ride = self.ride.as_mut()?;
        let horse = &mut self.all[ride.who];
        if ride.is_on() {
            // He is somewhere else now, whoever has brought him there.
            let moved = ride.eye.is_some_and(|was| was.distance(eye) > LEAP);
            if moved || parish.mounted.as_ref() != Some(&horse.own.id) {
                parish.mounted = None;
                parish.rope = None;
                self.ride = None;
                return None;
            }
        }
        match ride.part {
            Part::Up => {
                ride.up = (ride.up + dt / UP).min(1.);
                if ride.up >= 1. {
                    ride.part = Part::Rides;
                }
            }
            Part::Down => ride.up = (ride.up - dt / DOWN).max(0.),
            _ => {}
        }
        horse.strider.spurred = matches!(ride.part, Part::Rides);
        let own = std::mem::replace(&mut floor.moving[horse.solid], neighbours::NOWHERE);
        let him = |strider: &Strider, wide| Obstacle {
            half: Vec2::new(HALF.x, wide),
            ..body(strider.at(), strider.bearing())
        };
        let on = matches!(ride.part, Part::Rides | Part::Stops);
        if on {
            let wide = (ride.wide + SPREADS * dt).min(WIDE);
            if floor.holds(him(&horse.strider, wide)) {
                ride.wide = wide;
            }
        }
        let room = Room::new(floor, him(&horse.strider, ride.wide), &self.folk);
        let here = horse.at();
        // Whoever has got on below a low roof has to get out of there.
        let free = headroom(floor, here, here + Vec2::splat(0.01));
        let has = |at: Vec2, bearing: f32| {
            room.has(at, bearing) && (!on || !free || headroom(floor, here, at))
        };
        let want = match ride.part {
            Part::Rides => {
                let most = gaits(parish.place, here);
                self.hurries |= reins.fast && most == 1;
                ride.wants(&horse.strider, (reins, most), has, dt)
            }
            _ => Want::default(),
        };
        let ground = |p| floor.ground_height(p);
        horse.strider.advance(dt, want, ground, has);
        floor.moving[horse.solid] = own;

        let (place, bearing) = horse.strider.place();
        let carried = match ride.part {
            Part::Goes(_) | Part::Up => None,
            Part::Rides | Part::Stops => Some(Carried {
                eye: place + EYE * Vec3::Z,
                yaw: bearing,
                seat: None,
            }),
            Part::Down => {
                let [at, look] = Rider::place(&horse.build, place.truncate(), bearing);
                Some(Carried {
                    eye: floor.step(at.extend(0.), Vec3::ZERO),
                    yaw: super::bearing(look),
                    seat: None,
                })
            }
        };
        let share = ride.glides();
        let stands = carried.map_or(eye, |it| it.eye);
        ride.eye = ride.is_on().then_some(stands);
        let up = place + (EYE + HIGHER) * Vec3::Z;
        ride.aside = share * (up - stands);
        carried
    }

    /// How far up on a horse he is, for the lens, and how far his body is from
    /// where he would stand.
    pub fn up(&self) -> f32 {
        let carried = self.carrier.as_ref().map_or(0., Carrier::up);
        let carried = (self.hauls.iter().map(Hauler::up)).fold(carried, f32::max);
        carried.max(self.ride.as_ref().map_or(0., Ride::glides))
    }

    pub fn aside(&self) -> Vec3 {
        let carried = self.carrier.as_ref().map_or(Vec3::ZERO, Carrier::aside);
        let carried = carried + self.hauls.iter().map(Hauler::aside).sum::<Vec3>();
        carried + self.ride.as_ref().map_or(Vec3::ZERO, |ride| ride.aside)
    }

    /// Something else than a horse has him on its seat.
    pub fn is_carried(&self) -> bool {
        let carrier = self.carrier.as_ref().is_some_and(Carrier::has_him);
        carrier || self.hauls.iter().any(Hauler::has_him)
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Vec<(String, [Vec2; 2])> {
        let mut all = (self.carrier.as_mut()).map_or_else(Vec::new, Carrier::calls_out);
        all.extend(self.hauls.iter_mut().filter_map(Hauler::calls_out));
        all.extend(self.droves.iter_mut().filter_map(Drover::calls_out));
        all.extend(self.wayside.calls_out());
        all
    }

    /// Who is not in this place any more from the next picture on, once.
    pub fn sends_away(&mut self) -> Vec<&'static str> {
        let hauls = self.hauls.iter_mut().filter_map(Hauler::sends_away);
        let droves = self.droves.iter_mut().filter_map(Drover::sends_away);
        hauls.chain(droves).collect()
    }

    /// He sleeps beside a carrier who goes on for a while.
    pub fn is_asleep(&self) -> bool {
        self.hauls.iter().any(Hauler::is_asleep) || self.droves.iter().any(Drover::is_asleep)
    }

    pub fn ends_leg(&self) -> bool {
        let ponies = self.ponies.as_ref().is_some_and(Ponies::ends_leg);
        let steady = self.ride.as_ref().is_none_or(Ride::is_steady);
        ponies && steady || self.carrier.as_ref().is_some_and(Carrier::ends_leg)
    }

    pub fn has_waited(&self) -> bool {
        let ponies = self.ponies.as_ref().is_some_and(Ponies::has_waited);
        ponies || self.carrier.as_ref().is_some_and(Carrier::has_waited)
    }

    /// Where his eyes are over the ground while he sits on one.
    pub fn seat(&self) -> Option<Vec3> {
        let carrier = self.carrier.as_ref().and_then(Carrier::eye);
        carrier.or_else(|| self.hauls.iter().find_map(Hauler::eye))
    }

    /// Who else sits there, and where that is.
    pub fn riders(&self, cast: &[String], floor: &Footing) -> Vec<(String, [Vec2; 2])> {
        let carrier = self.carrier.iter();
        let sits = carrier.filter_map(|it| it.rider(cast, floor));
        let ponies = self.ponies.iter().filter_map(|it| it.rider(cast));
        let hauls = self.hauls.iter().filter_map(|it| it.rider(cast, floor));
        let droves = self.droves.iter().filter_map(|it| it.rider(cast));
        sits.chain(ponies).chain(hauls).chain(droves).collect()
    }

    /// T on such a seat is meant for it, and not for the clock.
    pub fn dozes(&mut self, now: &mut Now) -> bool {
        let carrier = self.carrier.as_mut().is_some_and(|it| it.dozes(now));
        let hauls = self.hauls.iter_mut().any(|it| it.dozes(now));
        carrier || hauls || self.droves.iter_mut().any(|it| it.dozes(now))
    }

    pub fn way(&self) -> Option<Way> {
        if let Some(way) = self.carrier.as_ref().and_then(Carrier::way) {
            return Some(way);
        }
        if let Some(way) = self.hauls.iter().find_map(Hauler::way) {
            return Some(way);
        }
        if let Some(way) = self.wayside.way(&self.hauls) {
            return Some(way);
        }
        let ride = self.ride.as_ref()?;
        let Part::Goes(approach) = &ride.part else {
            return None;
        };
        let [at, look] = self.beside(ride.who);
        Some(approach.way(at, look))
    }

    /// Why he cannot do anything else now.
    pub fn holds_up(&self) -> Option<&'static str> {
        if self.is_carried() {
            return Some("Get down first");
        }
        let ride = self.ride.as_ref()?;
        ride.is_on().then_some("Get off your horse first")
    }

    /// Where he stands to get on, and the way that he looks there.
    fn beside(&self, who: usize) -> [Vec2; 2] {
        let horse = &self.all[who];
        Rider::place(&horse.build, horse.at(), horse.strider.bearing())
    }

    /// Whether this one has a saddle on.
    fn is_saddled(&self, who: usize) -> bool {
        let led = self.lead.as_ref().filter(|lead| lead.who == who);
        let stands = self.all[who].stands.as_ref();
        led.map_or_else(
            || stands.is_some_and(|it| it.wears.iter().any(|it| it == "saddle")),
            |lead| lead.saddled,
        )
    }

    /// What he could do at a saddle, or at the back where one belongs.
    pub fn ride_offers(&self, now: &Now) -> Vec<Offer> {
        let eye = now.view.eye;
        if let Some(ride) = &self.ride {
            let off = Offer {
                at: eye.with_z(eye.z - 1.5),
                reach: 1.,
                line: if now.parish.paid.as_ref().is_some_and(|it| it.up) {
                    "Get off       T   Sleep"
                } else {
                    "Get off"
                },
                id: OFF,
            };
            return Vec::from_iter(matches!(ride.part, Part::Rides).then_some(off));
        }
        let near = |(who, horse): (usize, &Horse)| {
            if now.parish.is_hitched(&horse.own.id) {
                return None;
            }
            if (self.lead.as_ref()).is_some_and(|lead| lead.who != who) || !horse.own.is_ridden() {
                return None;
            }
            let at = horse.point("seat")?;
            let far = at.truncate().distance(eye.truncate());
            let name = (far < REACH).then(|| horse.name(now))??;
            let (what, id) = if self.is_saddled(who) {
                ("Get on", ON)
            } else if now.parish.may_lead(horse.own) {
                ("Saddle", SADDLE)
            } else {
                return None;
            };
            Some(Offer {
                at,
                reach: REACH,
                line: kept(format!("{what} {name}")),
                id: id + who,
            })
        };
        self.all.iter().enumerate().filter_map(near).collect()
    }

    /// Returns whether it was one of those.
    pub fn takes_ride(&mut self, id: usize, now: &mut Now) -> Result<bool> {
        if id < ON {
            return Ok(false);
        }
        if id == OFF {
            if let Some(ride) = self
                .ride
                .as_mut()
                .filter(|it| matches!(it.part, Part::Rides))
            {
                ride.part = Part::Stops;
            }
            return Ok(true);
        }
        let man = &now.parish.man;
        if man.drawn {
            now.say("Put your sword away first");
            return Ok(true);
        }
        if man.torch.is_some() || man.held.is_some() || !now.at_peace() {
            now.say("Both your hands have to be free");
            return Ok(true);
        }
        if id >= SADDLE {
            return self.saddles(id - SADDLE, now).map(|()| true);
        }
        self.gets_on(id - ON, now)
    }

    /// He goes to her side and gets on.
    pub fn gets_on(&mut self, who: usize, now: &mut Now) -> Result<bool> {
        let [at, _] = self.beside(who);
        let approach = Approach::find(now.floor, now.view.eye, at);
        let Some(approach) = approach.filter(|_| now.floor.clear(at)) else {
            now.say("There is no room to get on here");
            return Ok(true);
        };
        let here = self.all[who].at();
        let here = here.extend(now.floor.ground_height(here));
        let lead = self.lead.as_ref();
        let (from, told) = lead.map_or((here, false), |lead| (lead.from, lead.told));
        self.ride = Some(Ride::new(who, from, told, Part::Goes(approach)));
        Ok(true)
    }

    /// He puts on her what she wears when somebody takes her out. She stays
    /// where she is.
    fn saddles(&mut self, who: usize, now: &mut Now) -> Result<()> {
        now.let_pass(SADDLES, false);
        let horse = &mut self.all[who];
        if let Some(lead) = self.lead.as_mut().filter(|lead| lead.who == who) {
            lead.saddled = true;
            return horse.wear(&horse.own.out.iter().collect::<Vec<_>>());
        }
        let place = [horse.at(), ahead(horse.strider.bearing())];
        let tie = horse.stands.as_ref().and_then(|it| it.place.tie);
        now.parish.leaves(horse.own, place, tie, true);
        Ok(())
    }

    /// He sat on one of them when it was saved.
    pub fn sits_again(&mut self, now: &mut Now) -> Result<()> {
        if self.ride.is_some() {
            return Ok(());
        }
        let Some(id) = now.parish.mounted.clone() else {
            return Ok(());
        };
        let who = self.all.iter().position(|it| it.own.id == id);
        let who = who.filter(|_| now.parish.left.contains_key(&id));
        let stands = who.and_then(|who| now.parish.stands(self.all[who].own));
        let Some((who, stands)) = who.zip(stands) else {
            (now.parish.mounted, now.parish.rope) = (None, None);
            return Ok(());
        };
        self.all[who].put(who as u32, stands, now.floor)?;
        let at = self.all[who].at();
        let from = at.extend(now.floor.ground_height(at));
        // Whatever has come of it has come of it already.
        let mut ride = Ride::new(who, from, true, Part::Rides);
        ride.eye = None;
        self.ride = Some(ride);
        self.mounts(now)
    }

    /// She is his from now on, and nothing ties her.
    fn mounts(&mut self, now: &mut Now) -> Result<()> {
        let Some(ride) = &self.ride else {
            return Ok(());
        };
        let horse = &mut self.all[ride.who];
        horse.stands = None;
        // Whoever saves it in this moment finds out where she is too.
        let place = [horse.at(), ahead(horse.strider.bearing())];
        now.parish.leaves(horse.own, place, None, true);
        now.parish.mounted = Some(horse.own.id.clone());
        now.parish.rope = Some(horse.own.id.clone());
        self.reins()
    }

    /// The reins are in his hands, or lie on her neck.
    fn reins(&mut self) -> Result<()> {
        let Some(ride) = self.ride.as_ref().filter(|ride| ride.is_on()) else {
            return Ok(());
        };
        let horse = &mut self.all[ride.who];
        let held = ride.up > REINS;
        let things: Vec<_> = (horse.own.out.iter())
            .map(|it| match it.as_str() {
                "reins" if held => "reins-held",
                it => it,
            })
            .collect();
        horse.wear(&things)
    }

    /// What follows from where they are by now.
    pub fn ride_on(&mut self, now: &mut Now, frames: &[Frame]) -> Result<()> {
        let Some(ride) = &mut self.ride else {
            return Ok(());
        };
        let horse = &mut self.all[ride.who];
        if let Part::Goes(approach) = &mut ride.part {
            let [at, look] = Rider::place(&horse.build, horse.at(), horse.strider.bearing());
            let bound = now.fights() || now.parish.is_held() || now.parish.man.drawn;
            match approach.step(at, look, now, &frames[0]) {
                _ if bound => self.ride = None,
                Some(false) => self.ride = None,
                Some(true) if horse.strider.speed() == 0. => {
                    ride.part = Part::Up;
                    return self.mounts(now);
                }
                _ => {}
            }
            return Ok(());
        }
        if now.bout.as_ref().is_some_and(|bout| bout.duel.down()) {
            // Whatever has struck him down, he no longer sits there.
            (now.parish.mounted, now.parish.rope) = (None, None);
            self.ride = None;
            return Ok(());
        }
        let place = [horse.at(), ahead(horse.strider.bearing())];
        now.parish.leaves(horse.own, place, None, true);
        if ride.eye.is_some() {
            // Until then his eyes are not where she has him.
            now.parish.stood = Some([now.view.eye, now.view.forward].map(Into::into));
        }
        if !ride.told && ride.from.truncate().distance(horse.at()) > TAKEN {
            ride.told = true;
            now.parish.leads_off(horse.own, ride.from);
        }
        if matches!(ride.part, Part::Rides) && !std::mem::replace(&mut self.taught, true) {
            *now.cue = Some(KEYS);
        }
        if std::mem::take(&mut self.hurries) && !std::mem::replace(&mut self.warned, true) {
            now.say("Between the houses you ride at a walk");
        }
        let given = now.parish.rope.is_none() || now.parish.led.is_some();
        if matches!(ride.part, Part::Rides) && given {
            ride.part = Part::Stops;
        }
        if matches!(ride.part, Part::Stops) && horse.strider.speed().abs() < STILL {
            let [at, _] = Rider::place(&horse.build, horse.at(), horse.strider.bearing());
            if now.floor.clear(at) {
                ride.part = Part::Down;
            } else if !given {
                ride.part = Part::Rides;
                now.say("There is no room to get off here");
            }
        }
        if matches!(ride.part, Part::Down) && ride.up <= 0. {
            horse.strider.spurred = false;
            let ride = self.ride.take().expect("he rides");
            now.parish.mounted = None;
            let man = now.view.eye.truncate();
            let mut lead = Lead::new(ride.who, ride.from, [man, place[1]], true);
            lead.told = ride.told;
            let horse = &mut self.all[ride.who];
            self.lead = Some(lead);
            return horse.wear(&horse.own.out.iter().collect::<Vec<_>>());
        }
        self.reins()
    }

    /// He sits on her in this picture, or is on the way up or down, with his
    /// feet in the stirrups and the sword at his side.
    pub fn sits(&mut self, now: &mut Now, frames: &mut [Frame]) {
        let (Some(ride), Some(walk)) = (&mut self.ride, &self.walk) else {
            return;
        };
        let horse = &mut self.all[ride.who];
        let Some(last) = horse.last.as_mut().filter(|_| ride.is_on()) else {
            return;
        };
        let him = &mut frames[0];
        let (speed, turn) = (horse.strider.speed(), horse.strider.turns());
        let asks = Asks {
            speed: speed.abs(),
            turn,
            pull: ride.pulls(speed),
        };
        let how = (ride.up, asks);
        ride.rider.pose(walk, him, &horse.build, last, how, now.dt);
        ride.rider.holds(&horse.build, last, now.dt);
        ride.rider.irons(&horse.build, last);
        let turn = Quat::from_rotation_z(horse.strider.place().1);
        let Some(bout) = &mut now.bout else {
            return;
        };
        let belt = him
            .joint(crate::people::joint::WAIST)
            .point(bout.duel.belt());
        ride.sword.step(belt, turn, now.dt);
        let hangs = (turn * ride.sword.way, ride.glides());
        bout.astride(him, hangs, now.dt);
    }
}
