//! What carries the sword: a scabbard on his belt, or a loop of leather. The
//! belt holds it in one place and its weight lets it hang. It swings with his
//! steps until it meets his leg. As long as the blade is in it, both lie the
//! same way.
use super::{Duel, Fighter, Footing, Frame, Moment, Rigid, Vec3};
use crate::{
    people::{Actor, Walk, joint::WAIST, sword::nearest},
    scene::Scene,
};
use glam::{Mat3, Quat};

/// The fitted items that can carry it.
const STRAPS: [&str; 3] = ["sword-belt", "leather-girdle", "mail-strap"];
/// Where a belt over the shirt crosses the blade, in the rest pose of a man
/// of middle height.
const BELT: Vec3 = Vec3::new(0.174, -0.125, 1.);
/// The middle of the blade is this far before the face of the belt. The strap
/// is looked at so far to each side of that place.
const BEFORE: f32 = 0.009;
const BESIDE: f32 = 0.015;
/// From the middle of the handle to the belt and to the mouth of the
/// scabbard, as tools/blender/scabbard.py has it, and half of its breadth.
pub(super) const HANDLE: f32 = 0.1;
pub(super) const MOUTH: f32 = 0.0545;
pub(super) const BROAD: f32 = 0.030;

/// Which way it hangs while he stands upright, and which way one of its edges
/// looks. Its broad side lies against his thigh.
const HANGS: Vec3 = Vec3::new(0.26, 0.42, -0.87);
/// The end of a long one stays so high above his soles while he stands. It
/// hangs flatter for that.
const HIGH: f32 = 0.30;
const EDGE: Vec3 = Vec3::new(-0.508, -0.706, -0.493);
/// How the belt and its own weight bring it back there, and how his clothes
/// slow it down, per second. Its weight swings so far below the belt.
const BACK: f32 = 45.;
const SLOWER: f32 = 4.7;
const DEEP: f32 = 0.65;
/// Half of its thickness, how far its end is beyond the point of the blade,
/// and how far a loop goes below the belt, in metres.
pub(super) const THICK: f32 = 0.011;
pub(super) const CHAPE: f32 = 0.012;
const LOOP: f32 = 0.034;
/// Somebody who sits on a horse pushes it so far back round his waist, in
/// radians, where his arms do not meet the hilt.
const SLIDES: f32 = 0.75;
/// How fast it gives way there to the leg that he lifts, per second.
const GIVES: f32 = 9.;
/// He was set down somewhere else if the belt has moved so far in one step.
/// Nobody starts or stops faster than this, in metres a second for a second.
const JUMP: f32 = 0.3;
const SHOVE: f32 = 30.;

/// Where each of his belts would carry it, by the bit of the fitted item.
pub(super) fn straps(scene: &Scene, man: &Actor) -> Vec<(u32, Vec3)> {
    let out = BELT.truncate().normalize();
    let mut all = vec![];
    for piece in &man.pieces {
        let name = &man.items[piece.wear.item.trailing_zeros() as usize];
        if !STRAPS.contains(&name.as_str()) {
            continue;
        }
        let range = piece.range.start as usize..piece.range.end as usize;
        let (mut far, mut low, mut high) = (0f32, f32::MAX, f32::MIN);
        for v in &scene.vertices[range] {
            let at = v.position.truncate();
            let along = out.dot(at.truncate());
            if along > 0. && out.perp_dot(at.truncate()).abs() < BESIDE {
                (far, low, high) = (far.max(along), low.min(at.z), high.max(at.z));
            }
        }
        if far > 0. {
            let at = ((far + BEFORE) * out).extend(0.5 * (low + high));
            all.push((piece.wear.item, at));
        }
    }
    all
}

/// The place on the belt of a man for whom none was fitted.
pub(super) fn belt(stature: f32) -> Vec3 {
    BELT + Vec3::Z * (0.7 * stature)
}

/// Which way it hangs from a belt so high above his soles, if its end is so
/// far from there.
fn hangs(belt: f32, long: f32) -> Vec3 {
    let steep = ((belt - HIGH) / long).min(-HANGS.normalize().z);
    let level = HANGS.truncate().normalize() * (1. - steep * steep).sqrt();
    level.extend(-steep)
}

/// A sword whose blade goes this way through the belt.
fn through(belt: Vec3, way: Vec3, edge: Vec3) -> Rigid {
    let edge = edge.reject_from_normalized(way).normalize();
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(edge, way.cross(edge), way)),
        offset: belt - HANDLE * way,
    }
}

