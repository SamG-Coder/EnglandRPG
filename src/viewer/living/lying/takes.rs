//! His right hand goes to what he takes up, closes round it and brings it to
//! where it stays: food before him, where `eat.rs` has it from then on, a
//! sword to his side, and everything else into the bosom of his cote. He goes
//! there first if his arm would be too short or the thing lies badly for it.
use super::*;
use crate::{
    footing::Footing,
    people::{
        Food, Walk, joint,
        stroke::{Key, placed, seen},
        work::part,
    },
};
use glam::{Mat4, Quat};
use herbs::hands::{Course, Reach};
use labour::sways;
use rest::Approach;
use std::f32::consts::{FRAC_PI_2, PI, TAU};

/// The palm lies so far above the middle of a handle, so deep in something
/// soft, and nowhere nearer to the ground or to a table than this.
const ROUND: f32 = 0.022;
const SINKS: f32 = 0.02;
const CLEAR: f32 = 0.045;
/// Something so many times as long as it is wide has to lie across his palm.
const LONG: f32 = 1.8;
/// Nothing is taken from higher up with the palm on it, in metres.
const HIGHEST: f32 = 1.35;
/// He stays where he is if the thing is so near to where his hand wants it,
/// and does not turn for less than this many radians.
const NEAR: f32 = 0.13;
const TURNED: f32 = 0.45;
/// He reaches so many metres farther if he cannot stand nearer.
const FARTHER: [f32; 6] = [0., 0.08, 0.16, 0.24, 0.32, 0.40];
/// He turns by so many sixteenths at the most to get at it from another side.
const SIDES: i32 = 5;

/// What he does to get at something that lies there.
pub(super) struct Job {
    /// Which one it is.
    id: u64,
    at: [f32; 3],
    kind: String,
    model: &'static str,
    worn: f32,
    upright: bool,
    /// How it lies, and where his palm goes.
    lies: Mat4,
    palm: Vec3,
    /// Food stays in his hand.
    food: bool,
    stands: [Vec2; 2],
    /// He is still on his way there.
    approach: Option<Approach>,
    course: Course,
    time: f32,
    done: bool,
}

/// What he has in his hand, and how far it is still there and not yet where it
/// stays.
#[derive(Clone, Copy, Debug)]
pub(super) struct Held {
    pub at: Mat4,
    share: f32,
}

/// Where his palm goes to take something that lies like this, and which way
/// the thing has to lie across it, if that matters.
fn palm(size: [Vec3; 2], lies: Mat4, upright: bool) -> (Vec3, Option<Vec2>) {
    let [low, high] = size;
    let wide = high - low;
    let long = wide.max_position();
    let others = (0..3).filter(|&i| i != long).map(|i| wide[i]);
    let axis = Vec3::from_array(std::array::from_fn(|i| f32::from(i == long)));
    let middle = 0.5 * (low + high);
    let up = |p: Vec3| lies.transform_point3(p);
    let ends = (0..8).map(|k| {
        let corner = std::array::from_fn(|i| if k >> i & 1 == 0 { low[i] } else { high[i] });
        up(Vec3::from_array(corner)).z
    });
    let (floor, top) = ends.fold((f32::MAX, f32::MIN), |(a, b), z| (a.min(z), b.max(z)));
    if upright {
        return (up(middle), None);
    }
    if wide[long] > LONG * others.fold(0., f32::max) {
        // A handle has the origin in its middle.
        let at = up(Vec3::ZERO.clamp(low, high)) + ROUND * Vec3::Z;
        let along = lies.transform_vector3(axis).truncate();
        return (at.with_z(at.z.max(floor + CLEAR)), along.try_normalize());
    }
    let at = up(middle);
    (at.with_z((top - SINKS).max(floor + CLEAR)), None)
}

/// Where he stands to have this place under his hand, and which way he looks.
fn before(at: Vec2, front: Vec2, hand: Vec2) -> Vec2 {
    at - hand.x * front.perp() + hand.y * front
}

fn stands(
    (at, across): (Vec2, Option<Vec2>),
    meets: Key,
    floor: &Footing,
    eye: Vec3,
    look: Vec2,
) -> Option<[Vec2; 2]> {
    let [x, y, _] = meets.hand;
    let hand = Vec2::new(x, y);
    // So he has to look for the thing to lie across his palm.
    let along = Vec2::new(meets.along[0], meets.along[1]).to_angle();
    let across = across.map(|it| it.to_angle() - FRAC_PI_2 - along);
    let feet = eye.truncate();
    let off = |front: f32| {
        let turned = |to: f32| (front - to + PI).rem_euclid(TAU) - PI;
        across.map_or(0., |to| turned(to).abs())
    };
    let here = before(at, look, hand).distance(feet);
    if here < NEAR && off(look.to_angle()) < TURNED {
        return Some([feet, look]);
    }
    let ahead = (at - feet).try_normalize().unwrap_or(look).to_angle();
    let mut fronts: Vec<f32> = across.into_iter().collect();
    fronts.extend((0..=2 * SIDES).map(|k| {
        let side = if k % 2 == 0 { 1 } else { -1 };
        ahead + (side * ((k + 1) / 2)) as f32 * TAU / 16.
    }));
    let all = (fronts.into_iter()).flat_map(|front| FARTHER.map(|far| (front, far)));
    all.into_iter().find_map(|(front, far)| {
        let front = Vec2::from_angle(front);
        let to = before(at, front, hand - far * Vec2::Y);
        (floor.clear(to) && Approach::find(floor, eye, to).is_some()).then_some([to, front])
    })
}

