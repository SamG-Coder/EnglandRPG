//! The GPU half of an opened body. The fight sends complete new surfaces.
//! They join the wearer's spare range and follow the same joints and cloth as
//! the skin around them. The faces they replace collapse to nothing in the
//! structure's own copy of the indices, so every other reader is unaffected.
use super::{Binding, Dispatch, Places, Skinner, shader};
use crate::{
    accel::{Staging, World, deform::History, kernel::Kernel, opened::Region},
    gpu::{Buffer, Queue, Usage},
    people::{
        Rigid, Spare, Weights,
        cloth::{Attachment, Bend, Correction},
    },
    scene::Vertex,
};
use anyhow::{Context, Result, ensure};
use bytemuck::Zeroable;
use glam::{Quat, Vec2, Vec3, Vec4};
use std::{
    borrow::Cow,
    sync::{Arc, Mutex},
};

/// Extra joints of one wearer, after the ones he was born with. A loose limb,
/// the far side of a broken bone and the cloth of a loose sleeve follow their
/// own.
pub(crate) const EXTRA: usize = 40;

/// A sleeve that has come away with an arm has nobody to hold it up, and sinks
/// onto the arm. This many rows move its cloth, evenly around the forearm from
/// x towards y. All turn with the arm, so two of them blend to a plain shift.
pub(crate) const AROUND: usize = 8;

/// The arm in such a sleeve, as the last frame showed it.
pub(crate) struct Arm {
    /// The row that moved the forearm, and the first one of its sleeve.
    pub like: u8,
    pub rows: u8,
    /// Points of its skin all around.
    pub skin: Vec<(Vec3, Weights)>,
    /// Height of the elbow. Above it the sleeve keeps its shape.
    pub elbow: f32,
    /// Cloth that stands this far off the skin goes all the way.
    pub loose: f32,
}

/// What moves a stretch of new points.
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Follow {
    Joints,
    Cloth,
    Stiff(Stiff),
}

/// Cloth that has come away with a limb. It keeps the shape it had in the
/// last frame, as seen from one joint, and follows a row of its own.
#[derive(Clone, Copy, PartialEq)]
pub(crate) struct Stiff {
    pub like: u8,
    pub row: u8,
}

/// The binding of a point of sewn cloth and its place in the weave.
pub(crate) type Sewn = (Binding, Attachment);

/// What some existing points get, in stretches of IDs that follow each other.
pub(crate) struct Runs<T> {
    /// First ID and length of each stretch.
    pub spans: Vec<(u32, u32)>,
    pub items: Vec<T>,
}

impl<T> Default for Runs<T> {
    fn default() -> Self {
        Self {
            spans: vec![],
            items: vec![],
        }
    }
}

impl<T> Extend<(u32, T)> for Runs<T> {
    fn extend<I: IntoIterator<Item = (u32, T)>>(&mut self, points: I) {
        for (id, item) in points {
            match self.spans.last_mut() {
                Some(span) if span.0 + span.1 == id => span.1 += 1,
                _ => self.spans.push((id, 1)),
            }
            self.items.push(item);
        }
    }
}

/// One change to one man, complete in itself and applied in order.
#[derive(Default)]
pub(crate) struct Edit {
    pub actor: usize,
    /// Which of the scene's rooms he has.
    pub room: usize,
    /// Forget every earlier change first.
    pub reset: bool,
    /// Start of `vertices` in the spare range.
    pub first: u32,
    pub vertices: Vec<Vertex>,
    pub bindings: Vec<Binding>,
    pub ties: Vec<Attachment>,
    /// Lengths of consecutive stretches of these.
    pub runs: Vec<(u32, Follow)>,
    /// Spare part, first face within it, and faces of global vertex IDs.
    pub faces: Vec<(usize, u32, Vec<[u32; 3]>)>,
    /// Faces to hide or restore, by part and by face within the part.
    pub replaced: Vec<(usize, u32, [u32; 3])>,
    /// Existing vertices that now follow other joints.
    pub rebound: Runs<Binding>,
    /// The same for hair, always all three corners of a ring.
    pub hair: Runs<Binding>,
    /// Existing points of cloth that join the weave again, or leave it.
    pub retied: Runs<Option<Attachment>>,
    /// Bones that broke under his clothes.
    pub bends: Vec<Bend>,
    /// Existing points of sewn cloth that now follow a limb instead.
    pub stiff: Vec<(Stiff, Runs<Sewn>)>,
    /// The arm that all this loose cloth sinks onto.
    pub arm: Option<Arm>,
}