/// How one with a blade so long hangs at the side of a man in the rest pose.
#[cfg(test)]
pub(super) fn at_rest(stature: f32, blade: f32) -> Rigid {
    let belt = belt(stature);
    through(belt, hangs(belt.z, blade + CHAPE - HANDLE), EDGE)
}

#[derive(Default)]
pub(super) struct Hang {
    /// It is a scabbard. A loop holds the bare blade.
    pub scabbard: bool,
    /// Where he has laid it, with the sword, while he sits or lies.
    pub off: Option<Rigid>,
    /// Where on him the belt had it in the last step, and where that was.
    from: Vec3,
    pub belt: Vec3,
    speed: Option<Vec3>,
    /// From the belt to its end, how fast that turns, and one of its edges.
    pub way: Vec3,
    rate: Vec3,
    pub edge: Vec3,
    /// The place at the belt, the way and the edge as his hand or the blade
    /// has them now.
    lies: [Vec3; 3],
    /// How far his leg pushes it outwards while he gets on a horse or off.
    pushed: f32,
}

impl Hang {
    /// It hangs as it does while nothing moves it. Half of it goes with his
    /// hips, and its weight sees to the rest.
    pub fn rest(&mut self, frame: &Frame, from: Vec3, sword: (f32, bool)) {
        let waist = frame.joint(WAIST);
        self.way = resting(waist, frame, hangs(from.z, self.long(sword)));
        (self.rate, self.speed) = (Vec3::ZERO, None);
        self.fix(waist, from);
    }

    pub fn shift(&mut self, by: Vec3) {
        self.off.iter_mut().for_each(|it| it.offset += by);
        self.belt += by;
        self.lies[0] += by;
    }

    /// Something else has moved him, so it is at rest after the next step.
    fn stills(&mut self) {
        self.belt = Vec3::INFINITY;
    }

    /// Where on him the belt has it now.
    fn fix(&mut self, waist: Rigid, from: Vec3) {
        (self.from, self.belt) = (from, waist.point(from));
        self.edge = waist.rotation * EDGE;
        self.lies = [self.belt, self.way, self.edge];
    }

    /// How far its end is from the belt.
    fn long(&self, (blade, filled): (f32, bool)) -> f32 {
        match (self.scabbard, filled) {
            (true, _) => blade + CHAPE - HANDLE,
            (_, true) => blade - HANDLE,
            _ => LOOP,
        }
    }

    /// It goes on by one step. `sword` is how far the point of one would be
    /// from the middle of its handle, and whether one is in it.
    pub fn swing(
        &mut self,
        (walk, frame): (&Walk, &Frame),
        from: Vec3,
        sword: (f32, bool),
        floor: &Footing,
        dt: f32,
    ) {
        let waist = frame.joint(WAIST);
        let belt = waist.point(from);
        if dt <= 0. || belt.distance(self.belt) > JUMP {
            return self.rest(frame, from, sword);
        }
        let long = self.long(sword);
        let speed = (belt - self.belt) / dt;
        let push = self.speed.map_or(Vec3::ZERO, |before| before - speed);
        let push = push.clamp_length_max(SHOVE * dt) / DEEP;
        let still = resting(waist, frame, hangs(from.z, long));
        let pull = BACK * (still - self.way) - SLOWER * self.rate;
        let rate = self.rate + pull * dt + push;
        let way = clear(walk, frame, belt, (self.way + rate * dt).normalize(), long);
        let end = belt + long * way;
        let sunk = floor.ground_height(end.truncate()) + THICK - end.z;
        let way = (way + Vec3::Z * (sunk.max(0.) / long)).normalize();
        self.rate = (way - self.way) / dt;
        (self.way, self.speed) = (way, Some(speed));
        self.fix(waist, from);
    }

    /// It lies like this as far as the share says, because the blade is in it
    /// or the left hand holds it.
    pub fn follow(&mut self, held: [Vec3; 3], share: f32) {
        self.lies = std::array::from_fn(|i| self.lies[i].lerp(held[i], share));
    }

    /// Its place at the belt while this edge is where the hand turns it. On
    /// its edge it needs more room, and the hand lifts it off the belt.
    pub fn held(&self, waist: Rigid, edge: Vec3) -> Vec3 {
        let out = waist.rotation * self.from.with_z(0.).normalize();
        let deep = BROAD * edge.normalize().dot(out).abs() - BEFORE;
        self.belt + deep.max(0.) * out
    }

    /// Where a sword is that is wholly in it.
    pub fn place(&self) -> Rigid {
        let [at, way, edge] = self.lies;
        through(at, way.normalize(), edge)
    }

    /// The belt has it somewhere else since the last step.
    pub fn moved(&self, from: Vec3) -> bool {
        self.from != from
    }
}

