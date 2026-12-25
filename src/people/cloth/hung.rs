//! A garment that hangs from the wearer instead of following his skin.
//!
//! Every node carries its place in the fitted drape, so a standing man wears
//! exactly the fitted folds. Threads hold their length when pulled and fold
//! when pushed. Gravity acts on the difference between the present and the
//! fitted posture. The body, the arms and the ground hold the cloth off.
mod grid;
mod over;
mod pit;
#[cfg(test)]
mod tests;

use super::{
    Air, Bend, Correction, Frame, Pattern, Region, Rigid, STEP, Saddle, Walk, Weights, asset, bent,
    lanes::{Field, Lane, Points, Turns, WIDE, columns},
    live::saddle,
    skin::{Bones, Bound},
    weights,
};
use crate::people::{
    JOINTS,
    skeleton::{ARM, CHEST, FOREARM, HAND, PELVIS, limb},
};
use asset::{Hang, Place};
use glam::{Quat, Vec3, Vec4};
use grid::Grid;
use over::Over;

/// Rounds over all threads in one step of the clock.
const PASSES: usize = 6;
/// Steps that a garment takes to come to rest after a jump.
pub(super) const SETTLE: u32 = 36;
/// Steps before the first picture of one that goes on while the game runs. It
/// settles on him from there, so that no picture has to wait for it. After
/// eight steps the thighs of a running man still show through a shirt.
pub(super) const BEGIN: u32 = 16;
/// One node in so many looks for a nearer place on the body in each step.
const SEARCH: usize = 4;
const GRAVITY: f32 = 9.81;
/// Water carries nearly all of the weight of cloth, and takes so much of its
/// speed in a second.
const FLOATS: f32 = 0.1;
const THICK: f32 = 9.;
const FAR: f32 = 1.0e9;
/// Most speed of a node against its fitted place. An arm can swing half its
/// own width in one step and must not leave the sleeve.
const HASTE: f32 = 3.5;
/// The same as a distance, beside the free movement of the node.
const STRAY: f32 = 0.3;
/// His neck stands in the neckline. Cloth so near to the middle of the neck
/// goes no farther than the second number, and for every metre beyond it may
/// go so much farther. In metres.
const NECK: [f32; 3] = [0.13, 0.05, 0.7];
/// Skin and seams hold the cloth like friction, and a raised arm draws it
/// along. The pull to the fitted place grows no further from this distance
/// on: a start in metres and a share of the free movement.
const GRASP: [f32; 2] = [0.004, 0.5];
/// The same along the threads that run down a sleeve or the body. Cloth
/// slides that way with little resistance.
const EASE: [f32; 2] = [0.001, 0.2];
/// Cloth that has slid over the skin cuts the corners of a curve between its
/// nodes. Room for that as a share of the way, and the most in metres.
const SPARE: [f32; 2] = [0.14, 0.007];
/// Skin beside the nearest place curves out of the way from this distance on.
const BESIDE: f32 = 0.025;
/// Convex curvature of the skin in 1/m that a node takes into account.
const CURVE: f32 = 25.;
/// Most that skin beside the nearest place comes up over the plane there.
const HOLLOW: f32 = 0.015;
/// Only skin that faces nearly the same way does, not the other side of a bent
/// elbow. Least cosine between the two.
const ALIKE: f32 = 0.5;
/// Steepest that skin beside the nearest place goes back from the plane there.
const STEEP: f32 = 3.;
/// A place this far to the side of a node is no support for it.
const APART: f32 = 0.12;
/// A node this deep lies beyond the far side of a limb.
const BEYOND: f32 = 0.2;
/// A padded sleeve with its buttons and the lining of a mantle stand so far off
/// the bare arm, and the mantle can lag so far behind an arm that lifts it, in
/// metres.
const MANTLE: [f32; 2] = [0.034, 0.35];
/// A mantle that hangs less freely than this, in metres, lies under a hood.
const HOODED: f32 = 0.015;
/// From the wrist to the finger tips, as a share of the way to the palm.
const FINGERS: f32 = 2.3;
/// Speed that remains along a surface that the cloth touches.
const SLIP: f32 = 0.5;
/// The same on the leather of a saddle.
const STICKS: f32 = 0.2;
/// Share of its error that each thread around the garment gives up at once.
const SHARE: f32 = 0.42;
/// Least that a thread runs on in its own direction over the body, as a share
/// of its length. Cloth round a limb cannot turn over, because it would have
/// to pass through itself.
const ONWARD: f32 = 0.4;
/// Further that a thread can lean back which leans in a fitted fold already.
const BACK: f32 = 0.2;
/// Longer and shorter a diagonal can get before the threads lock.
const LEAN: [f32; 2] = [0.28, 0.40];
/// Most turn of a sleeve round its arm in radians.
const TWIST: f32 = 0.5;
/// Most the middle of a sleeve can move away from the middle of the arm.
const ASIDE: f32 = 0.05;
/// Limit of the last bending pass, which leaves no ripple between nodes.
const SMOOTH: f32 = 1. / 64.;
/// Most an arm pushes the body of the garment in one round.
const NUDGE: f32 = 0.01;
/// A sleeve node deeper than this in the body of the garment has crossed it.
const CROSSED: f32 = 0.015;
/// One place in so many on the legs is a scout for the whole skirt.
const SCOUT: usize = 7;
/// Share of the swing of a thigh in the skirt over it. The leg pushes the rest.
const SWING: f32 = 0.45;
/// The gores in its sides let a skirt open so much wider than it was fitted, from
/// so many metres below his waist on. Squatting he needs that for his hips and
/// thighs, and without it the hem creeps up over them.
const GORES: [f32; 2] = [0.45, 0.15];
/// Speed that remains along the body for a skirt on its way down again, and how
/// far above its fitted place it has to be for that, in metres.
const DROPS: [f32; 2] = [0.9, 0.03];

/// Places on the skin and the inner clothing that push the cloth away.
struct Body {
    rest: Field,
    out: Field,
    bound: Bound,
    /// Skin in the pits of his arms, while it goes as on a bare man.
    straight: Vec<pit::Straight>,
    bare: bool,
    /// The other way in which his skin can go, see `Hung::bare`.
    other: Bound,
    near: Vec<[u16; 8]>,
    /// Shoulder, trunk and the two arms.
    part: Vec<u8>,
    /// Parts that the body of the garment and each sleeve may not rest on.
    /// Skin at the armpit is one surface only while the arm is raised.
    barred: [[bool; 4]; 3],
    /// Convex curvature of the skin around each place, and its part again.
    round: Vec<f32>,
    tag: Vec<f32>,
    /// Some places all over the hips and legs, and where they are now. A leg
    /// can pass under a skirt faster than the skirt can follow over the skin.
    scouts: Vec<u32>,
    scout: Field,
    /// Point, curvature, direction and part at the last and the next pose and
    /// in this step.
    was: Vec<[f32; 8]>,
    now: Vec<[f32; 8]>,
    at: Vec<[f32; 8]>,
}

/// The eight places around one.
struct Around {
    near: [u16; WIDE],
    at: Points,
    out: Points,
    /// One where the garment may rest there.
    open: Lane,
}

impl Body {
    fn new(hang: &Hang, walk: &Walk) -> Self {
        let n = hang.places.len();
        let size = n.next_multiple_of(WIDE);
        let (own, straight) = pit::read(hang, walk);
        let mut body = Self {
            rest: Field::new(size),
            out: Field::new(size),
            bound: Bound::new(size),
            straight,
            bare: true,
            other: Bound::new(size),
            near: hang.places.iter().map(|p| p.near).collect(),
            part: hang
                .places
                .iter()
                .map(|p| match p.limb {
                    0 => 1,
                    1 => 2 + u8::from(p.point.x > 0.),
                    _ => 0,
                })
                .collect(),
            barred: [
                [false, false, true, true],
                [false, true, false, true],
                [false, true, true, false],
            ],
            round: hang
                .places
                .iter()
                .map(|p| {
                    let bend = p.near.map(|k| {
                        let d = hang.places[usize::from(k)].point - p.point;
                        -2. * d.dot(p.normal) / d.length_squared().max(1e-6)
                    });
                    bend.into_iter().fold(0., f32::max).min(CURVE)
                })
                .chain(std::iter::repeat_n(0., size - n))
                .collect(),
            tag: vec![0.; size],
            scouts: vec![],
            scout: Field::new(0),
            was: vec![[0.; 8]; size],
            now: vec![[0.; 8]; size],
            at: vec![[0.; 8]; size],
        };
        let lower = (0..n).filter(|&i| hang.places[i].kind != 0);
        body.scouts = lower.step_by(SCOUT).map(|i| i as u32).collect();
        body.scout = Field::new(body.scouts.len().next_multiple_of(WIDE));
        for i in body.scouts.len()..body.scout.x.len() {
            body.scout.set(i, Vec3::splat(FAR));
        }
        for (i, p) in hang.places.iter().enumerate() {
            body.rest.set(i, p.point);
            body.out.set(i, p.normal);
            let ([x, y, z], [a, b, c]) = (p.point.to_array(), p.normal.to_array());
            body.tag[i] = f32::from(body.part[i]);
            body.at[i] = [x, y, z, body.round[i], a, b, c, body.tag[i]];
            body.bound.set(i, own[i]);
            body.other.set(i, pit::plain(p, walk));
        }
        body
    }

