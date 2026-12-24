//! A man going down. The fall starts from the pose and speed of the last
//! standing frame and runs as linked solid segments on a fixed clock, so
//! the result depends only on the time passed in. Muscles fade by group
//! and by cause. Once the body is at rest it costs nothing.
mod body;
mod contact;
mod dynamics;
mod limits;
mod pose;
#[cfg(test)]
mod review;
mod score;
#[cfg(test)]
mod tests;
mod tone;
use super::{Frame, Rigid, Walk, skeleton::*, stride::side};
use body::{Body, PARTS, State};
pub(crate) use contact::{Ground, Press, Wall};
use dynamics::{Motion, STEP};
use glam::{Quat, Vec2, Vec3};
use pose::Skin;
use std::sync::Arc;
pub(crate) use tone::Cause;
use tone::Plan;

/// Time over which the first pose's odd offsets and joint slack run out.
const SETTLE: f32 = 0.45;
/// Time without movement before the body is left alone.
const STILL: f32 = 0.25;

pub(crate) struct Fall {
    skin: Skin,
    motion: Motion,
    plan: Plan,
    before: State,
    ticks: u32,
    time: f64,
    quiet: f32,
    /// The last movement has been drawn. The pose is final.
    done: bool,
}

impl Fall {
    /// `impact` is the way and share of the blow, as `Response` keeps it.
    /// For a stumble it is the speed at which the balance was lost.
    pub(crate) fn by(walk: &Walk, start: &Frame, impact: Vec3, cause: Cause) -> Self {
        let skin = Skin::new(walk, start);
        let mut motion = Motion::new(Body::new(walk.stature), &skin.solids(start));
        let spots: [Vec3; PARTS] =
            std::array::from_fn(|i| motion.work.place[i].point(motion.body.com[i]));
        match cause {
            Cause::Head => {
                motion.strike(CHEST, spots[CHEST], impact * 16.);
                motion.strike(HEAD, spots[HEAD], impact * 6.);
            }
            Cause::Stumble => motion.speed[..3].copy_from_slice(&impact.to_array()),
            Cause::Leg(i) => {
                let out = motion.work.place[PELVIS].rotation * Vec3::X * side(i);
                let push = impact * 16. + out.with_z(0.) * 9.;
                motion.strike(CHEST, spots[CHEST], push);
            }
            _ => motion.strike(CHEST, spots[CHEST], impact * 22.),
        }
        Self {
            plan: Plan::new(cause, &motion, impact),
            before: motion.state.clone(),
            skin,
            motion,
            ticks: 0,
            time: 0.,
            quiet: 0.,
            done: false,
        }
    }

    /// Keep the speed of every limb between an earlier frame and the first
    /// one of the fall, so a step or a swing is not cut short.
    pub(crate) fn carry(mut self, before: &Frame) -> Self {
        let dt = self.skin.start().time - before.time;
        if self.ticks == 0 && (1e-3..0.1).contains(&dt) {
            let earlier = State::read(&self.motion.body, &self.skin.solids(before)).0;
            if self.plan.cause == Cause::Stumble {
                self.motion.speed.fill(0.);
            }
            self.motion.carry(&earlier, dt);
        }
        self
    }

    /// Share of the drawn pose's odd offsets. Those of the first frame run
    /// out. Those of the gait's stance come in as a man stands up.
    fn odd(&self, t: f32) -> f32 {
        match self.plan.finish(t) {
            Some((share, _)) => share,
            None => (1. - t / SETTLE).max(0.),
        }
    }

