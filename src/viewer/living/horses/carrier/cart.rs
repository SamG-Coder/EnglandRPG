//! The carrier's cart under way. The horse goes along the road and draws the
//! axle behind him, so the cart cuts the bends a little, as every cart does.
//! Both wheels lie on the ground at any moment, the shafts hang at the saddle
//! of the horse, and what the road does to them tilts everything that sits on
//! the cart. tools/highlands/carrier.py makes the models.
use super::*;
use crate::people::work::Grip;
use glam::{EulerRot, Mat4, Quat};

/// The models. Their X looks to the horse, and their zero lies on the road below
/// the axle, but that of a wheel in its nave.
pub(super) const BODY: &str = "cart";
pub(super) const WHEEL: &str = "cart-wheel";
pub(super) const LOAD: &str = "cart-load";
pub(super) const HARNESS: &str = "cart-harness";
/// Between the two wheels, and from the middle of one to its rim.
const TRACK: f32 = 1.46;
const RADIUS: f32 = 0.70;
/// From the axle to where the shafts hang at the saddle, and how high they are
/// there on a level road.
const LONG: f32 = 2.75;
const HANGS: f32 = 0.90;
/// How far that is before the middle between the hooves of the horse, and how
/// high the straps have it there.
const SADDLE: f32 = 0.15;
const STRAPS: f32 = 0.945;
/// From the axle to the middle of the horse.
pub(super) const HITCH: f32 = LONG - SADDLE;
/// A wheel goes over whatever is shorter than a part of it. It feels the road so
/// far before and behind its middle.
const FEELS: [f32; 5] = [-0.24, -0.12, 0., 0.12, 0.24];
/// The seconds in which the cart follows a jolt.
const SOFT: f32 = 0.05;
const RATE: f32 = 240.;
/// How somebody on the front board goes with it: how hard he is drawn back to
/// the upright, how it comes to rest, and how much of a slope he goes along
/// with.
const BACK: f32 = 42.;
const SLOWER: f32 = 6.5;
const WITH: f32 = 0.4;
/// How deep the axle falls when a wheel comes off, how far that one stands
/// outwards then and how it leans, in radians.
const DROPS: f32 = 0.34;
const OUT: f32 = 0.24;
const LEANS: f32 = 0.30;
/// Half of what it covers on the ground: about the wheels, and before them.
const BOXES: [[f32; 3]; 2] = [[0., 0.76, 0.98], [1.22, 0.50, 0.60]];

#[derive(Clone, Copy, Debug, Default)]
struct Tilt {
    /// The road below the axle, how far the front is up and the left side down.
    high: f32,
    nose: f32,
    side: f32,
}

pub(super) struct Cart {
    /// On the road below the middle of the axle, and where it looks.
    at: Vec2,
    way: Vec2,
    tilt: Tilt,
    /// How far each wheel has turned, the left one first, in radians.
    turned: [f32; 2],
    lean: Vec2,
    rate: Vec2,
    before: [f32; 2],
    left_over: f32,
    /// How far the right wheel is off its axle, up to one.
    pub off: f32,
}

/// The road as a wheel meets it.
fn meets(at: Vec2, way: Vec2, ground: &impl Fn(Vec2) -> f32) -> f32 {
    let low = |by: f32| (RADIUS * RADIUS - by * by).sqrt() - RADIUS;
    let all = FEELS.map(|by| ground(at + by * way) + low(by));
    all.into_iter().fold(f32::MIN, f32::max)
}

impl Cart {
    /// It stands behind that horse, and looks the same way.
    pub fn behind(horse: Vec2, way: Vec2, ground: impl Fn(Vec2) -> f32) -> Self {
        let mut it = Self {
            at: horse - HITCH * way,
            way,
            tilt: Tilt::default(),
            turned: [0.4, 1.9],
            lean: Vec2::ZERO,
            rate: Vec2::ZERO,
            before: [0.; 2],
            left_over: 0.,
            off: 0.,
        };
        it.tilt = it.lies(horse.extend(ground(horse)), &ground);
        it.before = [it.tilt.nose, it.tilt.side];
        it
    }

    pub fn way(&self) -> Vec2 {
        self.way
    }

    /// It goes on in a place whose measures lie so far from these.
    pub fn shift(&mut self, by: Vec3) {
        self.at += by.truncate();
        self.tilt.high += by.z;
    }

    /// How the road has it here.
    fn lies(&self, horse: Vec3, ground: &impl Fn(Vec2) -> f32) -> Tilt {
        let left = self.way.perp();
        let [a, b] =
            [1., -1.].map(|side| meets(self.at + side * 0.5 * TRACK * left, self.way, ground));
        let b = b - DROPS * self.off;
        let high = 0.5 * (a + b);
        Tilt {
            high,
            nose: ((horse.z + STRAPS - HANGS - high) / LONG).atan(),
            side: ((b - a) / TRACK).atan(),
        }
    }

    /// The horse is here now, so many seconds later.
    pub fn follows(&mut self, horse: Vec3, looks: Vec2, ground: impl Fn(Vec2) -> f32, dt: f32) {
        let hook = horse.truncate() + SADDLE * looks;
        let (was, before) = (self.at, self.way);
        self.way = (hook - self.at).normalize_or(self.way);
        self.at = hook - LONG * self.way;
        let went = (self.at - was).dot(self.way);
        let round = before.perp_dot(self.way).atan2(before.dot(self.way));
        for (turned, side) in self.turned.iter_mut().zip([1., -1.]) {
            // On the outside of a bend a wheel goes farther.
            let far = went - side * round * 0.5 * TRACK;
            *turned = (*turned + far / RADIUS).rem_euclid(std::f32::consts::TAU);
        }
        let goal = self.lies(horse, &ground);
        let share = 1. - (-dt / SOFT).exp();
        let tilt = &mut self.tilt;
        tilt.high += (goal.high - tilt.high) * share;
        tilt.nose += (goal.nose - tilt.nose) * share;
        tilt.side += (goal.side - tilt.side) * share;
        self.sways(dt);
    }

