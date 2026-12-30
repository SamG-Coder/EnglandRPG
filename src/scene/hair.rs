//! Hair lies behind everything else in the scene, its points and its faces.
//! A card that knows round threads keeps it in a form of its own
//! (accel/hair.rs), and the buffers of all other surfaces end before it.
use super::{Scene, Vertex};
use crate::{
    motion::{Kind, Part},
    nvidia::layers::Layer,
    people::Stretch,
};
use glam::Vec4;
use std::ops::Range;

/// A strand is a tube of rings with this many points.
pub(crate) const RING: usize = 3;
/// The faces from one ring to the next, as the fitting writes them.
pub(super) const TUBE: [u32; 18] = [0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3];
pub(crate) const SIDES: usize = TUBE.len() / 3;

/// The end of the scene, where there is nothing but hair.
#[derive(Clone, Debug, PartialEq)]
pub struct Tail {
    /// Its first point and its first face.
    pub vertex: u32,
    pub triangle: u32,
    /// One more than the last face. Behind those of the scene follow the ones
    /// that only come when somebody is near (crowd.rs).
    pub end: u32,
    /// The parts it belongs to, each with its points. They follow each other.
    pub locks: Vec<(usize, Range<u32>)>,
    /// What all hair has in common.
    pub specular: f32,
}

/// The first point and the first face of anybody. Nothing but people and their
/// hair comes after them.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct People {
    pub vertex: u32,
    pub triangle: u32,
}

impl Tail {
    /// Whether this part belongs to it.
    pub(crate) fn has(&self, part: &Part) -> bool {
        (self.triangle..self.end).contains(&part.first)
    }
}

impl Scene {
    /// The points of all surfaces that the card gets as they are. People have
    /// a form of their own, and so has hair as round threads.
    pub(crate) fn surfaces(&self, threads: Option<&Tail>) -> &[Vertex] {
        let end = self.people().map(|p| p.vertex);
        let end = end.or(threads.map(|t| t.vertex));
        &self.vertices[..end.map_or(self.vertices.len(), |end| end as usize)]
    }

    /// Where the people begin, if there are any.
    pub(crate) fn people(&self) -> Option<People> {
        let own = |p: &&Part| matches!(p.kind, Kind::Head | Kind::Skinned) && !p.lent;
        let part = self.parts.iter().filter(own).min_by_key(|p| p.first)?;
        let ids = &self.indices[3 * part.first as usize..][..3 * part.count as usize];
        // Trimming a skin surface can leave a few unreferenced points at
        // the beginning. Its deformation binding still owns the whole run.
        let first = *ids.iter().min()?;
        let bound = self
            .actors
            .get(part.actor)
            .and_then(|actor| actor.pieces.iter().map(|piece| piece.range.start).min());
        Some(People {
            vertex: bound.map_or(first, |i| i.min(first)),
            triangle: part.first,
        })
    }
}

/// The points of a part that consists of nothing but such tubes.
fn tubes(ids: &[u32]) -> Option<Range<u32>> {
    let first = *ids.iter().min()?;
    let end = ids.iter().max()? + 1;
    let (pieces, rest) = ids.as_chunks::<{ TUBE.len() }>();
    let whole = |ids: &[u32; TUBE.len()]| {
        (ids[0] - first).is_multiple_of(RING as u32)
            && ids.iter().zip(TUBE).all(|(id, k)| *id == ids[0] + k)
    };
    let regular =
        rest.is_empty() && (end - first).is_multiple_of(RING as u32) && pieces.iter().all(whole);
    regular.then_some(first..end)
}

/// Where things go when some stretches of them move behind all others.
struct Moves {
    stretches: Vec<Range<u32>>,
    /// How many lie in the stretches before each one, and in all of them.
    before: Vec<u32>,
    /// Where the first stretch begins from now on.
    tail: u32,
}

impl Moves {
    fn new(stretches: Vec<Range<u32>>, len: usize) -> Self {
        let mut before = vec![0];
        for s in &stretches {
            before.push(before[before.len() - 1] + s.len() as u32);
        }
        Self {
            tail: len as u32 - before[stretches.len()],
            stretches,
            before,
        }
    }

    /// The run that moves along with this one, and its new beginning.
    fn run(&self, id: u32) -> (Range<u32>, u32) {
        let k = self.stretches.partition_point(|s| s.end <= id);
        match self.stretches.get(k) {
            Some(s) if s.start <= id => (s.clone(), self.tail + self.before[k]),
            next => {
                let start = k.checked_sub(1).map_or(0, |last| self.stretches[last].end);
                let end = next.map_or(u32::MAX, |s| s.start);
                (start..end, start - self.before[k])
            }
        }
    }

