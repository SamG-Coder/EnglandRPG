//! They take him along before everybody's eyes. His hands are tied behind his
//! back, and he goes ahead with whoever has taken him at his side until it gets
//! dark.
use super::*;
use crate::{
    parish::{Errand, Stand},
    people::{
        joint,
        work::{Grip, Hand, Trunk, part},
    },
    viewer::{living::doom::bonds, living::rest::free, player::Way},
};
use glam::Mat4;

/// Seconds until his hands are tied, once whoever takes him has spoken, and
/// for which he goes on before it gets dark.
const TIES: f32 = 2.6;
const GOES: f32 = 6.;
/// In that time they take his arms back, wind the cord round and let go of it,
/// each from when until when.
const ARMS: [f32; 2] = [0., 0.8];
const WINDS: [f32; 2] = [0.8, 2.1];
const LETS_GO: [f32; 2] = [2.2, 2.6];
/// Whoever ties him takes hold so long before that, and his hands go in and
/// out so far, in metres, so many times a second.
const HOLDS: f32 = 0.35;
const PULLS: [f32; 2] = [0.045, 1.6];
/// How far the elbows are out, and how deep he bends for it at most.
const ELBOW: Vec3 = Vec3::new(-0.7, 0.12, -1.);
const BENDS: f32 = 0.6;
/// So far he goes at most, in metres, and what has to be free before him.
const FAR: f32 = 8.;
const FREE: f32 = 2.5;
/// Where the other one goes: beside him and a little behind, in metres.
const BESIDE: [f32; 2] = [0.72, 0.35];
/// Where he stands to tie him, to one side and behind, so that one can see it
/// past his back, and how fast he goes, in metres a second.
const TIES_AT: [f32; 2] = [0.46, 0.36];
/// Where tied hands are, behind the middle of him.
const HANDS: f32 = 0.16;
/// Whoever stands before him goes round him, so far away from him.
const ROUND: f32 = 1.;
/// From farther away nobody ties anything. Whoever is on his way there is
/// waited for so many seconds.
const REACH: f32 = 0.72;
const COMES: f32 = 5.;
const PACE: f32 = 1.2;
/// How far to the side the way may lead, in eighths of a half turn.
const TURNS: [f32; 15] = [
    0., 1., -1., 2., -2., 3., -3., 4., -4., 5., -5., 6., -6., 7., -7.,
];

/// He is on his way.
struct Road {
    by: String,
    /// Where he goes, and whether his hands are tied.
    to: Vec2,
    bound: bool,
    /// Seconds since they have him, and until somebody has said so.
    age: f32,
    said: f32,
    /// How long he has waited for whoever ties him, who is there or not.
    waited: f32,
    there: bool,
}

#[derive(Default)]
pub(super) struct Escort {
    /// Of everybody in the picture, first his own.
    walks: Vec<Arc<Walk>>,
    road: Option<Road>,
    /// The cord and its knots.
    cord: [Vec<Mat4>; 2],
}

/// The place between both of his wrists.
fn middle(walk: &Walk, frame: &Frame) -> Vec3 {
    let wrist = walk.right_arm()[2];
    let [a, b] = [1., -1.].map(|side| wrist * Vec3::new(side, 1., 1.));
    let at = |i: usize, p: Vec3| frame.joint(joint::limb(i) + joint::FOREARM).point(p);
    0.5 * (at(0, a) + at(1, b))
}

/// The way from here that leads him nearest to that point, as far as nothing
/// stands on it.
fn leads(floor: &Footing, eye: Vec3, goal: Vec2) -> Option<Vec2> {
    let from = eye.truncate();
    let way = (goal - from).normalize_or(Vec2::Y);
    let far = goal.distance(from).clamp(FREE, FAR);
    let along = |far: f32| {
        let end = move |k: &f32| {
            from + far * Vec2::from_angle(k * std::f32::consts::FRAC_PI_8).rotate(way)
        };
        TURNS.iter().map(end)
    };
    (along(far).chain(along(FREE))).find(|to| free(floor, eye.z, [from, *to]))
}

/// The other one ties his wrists and winds the cord round them with both hands.
/// He stands with his `front` to them.
fn hands(front: Vec2, wrists: Vec3, share: f32, age: f32) -> [Option<Hand>; 2] {
    let left = front.perp().extend(0.);
    let [far, often] = PULLS;
    [-1., 1.].map(|side| {
        let turn = std::f32::consts::TAU * often * age;
        let out = 0.05 + far * (1. + (turn).sin());
        let up = 0.5 * far * side * turn.cos();
        Some(Hand {
            at: wrists + side * out * left + up * Vec3::Z,
            along: Vec3::Z,
            palm: -side * left,
            elbow: ELBOW,
            grip: Grip::Full,
            share,
        })
    })
}

