//! Third-person locomotion consumes the displacement the world allowed.
//! The controller never pushes its own predictions back into collision.
//! Every decision falls on a whole tick of a fixed clock. A draw between two
//! ticks only looks ahead, so the display rate cannot change the gait.
mod contacts;
mod curves;

#[cfg(test)]
mod tests;

use super::{
    Frame, Rigid, Walk,
    gaze::{self, Heed, Look},
    life::{Drive, Nature, Vital},
    ramp,
    skeleton::*,
    stride::side,
};
pub(crate) use contacts::treads;
use contacts::{Foot, Pace};
use glam::{Quat, Vec2, Vec3};
use std::f32::consts::{PI, TAU};

const RATE: f32 = 120.;
const TICK: f32 = 1. / RATE;

pub(crate) struct Motion {
    pub frame: Frame,
    /// Anatomical side, left 0 and right 1. At most one impact per draw.
    pub landing: Option<usize>,
}

pub(crate) struct Locomotion {
    /// The man at the latest whole tick.
    body: Body,
    /// Where he was last drawn, how fast he was going and how much of the
    /// next tick had passed by then.
    drawn: Vec3,
    velocity: Vec2,
    ahead: f32,
}

#[derive(Clone)]
struct Body {
    centre: Vec3,
    yaw: f32,
    /// The side he keeps to the front, and the way he means to go.
    bearing: Option<f32>,
    course: Option<f32>,
    turn: f32,
    /// How far his eyes, head and chest are ahead of his hips, up to one, and
    /// how fast that changes.
    leads: [f32; 2],
    /// Whole ticks, and the share of the next one when looking ahead.
    ticks: u64,
    part: f32,
    feet: Option<[Foot; 2]>,
    gait: Pace,
    /// He keeps an opponent before him, and how far the rest of his body has
    /// taken that up. His feet stand on guard only while he stands. He walks
    /// and runs as he always does.
    fights: bool,
    ready: f32,
    /// Above this speed, in m/s, his feet leave the guard and walk.
    sets_off: f32,
    vital: Vital,
    height: f32,
    /// The height without the rise and fall of his stride, and how fast it
    /// changes.
    level: f32,
    rise: f32,
    /// How fast all of him goes up.
    climbs: f32,
    haste: Haste,
    /// Only those who stand about have an eye for who comes past.
    heed: Option<Heed>,
}

/// How quickly he turns, the most that he does, and how fast his hips come
/// along while he stands, per second.
type Haste = [f32; 3];
const QUICK: Haste = [14., 8.4, f32::INFINITY];
const READY: Haste = [9., 5.4, 28.];
const CALM: Haste = [4.2, 2.1, 7.];
/// So far from the goal, in radians, his head has gone ahead all the way.
const LOOKS: f32 = 0.7;
/// How hard he throws himself into a curve at a run, in m/s2.
const CURVE: f32 = 10.;

/// What pulls him down, and how hard his legs lift him against it at most, in
/// m/s2.
const G: f32 = 9.81;
const LIFTS: f32 = 20.;
/// He rises only as fast as he can stop again with this.
const STOPS: f32 = 5.;
/// So many seconds before a boot comes down he begins to let himself down for
/// it.
const SETTLES: f32 = 0.24;

/// Faster than this, in m/s, his feet leave the guard and walk, and at half of
/// it they take it up again. Whoever measures his distance to somebody goes
/// with small steps until he is faster than the second.
const SETS_OFF: f32 = 0.30;
const CAREFUL: f32 = 1.1;
/// How fast his feet change from the guard to a stride, per second.
const STRIDES: f32 = 6.;

/// How far his hips can face away from where he goes this fast. He walks
/// backwards as fast as he steps in a fight. At a run his legs take him
/// across his hips at `ACROSS` m/s and no faster.
fn across(speed: f32) -> f32 {
    const ACROSS: f32 = 1.5;
    let runs = ramp(1.6, 2.4, speed);
    PI + ((ACROSS / speed.max(ACROSS)).asin() - PI) * runs
}

fn wrap(angle: f32) -> f32 {
    (angle + PI).rem_euclid(TAU) - PI
}

