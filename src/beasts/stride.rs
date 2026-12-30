//! A horse under way. His clock goes in even steps, so he does the same at
//! every frame rate. A hoof stays where it was put until it is lifted, and
//! comes down where his body will pass over it.
use super::{
    gait::{GAITS, Gait, HOOVES, Hoof, Sway, Way},
    stand::idle,
    *,
};
use crate::people::Rigid;
use glam::Vec2;

/// Steps of his clock in a second.
const RATE: f32 = 120.;
const STEP: f32 = 1. / RATE;
/// How fast he gets faster, by gait, and how fast he can stop.
const GAINS: [f32; 3] = [0.9, 1.7, 2.2];
const BRAKES: [f32; 3] = [1.5, 2.4, 3.2];
/// The same with a rider who spurs him on.
const SPURRED: [f32; 3] = [1.3, 2.4, 3.0];
/// How fast he can turn, by gait, in radians a second, and how fast he gets
/// into a turn.
const TURNS: [f32; 3] = [0.95, 0.85, 0.65];
const EASES: f32 = 1.6;
/// Seconds in which one gait goes over into another.
const CHANGES: f32 = 0.16;
/// Slower than this he stands, and then he puts every hoof right that is more
/// than so far from its place.
const STILL: f32 = 0.03;
const SQUARE: f32 = 0.07;
/// So many metres behind its place a hoof lifts at the latest.
const REACH: f32 = 0.52;
/// So far behind its place the heel begins to come up, and there it is up.
const DRAWN: [f32; 2] = [0.17, 0.46];
/// Seconds in which a hoof in the air takes to another place to land.
const AIMS: f32 = 0.06;
/// Metres from the middle between his hooves to each of them.
const HUB: f32 = 0.55;
/// Degrees that the blade swings for every metre that the hoof is ahead.
const BLADE: f32 = 20.;
/// He looks ahead in steps of so many seconds.
const LOOK: f32 = 0.12;

/// What he is asked to do.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Want {
    /// Metres a second ahead, and radians a second to his left.
    pub speed: f32,
    pub turn: f32,
}

/// Where a hoof stands: the tip of its toe, and which way it looks.
#[derive(Clone, Copy, Debug, Default)]
struct Print {
    toe: Vec2,
    bearing: f32,
}

#[derive(Clone, Copy, Debug)]
struct Leg {
    /// The share of a stride since it landed. It lies near that of the whole
    /// horse, and comes back to it when the gait changes.
    phase: f32,
    /// The share of a stride that it stays on the ground this time.
    holds: f32,
    /// In the air, or on the ground for another round.
    up: bool,
    stays: bool,
    /// It has only just been lifted.
    fresh: bool,
    /// How far its heel may come up before that.
    heel: f32,
    from: Print,
    to: Print,
}

/// Everything that changes from step to step.
#[derive(Clone, Debug)]
struct State {
    clock: f64,
    at: Vec2,
    bearing: f32,
    speed: f32,
    turn: f32,
    gait: Gait,
    shares: [f32; 3],
    /// The left legs lead at a canter.
    left: bool,
    phase: f32,
    legs: [Leg; 4],
    /// The ground below his fore and his hind legs, as his body feels it.
    heights: [f32; 2],
    /// How much of a stride is in him, and for how long he has stood still.
    goes: f32,
    rests: f32,
    /// How much he does of what horses do who only stand there.
    calm: f32,
}

pub(crate) struct Strider {
    who: u32,
    size: f32,
    /// Somebody rides him and wants him to be quick.
    pub(crate) spurred: bool,
    /// The toes in the square stance.
    toes: [Vec3; 4],
    before: State,
    now: State,
    /// Seconds that no step has used yet.
    left_over: f32,
    landed: Vec<Vec2>,
}

fn wrap(turns: f32) -> f32 {
    turns - (turns + 0.5).floor()
}

fn heading(bearing: f32) -> Quat {
    Quat::from_rotation_z(bearing)
}