    fn place(&self, id: u32) -> u32 {
        let (run, to) = self.run(id);
        to + id - run.start
    }

    fn apply<T: Copy>(&self, all: &mut [T]) {
        let mut aside = Vec::with_capacity(all.len() - self.tail as usize);
        for s in &self.stretches {
            aside.extend_from_slice(&all[s.start as usize..s.end as usize]);
        }
        let mut to = self.stretches[0].start as usize;
        for (k, s) in self.stretches.iter().enumerate() {
            let next = self.stretches.get(k + 1);
            let next = next.map_or(all.len(), |s| s.start as usize);
            all.copy_within(s.end as usize..next, to);
            to += next - s.end as usize;
        }
        all[to..].copy_from_slice(&aside);
    }
}

/// Bring the hair of everybody to the end. Parts keep their numbers.
pub(crate) fn gather(scene: &mut Scene) {
    let mut hair: Vec<(usize, Range<u32>)> = vec![];
    // Round threads share one specular value. For a replaced head, keep
    // the large native groom in that format. Any other fibres with a
    // different reflectance stay as their original triangles.
    let groom = scene.parts.iter().find(|p| {
        p.layer == Some(Layer::Hair) && p.name.starts_with("Nobody | ") && !p.lent && !p.spare
    });
    let preferred = groom.map(|p| {
        scene.vertices[scene.indices[3 * p.first as usize] as usize]
            .normal
            .w
    });
    let mut specular = 0.;
    for (i, part) in scene.parts.iter().enumerate() {
        if part.layer != Some(Layer::Hair) || part.spare || part.lent {
            continue;
        }
        let ids = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
        let Some(points) = tubes(ids) else { continue };
        let own = &scene.vertices[points.start as usize..points.end as usize];
        if hair.is_empty() {
            specular = preferred.unwrap_or(own[0].normal.w);
        }
        // The native groom also supplies signed per-ring pigments. Other
        // hair must still be representable by colour and roughness alone.
        let native = part.name.starts_with("Nobody | ");
        let plain = |v: &Vertex| {
            let pigment = native && v.uv.is_finite() && v.uv.z == -1. && v.uv.w == 0.;
            (pigment || v.uv == Vec4::new(0., 0., -1., 0.))
                && v.color.w == 0.
                && v.normal.w == specular
        };
        if hair.last().is_none_or(|h| h.1.end <= points.start) && own.iter().all(plain) {
            hair.push((i, points));
        }
    }
    if hair.is_empty() {
        return;
    }
    let faces = hair.iter().map(|&(i, _)| {
        let part = &scene.parts[i];
        part.first..part.first + part.count
    });
    let faces = Moves::new(faces.collect(), scene.indices.len() / 3);
    let points = hair.iter().map(|h| h.1.clone()).collect();
    let points = Moves::new(points, scene.vertices.len());

    // Neighbouring corners nearly always move along together.
    let (mut run, mut to) = points.run(0);
    for id in &mut scene.indices {
        if !run.contains(id) {
            (run, to) = points.run(*id);
        }
        *id = to + *id - run.start;
    }
    points.apply(&mut scene.vertices);
    if !scene.wind.is_empty() {
        points.apply(&mut scene.wind);
    }
    faces.apply(scene.indices.as_chunks_mut::<3>().0);
    for part in scene.parts.iter_mut().filter(|p| !p.lent) {
        part.first = faces.place(part.first);
    }
    let shift = |range: &mut Range<u32>| {
        let start = points.place(range.start);
        *range = start..start + range.len() as u32;
    };
    for actor in &mut scene.actors {
        actor.pieces.iter_mut().for_each(|p| shift(&mut p.range));
        let mut strands = vec![];
        for s in &actor.strands {
            let mut done = 0;
            while done < s.count {
                let at = s.to + done;
                let count = (s.count - done).min(points.run(at).0.end - at);
                strands.push(Stretch {
                    from: s.from + done,
                    to: points.place(at),
                    count,
                });
                done += count;
            }
        }
        actor.strands = strands;
    }
    shift(&mut scene.store);
    hair.iter_mut().for_each(|(_, range)| shift(range));
    scene.hair = Some(Tail {
        vertex: points.tail,
        triangle: faces.tail,
        end: (scene.indices.len() / 3) as u32,
        locks: hair,
        specular,
    });
}

/// The corners of strands with these numbers of rings, one after another.
#[cfg(test)]
pub(crate) fn groom(first: u32, rings: &[u32]) -> Vec<u32> {
    let mut root = first;
    let mut ids = vec![];
    for &rings in rings {
        for ring in 0..rings - 1 {
            ids.extend(TUBE.map(|k| root + RING as u32 * ring + k));
        }
        root += RING as u32 * rings;
    }
    ids
}