fn gain(dt: f32, rate: f32) -> f32 {
    1. - (-dt * rate).exp()
}

/// The yaw of a man who faces this way.
fn bearing(way: Vec2) -> f32 {
    way.x.atan2(-way.y)
}

impl Locomotion {
    /// He goes on in a place whose measures lie so far from these.
    pub(crate) fn shift(&mut self, by: Vec3) {
        self.drawn += by;
        let body = &mut self.body;
        body.centre += by;
        body.height += by.z;
        body.level += by.z;
        (body.feet.iter_mut().flatten()).for_each(|foot| foot.shift(by));
        body.heed = None;
    }

    /// Ground position under the pelvis, world yaw about Z. Forward is -Y.
    pub(crate) fn new(feet: Vec3, yaw: f32) -> Self {
        Self {
            body: Body {
                centre: feet,
                yaw,
                bearing: None,
                course: None,
                turn: 0.,
                leads: [0.; 2],
                ticks: 0,
                part: 0.,
                feet: None,
                gait: Pace::default(),
                fights: false,
                ready: 0.,
                sets_off: SETS_OFF,
                vital: Vital::default(),
                height: 0.,
                level: 0.,
                rise: 0.,
                climbs: 0.,
                haste: READY,
                heed: None,
            },
            drawn: feet,
            velocity: Vec2::ZERO,
            ahead: 0.,
        }
    }

    /// He takes his time to turn round, or is quick again.
    pub(crate) fn calm(&mut self, calm: bool) {
        self.body.haste = if calm { CALM } else { READY };
    }

    /// He means to go this way and turns to it before his feet do.
    pub(crate) fn head(&mut self, way: Option<Vec2>) {
        self.body.course = way.filter(|d| d.length_squared() > 1e-6).map(bearing);
    }

    /// Where his body faces.
    pub(crate) fn facing(&self) -> Vec2 {
        Vec2::from_angle(self.body.yaw).rotate(Vec2::NEG_Y)
    }

    /// He keeps no side to the front, but turns to wherever he goes.
    pub(crate) fn is_free(&self) -> bool {
        !self.body.fights && self.body.bearing.is_none()
    }

    /// Somebody who stands about. He takes his time to turn round.
    pub(crate) fn idle(feet: Vec3, yaw: f32) -> Self {
        let mut it = Self::new(feet, yaw);
        it.calm(true);
        it.body.heed = Some(Heed::default());
        it
    }

    /// Whose eyes he can look into, if anybody is near.
    pub(crate) fn heed(&mut self, eyes: Option<Vec3>) {
        self.body.heed.get_or_insert_default().whom = eyes;
    }

    /// Discard world-space support on a camera cut. The clock must advance
    /// enough for dependent cloth to discard the old motion as well.
    pub(crate) fn reset(&mut self, feet: Vec3, yaw: f32) {
        let ticks = self.body.ticks;
        *self = if self.body.heed.is_some() {
            Self::idle(feet, yaw)
        } else {
            Self::new(feet, yaw)
        };
        self.body.ticks = ticks + 31;
    }

    /// He has got up from the ground and stands here with bent knees, turned
    /// that way. From this stance he goes on.
    pub(crate) fn rises(&mut self, rig: &Walk, feet: Vec3, yaw: f32, ground: impl Fn(Vec2) -> f32) {
        self.reset(feet, yaw);
        self.face(Vec2::from_angle(yaw).rotate(Vec2::NEG_Y));
        self.step(rig, feet, 0., ground);
    }

    /// A horse has him on its back or sets him down there: he is here and turned
    /// that way without a step of his own. Only his breath goes on.
    pub(crate) fn carried(
        &mut self,
        rig: &Walk,
        feet: Vec3,
        yaw: f32,
        ground: impl Fn(Vec2) -> f32,
    ) {
        let mut it = Self::new(feet, yaw);
        it.ahead = self.ahead;
        it.body.ticks = self.body.ticks;
        it.body.stand(rig, &ground);
        it.body.vital = self.body.vital;
        *self = it;
    }

