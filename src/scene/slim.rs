//! What is left of a scene once the card has it. The game still needs its
//! people, its site and how large the things in it are, so that somebody can
//! live there anew at any time. All else would take gigabytes.
use super::{Scene, Vertex, hair::People};
use crate::motion::{Kind, Part, Rig};
use std::{collections::BTreeSet, ops::Deref};

/// A scene on its way to the card. If nobody needs it as a whole any more, it
/// lets go of each piece as soon as the card has it. Otherwise the memory would
/// have to hold everything twice at the end, for what lies on the card counts.
pub enum Source<'a> {
    Stays(&'a Scene),
    Goes(&'a mut Scene),
}

impl<'a> From<&'a Scene> for Source<'a> {
    fn from(scene: &'a Scene) -> Self {
        Self::Stays(scene)
    }
}

impl Deref for Source<'_> {
    type Target = Scene;
    fn deref(&self) -> &Scene {
        match self {
            Self::Stays(scene) => scene,
            Self::Goes(scene) => scene,
        }
    }
}

impl Source<'_> {
    pub fn again(&mut self) -> Source<'_> {
        match self {
            Self::Stays(scene) => Source::Stays(scene),
            Self::Goes(scene) => Source::Goes(scene),
        }
    }

    /// The card has all images.
    pub(crate) fn drops_maps(&mut self) {
        if let Self::Goes(scene) = self {
            scene.maps = vec![];
        }
    }

    /// The card has the corners of everybody, and nothing else follows them.
    pub(crate) fn drops_corners(&mut self, of: Option<People>) {
        if let (Self::Goes(scene), Some(of)) = (self, of) {
            scene.vertices.truncate(of.vertex as usize);
            scene.vertices.shrink_to_fit();
            scene.wind.truncate(of.vertex as usize);
            scene.wind.shrink_to_fit();
        }
    }

    /// The card has their faces as well.
    pub(crate) fn drops_faces(&mut self, of: Option<People>) {
        if let (Self::Goes(scene), Some(of)) = (self, of) {
            scene.indices.truncate(3 * of.triangle as usize);
            scene.indices.shrink_to_fit();
        }
    }
}

impl Scene {
    /// The corners of each kind of small thing, and the highest triangle of
    /// all that moves in the wind. The other parts are there, but empty.
    fn sizes(&self) -> (Vec<Part>, Vec<Vertex>, Vec<u32>) {
        let mut known = BTreeSet::new();
        let first = self.objects.iter().filter(|it| known.insert(&it.name));
        let whole: BTreeSet<usize> = first.flat_map(|it| it.parts.clone()).collect();
        let (mut vertices, mut indices) = (vec![], vec![]);
        let parts = self.parts.iter().enumerate().map(|(i, part)| {
            let all = 3 * part.first as usize..3 * (part.first + part.count) as usize;
            let high = |corner: &&[u32; 3]| {
                let high = corner.map(|i| self.vertices[i as usize].position.z);
                high.into_iter().fold(f32::MIN, f32::max)
            };
            let corners = match part.kind {
                Kind::Object if whole.contains(&i) => &self.indices[all],
                Kind::Foliage => {
                    let all = self.indices[all].as_chunks::<3>().0.iter();
                    let highest = all.max_by(|a, b| high(a).total_cmp(&high(b)));
                    highest.map_or(&[][..], |it| &it[..])
                }
                _ => &[],
            };
            let first = indices.len() / 3;
            for &corner in corners {
                indices.push(vertices.len() as u32);
                vertices.push(self.vertices[corner as usize]);
            }
            Part::new(&part.name, first, corners.len() / 3, part.kind)
        });
        (parts.collect(), vertices, indices)
    }

    /// Lets go of whatever the card has by now, and gives back what moves in
    /// the pictures. Nobody has to wait until Windows has taken all of it.
    pub fn slims(&mut self) -> Rig {
        let (small, vertices, indices) = self.sizes();
        let parts = std::mem::replace(&mut self.parts, small);
        let rig = self.rig_with(parts);
        let shapes = (
            std::mem::replace(&mut self.vertices, vertices),
            std::mem::replace(&mut self.indices, indices),
        );
        let maps = (
            std::mem::take(&mut self.maps),
            std::mem::take(&mut self.wind),
        );
        let ground = self.landscape.take();
        let grass = (self.site.as_mut()).map(|site| std::mem::take(&mut site.instances));
        rayon_core::spawn(move || {
            let bytes = |a: usize, b: usize| (a + b) >> 20;
            let [shapes_mib, maps_mib] = [
                bytes(size_of_val(&*shapes.0), size_of_val(&*shapes.1)),
                bytes(size_of_val(&*maps.0), size_of_val(&*maps.1)),
            ];
            drop((shapes, maps, ground, grass));
            crate::load_mark(format_args!(
                "released {shapes_mib} MiB of geometry and {maps_mib} MiB of maps and wind"
            ));
        });
        rig
    }
}