impl Escort {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>) {
        *self = Self {
            walks,
            ..Self::default()
        };
    }

    /// Nobody leads him any more, whatever has come of it.
    pub fn anew(&mut self) {
        let walks = std::mem::take(&mut self.walks);
        self.settle(walks);
    }

    /// This man has taken him and leads him there. Returns the seconds until it
    /// gets dark. Whoever cannot walk is only taken away.
    pub fn begins(&mut self, by: &str, goal: Vec2, bound: bool, said: f32, now: &Now) -> f32 {
        let lies = now.bout.as_ref().is_some_and(|bout| bout.duel.down());
        let wet = now.floor.depth(now.view.eye.truncate()) > 0.;
        let walks = !lies && !wet && now.parish.mounted.is_none();
        let to = leads(now.floor, now.view.eye, goal).filter(|_| walks);
        self.road = to.map(|to| Road {
            by: by.into(),
            to,
            bound,
            age: 0.,
            said,
            waited: 0.,
            there: !bound,
        });
        said + if self.road.is_some() { TIES + GOES } else { 0. }
    }

    /// One picture of it.
    pub fn goes_on(&mut self, now: &mut Now, frames: &mut [Frame]) {
        self.cord = Default::default();
        let Some(road) = &mut self.road else {
            return;
        };
        if road.age < road.said || road.there {
            road.age += now.dt;
        } else {
            road.waited += now.dt;
        }
        let other = now.cast.iter().position(|who| *who == road.by);
        let far = other.and_then(|i| frames.get(i));
        let far = far.map(|it| it.root.truncate().distance(now.view.eye.truncate()));
        let near = far.is_none_or(|far| far < REACH);
        road.there |= near || road.waited > COMES;
        let (him, sets_off) = (now.view.eye.truncate(), road.said + TIES);
        let front = frames.first().and_then(|frame| frame.facing);
        let front = front.map_or(Vec2::Y, |it| (it * Vec3::NEG_Y).truncate());
        let front = front.normalize_or(Vec2::Y);
        let [beside, behind] = TIES_AT;
        let spot = |side: f32| him + side * beside * front.perp() - behind * front;
        let open = |to: &Vec2| free(now.floor, now.view.eye.z, [him, *to]);
        let from = other.and_then(|i| frames.get(i));
        let from = from.map_or(Vec2::ZERO, |it| it.root.truncate() - him);
        // On the side where he is already.
        let side = if front.perp().dot(from) < 0. { -1. } else { 1. };
        let side = [side, -side].into_iter().find(|side| open(&spot(*side)));
        let mut to = side.map_or(him - front * beside.hypot(behind), spot);
        let faces = (him - HANDS * front - to).normalize_or(front);
        if !road.there && front.dot(from) > 0. {
            to = him + side.unwrap_or(1.) * ROUND * front.perp() - 0.2 * front;
        }
        let errand = if road.age < sets_off {
            Errand {
                to: to.into(),
                near: 0.,
                pace: PACE,
                post: Some(Stand {
                    faces: faces.into(),
                    looks: (him.extend(now.view.eye.z - 0.6)).into(),
                    busy: true,
                    touches: true,
                    sits: false,
                }),
            }
        } else {
            let way = (road.to - him).normalize_or(Vec2::Y);
            let [side, behind] = BESIDE;
            let to = road.to + side * way.perp() - behind * way;
            let ahead = road.to + 3. * way;
            Errand {
                to: to.into(),
                near: 0.,
                pace: PACE,
                post: Some(Stand {
                    faces: way.into(),
                    looks: ahead.extend(now.view.eye.z).into(),
                    busy: true,
                    touches: true,
                    sits: false,
                }),
            }
        };
        now.parish.errands.insert(road.by.clone(), errand);
        let (Some(walk), Some(frame), true) = (self.walks.first(), frames.first_mut(), road.bound)
        else {
            return;
        };
        let since = road.age - road.said;
        walk.tie(frame, part(ARMS[0], ARMS[1], since));
        // The cord goes round piece by piece, and the knots come last.
        let wound = ((since - WINDS[0]) / (WINDS[1] - WINDS[0])).clamp(0., 1.);
        if wound > 0. {
            self.cord = bonds(walk, frame);
            let [cord, knots] = &mut self.cord;
            cord.truncate((wound * cord.len() as f32).ceil() as usize);
            knots.truncate(if wound < 1. { 0 } else { knots.len() });
        }
        let share = part(-HOLDS, 0.1, since) * (1. - part(LETS_GO[0], LETS_GO[1], since));
        if share > 0.
            && let Some(i) = other
            && let (Some(his), Some(other)) = (self.walks.get(i), frames.get(i))
        {
            let wrists = middle(walk, &frames[0]);
            let front = other
                .facing
                .map_or(front, |it| (it * Vec3::NEG_Y).truncate());
            let hands = hands(front, wrists, if near { share } else { 0. }, road.age);
            let trunk = Trunk {
                most: BENDS,
                ..Trunk::default()
            };
            his.work(&mut frames[i], trunk, hands);
        }
    }

    /// Whoever ties him is not there yet, and it gets dark later by that.
    pub fn waits(&self) -> bool {
        (self.road.as_ref()).is_some_and(|it| it.age >= it.said && !it.there)
    }

    /// Where he goes by himself.
    pub fn way(&self) -> Option<Way> {
        let road = self.road.as_ref()?;
        (road.age >= road.said + TIES).then_some(Way {
            to: road.to,
            front: None,
        })
    }

    /// It is dark, and nobody sees how it goes on.
    pub fn ends(&mut self, now: &mut Now) {
        if let Some(road) = self.road.take() {
            now.parish.errands.remove(&road.by);
        }
        self.cord = Default::default();
    }

    pub fn show(&self, objects: &mut Objects) {
        for (name, all) in ["cord", "cord-knot"].into_iter().zip(&self.cord) {
            for (k, at) in all.iter().enumerate() {
                objects.put(name, ("led", k as u64), *at);
            }
        }
    }
}