/// His speed and his turn after `dt` seconds in which he was asked for this.
fn changes(gains: f32, g: usize, [speed, turn]: [f32; 2], want: Want, dt: f32) -> [f32; 2] {
    let rate = dt
        * if want.speed.abs() > speed.abs() {
            gains
        } else {
            BRAKES[g]
        };
    let most = TURNS[g];
    let ease = EASES * dt;
    [
        speed + (want.speed - speed).clamp(-rate, rate),
        turn + (want.turn.clamp(-most, most) - turn).clamp(-ease, ease),
    ]
}

/// How far he comes in `t` seconds from one speed on his way to another.
fn comes(speed: f32, aim: f32, rate: f32, t: f32) -> f32 {
    let changes = ((aim - speed).abs() / rate).min(t);
    let rate = rate * (aim - speed).signum();
    speed * changes + 0.5 * rate * changes * changes + aim * (t - changes)
}

impl State {
    fn beat(&self, speed: f32) -> (f32, [f32; 2]) {
        let mut out = (0., [0.; 2]);
        for (gait, share) in GAITS.into_iter().zip(self.shares) {
            let beat = gait.beat(speed);
            out.0 += share * beat.time;
            (0..2).for_each(|i| out.1[i] += share * beat.holds[i]);
        }
        out
    }
}

impl Strider {
    /// He stands there on all four hooves.
    pub(crate) fn new(
        build: &Build,
        at: Vec2,
        bearing: f32,
        who: u32,
        ground: impl Fn(Vec2) -> f32,
    ) -> Self {
        let toes = HOOVES.map(|(left, hind)| {
            let [end, side] = [
                ["fore", "hind"][hind as usize],
                ["right", "left"][left as usize],
            ];
            build.rest(&format!("{end}-toe-{side}")).unwrap_or_default()
        });
        let legs = toes.map(|toe| {
            let print = Print {
                toe: at + (heading(bearing) * toe).truncate(),
                bearing,
            };
            Leg {
                phase: 0.,
                holds: 0.65,
                up: false,
                stays: false,
                fresh: false,
                heel: 0.,
                from: print,
                to: print,
            }
        });
        let mut now = State {
            clock: 0.,
            at,
            bearing,
            speed: 0.,
            turn: 0.,
            gait: Gait::Walk,
            shares: [1., 0., 0.],
            left: false,
            phase: 0.,
            legs,
            heights: [0.; 2],
            goes: 0.,
            rests: 60.,
            calm: 1.,
        };
        let size = build.withers / 1.28;
        now.heights = Self::below(&now, &toes, size, &ground);
        Self {
            who,
            size,
            spurred: false,
            toes,
            before: now.clone(),
            now,
            left_over: 0.,
            landed: vec![],
        }
    }

    /// How fast he gets faster now, by gait.
    fn spurs(&self) -> [f32; 3] {
        if self.spurred { SPURRED } else { GAINS }
    }

    fn gains(&self, gait: Gait) -> f32 {
        self.spurs()[gait as usize]
    }

    pub(crate) fn at(&self) -> Vec2 {
        self.now.at
    }

    /// He goes on in a place whose measures lie so far from these.
    pub(crate) fn shift(&mut self, by: Vec3) {
        for it in [&mut self.before, &mut self.now] {
            it.at += by.truncate();
            it.heights.iter_mut().for_each(|height| *height += by.z);
            for leg in &mut it.legs {
                leg.from.toe += by.truncate();
                leg.to.toe += by.truncate();
            }
        }
        self.landed.iter_mut().for_each(|at| *at += by.truncate());
    }

    /// The ground below his middle in the picture, between his last two steps,
    /// and where he looks there.
    pub(crate) fn place(&self) -> (Vec3, f32) {
        let [a, b] = [&self.before, &self.now].map(|it| {
            let [fore, hind] = it.heights;
            (it.at.extend(0.5 * (fore + hind)), it.bearing)
        });
        let t = self.left_over / STEP;
        (a.0.lerp(b.0, t), a.1 + (b.1 - a.1) * t)
    }

    /// Where his hooves have come down since the last time that this was asked.
    pub(crate) fn landed(&mut self) -> Vec<Vec2> {
        std::mem::take(&mut self.landed)
    }