    pub(crate) fn step(
        &mut self,
        rig: &Walk,
        feet: Vec3,
        dt: f32,
        ground: impl Fn(Vec2) -> f32,
    ) -> Motion {
        let mut landing = None;
        let span = feet - self.drawn;
        let teleport =
            !dt.is_finite() || !(0.0..=0.25).contains(&dt) || span.length() > dt * 6. + 0.25;
        if teleport {
            self.reset(feet, self.body.yaw);
        }
        if self.body.feet.is_none() {
            if dt == 0. {
                self.drawn = feet;
            }
            self.body.centre = self.drawn;
            self.body.stand(rig, &ground);
        }
        if dt > 0. && !teleport {
            let from = self.drawn;
            let start = self.ahead;
            let reached = start + dt * RATE;
            // Absorb the rounding of summed intervals. A display locked to a
            // simple fraction of the clock then stays locked to it.
            let whole = (reached + 1e-3).floor();
            for tick in 1..=whole as u32 {
                let t = (tick as f32 - start) / (reached - start);
                let centre = from.lerp(feet, t.min(1.));
                let velocity = (centre - self.body.centre).truncate() * RATE;
                // Limb 0 lies on -X, the wearer's right when looking along -Y.
                if let Some(i) = self.body.advance(rig, centre, velocity, 1., &ground) {
                    landing = Some(1 - i);
                }
            }
            self.ahead = (reached - whole).max(0.);
            if self.ahead < 1e-3 {
                self.ahead = 0.;
            }
            self.drawn = feet;
            self.velocity = span.truncate() / dt;
        }
        let frame = if self.ahead > 0. {
            let mut soon = self.body.clone();
            soon.advance(rig, self.drawn, self.velocity, self.ahead, &ground);
            soon.pose(rig)
        } else {
            self.body.pose(rig)
        };
        Motion { frame, landing }
    }

    /// A combat stance turns into the camera bearing and can step sideways
    /// or retreat. Ground contacts still determine when either foot lifts.
    pub(crate) fn face(&mut self, direction: Vec2) {
        if direction.length_squared() > 1e-6 {
            self.body.bearing = Some(bearing(direction));
            self.body.fights = true;
            self.body.gait.laden = true;
        }
    }

    /// He keeps his feet on guard for small steps to and fro.
    pub(crate) fn careful(&mut self) {
        self.body.sets_off = CAREFUL;
    }

    /// Which foot goes first in that stance: the left one behind his fists,
    /// the right one behind a sword.
    pub(crate) fn lead(&mut self, left: bool) {
        self.body.gait.left = left;
    }

    /// In that stance he sets his right foot so many metres farther ahead of
    /// him. It gets there and comes back with a step.
    pub(crate) fn lunge(&mut self, far: f32) {
        self.body.gait.lunge = far;
    }

    /// Let go of that stance. He turns to where he walks again, or to this
    /// side while he stands.
    pub(crate) fn regard(&mut self, direction: Option<Vec2>) {
        self.front(direction);
        self.body.gait.laden = true;
    }

    /// Keep this side to the front, whichever way he goes, or none.
    pub(crate) fn front(&mut self, direction: Option<Vec2>) {
        self.body.bearing = direction.filter(|d| d.length_squared() > 1e-6).map(bearing);
        self.body.fights = false;
    }
}

impl Body {
    /// Take up a stance on both feet.
    fn stand(&mut self, rig: &Walk, ground: &impl Fn(Vec2) -> f32) {
        let n = Nature::of(rig);
        self.gait.nature = n;
        self.gait.quick = rig.quick();
        self.gait.splay = [0, 1].map(|i| n.splay(i));
        self.gait.guard = self.fights;
        self.gait.alert = f32::from(u8::from(self.fights));
        self.ready = self.gait.alert;
        self.vital = if self.fights {
            Vital::default()
        } else {
            Vital::standing()
        };
        let centre = self.centre.truncate();
        self.feet = Some([0, 1].map(|i| Foot::planted(i, centre, self.yaw, &self.gait, ground)));
        self.height = self.centre.z - rig.sole_z;
        self.balance(rig, 0.);
    }