impl Edit {
    /// How many existing points something else moves from now on.
    pub fn moved(&self) -> usize {
        let sewn = self.stiff.iter().map(|s| s.1.items.len());
        self.rebound.items.len() + self.hair.items.len() + sewn.sum::<usize>()
    }
}

/// Shared with the renderer. An edit leaves the queue once it is recorded,
/// so a dropped or repeated frame can neither lose nor repeat one.
#[derive(Clone, Default)]
pub(crate) struct Opened {
    pub edits: Arc<Mutex<Vec<Edit>>>,
    /// Joints that replace or follow the ones in each actor's own pose.
    pub rows: Vec<Vec<(u8, Rigid)>>,
    /// One bit for each of whom some part is falling away from the rest.
    pub falling: u64,
}

impl Opened {
    /// Whether a wound of this man still has to be laid in.
    pub fn waits(&self, man: usize) -> bool {
        let edits = self.edits.lock().unwrap_or_else(|e| e.into_inner());
        edits.iter().any(|e| e.actor == man)
    }
}

impl std::fmt::Debug for Opened {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("Opened")
    }
}

pub(super) struct Extra {
    room: usize,
    kernel: Kernel<Dispatch>,
    binding: Buffer,
    ties: Buffer,
    /// Roughness and specular weight.
    finish: Buffer,
    /// Place of the spare range in the bound run of positions.
    lead: u32,
    runs: Vec<Dispatch>,
    /// Runs that have no position of the previous frame yet.
    fresh: usize,
}

fn bytes<T>(count: u32) -> u64 {
    u64::from(count) * size_of::<T>() as u64
}

/// Where the new values of some existing points go: with those of the man
/// himself, then with those of the points that earlier wounds added. `first`
/// tells where the values of one of his surfaces begin.
fn copies<T>(
    spans: &[(u32, u32)],
    parts: &[Dispatch],
    prefix: u32,
    spare: &Spare,
    first: impl Fn(&Dispatch) -> u32,
) -> Result<[Vec<Region>; 2]> {
    let mut to = [vec![], vec![]];
    let mut from = 0;
    for &(mut id, mut left) in spans {
        while left != 0 {
            let (whose, at, count) = if spare.vertices.contains(&id) {
                (1, id - spare.vertices.start, left)
            } else {
                let id = id - prefix;
                let part = parts
                    .iter()
                    .find(|p| (p.vertex..p.vertex + p.count).contains(&id))
                    .context("a moved point outside of every surface")?;
                let at = id - part.vertex;
                // The next surface may keep its values elsewhere.
                let count = left.min(part.count - at);
                (0, first(part).saturating_add(at), count)
            };
            to[whose].push((bytes::<T>(from), bytes::<T>(at), bytes::<T>(count)));
            from += count;
            id += count;
            left -= count;
        }
    }
    Ok(to)
}

impl Extra {
    fn new(
        s: &Skinner,
        (room, spare): (usize, &Spare),
        vertices: &Buffer,
        history: &History,
    ) -> Result<Self> {
        let count = spare.vertices.len() as u32;
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST;
        let g = &s.palette.gpu;
        let binding = Buffer::new(g, bytes::<Binding>(count), usage, false)?;
        let ties = Buffer::new(g, bytes::<Attachment>(count), usage, false)?;
        let finish = Buffer::new(g, bytes::<[f32; 2]>(count), usage, false)?;
        let (places, lead) = history.runs(spare.vertices.clone());
        let bound = places.map(|new| {
            let [bind, palette, live, ties, motion, finish] =
                [&binding, &s.palette, vertices, &ties, &s.motion, &finish].map(|b| b.desc()[0]);
            [bind, palette, live, new, ties, motion, finish]
        });
        Ok(Self {
            room,
            kernel: Kernel::new(g, shader(), bound)?,
            binding,
            ties,
            finish,
            lead,
            runs: vec![],
            fresh: 0,
        })
    }