    fn tick(&mut self, ground: &impl Ground) {
        let t = self.ticks as f32 * STEP;
        self.before = self.motion.state.clone();
        self.ticks += 1;
        if self.resting() {
            self.done = true;
            self.plan.hold();
            return;
        }
        self.done = false;
        let ground = Shifted(ground, self.skin.root());
        let drive = self.plan.drive(t, &self.motion, &self.skin, &ground);
        self.motion.untangle = self.plan.untangle;
        if let Some(rest) = self.plan.odd() {
            self.motion.rest = rest;
        }
        let left = (1. - t / SETTLE).max(0.);
        self.motion.step(&ground, &drive, self.odd(t), left);
        if let Some((share, goal)) = self.plan.finish(t)
            && share > 0.
        {
            // The share grows with time. Take only what is new in it, for
            // the body already holds the rest.
            let had = self.plan.finish(t - STEP).map_or(0., |(share, _)| share);
            let more = if share < 1. {
                (share - had) / (1. - had)
            } else {
                1.
            };
            self.motion.state = tone::mix(&self.motion.state, goal, more);
            // The gait's stance on a steep bank is a little deeper.
            let odd = self.odd(t);
            if share < 1. {
                let most = (self.plan.sunk() * share).max(0.008);
                self.motion.rescue(&ground, odd, most);
                self.motion.keep_off(odd, goal.at[0].truncate());
            }
        }
        let pace = self.motion.pace();
        self.quiet = if pace < 0.03 && t > 0.8 && self.plan.may_rest() {
            self.quiet + STEP
        } else {
            0.
        };
        if self.resting() {
            self.motion.speed.fill(0.);
        }
    }

    /// Move on by `dt` and pose the body. The same total time gives the
    /// same pose at any frame rate.
    pub(crate) fn advance(&mut self, dt: f32, ground: &impl Ground) -> Frame {
        self.time += f64::from(dt);
        let due = (self.time / f64::from(STEP) - 1e-3).ceil().max(0.) as u32;
        while self.ticks < due {
            self.tick(ground);
        }
        self.pose()
    }

    fn pose(&self) -> Frame {
        let late = f64::from(self.ticks) - self.time / f64::from(STEP);
        let t = 1. - late as f32;
        let t = if t > 0.998 || self.done {
            1.
        } else {
            t.max(0.)
        };
        let now = &self.motion.state;
        let state = if t == 1. {
            now
        } else {
            &tone::mix(&self.before, now, t)
        };
        let time = self.time as f32;
        let odd = self.odd(time);
        let place = state.place(&self.motion.body, Some((&self.motion.rest, odd)));
        // The clothing follows the actor's origin and heading. Move them to
        // the new place while he gets up, not all at once at the end.
        let mut base = Rigid {
            rotation: self.skin.yaw(),
            offset: Vec3::ZERO,
        };
        if let Some((origin, yaw, share)) = self.plan.home(t) {
            base.rotation = base.rotation.slerp(Quat::from_rotation_z(yaw), share);
            base.offset = origin;
        }
        self.skin.frame(&place, time, base, self.plan.show)
    }

    /// Nothing moves any more. The pose stays as it is from here on.
    pub(crate) fn resting(&self) -> bool {
        self.quiet >= STILL || self.plan.up()
    }
}

impl Fall {
    /// His hands are bound to each other as they are now, and stay so.
    pub(crate) fn tie(&mut self) {
        let mut contacts = std::mem::take(&mut self.motion.contacts);
        contacts.tie(&self.motion);
        self.motion.contacts = contacts;
    }
}

impl Fall {
    /// He has come down and hardly moves any more.
    pub(crate) fn settled(&self) -> bool {
        self.plan.settled(self.ticks as f32 * STEP, &self.motion)
    }

    /// This hand keeps what it has.
    pub(crate) fn holds(mut self, hand: usize) -> Self {
        self.plan.holds = Some(hand);
        self
    }

    /// He gets up as soon as he can.
    pub(crate) fn is_told(&self) -> bool {
        self.plan.rise.is_some()
    }

    /// Seconds until he stands, once he has begun to get up.
    pub(crate) fn rises(&self) -> Option<f32> {
        self.plan.left(self.time as f32)
    }

