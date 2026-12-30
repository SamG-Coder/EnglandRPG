//! Hair as round threads, on cards that know linear swept spheres. A tube
//! takes three corners for each ring and six faces from one ring to the next.
//! A thread takes a middle, a radius and one number. Nearly all that a man
//! has on the card is hair, so this decides how many people can be there.
use super::{
    Buffer, Geometry, Part, Scene, Staging, Usage, Vertex,
    articulate::{Binding, Runs},
    away::{self, Turns},
    crowd,
    opened::Region,
};
use crate::{
    gpu::swept::Chains,
    people::{Actor, Piece, Weights, weights},
    scene::hair::{RING, SIDES, Tail},
};
use anyhow::{Result, ensure};
use ash::vk::DescriptorBufferInfo;
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};
use std::{ops::Range, sync::Arc};

/// Half the width of a tube, taken over all sides, if its corners lie at a
/// distance of one from its axis. A thread is as wide as the tube that it
/// replaces. The same number stands in hair.glsl.
const WIDTH: f32 = 0.827;

/// The middle of a ring and the radius of the thread there.
pub(super) fn middle(ring: [Vec3; RING]) -> Vec4 {
    let middle = ring.iter().sum::<Vec3>() / RING as f32;
    let far = ring.iter().map(|p| p.distance(middle)).sum::<f32>() / RING as f32;
    middle.extend(WIDTH * far)
}

pub(super) fn corners(ring: &[Vertex; RING]) -> [Vec3; RING] {
    ring.map(|v| v.position.truncate())
}

/// Colour and roughness of a ring. Square roots keep dark shades apart.
pub(super) fn look(ring: &[Vertex; RING]) -> [u8; 4] {
    let v = &ring[0];
    let [r, g, b, _] = v.color.to_array().map(f32::sqrt);
    [r, g, b, v.position.w].map(|x| (255. * x.min(1.)).round() as u8)
}

/// What the shaders need to find a thread, see hair.glsl.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Threads {
    pieces: u64,
    looks: u64,
    rest: u64,
    now: u64,
    before: u64,
    first: u32,
    specular: f32,
    /// One more than the last face.
    end: u32,
    /// The optional two-channel pigment array occupies the old padding.
    pigment_count: u32,
    pigments: u64,
}
const _: () = assert!(size_of::<Threads>() == 64);

/// All hair of a scene. The rings and the pieces between them keep the order
/// in which their corners and faces lie in the scene.
pub(super) struct Hair {
    first: u32,
    face: u32,
    end: u32,
    specular: f32,
    /// The middles before anything moved, with the radius.
    pub rest: Arc<Buffer>,
    pub binding: Arc<Buffer>,
    /// The first ring of each piece on skin that can be bare, and how much
    /// farther on in `binding` lies what moves it then.
    bare: Vec<[u32; 2]>,
    pub looks: Arc<Buffer>,
    pigments: Option<Buffer>,
    /// The middles in this frame and in the last one. They take turns like
    /// the positions of everything else that moves.
    pub middles: Turns,
    /// The ring that each piece begins with. The next one ends it.
    pub pieces: Arc<Buffer>,
    /// The first ring of everybody whose near form comes and goes.
    pub near: Vec<u32>,
}

/// The rings of a piece, if it is hair. `first` is the first corner of all hair.
fn rings_of(first: u32, piece: &Piece) -> Option<Range<u32>> {
    let first = piece.range.start.checked_sub(first)? / RING as u32;
    Some(first..first + piece.range.len() as u32 / RING as u32)
}