fn mixed(a: Mat4, b: Mat4, share: f32) -> Mat4 {
    let [a, b] = [a, b].map(|m| m.to_scale_rotation_translation());
    Mat4::from_scale_rotation_translation(
        a.0.lerp(b.0, share),
        a.1.slerp(b.1, share),
        a.2.lerp(b.2, share),
    )
}

impl Job {
    /// Nothing if he cannot get at it like this.
    pub fn of(it: &Lying, how: &Seen, now: &Now) -> Option<Self> {
        let kind = now.kinds.of(&it.thing)?;
        let lies = now.objects.laid(how.model, how.spot, how.upright)?;
        let size = now.objects.size(how.model)?;
        let (palm, across) = palm(size, lies, how.upright);
        let high = palm.z - (now.view.eye.z - EYE);
        if high > HIGHEST {
            return None;
        }
        let man = &now.parish.man;
        let hangs =
            kind.sort == Sort::Sword && man.sword.is_none() && man.worn.contains_key(&Slot::Girdle);
        let food = Food::of(&it.thing.kind).is_some();
        let course = Course::of(if how.upright {
            Reach::Cup(high)
        } else if food {
            Reach::Food(high)
        } else if hangs {
            Reach::Sword(high)
        } else {
            Reach::Thing(high)
        });
        let look = now.view.forward.truncate().try_normalize()?;
        let eye = now.view.eye;
        let there = (palm.truncate(), across);
        let stands = stands(there, course.meets(), now.floor, eye, look)?;
        Some(Self {
            id: how.id,
            at: it.at,
            kind: it.thing.kind.clone(),
            model: how.model,
            worn: how.worn,
            upright: how.upright,
            lies,
            palm,
            food,
            stands,
            approach: Some(Approach::find(now.floor, eye, stands[0])?),
            course,
            time: 0.,
            done: false,
        })
    }

    pub fn way(&self) -> Way {
        let [to, front] = self.stands;
        match &self.approach {
            Some(approach) => approach.way(to, front),
            None => Way {
                to,
                front: Some(front),
            },
        }
    }

    /// He stands there and is at it.
    pub fn is_there(&self) -> bool {
        self.approach.is_none()
    }

    /// One picture of it. Returns whether he closes his hand round the thing
    /// now, or nothing if it is over.
    pub fn goes(&mut self, now: &Now, frame: &Frame) -> Option<bool> {
        let [to, front] = self.stands;
        if let Some(approach) = &mut self.approach {
            match approach.step(to, front, now, frame) {
                Some(true) => self.approach = None,
                Some(false) => return None,
                None => {}
            }
            return Some(false);
        }
        self.time += now.dt;
        let takes = self.time >= self.course.has[0] && !self.done;
        self.done |= takes;
        (self.time < self.course.ends).then_some(takes)
    }

    #[cfg(test)]
    pub fn time(&self) -> f32 {
        self.time
    }

    #[cfg(test)]
    pub fn hand_is_there(&self) -> bool {
        self.is_there() && self.course.at(self.time).1 >= 1.
    }

    /// Whether the thing is his by now.
    pub fn has_it(&self) -> bool {
        self.done
    }

    /// Which of the things that lie about it is.
    pub fn which(&self, lying: &[Lying]) -> Option<usize> {
        lying
            .iter()
            .position(|it| it.at == self.at && it.thing.kind == self.kind)
    }

    /// His hand goes there, and the thing with it as soon as he has it.
    /// Returns how far his hand is from where it should be as well.
    pub fn shows(&self, walk: &Walk, frame: &mut Frame) -> (Option<Held>, f32) {
        if !self.is_there() {
            return (None, 0.);
        }
        let (key, share, near) = self.course.at(self.time);
        let meets = self.course.meets();
        let palm = Rigid {
            rotation: Quat::IDENTITY,
            offset: self.palm,
        };
        let off = seen(frame, palm).offset - Vec3::from(meets.hand);
        let by = near * off + (1. - near) * sways(walk, frame);
        let missed = self.course.reaches(key.moved(by), share, walk, frame);
        let missed = if share >= 1. { missed } else { 0. };
        let [takes, leaves] = self.course.has;
        if self.time < takes {
            return (None, missed);
        }
        let [first, hand] = [(meets, off), (key, by)].map(|(key, by)| {
            let hand = key.moved(by).held().thing;
            placed(frame, hand)
        });
        let mut at = hand * first.inverse() * self.lies;
        if self.upright {
            // Nothing is spilt.
            let turn = Quat::from_mat4(&self.lies);
            let up = hand.transform_point3(first.inverse().transform_point3(self.palm));
            at = Mat4::from_rotation_translation(turn, up)
                * Mat4::from_translation(-self.lies.inverse().transform_point3(self.palm));
        }
        if self.food {
            let share = 1. - part(leaves, self.course.ends, self.time);
            return (Some(Held { at, share }), missed);
        }
        if self.time >= leaves {
            return (None, missed);
        }
        let hides = self.course.hides(self.time);
        let chest = Vec3::new(0., -0.02, 1.16 + 0.8 * walk.stature);
        let inside = frame.joint(joint::CHEST).point(chest);
        at.w_axis = (at.w_axis.truncate().lerp(inside, hides)).extend(1.);
        at *= Mat4::from_scale(Vec3::splat(1. - 0.7 * hides));
        (Some(Held { at, share: 1. }), missed)
    }

    /// Food goes over to where he holds it before he eats.
    pub fn put(&self, held: Held, objects: &mut Objects) {
        let holder = if self.food { ("eat", 0) } else { ("takes", 0) };
        objects.passes(self.model, ("lying", self.id), holder);
        let before = objects.place(self.model, holder);
        let at = before.map_or(held.at, |to| mixed(to, held.at, held.share));
        if objects.put(self.model, holder, at) {
            eat::left_over(objects, self.model, holder, self.worn);
        }
    }
}