    /// Write the positions to the run of this turn. Points that are new get
    /// a place in the frame before it too.
    pub fn record(&mut self, q: &Queue, turn: usize, seat: u32) {
        let pose = |turn, runs: &[Dispatch]| {
            for run in runs {
                let groups = run.count.div_ceil(128);
                self.kernel.dispatch(q.cmd, turn, &run.on(seat), groups);
            }
        };
        if self.fresh != 0 {
            pose(turn ^ 1, &self.runs[self.runs.len() - self.fresh..]);
            World::settle(q);
        }
        pose(turn, &self.runs);
        self.fresh = 0;
    }
}

impl Skinner {
    /// Somebody else has the room from now on. The last frame has retired.
    pub fn leave(&mut self, room: usize) {
        self.extra.take_if(|extra| extra.room == room);
    }

    /// Lay a wound in. Loose cloth keeps the shape of the last frame, so the
    /// next pose must not have begun.
    pub fn open(
        &mut self,
        stage: &mut Staging<'_>,
        spare: &Spare,
        places: Places<'_>,
        edit: &Edit,
    ) -> Result<()> {
        let Places {
            vertices,
            history,
            prefix,
            hair,
        } = places;
        self.solved()?;
        self.wounded = true;
        if self.extra.as_ref().is_none_or(|it| it.room != edit.room) {
            let room = (edit.room, spare);
            self.extra = Some(Extra::new(self, room, vertices, history)?);
        }
        let extra = self.extra.as_mut().unwrap();
        let (cloth, _) = self.cloth.as_mut().context("the clothing is away")?;
        if edit.reset {
            extra.runs.clear();
            extra.fresh = 0;
            cloth.mend();
        }
        for bend in &edit.bends {
            cloth.bend(bend);
        }
        let count = edit.vertices.len() as u32;
        let arm = edit.arm.as_ref();
        let arm = arm.and_then(|arm| Some((arm, self.shape.girth(arm)?)));
        let loosen = |b: Binding| arm.as_ref().map_or(b, |(arm, girth)| arm.loosen(girth, b));
        ensure!(
            edit.first + count <= spare.vertices.len() as u32
                && edit.bindings.len() == edit.vertices.len()
                && edit.ties.len() == edit.vertices.len()
                && edit.runs.iter().map(|r| r.0).sum::<u32>() == count,
            "invalid opened surface"
        );
        if count != 0 {
            let vertex = spare.vertices.start + edit.first;
            stage.place(&edit.vertices, vertices, bytes::<Vertex>(vertex - prefix))?;
            let mut bindings = Cow::Borrowed(&edit.bindings);
            let mut start = 0;
            for &(count, follow) in &edit.runs {
                let end = start + count as usize;
                if let Follow::Stiff(stiff) = follow {
                    let points = &mut bindings.to_mut()[start..end];
                    for (binding, tie) in points.iter_mut().zip(&edit.ties[start..end]) {
                        let fixed = self.shape.stiffen(stiff, binding, tie, cloth.state());
                        *binding = loosen(fixed);
                    }
                }
                start = end;
            }
            stage.place(&bindings, &extra.binding, bytes::<Binding>(edit.first))?;
            let finish: Vec<_> = (edit.vertices.iter())
                .map(|v| [v.position.w, v.normal.w])
                .collect();
            stage.place(&finish, &extra.finish, bytes::<[f32; 2]>(edit.first))?;
            stage.place(&edit.ties, &extra.ties, bytes::<Attachment>(edit.first))?;
            let mut at = edit.first;
            for &(count, follow) in edit.runs.iter().filter(|r| r.0 != 0) {
                let vertex = spare.vertices.start + at;
                extra.runs.push(Dispatch {
                    bind: at,
                    vertex: vertex - prefix,
                    position: extra.lead + at,
                    count,
                    cloth: if follow == Follow::Cloth {
                        at
                    } else {
                        u32::MAX
                    },
                    contact: 1,
                });
                extra.fresh += 1;
                at += count;
            }
        }
        let still = Attachment {
            corner: [cloth.len() as u16; 4],
            uv: [0; 2],
        };
        let mut rebind = |spans: &[(u32, u32)], values: &[Binding]| {
            let [own, new] = copies::<Binding>(spans, &self.parts, prefix, spare, |p| p.bind)?;
            stage.share(values, [(&own, &self.binding), (&new, &extra.binding)])
        };
        rebind(&edit.rebound.spans, &edit.rebound.items)?;
        if hair.is_none() {
            rebind(&edit.hair.spans, &edit.hair.items)?;
        }
        for (stiff, points) in &edit.stiff {
            let fix = |(b, tie): &Sewn| {
                let fixed = self.shape.stiffen(*stiff, b, tie, cloth.state());
                loosen(fixed)
            };
            let fixed: Vec<_> = points.items.iter().map(fix).collect();
            rebind(&points.spans, &fixed)?;
        }
        if let Some(hair) = hair {
            hair.rebind(stage, &edit.hair)?;
        }
        let mut retie = |spans: &[(u32, u32)], values: &[Attachment]| {
            let [own, new] = copies::<Attachment>(spans, &self.parts, prefix, spare, |p| p.cloth)?;
            stage.share(values, [(&own, &self.mapping), (&new, &extra.ties)])
        };
        let ties = edit.retied.items.iter().map(|t| t.unwrap_or(still));
        retie(&edit.retied.spans, &ties.collect::<Vec<_>>())?;
        for (_, points) in &edit.stiff {
            retie(&points.spans, &vec![still; points.items.len()])?;
        }
        Ok(())
    }
}