    /// Go on by one tick, or by a part of one to look ahead on a copy.
    fn advance(
        &mut self,
        rig: &Walk,
        centre: Vec3,
        velocity: Vec2,
        part: f32,
        ground: &impl Fn(Vec2) -> f32,
    ) -> Option<usize> {
        let dt = part * TICK;
        if part == 1. {
            self.ticks += 1;
        } else {
            self.part = part;
        }
        self.centre = centre;
        let before = self.yaw;
        self.steer(velocity, dt);
        let heading = [self.yaw, wrap(self.yaw - before)];
        let feet = self.feet.as_mut().unwrap();
        let g = &mut self.gait;
        let stands = velocity.length() < self.sets_off * if g.guard { 1. } else { 0.5 };
        g.guard = self.fights && stands;
        g.faces = self.fights;
        let way = if g.guard { 3.6 } else { -STRIDES };
        g.alert = (g.alert + way * dt).clamp(0., 1.);
        let way = if self.fights { 3.6 } else { -2.4 };
        self.ready = (self.ready + way * dt).clamp(0., 1.);
        let impact = g.advance(feet, centre.truncate(), heading, velocity, dt, ground);
        // His own height goes over the edge of a step more softly than the
        // ground does.
        g.evens += g.stair.share * (ground(centre.truncate()) - centre.z);
        // He starts out in the fitted stance and comes to rest in his own.
        g.stagger += (Nature::of(rig).stagger() - g.stagger) * gain(dt, 3. * g.amount);
        let work = g.amount * (0.10 + 0.86 * g.run);
        let idle = !self.fights && g.settled(feet);
        // Breathing takes much longer to calm down than to build up.
        self.vital.advance(work, idle, [13., 38.], dt);
        self.balance(rig, dt);
        if let Some(mut heed) = self.heed.take() {
            let drive = self.drive();
            let face = Quat::from_rotation_z(self.yaw) * rig.bridge();
            let from = self.over().with_z(self.height) + face;
            let own = self.idle(rig, &drive);
            heed.advance(Nature::of(rig), own, drive.time, from, self.yaw, dt);
            self.heed = Some(heed);
        }
        impact
    }

    fn steer(&mut self, velocity: Vec2, dt: f32) {
        // He throws himself round on guard. Otherwise his weight has to come
        // along.
        let free = !self.fights;
        let most = if free { 45. * dt } else { f32::INFINITY };
        let moves = velocity.length_squared() >= 0.0001;
        // Where his weight still takes him with speed he cannot face away.
        let goes = bearing(velocity);
        let speed = velocity.length();
        let aside = PI + (0.45 - PI) * ramp(1., 2.6, speed);
        let within = |way: f32, aside: f32| goes + wrap(way - goes).clamp(-aside, aside);
        let own = self.course.map(|way| within(way, aside));
        let own = own.or(moves.then_some(goes));
        let still = 1. - ramp(0.1, 0.7, speed);
        // On guard he steps to any side. Yet a run that he has not stopped
        // takes his hips along, or his legs could not follow.
        let faces = (self.bearing).map(|way| {
            if free {
                way
            } else {
                within(way, across(speed))
            }
        });
        let Some(target) = faces.or(own) else {
            self.turn -= (self.turn * gain(dt, 16.)).clamp(-most, most);
            self.gait.round = 0.;
            self.lead(0., dt);
            if free {
                self.yaw = wrap(self.yaw + self.turn * dt);
            }
            return;
        };
        // An about-turn could go either way. He carries on the way he is
        // already turning, or else goes to his left. Rounding never decides.
        let way = if self.turn < -0.3 { -0.4 } else { 0.4 };
        let delta = wrap(target - self.yaw - way) + way;
        let [eager, most_turn, gathers] = if free { self.haste } else { QUICK };
        let most_turn = if free {
            most_turn.min(CURVE / velocity.length().max(0.1))
        } else {
            most_turn
        };
        let speed = (delta * eager).clamp(-most_turn, most_turn);
        let follow = if free { 20. } else { 38. };
        // Standing, eyes, head and chest go first. The hips follow them, and
        // the feet the hips.
        self.gait.round = if free { delta } else { 0. };
        self.lead(
            if free {
                still * (delta / LOOKS).clamp(-1., 1.)
            } else {
                0.
            },
            dt,
        );
        let grows = speed * self.turn >= 0. && speed.abs() > self.turn.abs();
        let gathers = if free && grows {
            let after = gathers * ramp(0., 0.4, self.leads[0].abs()) * dt;
            most.min(most + (after - most) * still)
        } else {
            most
        };
        self.turn += ((speed - self.turn) * gain(dt, follow)).clamp(-gathers, gathers);
        // Walking freely he swings a little past and comes back. On guard he
        // never turns away from where he wants to face.
        let by = self.turn * dt;
        let by = if free {
            by
        } else {
            by.clamp(delta.min(0.), delta.max(0.))
        };
        self.yaw = wrap(self.yaw + by);
    }