/// Which way it hangs in this pose while nothing moves it.
fn resting(waist: Rigid, frame: &Frame, hangs: Vec3) -> Vec3 {
    let upright = frame.facing.unwrap_or(Quat::IDENTITY);
    (waist.rotation * hangs + upright * hangs).normalize()
}

/// His left leg holds it off.
fn clear(walk: &Walk, frame: &Frame, belt: Vec3, mut way: Vec3, long: f32) -> Vec3 {
    let joints = std::array::from_fn(|i| frame.joint(i));
    for rod in &walk.obstacles(&joints)[2..4] {
        let [own, his] = nearest([belt, belt + long * way], rod.ends);
        let short = rod.radius + THICK - own.distance(his);
        let arm = own.distance(belt);
        if short > 0. && arm > 0.05 {
            way = (way + (own - his).normalize_or_zero() * (short / arm)).normalize();
        }
    }
    way
}

/// It stays outside his left leg when he lifts that into the stirrup. This is
/// how far it has to go to the left for that, and no further.
fn outside(walk: &Walk, frame: &Frame, belt: Vec3, way: Vec3, long: f32) -> f32 {
    const STEP: f32 = 0.1;
    let joints = std::array::from_fn(|i| frame.joint(i));
    let legs = &walk.obstacles(&joints)[2..4];
    let left = frame.joint(WAIST).rotation * Vec3::X;
    let free = |far: f32| {
        let end = belt + long * (way + far * left).normalize();
        legs.iter().all(|rod| {
            let [own, his] = nearest([belt, end], rod.ends);
            own.distance(his) >= rod.radius + THICK || own.distance(belt) <= 0.05
        })
    };
    let all = (0..20).map(|i| i as f32 * STEP);
    let Some(mut near) = all.rev().find(|far| !free(*far)) else {
        return 0.;
    };
    let mut far = near + STEP;
    for _ in 0..6 {
        let half = 0.5 * (near + far);
        *(if free(half) { &mut far } else { &mut near }) = half;
    }
    far
}

impl Duel {
    /// A horse has the player on its back or sets him down. That does not
    /// swing what is at his side.
    pub(crate) fn carried(&mut self) {
        if let Some(hang) = &mut self.fighters[0].hang {
            hang.stills();
        }
    }

    /// Where on him the belt has what lies like this, as his waist sees both.
    pub(crate) fn belt_of(sheath: Rigid) -> Vec3 {
        sheath.point(HANDLE * Vec3::Z)
    }

    /// The player sits on a horse in this pose. What is at his side hangs this
    /// way, as far as the share says, and as he stood otherwise.
    pub(crate) fn astride(
        &mut self,
        shown: &mut Moment,
        frame: &Frame,
        (way, share): (Vec3, f32),
        dt: f32,
    ) {
        let girt = self.girt();
        let man = &mut self.fighters[0];
        let Some(hang) = man.hang.as_mut().filter(|_| share > 0.) else {
            return;
        };
        let waist = frame.joint(WAIST);
        let stood = waist.then(shown.sheath);
        let belt = waist.undo().point(stood.point(HANDLE * Vec3::Z));
        let belt = waist.point(Quat::from_rotation_z(SLIDES * share) * belt);
        // Its weight keeps it down however far he leans.
        let way = hang.way.lerp(way, share).normalize();
        let long = hang.long((man.sword.make.steel[1], girt));
        let far = outside(&man.walk, frame, belt, way, long);
        hang.pushed += (far - hang.pushed) * (1. - (-GIVES * dt).exp());
        let left = waist.rotation * Vec3::X;
        let way = (way + hang.pushed * left).normalize();
        let place = through(belt, way, stood.rotation * Vec3::X);
        shown.sheath = waist.undo().then(place);
        if girt {
            shown.swords[0] = place;
        }
    }
}

impl Fighter {
    /// The outermost of the belts that he has on carries the sword.
    pub(super) fn fasten(&mut self, dress: u32) {
        let far = |at: &Vec3| at.truncate().length();
        let on = self.straps.iter().filter(|(item, _)| dress & item != 0);
        let outer = on.map(|it| it.1).max_by(|a, b| far(a).total_cmp(&far(b)));
        self.belt = outer.unwrap_or(belt(self.walk.stature));
    }

    /// Where the scabbard or the loop is, as his waist sees it.
    pub(super) fn sheath(&self) -> Rigid {
        let waist = self.last.as_ref().map(|frame| frame.joint(WAIST));
        let own = waist.zip(self.hang.as_ref());
        own.map_or(super::STOWED, |(waist, it)| waist.undo().then(it.place()))
    }
}