/// The joint rows of the last frame, to find where a point was drawn.
#[derive(Default)]
pub(super) struct Shape {
    pub rows: Vec<[[f32; 4]; 2]>,
}

/// Directions in which the width of an arm is known, and height of a ring.
const WAYS: usize = 2 * AROUND;
const RING: f32 = 0.008;

/// The outline of an arm in the bind pose of its forearm, ring by ring.
pub(crate) struct Girth {
    low: f32,
    rings: Vec<(Vec2, [f32; WAYS])>,
}

/// Place of a direction among `WAYS`.
fn way(d: Vec2) -> f32 {
    (d.y.atan2(d.x) / std::f32::consts::TAU).rem_euclid(1.) * WAYS as f32
}

impl Girth {
    pub(crate) fn new(points: &[Vec3]) -> Option<Self> {
        let low = points.iter().map(|p| p.z).reduce(f32::min)?;
        let high = points.iter().map(|p| p.z).reduce(f32::max)?;
        let ring = |p: &Vec3| ((p.z - low) / RING) as usize;
        let mut boxes =
            vec![[Vec2::INFINITY, Vec2::NEG_INFINITY]; ((high - low) / RING) as usize + 1];
        for p in points {
            let [a, b] = &mut boxes[ring(p)];
            *a = a.min(p.truncate());
            *b = b.max(p.truncate());
        }
        let blank = |[a, b]: &[Vec2; 2]| ((*a + *b) * 0.5, [0f32; WAYS]);
        let mut rings: Vec<_> = boxes.iter().map(blank).collect();
        for p in points {
            let (middle, wide) = &mut rings[ring(p)];
            let d = p.truncate() - *middle;
            let k = way(d).round() as usize % WAYS;
            wide[k] = wide[k].max(d.length());
        }
        // Where no point fell, the next one on either side counts.
        for (_, wide) in &mut rings {
            let known = *wide;
            for (k, w) in wide.iter_mut().enumerate().filter(|w| *w.1 == 0.) {
                let next = |step: usize| {
                    let mut ways = (1..WAYS).map(|i| known[(k + i * step) % WAYS]);
                    ways.find(|w| *w > 0.).unwrap_or(0.)
                };
                *w = next(1).max(next(WAYS - 1));
            }
        }
        let full = |r: &&(Vec2, [f32; WAYS])| r.1[0] > 0.;
        let mut last = *rings.iter().find(full)?;
        for r in &mut rings {
            if full(&&*r) {
                last = *r;
            }
            *r = last;
        }
        Some(Self { low, rings })
    }