    #[inline(always)]
    fn follow(&mut self, bones: &Bones, joints: &[Rigid], root: Vec3) {
        std::mem::swap(&mut self.was, &mut self.now);
        for i in (0..self.now.len()).step_by(WIDE) {
            let (turn, offset) = self.bound.blend(bones, i);
            let p = turn.rotate(self.rest.load(i)) + offset + Points::all(root);
            let n = turn.rotate(self.out.load(i));
            let [round, tag] = [&self.round, &self.tag].map(|v| Lane::load(v, i));
            let rows = [p.x, p.y, p.z, round, n.x, n.y, n.z, tag];
            for (to, row) in self.now[i..i + WIDE].iter_mut().zip(columns(rows)) {
                *to = row.0;
            }
        }
        for it in self.straight.iter().filter(|_| self.bare) {
            it.draw(self.rest.get(it.place()), joints, root, &mut self.now);
        }
    }

    #[inline(always)]
    fn advance(&mut self, t: f32) {
        for ((at, a), b) in self.at.iter_mut().zip(&self.was).zip(&self.now) {
            for k in 0..8 {
                at[k] = a[k] + (b[k] - a[k]) * t;
            }
        }
        for (i, &k) in self.scouts.iter().enumerate() {
            let at = &self.at[k as usize];
            self.scout.set(i, Vec3::new(at[0], at[1], at[2]));
        }
    }

    #[inline(always)]
    fn around(&self, place: u32, layer: usize) -> Around {
        let near = self.near[place as usize];
        let [x, y, z, _, a, b, c, part] = columns(near.map(|k| Lane(self.at[usize::from(k)])));
        let mut open = Lane::all(1.);
        for (k, _) in self.barred[layer].iter().enumerate().filter(|b| *b.1) {
            let other = part - Lane::all(k as f32);
            open = (other * other).below(Lane::all(0.25), Lane::all(0.), open);
        }
        Around {
            near,
            at: Points { x, y, z },
            out: Points { x: a, y: b, z: c },
            open,
        }
    }

    /// Another place on the hips and legs, if it is much nearer.
    #[inline(always)]
    fn wider(&self, p: Vec3, look: Vec3, from: u32) -> Option<(u32, Around)> {
        let at = Points::all(p);
        let mut least = Lane::all(FAR);
        let mut first = Lane::all(0.);
        for i in (0..self.scout.x.len()).step_by(WIDE) {
            let d = self.scout.load(i) - at;
            let d = d.dot(d);
            first = d.below(least, Lane::all(i as f32), first);
            least = least.min(d);
        }
        let mut best = (FAR, 0);
        for l in 0..WIDE {
            if least.0[l] < best.0 {
                best = (least.0[l], first.0[l] as usize + l);
            }
        }
        let &other = self.scouts.get(best.1)?;
        let distance = |k: u32| {
            let q = &self.at[k as usize];
            p.distance_squared(Vec3::new(q[0], q[1], q[2]))
        };
        let other = self.nearer(p, look, other, other, 0);
        (distance(other.0) < 0.8 * distance(from)).then_some(other)
    }

    /// Walk over the skin towards the nearest place. The cloth cannot jump
    /// to another limb this way.
    #[inline(always)]
    fn nearer(&self, p: Vec3, look: Vec3, from: u32, fitted: u32, layer: usize) -> (u32, Around) {
        // Only a sleeve knows on which side of its limb it lies.
        let least_facing = if layer == 0 { -FAR } else { 0. };
        let facing = |k: u32| {
            let q = &self.at[k as usize];
            q[4] * look.x + q[5] * look.y + q[6] * look.z
        };
        let closed = |k: u32| self.barred[layer][self.part[k as usize] as usize];
        let mut best = if closed(from) { fitted } else { from };
        // Go round the limb to the side that the cloth lies on.
        for _ in 0..4 {
            let now = facing(best);
            if now >= least_facing {
                break;
            }
            let near = self.near[best as usize].iter().map(|&k| u32::from(k));
            let Some(next) = near
                .filter(|&k| !closed(k) && facing(k) > now)
                .max_by(|&a, &b| facing(a).total_cmp(&facing(b)))
            else {
                break;
            };
            best = next;
        }
        let [x, y, z, ..] = self.at[best as usize];
        let mut least = p.distance_squared(Vec3::new(x, y, z));
        let (at, look, far) = (Points::all(p), Points::all(look), Lane::all(FAR));
        let mut around = self.around(best, layer);
        for _ in 0..3 {
            let start = best;
            let d = around.at - at;
            let d = around
                .out
                .dot(look)
                .below(Lane::all(least_facing), far, d.dot(d));
            let d = around.open.below(Lane::all(0.5), far, d);
            for (&k, d) in around.near.iter().zip(d.0) {
                (least, best) = if d < least {
                    (d, u32::from(k))
                } else {
                    (least, best)
                };
            }
            if best == start {
                break;
            }
            around = self.around(best, layer);
        }
        (best, around)
    }

    /// How far the skin beside a place comes up over the plane there. Skin
    /// that is even on a standing man can be hollow in another pose.
    #[inline(always)]
    fn rise(&self, p: Vec3, place: u32, around: &Around) -> f32 {
        let [x, y, z, _, a, b, c, _] = self.at[place as usize];
        let middle = Vec3::new(x, y, z);
        let normal = Points::all(Vec3::new(a, b, c));
        let (zero, one) = (Lane::all(0.), Lane::all(1.));
        let way = around.at - Points::all(middle);
        let up = way.dot(normal);
        let alike = around.out.dot(normal);
        let share = Points::all(p - middle).dot(way) / way.dot(way).max(Lane::all(1e-8));
        let over = up * share.max(zero).min(one);
        let over = Lane::all(ALIKE).below(alike, over, zero);
        let over = around.open.below(Lane::all(0.5), zero, over);
        over.largest().clamp(0., HOLLOW)
    }

    /// How far the skin goes back from the plane of a place on the way to a
    /// node beside it. Skin that is even on a standing man turns a corner in
    /// the armpit when he lifts his arm. The plane of the last place on his
    /// ribs goes on under the arm and would hold a sleeve down there.
    #[inline(always)]
    fn back(&self, p: Vec3, place: u32, around: &Around) -> f32 {
        let [x, y, z, _, a, b, c, _] = self.at[place as usize];
        let (middle, normal) = (Vec3::new(x, y, z), Vec3::new(a, b, c));
        let beside = (p - middle).reject_from_normalized(normal);
        let far = beside.length();
        if far <= BESIDE || !self.bare {
            return 0.;
        }
        let zero = Lane::all(0.);
        let plane = Points::all(normal);
        let way = around.at - Points::all(middle);
        let up = way.dot(plane);
        let flat = way - plane * up;
        let long = flat.length().max(Lane::all(0.004));
        // The places on that way say most.
        let ahead = (Points::all(beside / far).dot(flat) / long).max(zero);
        let share = ahead * ahead;
        let share = share * share;
        let slope = around.open.below(Lane::all(0.5), zero, up / long);
        let [slope, share] = [slope * share, share].map(|v| v.0.iter().sum::<f32>());
        let steep = (-slope / share.max(1e-4)).clamp(0., STEEP);
        steep * (far - BESIDE)
    }

    fn change_basis(&mut self, basis: Rigid) {
        for v in &mut self.now {
            let p = basis.point(Vec3::new(v[0], v[1], v[2]));
            let n = basis.rotation * Vec3::new(v[4], v[5], v[6]);
            *v = [p.x, p.y, p.z, v[3], n.x, n.y, n.z, v[7]];
        }
    }
}

/// One arm in the fitted pose.
struct Arm {
    shoulder: Vec3,
    elbow: Vec3,
    wrist: Vec3,
    /// From the elbow through the wrist.
    axis: Vec3,
}

/// A tapered length of an arm.
#[derive(Clone, Copy, Default)]
struct Reach {
    from: Vec3,
    span: Vec3,
    inverse: f32,
    radius: [f32; 2],
    /// It ends flat here, as a share of the length, and round at the far end.
    start: f32,
}

impl Reach {
    fn new(from: Vec3, to: Vec3, radius: [f32; 2], start: f32) -> Self {
        let span = to - from;
        Self {
            from,
            span,
            inverse: span.length_squared().max(1e-6).recip(),
            radius,
            start,
        }
    }

    fn clear(&self, p: Vec3) -> f32 {
        let t = (p - self.from).dot(self.span) * self.inverse;
        if t < self.start {
            return FAR;
        }
        let t = t.clamp(0., 1.);
        let [a, b] = self.radius;
        p.distance(self.from + t * self.span) - a - (b - a) * t
    }
}

/// Skin of the arm with the sleeve over it.
const LIMB: [f32; 4] = [0.056, 0.050, 0.038, 0.046];
const PALM: f32 = 0.085;
/// The arm grows out of the shoulder above this share of its length and does
/// not lie on the body of the garment there.
const ROOT: f32 = 0.32;

impl Arm {
    /// An arm at rest, or one that is `out` radians farther out.
    fn new(walk: &Walk, i: usize, out: f32) -> Self {
        let h = walk.stature;
        let s = crate::people::stride::side(i);
        let bind = walk.arm_bind(i);
        let fitted = |p: Vec3| bind.rotation.conjugate() * (p - bind.offset);
        let mut elbow = fitted(walk.elbow(i));
        let mut wrist = fitted(Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h));
        if out != 0. {
            [elbow, wrist] = [elbow, wrist].map(|p| walk.arm_out(i, out).point(p));
        }
        Self {
            shoulder: walk.shoulder(i),
            elbow,
            wrist,
            axis: (wrist - elbow).normalize(),
        }
    }

    /// `top` carries the shoulder. The others carry the lower end of each
    /// bone and the hand.
    fn reach(&self, top: Rigid, [arm, fore, hand]: [Rigid; 3]) -> [Reach; 3] {
        let elbow = arm.point(self.elbow);
        let wrist = fore.point(self.wrist);
        let palm = hand.point(self.wrist + PALM * self.axis);
        [
            Reach::new(top.point(self.shoulder), elbow, [LIMB[0], LIMB[1]], ROOT),
            Reach::new(elbow, wrist, [LIMB[1], LIMB[2]], -FAR),
            Reach::new(wrist, palm, [LIMB[2], LIMB[3]], -FAR),
        ]
    }
}