#[cfg(test)]
mod tests {
    use super::*;
    use bytemuck::Zeroable;
    use std::path::Path;

    #[test]
    fn only_whole_tubes_count_as_hair() {
        let ids = groom(40, &[3, 2, 5]);
        assert_eq!(tubes(&ids), Some(40..70));
        assert_eq!(tubes(&ids[..18]), Some(40..46));
        assert_eq!(tubes(&ids[..15]), None);
        let mut turned = ids.clone();
        turned.swap(4, 5);
        assert_eq!(tubes(&turned), None);
        // A card of two triangles is no tube.
        assert_eq!(tubes(&[0, 1, 2, 2, 1, 3]), None);
        assert_eq!(tubes(&[]), None);
    }

    #[test]
    fn hair_goes_behind_everything_and_nothing_else_changes() {
        let mut scene = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        let blank = Vertex {
            uv: Vec4::new(0., 0., -1., 0.),
            ..Vertex::zeroed()
        };
        let skin = scene.vertices.len() as u32;
        let mut add = |name: &str, ids: Vec<u32>, layer| {
            let count = ids.len() / 3;
            let mut part = Part::new(name, scene.indices.len() / 3, count, Kind::Static);
            part.layer = layer;
            let top = *ids.iter().max().unwrap() as usize + 1;
            scene.vertices.resize(top, blank);
            scene.indices.extend(ids);
            scene.parts.push(part);
            top as u32
        };
        let start = add("skin", vec![skin, skin + 1, skin + 2], Some(Layer::Skin));
        let one = add("body hair", groom(start, &[4, 2]), Some(Layer::Hair));
        let two = add("eyes", vec![one, one + 2, one + 1], Some(Layer::Eyes));
        let three = add("scalp", groom(two, &[2, 2, 3]), Some(Layer::Hair));
        // Flat hair stays among the other surfaces.
        let four = add(
            "cards",
            vec![three, three + 1, three + 2],
            Some(Layer::Hair),
        );
        add("boots", vec![four, four + 1, four + 2], Some(Layer::Cloth));
        for (i, v) in scene.vertices.iter_mut().enumerate() {
            v.position.x = i as f32;
        }
        let corners = |scene: &Scene| -> Vec<Vec<f32>> {
            let face = |p: &Part| 3 * p.first as usize..3 * (p.first + p.count) as usize;
            let place = |&id: &u32| scene.vertices[id as usize].position.x;
            let parts = scene.parts.iter();
            parts
                .map(|p| scene.indices[face(p)].iter().map(place).collect())
                .collect()
        };
        let before = corners(&scene);
        let (points, faces) = (scene.vertices.len(), scene.indices.len() / 3);
        gather(&mut scene);
        assert_eq!(corners(&scene), before);
        assert_eq!(
            (scene.vertices.len(), scene.indices.len() / 3),
            (points, faces)
        );
        let tail = scene.hair.take().unwrap();
        let locks = [0..18, 18..39].map(|r| tail.vertex + r.start..tail.vertex + r.end);
        assert!(tail.locks.iter().map(|l| &l.1).eq(&locks));
        assert_eq!(tail.vertex as usize, points - 3 * (6 + 7));
        assert_eq!(tail.triangle as usize, faces - 6 * (4 + 4));
        for part in &scene.parts {
            let hair = matches!(part.name.as_str(), "body hair" | "scalp");
            assert_eq!(part.first >= tail.triangle, hair, "{}", part.name);
            let ids = &scene.indices[3 * part.first as usize..][..3 * part.count as usize];
            assert!(ids.iter().all(|&id| (id >= tail.vertex) == hair));
        }
    }

    #[test]
    fn a_stretch_that_hair_leaves_falls_into_pieces() {
        let moves = Moves::new(vec![10..16, 20..26], 40);
        assert_eq!(moves.tail, 28);
        let place = |id| moves.place(id);
        assert_eq!([0, 9, 16, 19, 26, 39].map(place), [0, 9, 10, 13, 14, 27]);
        assert_eq!([10, 15, 20, 25].map(place), [28, 33, 34, 39]);
        assert_eq!(moves.run(3).0, 0..10);
        assert_eq!(moves.run(12).0, 10..16);
        assert_eq!(moves.run(17).0, 16..20);
        assert_eq!(moves.run(30).0, 26..u32::MAX);
        let mut all: Vec<u32> = (0..40).collect();
        moves.apply(&mut all);
        assert!((0..40).all(|id| all[place(id) as usize] == id));
    }
}
