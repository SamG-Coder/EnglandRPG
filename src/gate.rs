//! A double gate, exported standing open. The player takes the free end
//! and moves with it. Both collision tests and path tracing use that pose.
//! A closed leaf rests against its mate. There is no secured state yet.

use crate::{
    footing::{Footing, Obstacle},
    motion::{Kind, Pose},
    scene::{Camera, Scene},
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec2, Vec3};
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Leaf {
    part: String,
    pivot: [f32; 3],
    horn: [f32; 3],
    turn: f32,
    #[serde(skip)]
    index: usize,
    #[serde(skip)]
    centre: Vec2,
    #[serde(skip)]
    half: Vec2,
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gate {
    leaves: [Leaf; 2],
    #[serde(skip)]
    shut: [f32; 2],
    #[serde(skip)]
    reopen: [bool; 2],
    #[serde(skip)]
    action: Option<Action>,
    /// The leaf that somebody else has in his hand.
    #[serde(skip)]
    pub held: Option<usize>,
}

/// Where one stands who has hold of a leaf: so far from the hinge, and so far
/// beside its middle.
const HOLD: Vec2 = Vec2::new(1.40, 0.525);
/// Somebody else stands nearer to it, with his hand on the top rail.
const BESIDE: f32 = 0.46;
/// His hand is so far from the hinge. The rail runs so far beside the hinge,
/// on the side of the yard, and its upper edge is so far above it. Towards the
/// free end it hangs by this share of the way.
const RAIL: f32 = 1.44;
const ASIDE: f32 = 0.061;
const EDGE: f32 = 0.972;
const HANGS: f32 = 0.017;
/// Nobody is nearer to a leaf that turns, from its side to his middle.
const ROOM: f32 = 0.32;

impl Leaf {
    fn origin(&self) -> Vec2 {
        Vec3::from(self.pivot).truncate()
    }
    fn basis(&self, q: f32) -> (Vec2, Vec2) {
        let angle = Vec2::from_angle((q - 1.) * self.turn);
        (angle.rotate(Vec2::NEG_Y * self.turn.signum()), -angle)
    }

    fn handle(&self, q: f32) -> Vec3 {
        self.matrix(q).transform_point3(self.horn.into())
    }
    fn matrix(&self, q: f32) -> Mat4 {
        let p = Vec3::from(self.pivot);
        let rot = Quat::from_rotation_z(self.turn * q);
        Mat4::from_rotation_translation(rot, p - rot * p)
    }
    fn solid(&self, q: f32) -> Obstacle {
        let (u, v) = self.basis(q);
        Obstacle {
            centre: self.origin() + u * self.centre.x + v * self.centre.y,
            along: u,
            half: self.half,
        }
    }

    fn bind(&mut self, scene: &mut Scene, side: f32) -> Result<()> {
        let pivot = Vec3::from(self.pivot);
        let horn = Vec3::from(self.horn);
        ensure!(
            pivot.is_finite()
                && horn.is_finite()
                && pivot.abs().max_element() < 10000.
                && (1.5..=1.85).contains(&(self.turn * side)),
            "implausible gate swing"
        );
        let (u, v) = self.basis(0.);
        let grip = horn - pivot;
        ensure!(
            (1.5..=1.81).contains(&grip.truncate().dot(u))
                && grip.truncate().dot(v).abs() < 0.23
                && (0.61..1.1).contains(&grip.z),
            "grip does not lie on the free end of {}",
            self.part
        );
        let mut parts = scene
            .parts
            .iter_mut()
            .enumerate()
            .filter(|(_, p)| p.name == self.part);
        let (id, part) = parts.next().context("missing gate leaf")?;
        ensure!(
            parts.next().is_none() && part.kind == Kind::Static && part.count > 0,
            "invalid gate part {}",
            self.part
        );
        // Measure the envelope of the actual packed vertices, including
        // ironwork, tie and wooden horn, in the local frame of this leaf.
        let ids = &scene.indices[3 * part.first as usize..3 * (part.first + part.count) as usize];
        let mut lo = Vec3::INFINITY;
        let mut hi = Vec3::NEG_INFINITY;
        let mut nearest = f32::INFINITY;
        for &j in ids {
            let p = scene
                .vertices
                .get(j as usize)
                .context("invalid gate vertex")?
                .position
                .truncate();
            let d = p - pivot;
            let local = Vec3::new(d.truncate().dot(u), d.truncate().dot(v), d.z);
            nearest = nearest.min(p.distance_squared(horn));
            lo = lo.min(local);
            hi = hi.max(local);
        }
        ensure!(
            lo.cmpge(Vec3::new(-0.09, -0.19, -0.13)).all()
                && hi.cmple(Vec3::new(1.78, 0.24, 1.30)).all()
                && lo.x < 0.09
                && hi.x > 1.68
                && hi.z > 0.9
                && lo.z < 0.1
                && nearest < 0.04f32.powi(2),
            "gate hardware or hinge does not match {} ({lo} .. {hi})",
            self.part
        );
        self.centre = 0.5 * (lo + hi).truncate();
        self.half = 0.5 * (hi - lo).truncate() + Vec2::splat(0.011);
        self.index = id;
        part.kind = Kind::Interactive;
        Ok(())
    }
}

#[derive(Clone, Copy)]
struct Action {
    start: Camera,
    elapsed: f32,
    align: f32,
    duration: f32,
    index: usize,
    from: f32,
    to: f32,
    offset: Vec2,
}

fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Action {
    fn sample(&self, leaf: &Leaf) -> (f32, Vec2, Vec3) {
        let t = ease(self.elapsed / self.align);
        let f = ease((self.elapsed - self.align) / self.duration);
        // Return the exact endpoint even after interrupting a swing. The
        // route across the yard is unlocked only by two fully open leaves.
        let q = if self.elapsed >= self.align + self.duration {
            self.to
        } else {
            self.from + (self.to - self.from) * f
        };
        let (u, v) = leaf.basis(q);
        let stance = leaf.origin() + self.offset.x * u + self.offset.y * v;
        let xy = self.start.eye.truncate().lerp(stance, t);
        // Look a little above the hand to retain the latching stile and
        // the way beyond it. Preserve the lens and initial gaze on entry.
        let hand = leaf.handle(q);
        let look = (hand.truncate() - xy).extend(-0.36).normalize_or_zero();
        (q, xy, self.start.forward.lerp(look, t).normalize_or_zero())
    }
}

impl Gate {
    pub fn bind(&mut self, scene: &mut Scene) -> Result<()> {
        let [south, north] = &mut self.leaves;
        south.bind(scene, -1.)?;
        north.bind(scene, 1.)?;
        ensure!(
            (north.origin() - south.origin()).abs_diff_eq(Vec2::new(0., 3.5), 0.01)
                && south.handle(1.).distance(north.handle(1.)) < 0.19,
            "gate leaves do not meet"
        );
        Ok(())
    }
    pub fn obstacles(&self) -> [Obstacle; 2] {
        std::array::from_fn(|i| self.leaves[i].solid(self.shut[i]))
    }
    /// How far each leaf has turned.
    pub fn shut(&self) -> [f32; 2] {
        self.shut
    }
    #[cfg(test)]
    pub fn apply(&self, pose: &mut Pose) {
        self.show(pose, self.shut);
    }
    pub fn show(&self, pose: &mut Pose, shut: [f32; 2]) {
        for (leaf, shut) in self.leaves.iter().zip(shut) {
            pose.transforms[leaf.index] = leaf.matrix(shut);
        }
    }
    pub fn busy(&self) -> bool {
        self.action.is_some()
    }
    /// Where somebody stands who has hold of a leaf when it has turned so far,
    /// on the side of the yard with 1 or on that of the lane with -1.
    pub fn stance(&self, index: usize, shut: f32, side: f32) -> Vec2 {
        let leaf = &self.leaves[index];
        let (u, v) = leaf.basis(shut);
        leaf.origin() + u * HOLD.x + v * (leaf.centre.y + BESIDE * side)
    }

    /// Where his hand lies on the top rail now, and the way along it to its
    /// free end.
    pub fn rail(&self, index: usize) -> [Vec3; 2] {
        let leaf = &self.leaves[index];
        let (u, v) = leaf.basis(self.shut[index]);
        let at = u * RAIL + v * ASIDE;
        let along = u.extend(-HANGS).normalize();
        [
            Vec3::from(leaf.pivot) + at.extend(EDGE - HANGS * RAIL),
            along,
        ]
    }

    /// The free end of a leaf that has turned so far, and the side of the
    /// yard there.
    pub fn end(&self, index: usize, shut: f32) -> [Vec2; 2] {
        let leaf = &self.leaves[index];
        let (u, v) = leaf.basis(shut);
        [leaf.origin() + u * (leaf.centre.x + leaf.half.x), v]
    }

    /// Points along a leaf as it stands now, from its hinge to its free end.
    pub fn along(&self, index: usize) -> impl Iterator<Item = Vec2> {
        let from = self.leaves[index].origin();
        let [to, _] = self.end(index, self.shut[index]);
        (0..=8).map(move |n| from.lerp(to, n as f32 / 8.))
    }

    /// How far a leaf has to turn so that this point is where one stands who
    /// has hold of it.
    pub fn turned(&self, index: usize, side: f32, at: Vec2) -> f32 {
        let leaf = &self.leaves[index];
        let open = self.stance(index, 0., side) - leaf.origin();
        (open.angle_to(at - leaf.origin()) / leaf.turn).clamp(0., 1.)
    }

    /// Whether a leaf could turn so far without touching anybody.
    pub fn admitted(&self, index: usize, shut: f32, others: &[Vec2]) -> bool {
        let solid = self.leaves[index].solid(shut);
        others.iter().all(|p| solid.distance(*p) > ROOM)
    }

    /// Somebody who has hold of a leaf has turned it so far.
    pub fn turn(&mut self, floor: &mut Footing, index: usize, shut: f32) {
        self.shut[index] = shut;
        self.reopen[index] = shut > 0.5;
        floor.moving[index] = self.leaves[index].solid(shut);
    }

    /// Where one takes hold of a leaf.
    pub fn hand(&self, index: usize) -> Vec3 {
        self.leaves[index].handle(self.shut[index])
    }
    /// A place beside the free end, on the lane side when shut.
    pub fn beside(&self, index: usize) -> Vec2 {
        let leaf = &self.leaves[index];
        let (u, v) = leaf.basis(self.shut[index]);
        leaf.origin() + u * 1.37 - v * 0.56
    }
    pub fn open(&self) -> bool {
        self.shut == [0., 0.] && !self.busy()
    }
    pub fn reset(&mut self, floor: &mut Footing) {
        self.set(floor, [false; 2]);
    }

    /// Leave each leaf shut or open.
    pub fn set(&mut self, floor: &mut Footing, shut: [bool; 2]) {
        self.shut = shut.map(|shut| f32::from(u8::from(shut)));
        self.reopen = shut;
        self.action = None;
        let own = self.obstacles();
        floor.moving[..own.len()].copy_from_slice(&own);
    }

    /// Both leaves have come to rest shut.
    pub fn closed(&self) -> bool {
        self.shut == [1., 1.] && !self.busy()
    }

    /// A grounded inspection start beside the actual horn, on the lane
    /// side when shut. It moves with the leaf rather than cutting into it.
    pub fn visit(&self, floor: &Footing, index: usize) -> Option<Camera> {
        let pos = self.beside(index);
        if !floor.clear(pos) {
            return None;
        }
        let eye = floor.step(pos.extend(0.), Vec3::ZERO);
        Camera::new(eye, self.hand(index) + 0.24 * Vec3::Z, 87.).ok()
    }

    fn target(&self, viewer: Camera) -> Option<usize> {
        // Looking at a horn picks one leaf even when the two meet.
        let mut best = None;
        let mut high = -1.;
        let bearing = viewer.forward.truncate().normalize_or_zero();
        for (i, leaf) in self.leaves.iter().enumerate() {
            if self.held == Some(i) {
                continue;
            }
            let d = leaf.handle(self.shut[i]) - viewer.eye;
            let xy = d.truncate().length();
            // Pitch limits reach, but rank by bearing. Looking just over
            // a grip otherwise favours the further horn at a closed seam.
            let alignment = bearing.dot(d.truncate().normalize_or_zero());
            if (0.26..=1.25).contains(&xy)
                && (-1.19..=-0.31).contains(&d.z)
                && viewer.forward.dot(d.normalize_or_zero()) > 0.54
                && alignment > high
            {
                high = alignment;
                best = Some(i);
            }
        }
        best
    }

    pub fn hint(&self, viewer: Camera, loaded: bool) -> &'static str {
        if self.busy() {
            return "X   Stop swinging the gate";
        }
        let Some(i) = self.target(viewer) else {
            return "";
        };
        if loaded {
            return "You need a free hand for the gate";
        }
        match (i, self.reopen[i]) {
            (0, false) => "X   Close the south gate leaf",
            (0, true) => "X   Open the south gate leaf",
            (_, false) => "X   Close the north gate leaf",
            (_, true) => "X   Open the north gate leaf",
        }
    }

    /// Check the approach and both sides of the entire swing against the
    /// active footing first. No clearance through a post, wall or other leaf
    /// is granted by pressing the interaction key.
    fn admits(&self, mut action: Action, floor: &Footing) -> bool {
        let leaf = &self.leaves[action.index];
        let mut moving = floor.moving.clone();
        let mut eye = action.start.eye.truncate();
        let reach = eye.distance(leaf.origin()).max(action.offset.length()) + 0.01;
        let clear = floor.nearby(leaf.origin(), reach);
        // At most 11 mm of free-end travel at peak angular velocity.
        for j in 1..=720 {
            action.elapsed = (action.align + action.duration) * (j as f32 / 720.);
            let (q, pos, _) = action.sample(leaf);
            moving[action.index] = leaf.solid(q);
            if !clear(eye, pos, &moving) {
                return false;
            }
            eye = pos;
        }
        true
    }

    /// Whether the leaf would come upon one of these men on its way.
    fn meets(&self, index: usize, [from, to]: [f32; 2], men: &[Vec2]) -> bool {
        const PARTS: i32 = 36;
        let solid = |k| self.leaves[index].solid(from + (to - from) * k as f32 / PARTS as f32);
        // It can always leave somebody who stands close beside it.
        let near = |p: &Vec2| solid(0).distance(*p).min(ROOM);
        (1..=PARTS).any(|k| men.iter().any(|p| solid(k).distance(*p) < near(p)))
    }

    /// None means another nearby object may handle the key. A message
    /// reports rejection. The empty string signals a successful interaction.
    /// `men` are those who stand there without being a solid of the floor.
    pub fn interact(
        &mut self,
        c: Camera,
        floor: &Footing,
        loaded: bool,
        men: &[Vec2],
    ) -> Option<&'static str> {
        if let Some(a) = self.action.take() {
            // Cancelling before the gate has turned must not change the next
            // available direction. Mid-travel the next press reverses it.
            if self.shut[a.index] == a.from {
                self.reopen[a.index] = a.to == 0.;
            }
            return Some("");
        }
        let i = self.target(c)?;
        if loaded {
            return Some("You need a free hand for the gate");
        }
        let leaf = &self.leaves[i];
        let from = self.shut[i];
        let to = if self.reopen[i] { 0. } else { 1. };
        let (u, v) = leaf.basis(from);
        let offset = c.eye.truncate() - leaf.origin();
        let side = if offset.dot(v) > leaf.centre.y {
            1.
        } else {
            -1.
        };
        // Approach on the side where the player started. The outside
        // stance needs additional offset for the projecting brace.
        let grip = Vec2::new(HOLD.x, leaf.centre.y + HOLD.y * side);
        let distance = (grip.x * u + grip.y * v - offset).length();
        let a = Action {
            start: c,
            elapsed: 0.,
            align: (distance * 1.25).clamp(0.31, 1.51),
            duration: 2.78 * (to - from).abs().max(0.12),
            index: i,
            from,
            to,
            offset: grip,
        };
        if !self.admits(a, floor) {
            return Some("Step closer to the free end of the gate");
        }
        if self.meets(i, [from, to], men) {
            return Some("Somebody stands in the way of the gate");
        }
        self.action = Some(a);
        self.reopen[i] = to == 1.;
        Some("")
    }

    pub fn advance(&mut self, floor: &mut Footing, camera: &mut Camera, dt: f32) {
        let Some(mut a) = self.action else { return };
        let leaf = &self.leaves[a.index];
        let stop = (a.elapsed + dt).min(a.align + a.duration);
        let mut eye = camera.eye;
        while a.elapsed < stop {
            a.elapsed = (a.elapsed + 1. / 240.).min(stop);
            let (q, xy, forward) = a.sample(leaf);
            let solid = leaf.solid(q);
            let old = std::mem::replace(&mut floor.moving[a.index], solid);
            let next = floor.step(eye, (xy - eye.truncate()).extend(0.));
            if !next.truncate().abs_diff_eq(xy, 0.0001) {
                floor.moving[a.index] = old;
                self.action = None;
                return;
            }
            self.shut[a.index] = q;
            eye = next;
            camera.eye = eye;
            camera.forward = forward;
        }
        self.action = (a.elapsed < a.align + a.duration).then_some(a);
    }
}

#[cfg(test)]
pub(crate) mod tests;