/// Wrist and its direction towards the hand, and the arm above it.
#[derive(Clone, Copy, Default)]
struct Side {
    wrist: Vec3,
    axis: Vec3,
    reach: [Reach; 3],
}

impl Side {
    fn lerp(&self, b: &Self, t: f32) -> Self {
        Self {
            wrist: self.wrist.lerp(b.wrist, t),
            axis: self.axis.lerp(b.axis, t).normalize_or_zero(),
            reach: std::array::from_fn(|k| {
                let (p, q) = (self.reach[k], b.reach[k]);
                let from = p.from.lerp(q.from, t);
                Reach::new(from, from + p.span.lerp(q.span, t), q.radius, q.start)
            }),
        }
    }

    fn change_basis(&mut self, basis: Rigid) {
        self.wrist = basis.point(self.wrist);
        self.axis = basis.rotation * self.axis;
        for r in &mut self.reach {
            r.from = basis.point(r.from);
            r.span = basis.rotation * r.span;
        }
    }
}

/// One row of nodes round an arm.
struct Ring {
    first: u32,
    count: u32,
    side: u8,
    /// Upper arm or forearm.
    part: u8,
    /// Most distance of its middle from the middle of the arm.
    most: f32,
}

/// A sleeve node beside the body of the garment, and the node of the body
/// next to it, now and in the fitted drape.
struct Slip {
    slot: u32,
    near: u32,
    home: u32,
    gap: f32,
}

struct Touch {
    ends: [u32; 2],
    normal: Vec3,
    gap: f32,
}

/// Eight nodes of the body of the garment with an arm against them.
struct Press {
    slot: u32,
    normal: Points,
    most: Lane,
}

/// Points with `normal.dot(p) < height` are under the ground.
#[derive(Clone, Copy, Debug)]
pub(super) struct Ground {
    pub normal: Vec3,
    pub height: f32,
}

pub(super) struct Hung {
    grid: Grid,
    /// Longest distance to the next column and to the next row.
    across: Vec<f32>,
    along: Vec<f32>,
    /// Longest distance over two and four threads.
    far_across: [Vec<f32>; 2],
    far_along: [Vec<f32>; 2],
    /// Both diagonals of a cell, and one where there is a cell.
    bias: [Vec<f32>; 3],
    /// Second difference of the fitted drape and the share of its stiffness.
    curl: Field,
    stiff: Vec<f32>,
    /// Pull towards the fitted place and loss of motion, per second.
    spring: Vec<f32>,
    loss: Vec<f32>,
    /// Where that pull grows no further, across the threads and along them.
    grasp: Vec<f32>,
    ease: Vec<f32>,
    /// The same down the threads, and one for each node of a skirt.
    drop: Vec<f32>,
    loose: Vec<f32>,
    /// Direction of the threads along and across the fitted drape, and now.
    run: Field,
    slide_way: Field,
    breadth: Field,
    cross_way: Field,
    /// Least that the thread to the next column and the next row runs on.
    onward: [Vec<f32>; 2],
    /// Threads across and along the fitted drape, each as one over its length.
    grain: [Field; 2],
    /// Share of the weight that folds and skin carry in the fitted drape.
    borne: Field,
    /// Part of the fitted fold across the cloth. It turns with the cloth.
    crease: Vec<f32>,
    /// Most distance from the fitted place.
    stray: Vec<f32>,
    rest: Field,
    outward: Field,
    skin: Bound,
    /// Broken bones underneath, and the joints from before the first one.
    bends: Vec<Bend>,
    sound: Option<[Bound; 2]>,
    fixed: Vec<u32>,
    ties: Vec<([u32; 2], f32)>,
    bend: f32,
    drag: f32,

    x: Field,
    v: Field,
    old: Field,
    /// Common place of the nodes in every sewn group.
    base: Vec<Vec3>,
    normal: Field,
    /// Direction in which a node of a sleeve lies from the middle of the arm.
    look: Field,
    fold: Field,
    goal: [Field; 2],
    turn: Field,
    turn_w: Vec<f32>,
    pull: Field,
    bent: Field,

    body: Body,
    /// Nearest place on the body, now and in the fitted drape. One where it is
    /// so far to the side that the node has to search again.
    near: Vec<u32>,
    home: Vec<u32>,
    lost: Vec<f32>,
    /// Extra distance from the skin where the cloth has slid over it, and one
    /// where a sleeve lies against the body and there is no room for it.
    spare: Vec<f32>,
    close: Vec<f32>,
    /// Distance to keep from the skin, and how far that comes up over the
    /// plane of the nearest place under each node, or goes back from it. The
    /// estimate can be too high by the last value, because the fitted cloth
    /// lies below it.
    clear: Vec<f32>,
    hollow: Vec<f32>,
    excess: Vec<f32>,
    plane: Field,
    depth: Vec<f32>,
    ticks: usize,

    arms: [Arm; 2],
    sides: [[Side; 2]; 2],
    /// Which of them hang under it and lift it, instead of pressing it in.
    covers: [bool; 2],
    /// Lanes of the garment body, and one for nodes an arm can push.
    trunk: Vec<u32>,
    guard: Vec<f32>,
    press: Vec<Press>,
    slips: Vec<Slip>,
    touch: Vec<Touch>,
    /// Outward direction of every node in the fitted drape, now.
    outer: Field,
    rings: Vec<Ring>,
    /// Lanes at each wrist and how far their nodes may slide to the hand.
    cuffs: Vec<(u32, usize)>,
    slide: Vec<f32>,
    present: [Side; 2],
    raised: [bool; 2],
    sleeve: Vec<bool>,
    skirt: Vec<bool>,
    spin: Vec<f32>,
    ground: Option<Ground>,
    /// Some of the cloth is close to the ground.
    low: bool,
    /// The saddle under him at both ends of the way, and in this step.
    saddles: [Option<Saddle>; 2],
    saddle: Option<Saddle>,
    /// Mail that lies on it.
    over: Option<Over>,
}

fn skirt(p: Vec3, walk: &Walk) -> Weights {
    // The hem of a long one hangs beside the ankles and not from them.
    let p = p.with_z(p.z.max(0.30));
    let w = weights(p, walk, Region::Lower, Some(0.));
    if w.joint[0] as usize != PELVIS || w.joint[2] == w.joint[1] {
        return w;
    }
    let leg = 1. - f32::from(w.weight[0]) / 65535.;
    Weights::pair(PELVIS, w.joint[1] as usize, SWING * leg)
}

impl Hung {
    pub fn new(p: &Pattern, hang: &Hang, walk: &Walk) -> Self {
        let grid = Grid::new(hang);
        let size = grid.size;
        let field = || Field::new(size);
        let blank = || vec![0f32; size];
        let mut cloth = Self {
            across: vec![FAR; size],
            along: vec![FAR; size],
            far_across: std::array::from_fn(|_| vec![FAR; size]),
            far_along: std::array::from_fn(|_| vec![FAR; size]),
            bias: [blank(), blank(), blank()],
            curl: field(),
            stiff: blank(),
            spring: vec![1e12; size],
            loss: blank(),
            grasp: vec![FAR; size],
            ease: vec![FAR; size],
            drop: vec![FAR; size],
            loose: blank(),
            run: field(),
            slide_way: field(),
            breadth: field(),
            cross_way: field(),
            onward: std::array::from_fn(|_| vec![-FAR; size]),
            grain: [field(), field()],
            borne: field(),
            crease: blank(),
            stray: vec![1.; size],
            rest: field(),
            outward: field(),
            skin: Bound::new(size),
            bends: vec![],
            sound: None,
            fixed: vec![],
            ties: vec![],
            bend: 0.,
            // Air slips round the wearer, so only part of it meets the cloth.
            drag: 0.25 / hang.mass,
            x: field(),
            v: field(),
            old: field(),
            base: vec![],
            normal: field(),
            look: field(),
            fold: field(),
            goal: [field(), field()],
            turn: field(),
            turn_w: vec![1.; size],
            pull: field(),
            bent: field(),
            body: Body::new(hang, walk),
            near: vec![0; size],
            home: vec![0; size],
            lost: blank(),
            spare: blank(),
            close: blank(),
            clear: vec![-FAR; size],
            hollow: blank(),
            excess: blank(),
            plane: field(),
            depth: vec![-FAR; size],
            ticks: 0,
            arms: [0, 1].map(|i| Arm::new(walk, i, 0.)),
            sides: Default::default(),
            covers: hang.covers,
            trunk: vec![],
            guard: blank(),
            press: vec![],
            slips: vec![],
            touch: vec![],
            outer: field(),
            rings: vec![],
            cuffs: vec![],
            slide: vec![FAR; size],
            present: Default::default(),
            raised: [false; 2],
            sleeve: vec![false; size],
            skirt: vec![false; size],
            spin: vec![1.; size],
            ground: None,
            low: false,
            saddles: [None; 2],
            saddle: None,
            over: None,
            grid,
        };
        let worn = cloth.weave(p, hang, walk);
        cloth.layers(hang, walk, p.opened, &worn);
        cloth
    }

    /// However deep he bends, his neck stays in the neckline.
    pub fn hold_neck(&mut self, walk: &Walk) {
        let neck = crate::people::under::neck(walk);
        let [ring, most, more] = NECK;
        for (i, stray) in self.stray.iter_mut().enumerate() {
            let beyond = (self.rest.get(i).distance(neck) - ring).max(0.);
            *stray = stray.min(most + more * beyond);
        }
    }