    /// Radians from the south to the left of it, which is where he looks.
    pub(crate) fn bearing(&self) -> f32 {
        self.now.bearing
    }

    pub(crate) fn speed(&self) -> f32 {
        self.now.speed
    }

    /// Radians a second to his left.
    pub(crate) fn turns(&self) -> f32 {
        self.now.turn
    }

    /// How much he does of what horses do who only stand there, up to one. He
    /// does nothing of it while he is under way.
    #[cfg(test)]
    pub(crate) fn calm(&self) -> f32 {
        self.now.calm
    }

    /// Whether this hoof is on the ground: the right fore one, the left fore
    /// one, the right hind one, the left hind one.
    #[cfg(test)]
    pub(crate) fn stands_on(&self, hoof: usize) -> bool {
        !self.now.legs[hoof].up
    }

    /// The mean height of the ground below his fore and his hind legs.
    fn below(it: &State, toes: &[Vec3; 4], size: f32, ground: &impl Fn(Vec2) -> f32) -> [f32; 2] {
        let turn = heading(it.bearing);
        [0, 2].map(|end| {
            let around = [-0.16, 0., 0.16].map(|y| {
                let at =
                    |i: usize| it.at + (turn * (toes[end + i] + Vec3::Y * y * size)).truncate();
                ground(at(0)) + ground(at(1))
            });
            around.iter().sum::<f32>() / 6.
        })
    }

    /// Where he would come to, and with which bearing, if he went on like this
    /// for so many seconds and then stopped. Nothing if there is no room for it.
    pub(crate) fn fits(
        &self,
        want: Want,
        seconds: f32,
        room: impl Fn(Vec2, f32) -> bool,
    ) -> Option<(Vec2, f32)> {
        self.fits_by(|_| want, seconds, room)
    }

    /// The same if what he does goes by the bearing that he has by then.
    pub(crate) fn fits_by(
        &self,
        want: impl Fn(f32) -> Want,
        seconds: f32,
        room: impl Fn(Vec2, f32) -> bool,
    ) -> Option<(Vec2, f32)> {
        let it = &self.now;
        let here = (it.at, it.bearing, [it.speed, it.turn]);
        self.comes_to(here, want, seconds, room)
    }

    /// The same if he stood somewhere else before, with this bearing.
    pub(crate) fn fits_from(
        &self,
        first: (Vec2, f32),
        want: Want,
        seconds: f32,
        room: impl Fn(Vec2, f32) -> bool,
    ) -> Option<(Vec2, f32)> {
        self.comes_to((first.0, first.1, [0.; 2]), |_| want, seconds, room)
    }

    fn comes_to(
        &self,
        (mut at, mut bearing, mut goes): (Vec2, f32, [f32; 2]),
        want: impl Fn(f32) -> Want,
        seconds: f32,
        room: impl Fn(Vec2, f32) -> bool,
    ) -> Option<(Vec2, f32)> {
        let it = &self.now;
        let mut left = seconds;
        while left > 0. || goes[0] != 0. {
            let want = want(bearing);
            let asked = if left > 0. {
                want
            } else {
                Want { speed: 0., ..want }
            };
            goes = changes(self.gains(it.gait), it.gait as usize, goes, asked, LOOK);
            bearing += goes[1] * LOOK;
            at += (heading(bearing) * Vec3::NEG_Y).truncate() * goes[0] * LOOK;
            left -= LOOK;
            if !room(at, bearing) {
                return None;
            }
        }
        Some((at, bearing))
    }

    /// Go on for so many seconds. `room` says whether he may come to a place
    /// with a bearing.
    pub(crate) fn advance(
        &mut self,
        dt: f32,
        want: Want,
        ground: impl Fn(Vec2) -> f32,
        room: impl Fn(Vec2, f32) -> bool,
    ) {
        self.left_over += dt.clamp(0., 0.25);
        self.landed.clear();
        while self.left_over >= STEP {
            self.left_over -= STEP;
            self.before = self.now.clone();
            self.step(want, &ground, &room);
        }
    }