    /// Whoever sits up there stays behind a jolt, and swings back.
    fn sways(&mut self, dt: f32) {
        self.left_over += dt;
        let steps = (self.left_over * RATE).floor();
        self.left_over -= steps / RATE;
        let now = [self.tilt.nose, self.tilt.side];
        let first = self.before;
        self.before = now;
        for k in 1..=steps as u32 {
            let t = k as f32 / steps;
            let [nose, side] = [0, 1].map(|i| first[i] + (now[i] - first[i]) * t);
            // The front goes up, and he goes back with it a little.
            let goal = WITH * Vec2::new(-nose, side);
            self.rate += (BACK * (goal - self.lean) - SLOWER * self.rate) / RATE;
            self.lean += self.rate / RATE;
        }
    }

    pub fn lean(&self) -> Lean {
        Lean {
            ahead: self.lean.x,
            left: self.lean.y,
        }
    }

    /// From the measures of the model into the world.
    pub fn pose(&self) -> Mat4 {
        self.turns() * Mat4::from_translation(-RADIUS * Vec3::Z)
    }

    /// The axle, turned as it lies.
    fn turns(&self) -> Mat4 {
        let Tilt { high, nose, side } = self.tilt;
        let turn = Quat::from_euler(EulerRot::ZYX, self.way.to_angle(), -nose, -side);
        Mat4::from_rotation_translation(turn, self.at.extend(high + RADIUS))
    }

    /// The left wheel and the right one, whose nave looks outwards.
    pub fn wheels(&self) -> [Mat4; 2] {
        let axle = self.turns();
        [(0, 1.), (1, -1.)].map(|(i, side)| {
            let off = if i == 1 { self.off } else { 0. };
            let place = Vec3::Y * (side * (0.5 * TRACK + OUT * off));
            // It stands on the road and leans to the cart while it is off.
            let up = Vec3::Z * (0.5 * DROPS * off);
            let place = Mat4::from_translation(place + up) * Mat4::from_rotation_x(-LEANS * off);
            let out = if side < 0. { std::f32::consts::PI } else { 0. };
            axle * place * Mat4::from_rotation_z(out) * Mat4::from_rotation_y(side * self.turned[i])
        })
    }

    /// What nobody can walk through.
    pub fn solids(&self) -> [Obstacle; 2] {
        BOXES.map(|[ahead, long, wide]| Obstacle {
            centre: self.at + ahead * self.way,
            along: self.way,
            half: Vec2::new(long, wide),
        })
    }

    /// One of the two places on the front board, on the left side or on the
    /// right one, and the way up to it.
    pub fn perch(&self, left: bool, ground: impl Fn(Vec2) -> f32) -> Perch {
        let s = if left { 1. } else { -1. };
        let pose = self.pose();
        let at = |x: f32, y: f32, z: f32| pose.transform_point3(Vec3::new(x, s * y, z));
        let from = self.at + 1.40 * self.way + s * 1.12 * self.way.perp();
        // He holds the last two staves of the side. The hand farther back is the
        // left one of whoever climbs up from the right.
        let stave = |x: f32| {
            let [low, high] = [at(x, 0.54, 0.80), at(x, 0.67, 1.50)];
            [low.lerp(high, 0.62), (high - low).normalize()]
        };
        let [back, front] = [1.08, 1.32].map(stave);
        Perch {
            from: from.extend(ground(from)),
            faces: -s * self.way.perp(),
            step: at(1.36, 0.71, 0.42),
            board: at(1.60, 0.33, 0.812),
            seat: at(1.215, 0.33, 1.292),
            ahead: self.way,
            edge: 0.15,
            holds: if left { [back, front] } else { [front, back] },
            grip: Grip::Shaft,
        }
    }

    /// The front edge of the seat beside somebody on the right, for his right
    /// hand, and which way it runs.
    pub fn edge(&self) -> [Vec3; 2] {
        let pose = self.pose();
        [
            pose.transform_point3(Vec3::new(1.335, -0.575, 1.268)),
            pose.transform_vector3(Vec3::Y).normalize(),
        ]
    }

    /// Where the fists of somebody on the left are with the reins in them, the
    /// right one first.
    pub fn fists(&self) -> [Vec3; 2] {
        let pose = self.pose();
        [0.22, 0.44].map(|y| pose.transform_point3(Vec3::new(1.60, y, 1.545)))
    }

    /// How a sword lies on the packs behind him, the hilt to the front.
    pub fn sword(&self) -> Rigid {
        let pose = self.pose();
        let [hilt, point] = [Vec3::new(0.93, -0.33, 1.292), Vec3::new(-0.1, -0.24, 1.288)]
            .map(|at| pose.transform_point3(at));
        let blade = (point - hilt).normalize();
        let edge = blade.cross(Vec3::Z).normalize();
        let turn = glam::Mat3::from_cols(edge, blade.cross(edge), blade);
        Rigid {
            rotation: Quat::from_mat3(&turn),
            offset: hilt,
        }
    }

    /// A place at its left side or at its right one: so far before the axle, so
    /// far out and so high.
    pub fn side(&self, left: bool, ahead: f32, out: f32, high: f32) -> Vec3 {
        let s = if left { 1. } else { -1. };
        self.pose()
            .transform_point3(Vec3::new(ahead, s * out, high))
    }
}
