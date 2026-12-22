//! One man and the fire in his left hand, from the moment he reaches for it
//! until it is away again. He takes it from his belt on the side that nobody
//! sees, so that it never appears in an empty fist.
use super::{
    burn::{Fire, Moment},
    hangs,
    lamp::Lamp,
};
use crate::{
    parish::Thing,
    people::{Frame, Grasp, LeftArm, Walk},
    renderer::Flame,
};
use glam::{Mat4, Quat, Vec2, Vec3, Vec4};
use std::sync::Arc;

/// From the hand to where the flame stands on the head, in metres.
pub(super) const HEAD: f32 = 0.55;
/// More than there are people. Whatever somebody takes up next has a number
/// of its own.
const OTHERS: u64 = 1000;
/// Seconds from his belt into his fist.
const DRAWN: f32 = 0.25;
/// A lantern at his belt, against a torch there: its body is as high as his
/// belt, and its grip points ahead.
const HUNG: Mat4 = Mat4::from_cols(
    Vec4::Z,
    Vec4::new(-1., 0., 0., 0.),
    Vec4::new(0., -1., 0., 0.),
    Vec4::new(0., 0., 0.17, 1.),
);
/// The lens has to go so far round him, as a cosine, before he takes the
/// other side.
const OTHER: f32 = 0.25;

pub(super) struct Bearer {
    walk: Arc<Walk>,
    arm: LeftArm,
    /// Where his hand fetches it or leaves it.
    side: Option<Grasp>,
    /// What is in his hand in this picture, and how far it is on its way from
    /// the belt into his fist.
    holds: Option<Thing>,
    drawn: f32,
    /// Where his feet were in the last picture, how fast he goes, and where
    /// his head is.
    stood: Option<Vec3>,
    speed: f32,
    head: Option<Vec3>,
    /// The shaft in his fist, in this picture and in the last one.
    shaft: Option<[Mat4; 2]>,
    pub fire: Fire,
    lamp: Lamp,
    /// Which copy of the model is his.
    pub copy: u64,
}

impl Bearer {
    pub fn new(walk: Arc<Walk>, copy: u64) -> Self {
        Self {
            walk,
            arm: LeftArm::default(),
            side: None,
            holds: None,
            drawn: 0.,
            stood: None,
            speed: 0.,
            head: None,
            shaft: None,
            fire: Fire::default(),
            lamp: Lamp::default(),
            copy,
        }
    }

    /// One picture goes by. `should` be in his hand is this, and `act` is
    /// what he does with that hand if it is more than carrying it.
    pub fn go(
        &mut self,
        should: Option<&Thing>,
        act: Option<Grasp>,
        his: &mut Frame,
        lens: Vec3,
        dt: f32,
    ) {
        if let Some(was) = self.stood.replace(his.root) {
            let far = (his.root - was).truncate().length();
            if dt > 0. && far < 0.4 + 9. * dt {
                self.speed = far / dt;
            }
        }
        let low = should.or(self.holds.as_ref()).is_some_and(hangs);
        let up = act.unwrap_or(match low {
            true => Grasp::Low,
            false => Grasp::Up(self.speed),
        });
        if dt == 0. && should.is_some() != self.holds.is_some() {
            // Behind a page the world stands still, and he is seen on it as
            // he will be.
            self.arm = LeftArm::settled(should.map(|_| up));
            (self.holds, self.drawn) = (should.cloned(), 1.);
            self.quench();
        }
        let changes = should.is_some() != self.holds.is_some();
        let hold = if changes {
            Some(self.hidden(his, lens))
        } else {
            self.side = None;
            should.map(|_| up).or(act)
        };
        self.arm.aim(hold, dt);
        let grip = self.walk.raise(his, &self.arm);
        self.head = Some(self.walk.head(his));

        let there = changes && hold.is_some_and(|hold| self.arm.near(hold));
        let step = dt / DRAWN;
        match (should, &self.holds) {
            (Some(thing), None) if there => {
                (self.holds, self.drawn, self.shaft) = (Some(thing.clone()), 0., None);
            }
            (Some(thing), Some(_)) => {
                self.holds = Some(thing.clone());
                self.drawn = (self.drawn + step).min(1.);
            }
            (None, Some(_)) if there && self.drawn <= 0. => {
                self.holds = None;
                self.quench();
            }
            (None, Some(_)) if there => self.drawn = (self.drawn - step).max(0.),
            _ => {}
        }
        let grip = if low { self.lamp.hang(grip, dt) } else { grip };
        let now = if self.drawn < 1. {
            let belt = self.walk.out_of_sight(his, lens);
            slid(if low { belt * HUNG } else { belt }, grip, self.drawn)
        } else {
            grip
        };
        let was = self.shaft.map_or(now, |[now, _]| now);
        self.shaft = self.holds.as_ref().map(|_| [now, was]);
    }

    /// The side of him that the lens does not see.
    fn hidden(&mut self, his: &Frame, lens: Vec3) -> Grasp {
        let behind = seen_from(his, lens).normalize_or(Vec2::Y).y;
        let last = self.side;
        let side = match last {
            Some(Grasp::Before) if behind > -OTHER => Grasp::Before,
            Some(Grasp::Behind) if behind < OTHER => Grasp::Behind,
            _ if behind > 0. => Grasp::Before,
            _ => Grasp::Behind,
        };
        self.side = Some(side);
        side
    }

    /// His hand is where this hold wants it.
    pub fn near(&self, hold: Grasp) -> bool {
        self.arm.near(hold)
    }

    /// What is in his hand, and where the shaft in it is now and was in the
    /// last picture.
    pub fn shown(&self) -> Option<(&Thing, [Mat4; 2])> {
        self.holds.as_ref().zip(self.shaft)
    }

    /// The fire goes on on whatever he holds. Returns whether the rain has
    /// put it out.
    pub fn burn(&mut self, feeds: f32, rain: impl Fn(Vec3) -> f32, dt: f32) -> bool {
        let Some((thing, [at, _])) = self.shown() else {
            return false;
        };
        let lit = thing.lit && self.drawn >= 1.;
        if hangs(thing) {
            self.lamp.shine(at, lit, dt);
            return false;
        }
        let root = at.transform_point3(Vec3::Z * HEAD);
        let now = Moment {
            root,
            lit,
            feeds,
            rain: rain(root),
            head: self.head,
        };
        self.fire.go(now, dt)
    }

    /// Nothing of its fire is left.
    pub fn quench(&mut self) {
        self.fire.clear();
        self.lamp = Lamp::default();
    }

    pub fn flame(&self) -> Option<Flame> {
        self.lamp.flame().or(self.fire.flame())
    }

    /// It leaves his hand where it is, with its fire and its copy of the
    /// model.
    pub fn let_go(&mut self) -> Option<([Mat4; 2], Fire, u64)> {
        let shaft = self.shaft.take()?;
        self.holds = None;
        let copy = self.copy;
        self.copy += OTHERS;
        Some((shaft, std::mem::take(&mut self.fire), copy))
    }
}

/// How far to his left and behind him the lens is.
fn seen_from(his: &Frame, lens: Vec3) -> Vec2 {
    let turn = his.facing.unwrap_or(Quat::IDENTITY);
    (turn.conjugate() * (lens - his.root)).truncate()
}

/// Part of the way from one place to another, for something that is stiff.
fn slid(from: Mat4, to: Mat4, part: f32) -> Mat4 {
    let t = part * part * (3. - 2. * part);
    let [(_, a, p), (_, b, q)] = [from, to].map(|m| m.to_scale_rotation_translation());
    Mat4::from_rotation_translation(a.slerp(b, t), p.lerp(q, t))
}