    /// Where eyes, head and chest are ahead of the hips follows `goal`.
    fn lead(&mut self, goal: f32, dt: f32) {
        let rate = 3. * self.haste[0];
        let [at, speed] = &mut self.leads;
        let off = *at - goal;
        let b = *speed + rate * off;
        let decay = (-dt * rate).exp();
        *speed = (*speed - rate * b * dt) * decay;
        *at = goal + (off + dt * b) * decay;
    }

    /// On his way he looks into a curve by as much as he turns.
    fn steering(&self) -> f32 {
        let curve = (self.turn * 0.12).clamp(-1., 1.);
        if self.leads[0].abs() > curve.abs() {
            self.leads[0]
        } else {
            curve
        }
    }

    fn drive(&self) -> Drive {
        let g = &self.gait;
        Drive {
            time: (self.ticks as f64 + f64::from(self.part)) / f64::from(RATE),
            beat: PI * g.beat(),
            amount: g.amount,
            run: g.run,
            drawn: g.drawn,
            swing: g.swing,
            shift: g.shift,
            step: g.step,
            thrust: Vec2::from_angle(-self.yaw).rotate(g.thrust),
            climb: g.climb * g.amount,
            aside: g.aside * g.amount,
            steering: self.steering(),
            vital: self.vital,
            guard: ramp(0., 1., self.ready),
        }
    }

    /// The point the body stands over, between the feet and in motion a
    /// little towards the one that carries it. Walking freely he is a little
    /// ahead of himself after each footfall, and leans where he throws his
    /// weight.
    fn over(&self) -> Vec3 {
        let g = &self.gait;
        let sway = g.either(0.020 - 0.009 * g.run, 0.030 - 0.014 * g.run) * g.shift;
        let back = Vec2::new(0., -0.009 * self.drive().twice(1.82));
        let across = Vec2::from_angle(self.yaw);
        let own = across.rotate(back) + 0.08 * g.thrust;
        self.centre + (across * sway + g.either(1., 0.) * own).extend(0.)
    }