    /// Lengths, stiffness and support of the threads. Returns the places of
    /// the nodes when it was fitted.
    fn weave(&mut self, p: &Pattern, hang: &Hang, walk: &Walk) -> Field {
        let grid = &self.grid;
        for (node, (n, thread)) in p.nodes.iter().zip(&hang.threads).enumerate() {
            let i = grid.slot[node] as usize;
            self.rest.set(i, n.point);
            self.skin.set(
                i,
                match thread.kind as u32 {
                    0 => weights(thread.place, walk, Region::Body, None),
                    1 => skirt(thread.place, walk),
                    _ => weights(thread.place, walk, Region::Lower, None),
                },
            );
            [self.near[i], self.home[i]] = [thread.near; 2];
            self.skirt[i] = thread.kind as u32 == 1;
            self.stray[i] = if self.skirt[i] {
                0.15 + 2.5 * n.travel
            } else {
                STRAY + n.travel
            };
            if n.travel <= 0. {
                self.fixed.push(i as u32);
            } else {
                let k = GRAVITY / n.travel;
                self.spring[i] = k;
                self.loss[i] = (0.7 * k.sqrt()).clamp(3.5, 40.);
                self.grasp[i] = GRASP[0] + GRASP[1] * n.travel;
                self.ease[i] = EASE[0] + EASE[1] * n.travel;
                self.drop[i] = self.ease[i];
                if self.skirt[i] {
                    // Nothing carries one that has been pushed up. All of its
                    // weight draws it down.
                    self.drop[i] = self.drop[i].max(n.travel);
                    self.loose[i] = 1.;
                }
            }
        }
        let worn = self.open(walk, p.opened);
        let grid = &self.grid;
        let skirt = hang.threads.iter().zip(&p.nodes);
        let skirt = skirt.filter(|it| it.0.kind as u32 == 1);
        let waist = skirt.fold(-FAR, |z, it| z.max(it.1.point.z));
        let point = |i: usize| worn.get(i);
        let mut node = 0;
        let mut steps = (0., 0.);
        for &[h, w] in &hang.pieces {
            for r in 0..usize::from(h) {
                for c in 0..usize::from(w) {
                    let i = grid.slot[node] as usize;
                    let [right, up] = hang.threads[node].taut;
                    let mut thread = |to: &mut [f32], j: usize, taut: f32| {
                        let long = taut.max(point(i).distance(point(j)));
                        to[i] = long * 1.004;
                        steps.0 += long;
                        steps.1 += 1.;
                    };
                    let (across, along) = (c + 1 < usize::from(w), r + 1 < usize::from(h));
                    let above = node + usize::from(w);
                    if across {
                        thread(&mut self.across, i + 1, right);
                        if self.skirt[i] {
                            let below = (waist - p.nodes[node].point.z) / GORES[1];
                            self.across[i] *= 1. + GORES[0] * below.min(1.);
                        }
                    }
                    if along {
                        thread(&mut self.along, grid.slot[above] as usize, up);
                    }
                    if across && along {
                        let j = grid.slot[above] as usize;
                        self.bias[0][i] = point(i).distance(point(j + 1));
                        self.bias[1][i] = point(i + 1).distance(point(j));
                        self.bias[2][i] = 1.;
                    }
                    let open = grid.next[i].contains(&(i as u32));
                    self.stiff[i] = f32::from(!open);
                    node += 1;
                }
            }
        }
        let mut first = 0;
        for &[h, w] in &hang.pieces {
            let [h, w] = [h, w].map(usize::from);
            let at = |r: usize, c: usize| grid.slot[first + r * w + c] as usize;
            for level in 0..2 {
                let step = 2 << level;
                for r in 0..h {
                    for c in 0..w {
                        if c + step < w {
                            let all = (0..step).map(|k| self.across[at(r, c + k)]);
                            self.far_across[level][at(r, c)] = all.sum();
                        }
                        if r + step < h {
                            let all = (0..step).map(|k| self.along[at(r + k, c)]);
                            self.far_along[level][at(r, c)] = all.sum();
                        }
                    }
                }
            }
            first += h * w;
        }
        self.ties = hang
            .ties
            .iter()
            .map(|t| (t.ends.map(|k| grid.slot[usize::from(k)]), t.most))
            .collect();
        // Bending of an even grid, limited to what one pass can follow.
        let step = (steps.0 / f32::max(steps.1, 1.)).max(0.004);
        let each = hang.bend / (hang.mass * step.powi(4)) * STEP * STEP;
        self.bend = (each / (PASSES / 2) as f32).min(0.028);
        let mut field = worn.clone();
        grid.join(&mut field);
        for &[i, s] in &grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let around =
                field.load(i - 1) + field.load(i + 1) + field.load(i - s) + field.load(i + s);
            self.curl.store(i, around - field.load(i) * Lane::all(4.));
        }
        grid.extend(&mut field);
        for &[i, s] in &grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let across = field.load(i + 1) - field.load(i - 1);
            let along = field.load(i + s) - field.load(i - s);
            for (to, d) in self.grain.iter_mut().zip([across, along]) {
                to.store(i, d * (Lane::all(1.) / d.dot(d).max(Lane::all(1e-8))));
            }
            let way = along * (Lane::all(1.) / along.length());
            self.run.store(i, way);
            let breadth = across * (Lane::all(1.) / across.length());
            self.breadth.store(i, breadth);
            let up = Points::all(Vec3::Z);
            self.borne.store(i, up - way * way.z.max(Lane::all(0.)));
        }
        let mut node = 0;
        for &[h, w] in &hang.pieces {
            let [h, w] = [h, w].map(usize::from);
            for k in 0..h * w {
                let i = grid.slot[node] as usize;
                let least = |j: u32, long: f32, way: &Field| {
                    let own = point(j as usize) - point(i);
                    (own.dot(way.get(i)) - BACK * long).min(ONWARD * long)
                };
                if k % w + 1 < w {
                    let next = grid.slot[node + 1];
                    self.onward[0][i] = least(next, self.across[i], &self.breadth);
                }
                if k / w + 1 < h {
                    let next = grid.slot[node + w];
                    self.onward[1][i] = least(next, self.along[i], &self.run);
                }
                node += 1;
            }
        }
        // The fitted cloth keeps its place, however hollow the skin is there.
        for (node, (n, thread)) in p.nodes.iter().zip(&hang.threads).enumerate() {
            let i = self.grid.slot[node] as usize;
            let point = worn.get(i);
            let left = u32::from(point.x > 0.);
            let layer = (thread.sleeve * (1 + left)) as usize;
            let [x, y, z, _, a, b, c, _] = self.body.at[thread.near as usize];
            let height = (point - Vec3::new(x, y, z)).dot(Vec3::new(a, b, c));
            let around = self.body.around(thread.near, layer);
            let room = height - self.body.rise(point, thread.near, &around);
            self.clear[i] = n.clearance.min(room.max(0.));
            self.excess[i] = (-room).max(0.);
        }
        self.x = field;
        self.facing();
        self.outward.copy(&self.normal);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let (n, curl) = (self.normal.load(i), self.curl.load(i));
            let across = curl.dot(n);
            across.store(&mut self.crease, i);
            self.curl.store(i, curl - n * across);
        }
        if p.opened == 0. {
            return worn;
        }
        // From here on it turns with the skin out of the rest pose.
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let back = Turns {
                v: self.turn.load(i),
                w: Lane::load(&self.turn_w, i),
            }
            .undo();
            let [across, along] = &mut self.grain;
            for way in [
                across,
                along,
                &mut self.run,
                &mut self.breadth,
                &mut self.borne,
                &mut self.outward,
                &mut self.curl,
            ] {
                way.store(i, back.rotate(way.load(i)));
            }
        }
        worn
    }

    /// Which nodes an arm can meet, and the cuffs. It is asked as it was
    /// `worn` when it was fitted, with the arms `out` radians farther out.
    fn layers(&mut self, hang: &Hang, walk: &Walk, out: f32, worn: &Field) {
        let grid = &self.grid;
        let rest = |i: u32| worn.get(i as usize);
        let arms = [0, 1].map(|i| Arm::new(walk, i, out));
        let fitted = [0, 1].map(|i| arms[i].reach(Rigid::ID, [Rigid::ID; 3]));
        let sleeve = &mut self.sleeve;
        for (node, t) in hang.threads.iter().enumerate() {
            sleeve[grid.slot[node] as usize] = t.sleeve == 1;
        }
        let trunk: Vec<u32> = grid
            .slot
            .iter()
            .copied()
            .filter(|&i| !sleeve[i as usize])
            .collect();
        for &i in &trunk {
            let p = rest(i);
            // Close to the neck a hood hides the mantle and holds it down.
            let swings = self.spring[i as usize] < GRAVITY / HOODED;
            let free = (fitted.iter().zip(hang.covers)).all(|(arm, covered)| match covered {
                true => swings,
                false => arm.iter().all(|r| r.clear(p) > 0.018),
            });
            self.guard[i as usize] = f32::from(free);
        }
        self.trunk = grid
            .lanes
            .iter()
            .map(|l| l[0])
            .filter(|&i| self.guard[i as usize..i as usize + WIDE].contains(&1.))
            .collect();
        let armhole: Vec<Vec3> = grid
            .groups()
            .filter(|g| {
                g.iter().any(|&i| sleeve[i as usize]) && g.iter().any(|&i| !sleeve[i as usize])
            })
            .map(|g| rest(g[0]))
            .collect();
        let axilla = armhole.iter().fold(f32::INFINITY, |z, p| z.min(p.z));
        for &i in grid.slot.iter().filter(|&&i| sleeve[i as usize]) {
            let p = rest(i);
            let side = usize::from(p.x > 0.);
            let arm = &arms[side];
            let reach = (p - arm.wrist).dot(arm.axis);
            if reach > -0.06 {
                self.slide[i as usize] = reach + 0.003;
                self.cuffs.push((i, side));
            }
            if p.z > axilla - 0.02 || armhole.iter().any(|q| q.distance_squared(p) < 0.0016) {
                continue;
            }
            let Some(&near) = trunk.iter().min_by(|&&a, &&b| {
                rest(a)
                    .distance_squared(p)
                    .total_cmp(&rest(b).distance_squared(p))
            }) else {
                continue;
            };
            let gap = (p - rest(near)).dot(self.outward.get(near as usize));
            self.slips.push(Slip {
                slot: i,
                near,
                home: near,
                gap: gap.clamp(0., 0.004),
            });
        }
        let mut node = 0;
        for &[h, w] in &hang.pieces {
            for _ in 0..h {
                let first = grid.slot[node];
                node += usize::from(w);
                if sleeve[first as usize] {
                    let row = first..first + u32::from(w);
                    let side = usize::from(rest(first).x > 0.);
                    let arm = &arms[side];
                    let middle = row.map(rest).sum::<Vec3>() / f32::from(w);
                    let past = (middle - arm.elbow).dot(arm.elbow - arm.shoulder) > 0.;
                    let r = &fitted[side][usize::from(past)];
                    let off = (middle - r.from).reject_from(r.span);
                    self.rings.push(Ring {
                        first,
                        count: u32::from(w),
                        side: side as u8,
                        part: u8::from(past),
                        most: off.length() + ASIDE,
                    });
                }
            }
        }
        // A lane belongs to one sleeve, so it needs one entry.
        let lanes: Vec<u32> = grid.lanes.iter().map(|l| l[0]).collect();
        for c in &mut self.cuffs {
            c.0 = lanes[lanes.partition_point(|&l| l <= c.0) - 1];
        }
        self.cuffs.sort_unstable();
        self.cuffs.dedup();
    }

    /// Take the skin and the nodes along while his arms go `out` radians
    /// farther out than at rest. Returns where the nodes are then.
    fn open(&mut self, walk: &Walk, out: f32) -> Field {
        let mut worn = self.rest.clone();
        self.turn_w.fill(1.);
        if out != 0. {
            let bones = walk.opened(out).map(Rigid::dual);
            for &[i, _] in &self.grid.lanes {
                let i = i as usize;
                let (turn, offset) = self.skin.blend(&bones, i);
                worn.store(i, turn.rotate(self.rest.load(i)) + offset);
                self.turn.store(i, turn.v);
                turn.w.store(&mut self.turn_w, i);
            }
            self.body.follow(&bones, &walk.opened(out), Vec3::ZERO);
            self.body.advance(1.);
        }
        worn
    }

    /// Its nodes, and as many again for the mail on it.
    pub fn len(&self) -> usize {
        self.grid.slot.len() * if self.over.is_some() { 2 } else { 1 }
    }

    /// Mail lies on it from now on.
    pub fn carry(&mut self, mail: &Pattern) {
        self.over = Some(Over::new(&self.grid, &mail.nodes));
    }

    #[cfg(test)]
    pub fn free(&self) -> usize {
        self.grid.slot.len() - self.fixed.len()
    }

    /// Place and height above it, the place it rests on and its fitted place,
    /// for every node.
    #[cfg(test)]
    pub fn inspect(&self, root: Vec3) -> Vec<[f32; 8]> {
        let grid = &self.grid;
        let slots = grid.slot.iter().map(|&i| i as usize);
        slots
            .map(|i| {
                let (p, k) = (self.x.get(i), self.near[i]);
                let over = p.dot(self.plane.get(i)) - self.depth[i];
                let [q, g] = [p - root, self.goal[1].get(i) - root];
                [q.x, q.y, q.z, over, k as f32, g.x, g.y, g.z]
            })
            .collect()
    }

    /// Where the places on the body are.
    #[cfg(test)]
    pub fn places(&self, root: Vec3) -> Vec<[f32; 8]> {
        let places = self.body.at.iter().take(self.body.near.len());
        places
            .map(|q| {
                [
                    q[0] - root.x,
                    q[1] - root.y,
                    q[2] - root.z,
                    0.,
                    q[4],
                    q[5],
                    q[6],
                    0.,
                ]
            })
            .collect()
    }

    /// Whether his skin goes with a raised arm as on a bare man. One sees all
    /// of it through a cut, and with a wound it goes another way
    /// (accel/articulate.rs). The cloth has to lie over that one then.
    pub fn bare(&mut self, so: bool) {
        let body = &mut self.body;
        if body.bare != so {
            body.bare = so;
            std::mem::swap(&mut body.bound, &mut body.other);
        }
    }

    /// Cloth and skin past a break follow its far side.
    pub fn bend(&mut self, bend: &Bend) {
        self.bare(false);
        let body = &mut self.body;
        self.sound
            .get_or_insert_with(|| [self.skin.clone(), body.bound.clone()]);
        let row = (JOINTS + self.bends.len()) as u8;
        for &i in &self.grid.slot {
            let i = i as usize;
            self.skin.split(i, bend, row, self.rest.get(i));
        }
        for i in 0..body.near.len() {
            body.bound.split(i, bend, row, body.rest.get(i));
        }
        self.bends.push(bend.clone());
    }

    pub fn mend(&mut self) {
        if let Some([skin, body]) = self.sound.take() {
            self.skin = skin;
            self.body.bound = body;
            self.bends.clear();
        }
    }

    pub fn change_basis(&mut self, basis: Rigid) {
        for &i in &self.grid.slot {
            let i = i as usize;
            self.x.set(i, basis.point(self.x.get(i)));
            self.v.set(i, basis.rotation * self.v.get(i));
            self.normal.set(i, basis.rotation * self.normal.get(i));
            self.goal[1].set(i, basis.point(self.goal[1].get(i)));
        }
        self.body.change_basis(basis);
        for side in &mut self.sides[1] {
            side.change_basis(basis);
        }
        self.saddles[1] = self.saddles[1].map(|it| it.seen(basis));
        if let Some(over) = &mut self.over {
            over.change_basis(&self.grid, basis.rotation);
        }
    }

    /// Forget what it has touched since it was fitted. Every node looks for
    /// its place on the skin in the next step.
    pub fn renew(&mut self) {
        self.near.copy_from_slice(&self.home);
        self.lost.fill(1.);
        for state in [&mut self.hollow, &mut self.spare, &mut self.close] {
            state.fill(0.);
        }
        for slip in &mut self.slips {
            slip.near = slip.home;
        }
        self.raised = [false; 2];
        self.ticks = 0;
    }

    /// Follow the wearer to a new pose in a number of equal steps, or start
    /// again in that pose and settle for as many.
    pub fn integrate(
        &mut self,
        frame: &Frame,
        steps: u32,
        reset: bool,
        air: Air,
        ground: Option<Ground>,
        out: Option<&mut [Correction]>,
    ) {
        #[cfg(target_arch = "x86_64")]
        if std::is_x86_feature_detected!("avx2") {
            // SAFETY: the processor has these instructions.
            unsafe { self.wide(frame, steps, reset, air, ground, out) };
            return;
        }
        self.any(frame, steps, reset, air, ground, out);
    }

    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2")]
    fn wide(
        &mut self,
        frame: &Frame,
        steps: u32,
        reset: bool,
        air: Air,
        ground: Option<Ground>,
        out: Option<&mut [Correction]>,
    ) {
        self.any(frame, steps, reset, air, ground, out);
    }

    #[inline(always)]
    fn any(
        &mut self,
        frame: &Frame,
        steps: u32,
        reset: bool,
        air: Air,
        ground: Option<Ground>,
        out: Option<&mut [Correction]>,
    ) {
        self.follow(frame, ground);
        let dt = air.ticks * STEP;
        if reset {
            self.start();
            for _ in 0..steps {
                self.step(
                    1.,
                    STEP,
                    0.,
                    Air {
                        velocity: Vec3::ZERO,
                        ..air
                    },
                );
            }
            if let Some(over) = &mut self.over {
                over.start(&self.v);
            }
        } else {
            let rate = 1. / (steps as f32 * dt);
            for k in 1..=steps {
                self.step(k as f32 / steps as f32, dt, rate, air);
            }
        }
        if let Some(out) = out {
            self.surface(out, frame.root);
        }
    }

    /// Carry the fitted drape and the body to a pose.
    #[inline(always)]
    fn follow(&mut self, frame: &Frame, ground: Option<Ground>) {
        let mut joints = frame.joints;
        let far = bent(self.bends.iter(), &mut joints, frame.time);
        let whole = joints.map(Rigid::dual);
        let broken: Vec<_>;
        let mut bones = &whole[..];
        if !far.is_empty() {
            let past = far.iter().map(|r| r.dual());
            broken = whole.into_iter().chain(past).collect();
            bones = &broken;
        }
        self.goal.swap(0, 1);
        self.sides.swap(0, 1);
        self.saddles[0] = self.saddles[1];
        self.saddles[1] = saddle(frame).map(|it| {
            it.seen(Rigid {
                rotation: Quat::IDENTITY,
                offset: frame.root,
            })
        });
        let root = Points::all(frame.root);
        let weight = Lane::all(GRAVITY);
        let zero = Lane::all(0.);
        let plane = ground.unwrap_or(Ground {
            normal: Vec3::Z,
            height: -FAR,
        });
        let up = Points::all(plane.normal);
        let mut lowest = Lane::all(FAR);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let (turn, offset) = self.skin.blend(bones, i);
            let goal = turn.rotate(self.rest.load(i)) + offset + root;
            self.goal[1].store(i, goal);
            self.turn.store(i, turn.v);
            turn.w.store(&mut self.turn_w, i);
            self.bent.store(i, turn.rotate(self.curl.load(i)));
            // The fitted drape already hangs under its own weight. Folds and
            // skin carry a part of it, which turns with the wearer. Threads
            // carry the rest, but only while they hang from above.
            let way = turn.rotate(self.run.load(i));
            self.slide_way.store(i, way);
            let breadth = turn.rotate(self.breadth.load(i));
            self.cross_way.store(i, breadth);
            self.pull.store(i, turn.rotate(self.borne.load(i)));
            self.outer.store(i, turn.rotate(self.outward.load(i)));
            lowest = lowest.min(goal.dot(up));
        }
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let way = self.slide_way.load(i);
            let borne = self.pull.load(i);
            let mut pull = borne + way * way.z.max(zero);
            pull.z = pull.z - Lane::all(1.);
            self.pull.store(i, pull * weight);
        }
        let least = lowest.0.into_iter().fold(FAR, f32::min);
        self.low = ground.is_some() && least < plane.height + 0.3;
        self.ground = ground;
        self.body.follow(bones, &joints, frame.root);
        for i in 0..2 {
            let arm = &self.arms[i];
            let bind = frame.joints[limb(i) + ARM].rotation * (arm.elbow - arm.shoulder);
            let down = frame.joints[CHEST].rotation * Vec3::NEG_Z;
            let hangs = bind.normalize().dot(down);
            let raised = hangs < if self.raised[i] { 0.80 } else { 0.70 };
            self.raised[i] = raised;
            self.body.barred[0][2 + i] = !raised;
            self.body.barred[1 + i][1] = !raised;
        }
        self.sides[1] = [0, 1].map(|i| {
            let arm = &self.arms[i];
            let place = |mut joint: Rigid| {
                joint.offset += frame.root;
                joint
            };
            // The lower end of a broken bone lies past the break.
            let end = |j: usize| {
                let joint = limb(i) + j;
                let mut breaks = self.bends.iter().zip(&far);
                let past = breaks.rfind(|b| b.0.joint == joint).map(|b| *b.1);
                place(past.unwrap_or(joints[joint]))
            };
            let [arm_end, fore, hand] = [ARM, FOREARM, HAND].map(end);
            Side {
                wrist: hand.point(arm.wrist),
                axis: (fore.rotation * arm.axis + hand.rotation * arm.axis).normalize_or_zero(),
                reach: arm.reach(place(joints[limb(i) + ARM]), [arm_end, fore, hand]),
            }
        });
    }

    #[inline(always)]
    fn start(&mut self) {
        let [was, now] = &mut self.goal;
        was.copy(now);
        self.x.copy(now);
        self.v.clear();
        self.body.was.copy_from_slice(&self.body.now);
        self.sides[0] = self.sides[1];
        self.saddles[0] = self.saddles[1];
        self.grid.gather(&self.x, &mut self.base);
        self.grid.weld(&mut self.x, &mut self.base);
        self.facing();
    }

    #[inline(always)]
    fn step(&mut self, t: f32, dt: f32, rate: f32, air: Air) {
        self.body.advance(t);
        self.saddle = match self.saddles {
            [Some(a), Some(b)] => Some(a.between(b, t)),
            [_, now] => now,
        };
        self.fall(t, dt, rate, air);
        self.grid.gather(&self.x, &mut self.base);
        self.meet(t);
        for pass in 0..PASSES {
            if pass % 2 == 0 {
                self.flex(if pass + 2 >= PASSES { SMOOTH } else { 1. });
            } else {
                self.shear();
            }
            // A pull travels over four threads, then two, then one.
            match pass % 3 {
                0 => self.reach_out(1),
                1 => self.reach_out(0),
                _ => self.stretch(),
            }
            self.hold(t);
            self.grid.weld(&mut self.x, &mut self.base);
            self.tie();
            self.part();
        }
        self.hold(t);
        self.grid.weld(&mut self.x, &mut self.base);
        self.move_on(t, dt, rate);
        self.facing();
        if let Some(over) = &mut self.over {
            over.step(&self.grid, &self.v, &self.normal, dt);
        }
        self.ticks += 1;
    }

    /// Free motion for one step, with a soft pull to the fitted drape.
    #[inline(always)]
    fn fall(&mut self, t: f32, dt: f32, rate: f32, air: Air) {
        let one = Lane::all(1.);
        let (h, t, rate) = (Lane::all(dt), Lane::all(t), Lane::all(rate));
        let wind = Points::all(air.velocity);
        let drag = Lane::all(self.drag / (1. + 0.65 * air.moisture) * dt);
        let wet = Lane::all(1. + 0.8 * air.moisture);
        let haste = Lane::all(HASTE);
        let water = Lane::all(air.water);
        let [floats, slows] = [FLOATS, 1. / (1. + THICK * dt)].map(Lane::all);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let (a, b) = (self.goal[0].load(i), self.goal[1].load(i));
            let x = self.x.load(i);
            let [weighs, slows] = [floats, slows].map(|share| x.z.below(water, share, one));
            let n = self.normal.load(i);
            let carried = (b - a) * rate;
            let loss = one / (one + Lane::load(&self.loss, i) * wet * h);
            let own = (self.v.load(i) - carried) * loss;
            let mut v = carried + own * (haste / own.length()).min(one);
            let across = (v - wind).dot(n);
            let size = (across * across).sqrt().min(Lane::all(8.));
            v = (v - n * (across * size * drag)) * slows;
            let k = Lane::load(&self.spring, i) * h * h;
            let next = x + (v + self.pull.load(i) * weighs * h) * h;
            let goal = a + (b - a) * t;
            let off = goal - next;
            let way = self.slide_way.load(i);
            let slid = off.dot(way);
            let beside = off - way * slid;
            let most = Lane::load(&self.ease, i);
            let down = Lane::load(&self.drop, i);
            let slid = slid.min(most).max(Lane::all(0.) - down);
            let hold = (Lane::load(&self.grasp, i) / beside.length()).min(one);
            self.old.store(i, x);
            self.x
                .store(i, next + (beside * hold + way * slid) * (k / (one + k)));
        }
    }

    /// The side of its arm on which each node of a sleeve belongs. A sleeve
    /// can turn round the arm, but only a whole ring at a time.
    #[inline(always)]
    fn turn_rings(&mut self, sides: &[Side; 2]) {
        for ring in &self.rings {
            let r = &sides[usize::from(ring.side)].reach[usize::from(ring.part)];
            let axis = r.span * r.inverse.sqrt();
            let (axes, from) = (Points::all(axis), Points::all(r.from));
            let aside = |p: Points| p - axes * p.dot(axes);
            let first = ring.first as usize;
            let row = (0..ring.count as usize).step_by(WIDE);
            let row = row.map(|c| (first + c, ring.count as usize - c));
            // An arm that moves far between two pictures stays in its sleeve.
            let mut sum = Points::all(Vec3::ZERO);
            for (i, left) in row.clone() {
                sum = sum + self.x.load(i) * Lane::first(left);
            }
            let middle = sum.sum() / ring.count as f32 - r.from;
            let off = middle - axis * middle.dot(axis);
            let far = off.length();
            if far > ring.most {
                let back = Points::all(off * (ring.most / far - 1.));
                for (i, _) in row.clone() {
                    self.x.store(i, self.x.load(i) + back);
                }
            }
            let mut sum = Points::all(Vec3::ZERO);
            for (i, left) in row.clone() {
                let own = aside(self.outer.load(i));
                let off = aside(self.x.load(i) - from);
                let scale = (off.dot(off) + Lane::all(1e-8)).sqrt();
                let scale = Lane::first(left) / scale;
                sum.x = sum.x + own.dot(off) * scale;
                sum.y = sum.y + own.cross(off).dot(axes) * scale;
            }
            let turn = sum.sum();
            let turn = turn.y.atan2(turn.x).clamp(-TWIST, TWIST);
            let (sin, cos) = (Lane::all(turn.sin()), Lane::all(turn.cos()));
            for (i, _) in row {
                let own = self.outer.load(i);
                let along = axes * own.dot(axes);
                let own = own - along;
                self.look
                    .store(i, along + own * cos + axes.cross(own) * sin);
            }
        }
    }

    /// Find what the cloth touches in this step.
    #[inline(always)]
    fn meet(&mut self, t: f32) {
        let turn = self.ticks % SEARCH;
        let sides = [0, 1].map(|i| self.sides[0][i].lerp(&self.sides[1][i], t));
        self.turn_rings(&sides);
        for (node, &slot) in self.grid.slot.iter().enumerate() {
            let i = slot as usize;
            if node % SEARCH != turn && self.lost[i] == 0. {
                continue;
            }
            let (p, look) = (self.x.get(i), self.look.get(i));
            let layer = match self.sleeve[i] {
                true => 1 + usize::from(self.rest.x[i] > 0.),
                false => 0,
            };
            let mut found = self.body.nearer(p, look, self.near[i], self.home[i], layer);
            if self.skirt[i] {
                found = self.body.wider(p, look, found.0).unwrap_or(found);
            }
            self.near[i] = found.0;
            let rise = self.body.rise(p, found.0, &found.1);
            self.hollow[i] = if rise > 0. {
                (rise - self.excess[i]).max(0.)
            } else {
                -self.body.back(p, found.0, &found.1)
            };
        }
        let (zero, one, t) = (Lane::all(0.), Lane::all(1.), Lane::all(t));
        let [free, apart] = [BESIDE, APART].map(|v| Lane::all(v * v));
        let quick = Lane::all(0.0003);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let near: &[u32; WIDE] = self.near[i..i + WIDE].try_into().unwrap();
            let [px, py, pz, round, x, y, z, _] =
                columns(near.map(|k| Lane(self.body.at[k as usize])));
            let place = Points {
                x: px,
                y: py,
                z: pz,
            };
            let plane = Points { x, y, z };
            self.plane.store(i, plane);
            let x = self.x.load(i);
            // Cloth that has slid over a curve cuts its corners between nodes.
            let goal = self.goal[0].load(i) * (one - t) + self.goal[1].load(i) * t;
            let off = x - goal;
            let slid = off.dot(off).sqrt() * Lane::all(SPARE[0]);
            let most = slid.min(Lane::all(SPARE[1])) * (one - Lane::load(&self.close, i));
            let spare = Lane::load(&self.spare, i);
            let spare = spare + (most - spare).max(zero - quick).min(quick);
            spare.store(&mut self.spare, i);
            let clear = Lane::load(&self.clear, i);
            let depth = place.dot(plane) + Lane::load(&self.hollow, i) + clear + spare;
            let d = x - place;
            let over = d.dot(plane);
            let beside = d.dot(d) - over * over;
            free.below(beside, one, zero).store(&mut self.lost, i);
            // Away from its place the skin curves out of the way.
            let depth = depth - Lane::all(0.5) * round * (beside - free).max(zero);
            apart
                .below(beside, Lane::all(-FAR), depth)
                .store(&mut self.depth, i);
        }
        self.press.clear();
        for &slot in &self.trunk {
            let i = slot as usize;
            let x = self.x.load(i);
            let (a, b) = (self.goal[0].load(i), self.goal[1].load(i));
            let fitted = a + (b - a) * t;
            let mut push = Press {
                slot,
                normal: Points::all(Vec3::ZERO),
                most: Lane::all(FAR),
            };
            let mut worst = Lane::all(-0.01);
            for (k, r) in sides.iter().flat_map(|s| &s.reach).enumerate() {
                let covered = self.covers[k / 3];
                if k % 3 == 0 && self.raised[k / 3] && !covered {
                    continue;
                }
                let (from, span) = (Points::all(r.from), Points::all(r.span));
                let inverse = Lane::all(r.inverse);
                let reach = (x - from).dot(span) * inverse;
                let tip = if covered && k % 3 == 2 { FINGERS } else { 1. };
                let along = reach.max(zero).min(Lane::all(tip));
                let axis = from + span * along;
                // The cloth belongs on the side of the arm where it was
                // fitted, and never has to go further than that. A mantle
                // stays outside of an arm that hangs under it.
                let own = if covered {
                    self.outer.load(i)
                } else {
                    fitted - axis
                };
                let own = own - span * (own.dot(span) * inverse);
                let far = own.length().max(Lane::all(1e-4));
                let own = own * (one / far);
                let off = x - axis;
                let height = off.dot(own);
                let radius =
                    Lane::all(r.radius[0]) + Lane::all(r.radius[1] - r.radius[0]) * along.min(one);
                let [lining, lag] = MANTLE.map(Lane::all);
                // The padding of a sleeve is thin at the shoulder.
                let lining = if k % 3 == 0 { lining * along } else { lining };
                let (radius, far, behind) = if covered {
                    (radius + lining, Lane::all(FAR), lag)
                } else {
                    (radius, far, radius * Lane::all(2.))
                };
                let room = radius * radius - (off.dot(off) - height * height);
                let wall = room.max(zero).sqrt().min(far);
                let over = zero.below(room, wall - height, Lane::all(-FAR));
                let over = (zero - behind).below(height, over, Lane::all(-FAR));
                let over = reach.below(Lane::all(r.start), Lane::all(-FAR), over);
                let level = zero - axis.dot(own) - wall;
                push.most = worst.below(over, level, push.most);
                push.normal = Points {
                    x: worst.below(over, zero - own.x, push.normal.x),
                    y: worst.below(over, zero - own.y, push.normal.y),
                    z: worst.below(over, zero - own.z, push.normal.z),
                };
                worst = worst.max(over);
            }
            push.most = zero.below(Lane::load(&self.guard, i), push.most, Lane::all(FAR));
            if (zero - push.most).largest() > -0.5 * FAR {
                self.press.push(push);
            }
        }
        self.touch.clear();
        self.close.fill(0.);
        for (k, slip) in self.slips.iter_mut().enumerate() {
            let p = self.x.get(slip.slot as usize);
            if k % SEARCH == turn {
                for _ in 0..3 {
                    let start = slip.near;
                    let mut least = self.x.get(start as usize).distance_squared(p);
                    for &j in &self.grid.next[start as usize] {
                        let d = self.x.get(j as usize).distance_squared(p);
                        // A sleeve is no part of the body it hangs beside.
                        if d < least && !self.sleeve[j as usize] {
                            least = d;
                            slip.near = j;
                        }
                    }
                    if slip.near == start {
                        break;
                    }
                }
            }
            let offset = p - self.x.get(slip.near as usize);
            if offset.length_squared() > 0.0036 {
                continue;
            }
            let normal = self.normal.get(slip.near as usize);
            if offset.dot(normal) < slip.gap + 0.016 {
                self.close[slip.slot as usize] = 1.;
                self.close[slip.near as usize] = 1.;
            }
            if offset.dot(normal) < slip.gap + 0.008 {
                self.touch.push(Touch {
                    ends: [slip.slot, slip.near],
                    normal,
                    gap: slip.gap,
                });
            }
        }
        self.present = sides;
    }

    /// Bend towards the fitted folds. The energy is that of a thin plate.
    #[inline(always)]
    fn flex(&mut self, most: f32) {
        self.grid.join(&mut self.x);
        let four = Lane::all(4.);
        for &[i, s] in &self.grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let x = &self.x;
            let around = x.load(i - 1) + x.load(i + 1) + x.load(i - s) + x.load(i + s);
            let bent = self.bent.load(i) + self.normal.load(i) * Lane::load(&self.crease, i);
            let curl = around - x.load(i) * four - bent;
            self.fold.store(i, curl * Lane::load(&self.stiff, i));
        }
        self.grid.join(&mut self.fold);
        let give = Lane::all(self.bend.min(most));
        for &[i, s] in &self.grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let e = &self.fold;
            let around = e.load(i - 1) + e.load(i + 1) + e.load(i - s) + e.load(i + s);
            let x = self.x.load(i) - (around - e.load(i) * four) * give;
            self.x.store(i, x);
        }
    }

    /// Threads turn against each other until they lock.
    #[inline(always)]
    fn shear(&mut self) {
        let free = LEAN.map(Lane::all);
        for row in &self.grid.rows {
            if row.up == 0 {
                continue;
            }
            let (first, up) = (row.first as usize, row.up as usize);
            let mut last = [Points::all(Vec3::ZERO); 2];
            for k in 0..row.lanes as usize {
                let i = first + k * WIDE;
                let (x, y) = (self.x.load(i), self.x.load(i + up));
                let cell = Lane::load(&self.bias[2], i);
                let long = [0, 1].map(|k| Lane::load(&self.bias[k], i));
                let a = lean(self.x.load(i + up + 1) - x, long[0], cell, free);
                let b = lean(y - self.x.load(i + 1), long[1], cell, free);
                self.x.store(i, x + a + last[1].follow::<1>(b));
                self.x.store(i + up, y - b - last[0].follow::<1>(a));
                last = [a, b];
            }
        }
    }

    /// Threads along the garment row by row, then those around it.
    #[inline(always)]
    fn stretch(&mut self) {
        let half = Lane::all(0.5);
        for pairs in &self.grid.pairs {
            for &[i, s] in pairs {
                let (i, j) = (i as usize, (i + s) as usize);
                let (a, b) = (self.x.load(i), self.x.load(j));
                let (d, way) = (b - a, self.slide_way.load(i));
                let least = Lane::load(&self.onward[1], i);
                let e = draw(d, Lane::load(&self.along, i)) - spread(d, way, least);
                let e = e * half;
                self.x.store(i, a + e);
                self.x.store(j, b - e);
            }
        }
        let share = Lane::all(SHARE);
        for row in &self.grid.rows {
            let first = row.first as usize;
            let mut last = Points::all(Vec3::ZERO);
            for k in 0..row.lanes as usize {
                let i = first + k * WIDE;
                let x = self.x.load(i);
                let d = self.x.load(i + 1) - x;
                let (way, least) = (self.cross_way.load(i), Lane::load(&self.onward[0], i));
                let e = draw(d, Lane::load(&self.across, i)) - spread(d, way, least);
                let e = e * share;
                self.x.store(i, x + e - last.follow::<1>(e));
                last = e;
            }
        }
    }

    /// The same over two or four threads at once. A pull travels further in
    /// one round this way.
    #[inline(always)]
    fn reach_out(&mut self, level: usize) {
        let half = Lane::all(0.5);
        let step = 2 << level;
        for &[i, j] in &self.grid.spans[level] {
            let (i, j) = (i as usize, j as usize);
            let (a, b) = (self.x.load(i), self.x.load(j));
            let e = draw(b - a, Lane::load(&self.far_along[level], i)) * half;
            self.x.store(i, a + e);
            self.x.store(j, b - e);
        }
        let share = Lane::all(SHARE);
        for row in &self.grid.rows {
            let first = row.first as usize;
            let mut last = Points::all(Vec3::ZERO);
            for k in 0..row.lanes as usize {
                let i = first + k * WIDE;
                let x = self.x.load(i);
                let d = self.x.load(i + step) - x;
                let e = draw(d, Lane::load(&self.far_across[level], i)) * share;
                let before = match level {
                    0 => last.follow::<2>(e),
                    _ => last.follow::<4>(e),
                };
                self.x.store(i, x + e - before);
                last = e;
            }
        }
    }

    /// A belt or a seam that does not move against the body.
    #[inline(always)]
    fn hold(&mut self, t: f32) {
        for &i in &self.fixed {
            let i = i as usize;
            self.x
                .set(i, self.goal[0].get(i).lerp(self.goal[1].get(i), t));
        }
    }

    #[inline(always)]
    fn tie(&mut self) {
        for &([a, b], most) in &self.ties {
            let (a, b) = (a as usize, b as usize);
            let (p, q) = (self.x.get(a), self.x.get(b));
            let d = q - p;
            let size = d.length();
            if size > most {
                let e = d * (0.5 * (size - most) / size);
                self.x.set(a, p + e);
                self.x.set(b, q - e);
            }
        }
    }

    /// Keep the cloth outside of everything that it touches.
    #[inline(always)]
    fn part(&mut self) {
        let zero = Lane::all(0.);
        for press in &self.press {
            let i = press.slot as usize;
            let x = self.x.load(i);
            let over = (x.dot(press.normal) - press.most)
                .max(zero)
                .min(Lane::all(NUDGE));
            self.x.store(i, x - press.normal * over);
        }
        for t in &self.touch {
            let [a, b] = t.ends.map(|i| i as usize);
            let (p, q) = (self.x.get(a), self.x.get(b));
            let depth = t.gap - (p - q).dot(t.normal);
            if (0.0..CROSSED).contains(&depth) {
                let e = t.normal * (0.5 * depth);
                self.x.set(a, p + e);
                self.x.set(b, q - e);
            }
        }
        if let Some(saddle) = self.saddle {
            for &[i, _] in &self.grid.lanes {
                let i = i as usize;
                let x = self.x.load(i);
                let (n, off) = saddle.off(x);
                let push = (zero - off).max(zero).min(Lane::all(0.03));
                self.x.store(i, x + n * push);
            }
        }
        // The flesh comes last. What he sits on is out of sight.
        let far = Lane::all(-BEYOND);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let x = self.x.load(i);
            let n = self.plane.load(i);
            let over = x.dot(n) - Lane::load(&self.depth, i);
            // Anything deeper lies beyond the far side of a limb.
            let push = over.below(far, zero, (zero - over).max(zero).min(Lane::all(0.03)));
            self.x.store(i, x + n * push);
        }
        for &(i, side) in &self.cuffs {
            let i = i as usize;
            let s = &self.present[side];
            let x = self.x.load(i);
            let axis = Points::all(s.axis);
            let past = (x - Points::all(s.wrist)).dot(axis) - Lane::load(&self.slide, i);
            self.x.store(i, x - axis * past.max(zero));
        }
        if let (true, Some(g)) = (self.low, self.ground) {
            let n = Points::all(g.normal);
            let height = Lane::all(g.height + 0.003);
            for &[i, _] in &self.grid.lanes {
                let i = i as usize;
                let x = self.x.load(i);
                self.x.store(i, x + n * (height - x.dot(n)).max(zero));
            }
        }
    }

    /// Velocity from the distance travelled, with friction where it touched.
    #[inline(always)]
    fn move_on(&mut self, t: f32, dt: f32, rate: f32) {
        let (h, rate) = (Lane::all(1. / dt), Lane::all(rate));
        let (one, near) = (Lane::all(1.), Lane::all(0.0015));
        let [eased, far] = DROPS.map(Lane::all);
        let (up, floor) = match (self.low, self.ground) {
            (true, Some(g)) => (Points::all(g.normal), Lane::all(g.height + 0.0045)),
            _ => (Points::all(Vec3::Z), Lane::all(-FAR)),
        };
        let t = Lane::all(t);
        for &[i, _] in &self.grid.lanes {
            let i = i as usize;
            let (a, b) = (self.goal[0].load(i), self.goal[1].load(i));
            let goal = a + (b - a) * t;
            let off = self.x.load(i) - goal;
            let x = goal + off * (Lane::load(&self.stray, i) / off.length()).min(one);
            self.x.store(i, x);
            let v = (x - self.old.load(i)) * h;
            let carried = (b - a) * rate;
            let over = x.dot(self.plane.load(i)) - Lane::load(&self.depth, i);
            let above = off.dot(self.slide_way.load(i)) * Lane::load(&self.loose, i);
            let slip = far.below(above, eased, Lane::all(SLIP));
            let grip = over.below(near, slip, one);
            let grip = x.dot(up).below(floor, Lane::all(0.1), grip);
            let grip = match self.saddle {
                Some(saddle) => saddle.off(x).1.below(near, Lane::all(STICKS), grip),
                None => grip,
            };
            self.v.store(i, carried + (v - carried) * grip);
        }
    }

    /// Outward direction at every node, continuous across the seams.
    #[inline(always)]
    fn facing(&mut self) {
        self.grid.join(&mut self.x);
        self.grid.extend(&mut self.x);
        for &[i, s] in &self.grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let across = self.x.load(i + 1) - self.x.load(i - 1);
            let along = self.x.load(i + s) - self.x.load(i - s);
            let n = across.cross(along);
            self.normal.store(i, n * (Lane::all(1.) / n.length()));
        }
    }

    /// Turn of the threads at every node from the fitted drape. It keeps its
    /// direction where the cloth folds back on itself.
    #[inline(always)]
    fn turns(&mut self) {
        let (zero, one, half) = (Lane::all(0.), Lane::all(1.), Lane::all(0.5));
        // Cosine and sine of half an angle.
        let halve =
            |cosine: Lane| [one + cosine, one - cosine].map(|v| (v * half).max(zero).sqrt());
        for &[i, s] in &self.grid.lanes {
            let (i, s) = (i as usize, s as usize);
            let skin = Turns {
                v: self.turn.load(i),
                w: Lane::load(&self.turn_w, i),
            };
            // First the shortest way from the fitted normal to the present one.
            let from = skin.rotate(self.outward.load(i));
            let normal = self.normal.load(i);
            let axis = from.cross(normal);
            let size = axis.length();
            let way = self.slide_way.load(i);
            let tiny = Lane::all(1e-3);
            let axis = Points {
                x: size.below(tiny, way.x, axis.x / size),
                y: size.below(tiny, way.y, axis.y / size),
                z: size.below(tiny, way.z, axis.z / size),
            };
            let [w, v] = halve(from.dot(normal));
            let turn = Turns { v: axis * v, w }.after(skin);
            // Then round the normal, until the threads lie as they do now.
            // A thread that is pushed together says little about its direction.
            let across = self.x.load(i + 1) - self.x.load(i - 1);
            let along = self.x.load(i + s) - self.x.load(i - s);
            let [a, b] = [0, 1].map(|k| turn.rotate(self.grain[k].load(i)));
            let c = a.dot(across) + b.dot(along);
            let s = (a.cross(across) + b.cross(along)).dot(normal);
            let size = (c * c + s * s + Lane::all(1e-12)).sqrt();
            let [w, v] = halve(c / size);
            let v = s.below(zero, zero - v, v);
            let turn = Turns { v: normal * v, w }.after(turn).unit();
            self.fold.store(i, turn.v);
            turn.w.store(&mut self.spin, i);
        }
    }

    /// Position and turn of every node from the fitted drape.
    #[inline(always)]
    fn surface(&mut self, out: &mut [Correction], root: Vec3) {
        self.turns();
        let turn = |i: usize, fold: &Field, w: &[f32]| fold.get(i).extend(w[i]);
        for group in self.grid.groups() {
            let first = turn(group[0] as usize, &self.fold, &self.spin);
            let mut sum = Vec4::ZERO;
            for &i in group {
                let q = turn(i as usize, &self.fold, &self.spin);
                sum += if q.dot(first) < 0. { -q } else { q };
            }
            let sum = sum.normalize_or(Vec4::W);
            for &i in group {
                self.fold.set(i as usize, sum.truncate());
                self.spin[i as usize] = sum.w;
            }
        }
        let root = Points::all(root);
        let (out, over) = out.split_at_mut(self.grid.slot.len());
        let (mut out, mut over) = (out.iter_mut(), over.iter_mut());
        for row in &self.grid.rows {
            for c in (0..row.count as usize).step_by(WIDE) {
                let i = row.first as usize + c;
                let turn = Turns {
                    v: self.fold.load(i),
                    w: Lane::load(&self.spin, i),
                };
                let (x, some) = (self.x.load(i) - root, row.count as usize - c);
                for v in Correction::eight(x, turn).into_iter().take(some) {
                    *out.next().unwrap() = v;
                }
                if let Some(it) = &self.over {
                    let x = x + it.off(i, self.normal.load(i));
                    for v in Correction::eight(x, turn).into_iter().take(some) {
                        *over.next().unwrap() = v;
                    }
                }
            }
        }
    }
}

/// Pull a thread back to its length. It folds where it is too short.
#[inline(always)]
fn draw(d: Points, long: Lane) -> Points {
    let size = d.length();
    d * ((size - long).max(Lane::all(0.)) / size)
}

/// How far the ends of a thread have to part until it runs on again.
#[inline(always)]
fn spread(d: Points, way: Points, least: Lane) -> Points {
    way * (least - d.dot(way)).max(Lane::all(0.))
}

#[inline(always)]
fn lean(d: Points, rest: Lane, cell: Lane, free: [Lane; 2]) -> Points {
    let zero = Lane::all(0.);
    let size = d.length();
    let over = size - rest;
    let [long, short] = free.map(|v| rest * v);
    let locked = (over - long).max(zero) - (zero - over - short).max(zero);
    let share = over * Lane::all(0.03) + locked * Lane::all(0.2);
    d * (share * cell / size)
}
