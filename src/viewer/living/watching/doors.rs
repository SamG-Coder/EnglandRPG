//! Doors that are shut at night. In the model they stand open. While he is on
//! the watch they hang shut in their frames from the time when nobody can see
//! it. Whoever lives there pushes his own open, and it falls to behind him.
//! The watchman pushes against it, and it shakes behind its bar.
use super::*;
use crate::{footing::Obstacle, motion::Kind, scene::LEAVES};
use std::f32::consts::{FRAC_PI_2, TAU};

/// The leaf of a house is so long, hangs so far from the edge of the opening
/// and so far behind the outer face of the wall, in metres.
const LEAF: f32 = 1.139;
const EDGE: f32 = 0.05;
const DEEP: f32 = 0.307;
/// Openings in south walls, this wide.
const WIDE: f32 = 1.10;
/// The outer face of its planks is so far before the line through its hinges.
const FACE: f32 = 0.028;
/// The watchman stands so far before the wall, and so high above the ground
/// his hand is on the door, beside the middle of it.
const BEFORE: f32 = 0.22;
const HIGH: f32 = 1.38;
const ASIDE: f32 = 0.15;
/// He stands so far to the right of the middle, and leans his staff so far
/// beside the opening against the wall. Its foot is so far before that.
const RIGHT: f32 = 0.10;
const LEANS: f32 = 0.09;
const FOOT: f32 = 0.22;
/// How far a leaf swings, in radians, and how fast it opens and falls to, in
/// radians a second.
const OPEN: f32 = 1.5;
const OPENS: f32 = 2.6;
const FALLS_TO: f32 = 1.5;
/// Metres from the doorway at which it opens for whoever lives there, and at
/// which nobody else is near.
const COMES: f32 = 1.5;
const ALONE: f32 = 2.;
/// A leaf is in the way of the player only so near to him.
const SOLID: f32 = 4.;
/// How far it gives when he pushes, how fast it shakes and for how long, in
/// radians, times a second, and seconds.
const GIVES: f32 = 0.0075;
const SHAKES: f32 = 11.;
const STILLS: f32 = 0.16;

/// A door in the south wall of a house: the right side of the opening, and the
/// outer face of the wall.
struct Place {
    right: f32,
    wall: f32,
}

const fn house(right: f32, wall: f32) -> Place {
    Place { right, wall }
}

/// In the order of `scene::LEAVES`.
const PLACES: [Place; LEAVES.len()] = [house(-10.55, -7.), house(-6.80, 13.), house(-7.20, 33.)];

impl Place {
    /// The hinge on which it hangs when it is shut.
    fn hinge(&self) -> Vec2 {
        Vec2::new(self.right - WIDE - 0.025, self.wall + DEEP)
    }

    fn middle(&self) -> Vec2 {
        Vec2::new(self.right - 0.5 * WIDE, self.wall + DEEP)
    }

    /// Where the watchman stands.
    fn stand(&self) -> Vec2 {
        Vec2::new(self.right - 0.5 * WIDE + RIGHT, self.wall - BEFORE)
    }

    /// Where it is when it has swung so far inwards from the frame. From where
    /// it stands open in the model it goes to the other side of the opening.
    fn turned(&self, angle: f32) -> Mat4 {
        let about = |at: Vec2, angle: f32| {
            Mat4::from_translation(at.extend(0.))
                * Mat4::from_rotation_z(angle)
                * Mat4::from_translation(-at.extend(0.))
        };
        let there = Vec2::new(self.right + EDGE, self.wall + DEEP);
        let goes = Mat4::from_translation((self.hinge() - there).extend(0.));
        about(self.hinge(), angle) * goes * about(there, -FRAC_PI_2)
    }
}

#[derive(Clone, Default)]
struct Leaf {
    part: Option<usize>,
    /// It hangs in its frame and has swung so far.
    shut: Option<f32>,
    /// Since when it shakes, in seconds.
    shakes: Option<f32>,
}

#[derive(Default)]
pub(super) struct Doors {
    all: [Leaf; LEAVES.len()],
    /// The place of the nearest one among what is in the way of the player.
    slot: Option<usize>,
}

/// Out of the way of everybody.
const NOWHERE: Obstacle = Obstacle {
    centre: Vec2::splat(f32::MAX),
    along: Vec2::X,
    half: Vec2::ZERO,
};

impl Doors {
    /// A shut door keeps the player out.
    pub fn settle(&mut self, floor: &mut Footing) {
        self.slot = Some(floor.moving.len());
        floor.moving.push(NOWHERE);
    }

    /// Only those whose parts can move.
    pub fn hang(&mut self, scene: &Scene) {
        self.all = LEAVES.map(|name| {
            let mut parts = scene.parts.iter();
            let part = parts.position(|it| it.name == name && it.kind == Kind::Interactive);
            Leaf {
                part,
                ..Leaf::default()
            }
        });
    }