    fn step(
        &mut self,
        want: Want,
        ground: &impl Fn(Vec2) -> f32,
        room: &impl Fn(Vec2, f32) -> bool,
    ) {
        let (size, toes, gains) = (self.size, self.toes, self.spurs());
        // A small horse does everything a little faster than a large one.
        let pace = size.sqrt();
        let it = &mut self.now;
        it.clock += f64::from(STEP);
        // Before he goes he puts the leg down that rests, and lifts his head.
        let wakes = want.speed != 0. || want.turn.abs() > STILL;
        let aim = f32::from(!wakes && it.rests > 1.5);
        it.calm += (aim - it.calm).clamp(-2.5 * STEP, 0.6 * STEP);
        let want = if it.calm > 0. { Want::default() } else { want };
        let g = it.gait as usize;
        [it.speed, it.turn] = changes(gains[g], g, [it.speed, it.turn], want, STEP);
        let bearing = it.bearing + it.turn * STEP;
        let at = it.at + (heading(bearing) * Vec3::NEG_Y).truncate() * it.speed * STEP;
        if room(at, bearing) {
            (it.at, it.bearing) = (at, bearing);
        } else {
            (it.speed, it.turn) = (0., 0.);
        }

        let speed = it.speed / pace;
        let gait = it.gait.after(speed.abs());
        if gait != it.gait {
            // The inner legs lead on a bend.
            it.left = it.turn > 0.02 || it.turn > -0.02 && self.who.is_multiple_of(2);
            it.gait = gait;
        }
        let ease = 1. - (-STEP / CHANGES).exp();
        for (gait, share) in GAITS.into_iter().zip(&mut it.shares) {
            *share += (f32::from(gait == it.gait) - *share) * ease;
        }

        // How fast his hooves have to go, whether he walks on or turns on the spot.
        let moves = speed.abs().max(it.turn.abs() * HUB);
        let places = toes.map(|toe| it.at + (heading(it.bearing) * toe).truncate());
        let away: [f32; 4] = std::array::from_fn(|i| it.legs[i].to.toe.distance(places[i]));
        let goes_on = moves > STILL
            || it.legs.iter().any(|leg| leg.up)
            || away.iter().any(|far| *far > SQUARE * size);
        // From the start he steps as fast as he will go.
        let soon = 0.8 * want.speed.abs().min(1.7);
        let (time, holds) = it.beat(moves.max(0.55).max(soon));
        let lands = it.gait.lands(it.left);
        let ahead = (heading(it.bearing) * Vec3::NEG_Y).truncate();
        if goes_on && it.goes == 0. && it.rests > 0. {
            // A hind leg goes first, the one that is further from its place.
            let first = if away[2] > away[3] { 2 } else { 3 };
            it.phase = lands[first] + holds[1] - 0.22;
            for (leg, lands) in it.legs.iter_mut().zip(lands) {
                leg.phase = (it.phase - lands).rem_euclid(1.);
                leg.stays = leg.phase >= holds[1] - 0.01;
            }
        }
        it.rests = if goes_on { 0. } else { it.rests + STEP };
        let aim = if goes_on { (moves / 0.8).min(1.) } else { 0. };
        it.goes += (aim - it.goes).clamp(-2.5 * STEP, 2.5 * STEP);

        let time = time * pace;
        if goes_on {
            it.phase = (it.phase + STEP / time).fract();
        }
        for i in 0..4 {
            if !goes_on {
                break;
            }
            let leg = &mut it.legs[i];
            let late = wrap(it.phase - lands[i] - leg.phase);
            // He makes up for it in the air. On the ground no leg waits for long,
            // least of all one that is behind already.
            let behind = (places[i] - leg.to.toe).dot(ahead);
            let rate = match leg.up {
                true => 1. + (3. * late).clamp(-0.6, 0.6),
                _ if behind > REACH * size => 5.,
                _ => 1. + (3. * late).clamp(-0.1, 0.5),
            } / time;
            let before = leg.phase;
            leg.phase += rate * STEP;
            if !leg.up && before < leg.holds {
                leg.phase = leg.phase.min(leg.holds.max(before + STEP / time));
            }
            // A leg that will not go keeps its heel down.
            let goes = moves > STILL || away[i] > SQUARE * size;
            leg.heel += (f32::from(goes) - leg.heel).clamp(-7. * STEP, 7. * STEP);
            if leg.up {
                // It comes down where the middle of its time on the ground will
                // find it in its place.
                let t = (1. - leg.phase).max(0.) / rate + 0.5 * holds[i / 2] * time;
                let g = it.gait as usize;
                let change = if want.speed.abs() > it.speed.abs() {
                    gains
                } else {
                    BRAKES
                }[g];
                let far = comes(it.speed, want.speed, change, t);
                let turns = it.turn * t;
                let half = heading(it.bearing + 0.5 * turns);
                let body = it.at + (half * Vec3::NEG_Y).truncate() * far;
                let bearing = it.bearing + turns;
                let narrow = 1. - 0.12 * it.shares[1] - 0.3 * it.shares[2];
                // At a walk he swings from the shoulder and steps under himself.
                let under = [0.01, -0.05][i / 2] * size * it.goes;
                let place = toes[i] * Vec3::new(narrow, 1., 1.) + Vec3::Y * under;
                let toe = body + (heading(bearing) * place).truncate();
                // The place does not leap when he thinks better of it.
                let ease = if leg.fresh {
                    1.
                } else {
                    1. - (-STEP / AIMS).exp()
                };
                leg.fresh = false;
                leg.to.toe += (toe - leg.to.toe) * ease;
                leg.to.bearing += (bearing - leg.to.bearing) * ease;
                if leg.phase >= 1. {
                    leg.phase -= 1.;
                    (leg.up, leg.from) = (false, leg.to);
                    self.landed.push(leg.to.toe);
                }
                continue;
            }
            if leg.phase >= 1. {
                leg.phase -= 1.;
                leg.stays = false;
            }
            leg.holds = holds[i / 2];
            if leg.phase >= leg.holds && !leg.stays {
                leg.up = goes;
                leg.stays = !goes;
                leg.fresh = true;
            }
        }

        let heights = Self::below(it, &toes, size, ground);
        let ease = 1. - (-STEP / 0.09).exp();
        for (now, aim) in it.heights.iter_mut().zip(heights) {
            *now += (aim - *now) * ease;
        }
    }

