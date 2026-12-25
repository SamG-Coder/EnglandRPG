//! One man and the fire in his left hand, from the moment he reaches for it
//! until it is away again. He takes it from his belt on the side that nobody
//! sees, so that it never appears in an empty fist.
use super::{
    burn::{Fire, Moment},
    hangs,
    lamp::Lamp,
    walls::Walls,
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
/// Seconds from his belt into his fist.
const DRAWN: f32 = 0.2;
/// A lantern at his belt, against a torch there: its body is as high as his
/// belt, and its grip points ahead.
const HUNG: Mat4 = Mat4::from_cols(
    Vec4::Z,
    Vec4::new(-1., 0., 0., 0.),
    Vec4::new(0., -1., 0., 0.),
    Vec4::new(0., 0., 0.17, 1.),
);
/// Metres to the next wall that his fire needs, and those that it needs until
/// he holds it as usual again.
const ROOM: [f32; 2] = [0.11, 0.17];
/// How high the flame stands on the torch.
const TALL: f32 = 0.35;
/// How quickly he turns into another way, and how much further he may turn
/// than his speed in it tells. See locomotion.rs.
const TURNS: f32 = 9.;
const FURTHER: f32 = 1.5;
/// The lens has to go so far round him, as a cosine, before he takes the
/// other side.
const OTHER: f32 = 0.25;

pub(super) struct Bearer {
    walk: Arc<Walk>,
    arm: LeftArm,
    /// Where his hand fetches it or leaves it, and whether it is behind his
    /// back now.
    side: Option<Grasp>,
    behind: bool,
    /// He has his sword in the other hand.
    pub armed: bool,
    /// He keeps watch.
    pub watches: bool,
    /// What is in his hand in this picture, and how far it is on its way from
    /// the belt into his fist.
    holds: Option<Thing>,
    drawn: f32,
    /// Where it lay, if he took it up from somewhere else.
    from: Option<Mat4>,
    /// Where his feet were in the last picture, how fast he goes, and where
    /// his throat is.
    stood: Option<Vec3>,
    speed: Vec3,
    /// Where he faced then, and how quickly he turns.
    faced: Option<Vec2>,
    spin: f32,
    throat: Option<Vec3>,
    /// How far the walls around him keep him from holding it as usual.
    pressed: usize,
    /// Seconds by which his clock is ahead behind a page.
    ahead: f32,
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
            behind: false,
            armed: false,
            watches: false,
            holds: None,
            drawn: 0.,
            from: None,
            stood: None,
            speed: Vec3::ZERO,
            faced: None,
            spin: 0.,
            throat: None,
            pressed: 0,
            ahead: 0.,
            shaft: None,
            fire: Fire::default(),
            lamp: Lamp::default(),
            copy,
        }
    }

    /// He goes on with it in a place whose measures lie so far from these.
    pub fn shift(&mut self, by: Vec3) {
        let moved = |at: Mat4| Mat4::from_translation(by) * at;
        self.from = self.from.map(moved);
        self.stood = self.stood.map(|at| at + by);
        self.throat = self.throat.map(|at| at + by);
        self.shaft = self.shaft.map(|it| it.map(moved));
        self.fire.shift(by);
        self.lamp.shift(by);
    }

    /// One picture goes by. `should` be in his hand is this, and `act` is
    /// what he does with that hand if it is more than carrying it.
    pub fn go(
        &mut self,
        should: Option<&Thing>,
        act: Option<Grasp>,
        his: &mut Frame,
        lens: Vec3,
        walls: &Walls,
        dt: f32,
    ) {
        let before = self.stood.replace(his.root);
        if let Some(was) = before {
            let way = (his.root - was).with_z(0.);
            if dt > 0. && way.length() < 0.4 + 9. * dt {
                self.speed = way / dt;
            }
        }
        let front = (his.facing.unwrap_or(Quat::IDENTITY) * Vec3::NEG_Y).truncate();
        if let Some(was) = self.faced.replace(front).filter(|_| dt > 0.) {
            self.spin = was.angle_to(front) / dt;
        }
        // Nobody brings a flame to his belt.
        if let Some(held) = self.holds.as_mut().filter(|_| should.is_none()) {
            held.lit = false;
        }
        let low = should.or(self.holds.as_ref()).is_some_and(hangs);
        let up = should.map(|_| match (act, low) {
            (Some(act), _) => act,
            (None, true) => Grasp::Low,
            (None, false) => self.past(his, walls),
        });
        let kind = |thing: Option<&Thing>| thing.map(|thing| thing.kind.clone());
        if dt > 0. {
            self.ahead = 0.;
        }
        let at_once = dt == 0. || before.is_none();
        if at_once && kind(should) != kind(self.holds.as_ref()) {
            // Behind a page the world stands still, and he is seen on it as
            // he will be. The same goes for the first picture of all.
            (self.arm, self.behind) = (LeftArm::settled(up), false);
            (self.holds, self.drawn, self.from) = (should.cloned(), 1., None);
            self.quench();
            if should.is_some_and(|thing| thing.lit) {
                self.fire = Fire::burning(self.copy);
            }
            // His body and his clothes follow a jump of his clock.
            if dt == 0. {
                self.ahead += 1.;
            }
        }
        his.time += self.ahead;
        // Until his fist has it, or the belt, that hand stays out of sight.
        let fetches = match self.holds {
            Some(_) => should.is_none() || self.drawn < 1. && self.from.is_none(),
            None => should.is_some(),
        };
        let side = fetches.then(|| self.hidden(his, lens));
        self.side = side;
        let hold = self.next(side.or(up).or(act));
        self.arm.aim(hold, dt);
        let grip = self.walk.raise(his, &self.arm);
        self.throat = Some(self.walk.throat(his));

        let there = side.is_some_and(|side| self.arm.near(side));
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
            (None, Some(_)) => self.drawn = (self.drawn + step).min(1.),
            _ => {}
        }
        let grip = if low { self.lamp.hang(grip, dt) } else { grip };
        let now = if self.drawn < 1. {
            let belt = self.walk.out_of_sight(his, lens);
            let belt = if low { belt * HUNG } else { belt };
            slid(self.from.unwrap_or(belt), grip, self.drawn)
        } else {
            self.from = None;
            grip
        };
        let was = self.shaft.map_or(now, |[now, _]| now);
        self.shaft = self.holds.as_ref().map(|_| [now, was]);
    }

    /// Where his hand goes now if it wants to get there. Between the small of
    /// his back and any other place the way is round the sword at his hip.
    fn next(&mut self, hold: Option<Grasp>) -> Option<Grasp> {
        if (hold == Some(Grasp::Behind)) != self.behind {
            if !self.arm.about(Grasp::Round) {
                return Some(Grasp::Round);
            }
            self.behind = !self.behind;
        }
        hold
    }

    /// How he carries it here, so that no wall comes into the flame while he
    /// goes on like this.
    fn past(&mut self, his: &Frame, walls: &Walls) -> Grasp {
        let speed = self.speed.length();
        let [usual, door] = if self.armed {
            [Grasp::Guard(speed), Grasp::Beside]
        } else {
            [Grasp::Up(speed), Grasp::Through(speed)]
        };
        let holds = [usual, door, Grasp::Beside];
        // He soon looks the way he goes. If he turns before he goes, his turn
        // tells how much of it is left.
        let front = self.faced.unwrap_or(Vec2::NEG_Y);
        let turn = match speed > 0.1 {
            true => front.angle_to(self.speed.truncate()),
            false => 0.,
        };
        let left = (FURTHER * self.spin / TURNS).clamp(-1.2, 1.2);
        let turn = if left.abs() > turn.abs() { left } else { turn };
        let free = |i: &usize| {
            let arm = LeftArm::settled(Some(holds[*i]));
            let shaft = self.walk.raise(&mut his.clone(), &arm);
            let reach = shaft.transform_point3(Vec3::Z * HEAD) - his.root;
            let wide = ROOM[usize::from(*i < self.pressed)];
            // His arm needs so long to get there.
            (0..10).all(|k| {
                let t = 0.08 * k as f32;
                let turned = Quat::from_rotation_z(turn * (1. - (-TURNS * t).exp()));
                let at = his.root + self.speed * t + turned * reach;
                !walls.touch(at, wide) && !walls.touch(at + Vec3::Z * TALL, wide)
            })
        };
        self.pressed = (0..3).find(free).unwrap_or(self.pressed);
        holds[self.pressed]
    }

    /// The side of him that the lens does not see.
    fn hidden(&self, his: &Frame, lens: Vec3) -> Grasp {
        let behind = seen_from(his, lens).normalize_or(Vec2::Y).y;
        match self.side {
            Some(Grasp::Before) if behind > -OTHER => Grasp::Before,
            Some(Grasp::Behind) if behind < OTHER => Grasp::Behind,
            _ if behind > 0. => Grasp::Before,
            _ => Grasp::Behind,
        }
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
    pub fn burn(&mut self, feeds: f32, rain: impl Fn(Vec3) -> Option<f32>, dt: f32) -> bool {
        let Some((thing, [at, _])) = self.shown() else {
            return false;
        };
        let lit = thing.lit && (self.drawn >= 1. || self.from.is_some());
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
            throat: self.throat,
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
    /// model. The next one that he takes is that copy.
    pub fn let_go(&mut self, next: u64) -> Option<([Mat4; 2], Fire, u64)> {
        let shaft = self.shaft.take()?;
        (self.holds, self.from, self.behind) = (None, None, false);
        let copy = std::mem::replace(&mut self.copy, next);
        Some((shaft, std::mem::take(&mut self.fire), copy))
    }

    /// His hand closes round something that lies there.
    pub fn take_up(&mut self, thing: &Thing, from: Mat4, fire: Fire, copy: u64) {
        (self.holds, self.from) = (Some(thing.clone()), Some(from));
        (self.drawn, self.shaft) = (0., None);
        (self.fire, self.copy) = (fire, copy);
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