    /// He comes to where he lies, finds his hands and gets up in this share
    /// of the usual time, whatever has felled him.
    pub(crate) fn comes_to(&self, walk: &Arc<Walk>, haste: f32) -> Self {
        let mut next = Self::by(walk, &self.pose(), Vec3::ZERO, Cause::Stumble);
        // What still rolls goes on rolling.
        next.motion.speed.clone_from(&self.motion.speed);
        next.plan.show.awake = self.plan.show.awake;
        next.plan.haste = haste;
        next.plan.holds = self.plan.holds;
        if self.plan.show.awake < 0.5 {
            next.plan.wakes = true;
        } else {
            next.plan.lies();
        }
        next.rise(walk);
        next
    }
}

/// Offered to the fight, the wounds and the clothing. The game itself does
/// not call all of these yet.
#[allow(dead_code)]
impl Fall {
    /// A fall from a blow to the body.
    pub(crate) fn new(walk: &Walk, start: &Frame, impact: Vec3) -> Self {
        Self::by(walk, start, impact, Cause::Blow)
    }

    /// Cut a limb off, `along` the bone from this joint to the next. The
    /// limb comes back as a fall of its own. Both go on as they moved, and
    /// `push` in N s throws the limb off. Each draws a whole skeleton, of
    /// which only its own side of the cut is meant to be seen.
    pub(crate) fn sever(&mut self, joint: usize, along: f32, push: Vec3) -> Self {
        let left = (1. - self.ticks as f32 * STEP / SETTLE).max(0.);
        let mut motion = self.motion.sever(joint, along, left);
        let spot = motion.work.place[joint].point(motion.body.com[joint]);
        motion.strike(joint, spot, push);
        self.quiet = 0.;
        Self {
            skin: self.skin.later(self.ticks as f32 * STEP),
            plan: self.plan.limp(&motion),
            before: motion.state.clone(),
            motion,
            ticks: 0,
            time: 0.,
            quiet: 0.,
            done: false,
        }
    }

    /// Take away a limb that something else moves from now on. The cut lies at
    /// `place` in the bind pose. He no longer leans on what he has lost.
    pub(crate) fn lose(&mut self, joint: usize, place: Vec3) {
        let along = self.motion.body.share(joint, place);
        self.sever(joint, along, Vec3::ZERO);
    }

    /// Let a man who stumbled get up as soon as he can. Until this is
    /// called he stays on the ground with his eyes open.
    pub(crate) fn rise(&mut self, walk: &Arc<Walk>) {
        if self.plan.cause == Cause::Stumble && self.plan.rise.is_none() {
            self.plan.rise = Some(walk.clone());
            self.quiet = 0.;
        }
    }

    /// Ground under a man who has got up again, and his heading, to start
    /// his gait from. His pose is the gait's ready stance at that place.
    pub(crate) fn standing(&self) -> Option<(Vec3, f32)> {
        let (centre, yaw) = self.plan.standing()?;
        Some((centre + self.skin.root(), yaw))
    }

    /// Where the body bears on the ground and on walls, in world metres.
    pub(crate) fn presses(&self) -> impl Iterator<Item = Press> + '_ {
        let root = self.skin.root();
        let found = self.motion.contacts.presses(&self.motion.body);
        found.map(move |p| Press {
            point: p.point + root,
            ..p
        })
    }
}

/// The solver works close to its own origin, whatever the map position.
struct Shifted<'a, G>(&'a G, Vec3);

impl<G: Ground> Ground for Shifted<'_, G> {
    fn height(&self, p: Vec2) -> f32 {
        self.0.height(p + self.1.truncate()) - self.1.z
    }

    fn stands(&self, at: Vec2) -> Vec2 {
        let origin = self.1.truncate();
        let there = self.0.stands(at + origin);
        // Where he has room he stays to the last bit.
        if there == at + origin {
            at
        } else {
            there - origin
        }
    }

    fn walls(&self, low: Vec2, high: Vec2, found: &mut Vec<Wall>) {
        let from = found.len();
        let origin = self.1.truncate();
        self.0.walls(low + origin, high + origin, found);
        for w in &mut found[from..] {
            w.low -= self.1;
            w.high -= self.1;
        }
    }
}