impl Hair {
    /// `absent` are not there at first.
    pub fn upload(
        stage: &mut Staging<'_>,
        s: &Scene,
        tail: &Tail,
        absent: &[usize],
    ) -> Result<Self> {
        let rings = s.vertices[tail.vertex as usize..].as_chunks::<RING>().0;
        let faces = &s.indices[3 * tail.triangle as usize..];
        let pieces = faces.as_chunks::<{ 3 * SIDES }>().0;
        let mut binding = vec![Weights::default(); rings.len()];
        for actor in &s.actors {
            bind(actor, tail, rings, &mut binding);
        }
        let mut follows = vec![false; rings.len() + 1];
        for piece in pieces {
            follows[(piece[0] - tail.vertex) as usize / RING + 1] = true;
        }
        let mut bare = vec![];
        for actor in &s.actors {
            bare.extend(uncover(actor, tail, rings, &follows, &mut binding));
        }
        let input =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let (near, open) = crowd::rings(s.crowd.as_ref(), binding.len())?;
        let open = open as usize;
        let all = s.crowd.as_ref().and_then(|it| it.pieces()).unwrap_or(0) as usize;
        let place = |ring: &_| middle(corners(ring)).truncate();
        let moving = input | Usage::TRANSFER_SRC;
        let owners = away::owners(s, absent, |piece| rings_of(tail.vertex, piece));
        // A native groom carries the two absorption parameters as signed
        // floats. Keep the full precision of the triangular fallback. Only
        // fitted rings have these values, never the extra crowd capacity.
        let native = tail
            .locks
            .iter()
            .any(|(i, _)| s.parts[*i].name.starts_with("Nobody | "));
        let pigments = if native {
            Some(stage.upload_each(
                rings,
                |ring| [ring[0].uv.x, ring[0].uv.y],
                Usage::SHADER_DEVICE_ADDRESS,
            )?)
        } else {
            None
        };
        Ok(Self {
            first: tail.vertex,
            face: tail.triangle,
            end: tail.end,
            specular: tail.specular,
            rest: stage.upload_open(rings, open, |ring| middle(corners(ring)), input)?,
            binding: stage.upload_open(&binding, open, |own| *own, Usage::empty())?,
            bare,
            pigments,
            looks: stage.upload_open(rings, open, look, Usage::SHADER_DEVICE_ADDRESS)?,
            middles: Turns::upload(stage, (rings, open), &owners, place, moving)?,
            pieces: stage.upload_open(
                pieces,
                all,
                |p| (p[0] - tail.vertex) / RING as u32,
                input,
            )?,
            near,
        })
    }

    /// The rings of a piece of somebody, if it is hair.
    pub fn rings(&self, piece: &Piece) -> Option<Range<u32>> {
        rings_of(self.first, piece)
    }

    /// How much farther on lies what moves this piece while his skin is bare,
    /// or 0.
    pub fn bare(&self, first: u32) -> u32 {
        let own = self.bare.iter().find(|it| it[0] == first);
        own.map_or(0, |it| it[1])
    }

    /// What strands.comp reads and writes in either turn. `ways` has the rows of
    /// his shoulders.
    pub fn bound(&self, palette: &Buffer, ways: &Buffer) -> [[DescriptorBufferInfo; 5]; 2] {
        self.middles
            .both
            .each_ref()
            .map(|new| [&self.rest, palette, &self.binding, new, ways].map(|b| b.desc()[0]))
    }

    pub fn geometry(&self, part: &Part) -> Geometry {
        let first = (part.first - self.face) / SIDES as u32;
        Geometry {
            raw: Default::default(),
            mask: None,
            threads: Some(Chains::new(
                self.middles.both[0].address(),
                self.rest.address() + size_of::<Vec3>() as u64,
                self.pieces.address() + u64::from(first) * size_of::<u32>() as u64,
            )),
            body: false,
            count: part.count / SIDES as u32,
        }
    }

    /// Where the structures find the middles of this turn.
    pub fn points(&self, turn: usize) -> u64 {
        self.middles.both[turn].address()
    }

    pub fn threads(&self, turn: usize) -> Threads {
        Threads {
            pieces: self.pieces.address(),
            looks: self.looks.address(),
            rest: self.rest.address(),
            now: self.points(turn),
            before: self.points(turn ^ 1),
            first: self.face,
            specular: self.specular,
            end: self.end,
            pigment_count: self.pigments.as_ref().map_or(0, |b| (b.size / 8) as u32),
            pigments: self.pigments.as_ref().map_or(0, |b| b.address()),
        }
    }