    /// The pose for the card, between his last two steps.
    pub(crate) fn frame(&self, build: &Build, ground: impl Fn(Vec2) -> f32) -> Frame {
        let [a, b] = [&self.before, &self.now].map(|it| self.pose(build, it, &ground));
        a.between(&b, self.left_over / STEP)
    }

    fn pose(&self, build: &Build, it: &State, ground: &impl Fn(Vec2) -> f32) -> Frame {
        let size = self.size;
        let ease = |t: f32| t * t * (3. - 2. * t);
        // He looks round, listens and rests a leg only while he stands.
        let (mut pose, wants) = idle(build, it.clock, self.who, ease(it.calm));
        let (_, holds) = it.beat((it.speed.abs() / size.sqrt()).max(0.55));
        let mut sway = Sway::default();
        for (gait, share) in GAITS.into_iter().zip(it.shares) {
            sway = sway.with(gait.sway(it.phase, holds, it.left), share * it.goes);
        }

        let facing = heading(it.bearing);
        let [fore, hind] = it.heights;
        let length = self.toes[2].y - self.toes[0].y;
        let steep = ((hind - fore) / length).atan();
        let root = it.at.extend(0.5 * (fore + hind));
        let world = Rigid {
            rotation: facing,
            offset: root,
        };

        // His body goes up and down over both pairs of legs, each in its time.
        let (withers, croup) = (
            build.at[limb(false, false)].y,
            build.at[limb(false, true)].y,
        );
        let pitch = (size * (sway.high[1] - sway.high[0]) / (croup - withers)).atan();
        let middle = (build.at[TRUNK].y - withers) / (croup - withers);
        let up = sway.high[0] + (sway.high[1] - sway.high[0]) * middle - sway.sink;
        let lean = -(it.speed * it.turn / 9.81).atan() * 0.6;
        pose.shift[TRUNK] += Vec3::new(sway.side, 0., up) * size;
        pose.turn[TRUNK] = Quat::from_rotation_x(0.9 * steep + pitch)
            * Quat::from_rotation_y(lean)
            * pose.turn[TRUNK];
        pose.bend(CROUP, sway.croup);
        let bend = 14. * (it.turn / 0.8).clamp(-1., 1.);
        pose.bend(NECK, [0.6 * sway.neck, 0., bend]);
        pose.bend(NECK + 1, [0.4 * sway.neck, 0., 0.7 * bend]);
        pose.bend(HEAD, [sway.head, 0., 0.4 * bend]);
        let late = |i: usize| 1. - 0.12 * i as f32;
        for i in 0..6 {
            let [up, side] = sway.tail;
            pose.bend(
                TAIL + i,
                [
                    [1., 0.3, 0., -0.1, -0.1, -0.1][i] * up,
                    0.3 * side * late(i),
                    0.,
                ],
            );
        }
        build.hang(&mut pose);

        for (i, (left, end)) in HOOVES.into_iter().enumerate() {
            let leg = &it.legs[i];
            let mut way = Hoof::default();
            let u = ((leg.phase - leg.holds) / (1. - leg.holds)).clamp(0., 1.);
            let state = if leg.up {
                Way::Air(u)
            } else {
                // The heel comes up at the end, and when the leg is stretched out
                // behind him.
                let place = world.point(self.toes[i]).truncate();
                let behind = (place - leg.to.toe).dot((facing * Vec3::NEG_Y).truncate()) / size;
                let left = if leg.stays { 1. } else { leg.holds - leg.phase };
                Way::Ground {
                    done: leg.phase / leg.holds,
                    left,
                    drawn: ((behind - DRAWN[0]) / (DRAWN[1] - DRAWN[0])).clamp(0., 1.),
                    heel: leg.heel,
                }
            };
            let goes = it.goes.max(0.35);
            for (gait, share) in GAITS.into_iter().zip(it.shares) {
                way = way.with(gait.hoof(end, state), share * goes);
            }
            let over = if leg.up { ease(u) } else { 0. };
            let [from, to] = [leg.from, leg.to].map(|print| sole(print, ground));
            let toe = from.0.lerp(to.0, over) + Vec3::Z * way.high * size;
            let on = from.1.slerp(to.1, over) * Quat::from_rotation_x(way.tip.to_radians());
            let hoof = Rigid {
                rotation: on,
                offset: toe - on * self.toes[i],
            };
            let mut own = world.undo().then(hoof);
            if end && !leg.up {
                own = own.then(wants[left as usize]);
            }
            let coffin = fetlock(left, end) + 1;
            pose.bend(coffin, [way.pastern, 0., 0.]);
            if !end {
                pose.bend(limb(left, false) + KNEE, [way.knee, 0., 0.]);
                let ahead = own.point(self.toes[i]).y - self.toes[i].y;
                pose.bend(limb(left, false), [BLADE * ahead / size, 0., 0.]);
            }
            build.plant(&mut pose, left, end, own);
        }
        build.frame(&pose, root, facing, it.clock as f32)
    }
}

/// The place of a print on the ground, and how a hoof lies on it.
fn sole(print: Print, ground: &impl Fn(Vec2) -> f32) -> (Vec3, Quat) {
    let turn = heading(print.bearing);
    let way = (turn * Vec3::Y).truncate();
    let across = 0.045 * way.perp();
    let heel = print.toe + 0.115 * way;
    let [toe, back] = [print.toe, heel].map(ground);
    let middle = print.toe.lerp(heel, 0.5);
    let aside = (ground(middle + across) - ground(middle - across)) / 0.09;
    let along = (back - toe) / 0.115;
    let up = Vec3::new(
        -(along * way.x + aside * way.perp().x),
        -(along * way.y + aside * way.perp().y),
        1.,
    );
    let lean = Quat::from_rotation_arc(Vec3::Z, up.normalize());
    // On rough ground the middle of the sole decides, not the very tip.
    let high = 0.5 * (toe + ground(middle) - 0.5 * (back - toe));
    (print.toe.extend(high), lean * turn)
}