    /// Middle of the arm at a height, and its half width all around.
    pub(crate) fn ring(&self, z: f32) -> (Vec2, [f32; WAYS]) {
        let last = self.rings.len() - 1;
        let at = ((z - self.low) / RING - 0.5).clamp(0., last as f32);
        let t = at.fract();
        let [a, b] = [at as usize, at as usize + 1].map(|i| &self.rings[i.min(last)]);
        let wide = std::array::from_fn(|k| a.1[k] + (b.1[k] - a.1[k]) * t);
        (a.0.lerp(b.0, t), wide)
    }

    /// How far a point stands off the skin, and its place among `WAYS`.
    pub(crate) fn gap(&self, p: Vec3) -> (f32, f32) {
        let (middle, wide) = self.ring(p.z);
        let out = p.truncate() - middle;
        let at = way(out);
        let (k, t) = (at as usize % WAYS, at.fract());
        let skin = wide[k] + (wide[(k + 1) % WAYS] - wide[k]) * t;
        (out.length() - skin, at)
    }
}

impl Arm {
    /// Let a point of the sleeve go its share of the way that the cloth on its
    /// side of the arm goes.
    pub(crate) fn loosen(&self, girth: &Girth, b: Binding) -> Binding {
        let (gap, at) = girth.gap(b.rest);
        let fade = ((self.elbow - b.rest.z) / 0.06).clamp(0., 1.);
        let share = ((gap - 0.0015) / self.loose).clamp(0., 1.) * fade;
        let at = at / 2.;
        let k = at as u8 % AROUND as u8;
        let far = (share * at.fract() * 65535.) as u16;
        let near = (share * 65535.) as u16 - far;
        Binding {
            joint: [
                b.joint[0],
                self.rows + k,
                self.rows + (k + 1) % AROUND as u8,
                0,
            ],
            weight: [u16::MAX - near - far, near],
            ..b
        }
    }
}

impl Shape {
    fn row(&self, row: u8) -> Option<Rigid> {
        let alone = Weights {
            joint: [row; 4],
            weight: [u16::MAX, 0],
        };
        (usize::from(row) < self.rows.len()).then(|| alone.resolve(&self.rows))
    }

    /// The outline of an arm, as seen from its forearm.
    fn girth(&self, arm: &Arm) -> Option<Girth> {
        let place = self.row(arm.like)?;
        let back = place.rotation.conjugate();
        let seen =
            |(p, w): &(Vec3, Weights)| back * (w.resolve(&self.rows).point(*p) - place.offset);
        Girth::new(&arm.skin.iter().map(seen).collect::<Vec<_>>())
    }

    /// The same sum as articulate.comp.
    fn place(&self, b: &Binding, tie: &Attachment, cloth: &[Correction]) -> (Vec3, Vec3) {
        let fitted = b.joint[3] != 0;
        let (mut p, mut n) = (Vec3::ZERO, b.normal);
        if !fitted {
            let skin = b.weights().resolve(&self.rows);
            (p, n) = (skin.point(b.rest), skin.rotation * n);
        }
        let [u, v] = tie.uv.map(|t| f32::from(t) / 65535.);
        let mut turn = Vec4::ZERO;
        for (k, w) in [(1. - u) * (1. - v), u * (1. - v), (1. - u) * v, u * v]
            .into_iter()
            .enumerate()
        {
            let Some(c) = cloth.get(usize::from(tie.corner[k])) else {
                continue;
            };
            p += c.displacement.truncate() * w;
            turn += c.rotation * if turn.dot(c.rotation) < 0. { -w } else { w };
        }
        let turn = Quat::from_vec4(turn.normalize_or(Vec4::W));
        if fitted {
            p += turn * b.rest;
        }
        (p, turn * n)
    }