    pub fn bytes(&self) -> u64 {
        let [a, b] = &self.middles.both;
        let all = [&self.rest, &self.binding, &self.looks, a, b, &self.pieces];
        all.iter().map(|b| b.size).sum::<u64>() + self.pigments.as_ref().map_or(0, |b| b.size)
    }

    /// Lay a wound in. It names the corners of whole rings.
    pub fn rebind(&self, stage: &mut Staging<'_>, moved: &Runs<Binding>) -> Result<()> {
        let (rings, rest) = moved.items.as_chunks::<RING>();
        let side = RING as u32;
        let whole = |&(id, n): &(u32, u32)| {
            id >= self.first && (id - self.first).is_multiple_of(side) && n.is_multiple_of(side)
        };
        ensure!(
            rest.is_empty() && moved.spans.iter().all(whole),
            "a wound moved part of a ring"
        );
        let regions = |size: usize| -> Vec<Region> {
            let mut from = 0;
            let run = |&(id, n): &(u32, u32)| {
                let to = (id - self.first) / side;
                let run = [from, to, n / side].map(|k| u64::from(k) * size as u64);
                from += n / side;
                (run[0], run[1], run[2])
            };
            moved.spans.iter().map(run).collect()
        };
        let rest: Vec<_> = rings.iter().map(|r| middle(r.map(|b| b.rest))).collect();
        let binding: Vec<_> = rings.iter().map(|r| r[0].weights()).collect();
        stage.share(&rest, [(&regions(size_of::<Vec4>()), &self.rest)])?;
        stage.share(&binding, [(&regions(size_of::<Weights>()), &self.binding)])
    }
}

/// What moves each ring of somebody's hair.
fn bind(actor: &Actor, tail: &Tail, rings: &[[Vertex; RING]], binding: &mut [Weights]) {
    for piece in actor.pieces.iter().filter(|p| p.range.start >= tail.vertex) {
        let own = [piece.range.start, piece.range.end];
        let [from, to] = own.map(|id| (id - tail.vertex) as usize / RING);
        for (weight, ring) in binding[from..to].iter_mut().zip(&rings[from..to]) {
            let p = middle(corners(ring)).truncate();
            *weight = weights(p, &actor.walk, piece.region, None);
        }
        // Lashes go with the lids.
        for (id, lid) in &piece.lids {
            binding[from + *id as usize / RING] = *lid;
        }
    }
}

/// What moves the hair of his body while it is bare comes behind all others.
/// Each hair goes with the skin at its root. Behind that of a piece is what else
/// the skin does there: the row of it in his shoulders, and how far it goes
/// straight between its joints, up to 255.
fn uncover(
    actor: &Actor,
    tail: &Tail,
    rings: &[[Vertex; RING]],
    follows: &[bool],
    binding: &mut Vec<Weights>,
) -> Vec<[u32; 2]> {
    let Some(skin) = &actor.bare else {
        return vec![];
    };
    let mut all = vec![];
    for piece in actor.pieces.iter().filter(|p| p.range.start >= tail.vertex) {
        let own = [piece.range.start, piece.range.end];
        let [from, to] = own.map(|id| (id - tail.vertex) as usize / RING);
        let shift = binding.len() - from;
        let mut root = None;
        let mut changed = false;
        let mut more = Vec::with_capacity(to - from);
        for ring in from..to {
            if !follows[ring] {
                root = skin.at(middle(corners(&rings[ring])).truncate());
            }
            let own = root.map_or(binding[ring], |it| it.own);
            let rest = root.map_or([0; 2], |it| [it.row, (255. * it.sinks).round() as u32]);
            changed |= bytemuck::cast::<_, u64>(own) != bytemuck::cast::<_, u64>(binding[ring]);
            changed |= rest != [0; 2];
            binding.push(own);
            more.push(bytemuck::cast::<_, Weights>(rest));
        }
        if changed {
            binding.extend(more);
            all.push([from as u32, shift as u32]);
        } else {
            binding.truncate(from + shift);
        }
    }
    all
}

#[cfg(test)]
mod tests;