    #[cfg(test)]
    pub fn all_there(&mut self) {
        for (i, leaf) in self.all.iter_mut().enumerate() {
            leaf.part = Some(i);
        }
    }

    /// Where he stands before this door, and which way he looks.
    pub fn stand(i: usize) -> [Vec2; 2] {
        [PLACES[i].stand(), Vec2::Y]
    }

    /// The place for his hand on this door.
    pub fn hand(i: usize, floor: &Footing) -> Vec3 {
        let place = &PLACES[i];
        let feet = floor.ground_height(place.stand());
        (place.middle() + Vec2::new(ASIDE, -FACE)).extend(feet + HIGH)
    }

    /// The staff against the wall beside this door: its foot, and a point
    /// high above that.
    pub fn leans(i: usize, floor: &Footing) -> [Vec3; 2] {
        let place = &PLACES[i];
        let foot = Vec2::new(place.right + LEANS, place.wall - FOOT);
        let foot = foot.extend(floor.ground_height(foot));
        let top = Vec2::new(place.right + LEANS + 0.02, place.wall - 0.02);
        [foot, top.extend(foot.z + staff::HIGH + staff::ABOVE)]
    }

    /// Whether any of them can be shut.
    pub fn can_move(&self) -> bool {
        self.all.iter().any(|leaf| leaf.part.is_some())
    }

    /// The shut doors that he could try, each with its middle.
    pub fn shut(&self) -> impl Iterator<Item = (usize, Vec2)> {
        let shut = |leaf: &Leaf| leaf.shut.is_some_and(|angle| angle < 0.02);
        let all = self.all.iter().enumerate();
        all.filter(move |(_, leaf)| shut(leaf))
            .map(|(i, _)| (i, PLACES[i].middle()))
    }

    /// He pushes against it.
    pub fn shake(&mut self, i: usize) {
        self.all[i].shakes = Some(0.);
    }

    /// They are shut while he goes round with the lantern. `others` is where
    /// everybody else is.
    pub fn advance(&mut self, now: &mut Now, others: &[Vec2]) {
        let (eye, out) = (now.view.eye.truncate(), now.parish.beat.out);
        for (leaf, place) in self.all.iter_mut().zip(&PLACES) {
            if leaf.part.is_none() {
                continue;
            }
            let middle = place.middle();
            let near = |far: f32| others.iter().any(|at| at.distance(middle) < far);
            let unseen = now.passed > 180. || eye.distance(middle) > 25.;
            if out && leaf.shut.is_none() && unseen && !near(ALONE) {
                leaf.shut = Some(0.);
            } else if !out && unseen {
                leaf.shut = None;
            }
            if let Some(angle) = &mut leaf.shut {
                let his = !out && eye.distance(middle) < COMES;
                *angle = if near(COMES) || his {
                    (*angle + OPENS * now.dt).min(OPEN)
                } else {
                    (*angle - FALLS_TO * now.dt).max(0.)
                };
            }
            leaf.shakes = leaf.shakes.map(|age| age + now.dt).filter(|age| *age < 1.);
        }
        let near = self.shut().find(|(_, at)| at.distance(eye) < SOLID);
        let solid = near.map_or(NOWHERE, |(_, centre)| Obstacle {
            centre,
            along: Vec2::X,
            half: Vec2::new(0.5 * LEAF, 0.04),
        });
        if let Some(slot) = self.slot {
            now.floor.moving[slot] = solid;
        }
    }

    pub fn show(&self, pose: &mut Pose) {
        for (leaf, place) in self.all.iter().zip(&PLACES) {
            let Some(angle) = leaf.shut else {
                continue;
            };
            let shakes = leaf.shakes.map_or(0., |age| {
                GIVES * (-age / STILLS).exp() * (TAU * SHAKES * age).sin().abs()
            });
            if let Some(part) = leaf.part {
                pose.transforms[part] = place.turned(angle + shakes);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_shut_leaf_fills_the_opening_and_an_open_one_leaves_it_free() {
        for place in &PLACES {
            let [right, wall] = [place.right, place.wall];
            // The two ends of the leaf in the model, on the line of its hinges.
            let ends = [0., LEAF].map(|far| Vec3::new(right + EDGE, wall + DEEP + far, 1.));
            let at = |angle: f32| ends.map(|end| place.turned(angle).transform_point3(end));
            let [from, to] = at(0.);
            assert!((from.x - (right - WIDE - 0.025)).abs() < 1e-3, "{from}");
            assert!(to.x > right && to.x < right + 0.03 && (to.y - from.y).abs() < 1e-3);
            let [from, to] = at(OPEN);
            assert!(to.y - from.y > 1.1 && to.x - from.x < 0.1, "{from} {to}");
            // The planks look out of the house.
            let out = place.turned(0.).transform_vector3(Vec3::X);
            assert!(out.y < -0.999);
            assert!((0.5..0.6).contains(&(place.middle().y - place.stand().y)));
        }
    }
}