    fn stiffen(
        &self,
        stiff: Stiff,
        b: &Binding,
        tie: &Attachment,
        cloth: &[Correction],
    ) -> Binding {
        let Some(place) = self.row(stiff.like) else {
            return *b;
        };
        let (p, n) = self.place(b, tie, cloth);
        let back = place.rotation.conjugate();
        Binding {
            rest: back * (p - place.offset),
            normal: back * n,
            joint: [stiff.row, stiff.row, stiff.row, 0],
            weight: [u16::MAX, 0],
        }
    }
}

impl Binding {
    /// A point that follows up to three joints.
    pub(crate) fn skin(rest: Vec3, normal: Vec3, w: Weights) -> Self {
        Self {
            rest,
            normal,
            joint: w.joint,
            weight: w.weight,
        }
    }

    pub(in crate::accel) fn weights(&self) -> Weights {
        let Self { joint, weight, .. } = *self;
        Weights { joint, weight }
    }

    /// Where it is when every row it follows has only shifted.
    #[cfg(test)]
    pub(crate) fn drawn(&self, shift: impl Fn(u8) -> Vec3) -> Vec3 {
        let [a, b] = self.weight;
        let share = [a, b, u16::MAX - a - b].map(|w| f32::from(w) / 65535.);
        let rows = self.joint.into_iter().zip(share);
        rows.fold(self.rest, |p, (row, w)| p + shift(row) * w)
    }

    #[cfg(test)]
    pub(crate) fn told<T: std::fmt::Debug>(&self, rows: impl Fn(Weights) -> T) -> String {
        let rows = rows(self.weights());
        format!("{:.5} with {rows:?} {}", self.rest, self.joint[3])
    }

    /// Whether the same things move two points. `rows` names those of weights.
    #[cfg(test)]
    pub(crate) fn alike<T: PartialEq>(&self, b: &Self, rows: impl Fn(Weights) -> T) -> bool {
        let rows = |b: &Self| rows(b.weights());
        let cell = self.joint[3] != 0;
        self.rest == b.rest
            && self.normal == b.normal
            && self.joint[3] == b.joint[3]
            && if cell {
                self.weight == b.weight
            } else {
                rows(self) == rows(b)
            }
    }

    /// A point that follows its own cell of sewn cloth. `bind` is where it
    /// was before anything moved and only serves the marks on the surface.
    pub(crate) fn cell(offset: Vec3, normal: Vec3, bind: Vec3) -> Self {
        Self {
            rest: offset,
            normal,
            joint: [0, 0, 0, 1],
            weight: super::rest_word(bind),
        }
    }
}

impl Default for Binding {
    fn default() -> Self {
        Self::zeroed()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_moved_point_is_found_on_either_side_of_the_spare_room() {
        let part = |vertex, count, bind| Dispatch {
            vertex,
            count,
            bind,
            ..Dispatch::zeroed()
        };
        // His skin, the room for wounds and then his hair.
        let parts = [part(0, 10, 0), part(50, 6, 10)];
        let spare = Spare {
            vertices: 110..150,
            parts: 0..0,
        };
        let spans = [(104, 3), (112, 2), (151, 4)];
        let [own, new] = copies::<u8>(&spans, &parts, 100, &spare, |p| p.bind).unwrap();
        assert_eq!(own, [(0, 4, 3), (5, 11, 4)]);
        assert_eq!(new, [(3, 2, 2)]);
        assert!(copies::<u8>(&[(150, 7)], &parts, 100, &spare, |p| p.bind).is_err());
    }
}
