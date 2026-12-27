//! The near form of one of a crowd as the card keeps it, for the file.
use crate::{
    accel::{articulate, bodies, hair, triangles},
    crowd::{Kind, Shape, Sizes},
    motion,
    people::{Actor, Piece, Region, Weights, weights},
    scene::{
        Scene, Vertex,
        hair::{RING, SIDES},
    },
};
use anyhow::{Context, Result, ensure};
use bytemuck::Pod;

/// Before a form is laid down the looks say so which of his maps they mean.
/// Smaller numbers belong to surfaces without any.
pub(super) const FIRST_MAP: f32 = -3.;
/// Where they say it.
pub(super) const MAP: std::ops::Range<usize> = 8..12;

pub(crate) struct Ready {
    pub parts: Vec<Shape>,
    pub sizes: Sizes,
    /// In the order of `Sizes::runs`.
    pub bytes: Vec<u8>,
}

#[derive(Default)]
struct Lists {
    looks: Vec<bodies::Look>,
    bounds: Vec<bodies::Bound>,
    places: Vec<bodies::Place>,
    faces: Vec<[u32; 3]>,
    rests: Vec<glam::Vec4>,
    bindings: Vec<Weights>,
    shades: Vec<[u8; 4]>,
    middles: Vec<[f32; 3]>,
    pieces: Vec<u32>,
}

/// Everything that he shows from near by. `map` tells the number of the map at
/// an address of the scene, in which nobody else lives.
pub(crate) fn ready(s: &Scene, map: impl Fn(usize) -> Option<usize>) -> Result<Ready> {
    let [actor] = &s.actors[..] else {
        anyhow::bail!("not one alone");
    };
    // Some hide all of their hair under a cloth.
    let tail = s.hair.as_ref();
    let near = |wear: crate::people::Wear| wear.item & actor.near != 0;
    let mut own = actor.pieces.iter().filter(|p| near(p.wear));
    let mut all = Lists::default();
    let mut parts = vec![];
    for part in s.parts.iter().filter(|p| near(p.wear)) {
        let ids = triangles(s, part);
        let from = *ids.iter().min().context("an empty surface")?;
        let to = *ids.iter().max().context("an empty surface")? + 1;
        let corners = &s.vertices[from as usize..to as usize];
        let piece = match part.kind {
            motion::Kind::Skinned => Some(own.next().context("a surface of nobody")?),
            _ => None,
        };
        ensure!(
            piece.is_none_or(|p| p.range == (from..to) && p.cloth.is_none() && p.beneath == 0)
                && part.wear.under == 0,
            "{} belongs to a whole man",
            part.name
        );
        let hair = tail.is_some_and(|tail| tail.has(part));
        let (faces, points) = if hair {
            (all.pieces.len(), all.rests.len())
        } else {
            (all.faces.len(), all.looks.len())
        };
        if hair {
            all.hair(ids, from, corners, actor, piece)?;
        } else {
            all.surface(ids, from, corners, actor, piece, &map)?;
        }
        let ends = if hair {
            [all.pieces.len(), all.rests.len()]
        } else {
            [all.faces.len(), all.looks.len()]
        };
        parts.push(Shape {
            name: part.name.clone(),
            layer: part.layer.context("a surface of unknown kind")?,
            item: part.wear.item.trailing_zeros(),
            over: piece.map_or(0, |p| p.over),
            hair,
            faces: [faces, ends[0] - faces].map(|n| n as u32),
            points: [points, ends[1] - points].map(|n| n as u32),
        });
    }
    ensure!(own.next().is_none(), "a surface got lost");
    all.done(parts)
}

impl Lists {
    fn surface(
        &mut self,
        ids: &[u32],
        from: u32,
        corners: &[Vertex],
        actor: &Actor,
        piece: Option<&Piece>,
        map: impl Fn(usize) -> Option<usize>,
    ) -> Result<()> {
        let first = self.looks.len() as u32;
        let (faces, _) = ids.as_chunks::<3>();
        self.faces
            .extend(faces.iter().map(|f| f.map(|id| id - from + first)));
        for v in corners {
            let mut v = *v;
            ensure!(bodies::plain(&v), "somebody shines like a lamp");
            if v.uv.z >= 0. {
                let number = map(v.uv.z as usize).context("a map of somebody else")?;
                ensure!(v.uv.w == 0., "a map with holes");
                v.uv.z = FIRST_MAP - number as f32;
            }
            self.looks.push(bodies::look(&v));
            self.places.push(bodies::place(&v));
        }
        self.bounds.extend(match piece {
            Some(piece) => articulate::bound(piece, corners, &actor.walk),
            None => articulate::stiff(corners, &actor.walk),
        });
        Ok(())
    }

    fn hair(
        &mut self,
        ids: &[u32],
        from: u32,
        corners: &[Vertex],
        actor: &Actor,
        piece: Option<&Piece>,
    ) -> Result<()> {
        let first = self.rests.len() as u32;
        let (pieces, rest) = ids.as_chunks::<{ 3 * SIDES }>();
        let (rings, over) = corners.as_chunks::<RING>();
        ensure!(rest.is_empty() && over.is_empty(), "part of a thread");
        let ring = |p: &[u32; 3 * SIDES]| (p[0] - from) / RING as u32 + first;
        self.pieces.extend(pieces.iter().map(ring));
        let region = piece.map_or(Region::Head, |p| p.region);
        let begin = self.bindings.len();
        for ring in rings {
            let middle = hair::middle(hair::corners(ring));
            self.rests.push(middle);
            self.middles.push(middle.truncate().to_array());
            self.shades.push(hair::look(ring));
            let own = weights(middle.truncate(), &actor.walk, region, None);
            self.bindings.push(own);
        }
        // Lashes go with the lids.
        for (id, lid) in piece.iter().flat_map(|p| &p.lids) {
            self.bindings[begin + *id as usize / RING] = *lid;
        }
        Ok(())
    }

    fn done(self, parts: Vec<Shape>) -> Result<Ready> {
        let sizes = Sizes {
            corners: self.looks.len() as u32,
            faces: self.faces.len() as u32,
            rings: self.rests.len() as u32,
            pieces: self.pieces.len() as u32,
        };
        fn raw<T: Pod>(all: &[T]) -> &[u8] {
            bytemuck::cast_slice(all)
        }
        let mut bytes = Vec::with_capacity(sizes.bytes());
        for (kind, size) in sizes.runs() {
            let own = match kind {
                Kind::Looks => raw(&self.looks),
                Kind::Bounds => raw(&self.bounds),
                Kind::Places => raw(&self.places),
                Kind::Faces => raw(&self.faces),
                Kind::Rests => raw(&self.rests),
                Kind::Bindings => raw(&self.bindings),
                Kind::Shades => raw(&self.shades),
                Kind::Middles => raw(&self.middles),
                Kind::Pieces => raw(&self.pieces),
            };
            ensure!(own.len() == size, "{kind:?} of another size");
            bytes.extend_from_slice(own);
        }
        Ok(Ready {
            parts,
            sizes,
            bytes,
        })
    }
}