    fn balance(&mut self, rig: &Walk, dt: f32) {
        let centre = self.over();
        let pelvis = rig.hips(&self.drive());
        let g = &self.gait;
        let angle = PI * g.phase;
        let walk = -0.002 - 0.030 * (angle + 0.04).cos().powi(2);
        let run = -0.022 - 0.062 * (angle + 1.24).sin().powi(2);
        // His hips do not go into every rut and up every step.
        let standing = centre.z + g.either(g.amount, 0.) * g.evens - rig.sole_z;
        // On guard the knees stay bent. As he goes and his feet pass each
        // other he rises, or he would creep.
        let flex = ramp(0., 1., g.alert) * (0.061 - 0.049 * g.amount);
        let guarded = g.amount * (walk + g.run * (run - walk) - 0.244 * g.grade);
        // Walking down a bank he gives a little in his knees, and along one
        // as well, for the sake of the lower leg.
        let gives = (1. - g.run) * curves::bank(g.climb, 0., 0.08) + 0.05 * g.aside.abs();
        let free = g.bob + g.amount * (g.stair.raises() - gives);
        let target = standing - flex + g.either(free, guarded);
        let bob = g.either(g.bob, 0.);
        let inverse = Quat::from_rotation_z(-self.yaw);
        let mut limit = standing + 0.10;
        for (i, foot) in self.feet.as_mut().unwrap().iter_mut().enumerate() {
            let leg = Leg::new(side(i), rig.stature);
            let reach = |foot: &Foot| {
                centre.z + leg.limit(pelvis, foot.local(centre, inverse, rig.sole_z).foot)
            };
            // Uphill the heel waits until his leg is almost straight.
            let g = &self.gait;
            let spare = g.either(0.002 - 0.06 * g.climb.clamp(0., 0.2), 0.009) * g.amount;
            let short = target.max(self.height) + spare - reach(foot);
            foot.relieve(short, centre, inverse, &self.gait, dt);
            limit = limit.min(reach(foot) + foot.slack());
            if let Some((there, left)) = foot.lands() {
                let low = reach(&there);
                limit = limit.min(low + (target - low).max(0.) * ramp(0., SETTLES, left));
            }
        }
        let g = &self.gait;
        // A damped centre of mass can follow terrain without following every
        // little rut. Never ask either leg to extend past its two-link reach.
        let cap = limit - g.either(0.002, 0.006) * g.amount;
        let soft = g.either(0.008, 0.018);
        let blend = (g.amount * soft - (target - cap).abs()).max(0.);
        let goal = target.min(cap) - blend * blend / (4. * soft);
        // The rise and fall of the stride itself does not wait for that.
        let goal = goal - bob;
        if dt == 0. {
            self.level = goal;
        } else {
            let rate = 35. + 13. * g.run;
            let lag = self.level - goal;
            let b = self.rise + rate * lag;
            let decay = (-dt * rate).exp();
            let z = goal + (lag + dt * b) * decay;
            self.rise = (self.rise - rate * b * dt) * decay;
            // Nobody sinks faster than he falls, and legs lift him only so
            // hard, and no faster than he can stop again, or he would hop.
            // Until then a boot that is out of reach comes along.
            let was = self.height;
            let lifts = (2. * STOPS * (goal - self.level).max(0.)).sqrt() * dt;
            let wish = (z.min(self.level + lifts).min(cap - bob) + bob - was) / dt;
            self.climbs = wish.clamp(self.climbs - G * dt, self.climbs + LIFTS * dt);
            let level = was + self.climbs * dt - bob;
            self.rise += (level - z) / dt;
            self.level = level;
        }
        self.height = self.level + bob;
        let root = centre.truncate().extend(self.height);
        for (i, foot) in self.feet.as_mut().unwrap().iter_mut().enumerate() {
            let leg = Leg::new(side(i), rig.stature);
            let sole = foot.local(root, inverse, rig.sole_z).foot;
            let short = if foot.is_up() {
                leg.shortfall(pelvis, sole)
            } else {
                leg.drag(pelvis, sole)
            };
            foot.hold_back(inverse.conjugate() * short);
        }
    }

    fn pose(&self, rig: &Walk) -> Frame {
        let drive = self.drive();
        let mut root = self.over();
        root.z = self.height;
        let facing = Quat::from_rotation_z(self.yaw);
        let pelvis = rig.hips(&drive);
        let mut joints = [Rigid::ID; JOINTS];
        joints[PELVIS] = pelvis;
        for (i, foot) in self.feet.as_ref().unwrap().iter().enumerate() {
            let sole = foot.local(root, facing.conjugate(), rig.sole_z);
            let leg = &mut joints[limb(i)..];
            leg[FOOT] = sole.foot;
            leg[TOE] = sole.toe;
            Leg::new(side(i), rig.stature).solve(pelvis, leg);
        }
        rig.embody(&mut joints, &drive, &self.look(rig, &drive));
        Frame {
            time: drive.time as f32,
            root,
            facing: Some(facing),
            joints,
            press: None,
            bath: None,
            again: false,
        }
    }

    fn look(&self, rig: &Walk, d: &Drive) -> Look {
        let look = self.idle(rig, d);
        self.heed.as_ref().map_or(look, |heed| heed.over(look))
    }

    /// Eyes and head go into a turn ahead of the feet. At rest his attention
    /// is free to wander.
    fn idle(&self, rig: &Walk, d: &Drive) -> Look {
        let look = gaze::glance(Nature::of(rig), d.time, d.leisure());
        let ahead = d.steering;
        Look {
            eyes: look.eyes + Vec2::new(0.46 * ahead, 0.032 + 0.036 * d.amount),
            head: look.head + Vec2::new(0.36 * ahead, 0.018),
            ..look
        }
    }
}
