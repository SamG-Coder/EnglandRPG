//! Small things that do not belong to the place: bread, a cup, a scabbard.
//! tools/blender/objects.py writes the models. Every copy is placed on its
//! own and stays out of sight until somebody puts it somewhere.
use super::{Capacity, Kind, Part, Scene, Vertex, map_address, map_entries, resident};
use crate::{motion::Thermal, nvidia::layers::Layer};
use anyhow::{Context, Result, ensure};
use bytemuck::Zeroable;
use flate2::read::ZlibDecoder;
use glam::Vec3;
use serde::Deserialize;
use std::{
    collections::BTreeSet,
    io::Read,
    ops::Range,
    path::{Path, PathBuf},
};

const LIST: &str = include_str!("../../assets/life/objects.json");
/// No thing reaches further than this from its origin, in metres. The roof over
/// the forge needs the most.
const REACH: f32 = 2.6;
/// Bread falls into its bites, and each of them is a surface.
const PIECES: usize = 24;
/// Bytes of one unpacked file.
const LARGEST: u64 = 256 << 20;

/// A model, and how many of it can be seen at once.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Model {
    pub name: String,
    pub file: PathBuf,
    /// The material on it that glows close to a flame that is carried.
    #[serde(default)]
    pub glows: Option<Layer>,
    /// It is iron that can be red hot.
    #[serde(default)]
    pub iron: bool,
    pub copies: usize,
    /// Linear red, green and blue that an undyed cloth takes on.
    #[serde(default = "undyed")]
    pub dye: [f32; 3],
}

fn undyed() -> [f32; 3] {
    [1.; 3]
}

/// One copy, which consists of one part of the scene for each material.
#[derive(Clone, Debug, PartialEq)]
pub struct Object {
    pub name: String,
    pub parts: Range<usize>,
}

/// Everything that the living village can put somewhere.
pub fn list() -> Result<Vec<Model>> {
    let models: Vec<Model> = serde_json::from_str(LIST).context("assets/life/objects.json")?;
    let names: BTreeSet<_> = models.iter().map(|m| &m.name).collect();
    ensure!(names.len() == models.len(), "two objects of one name");
    ensure!(
        models.iter().all(|m| (1..=64).contains(&m.copies)),
        "between one and 64 copies of an object"
    );
    ensure!(
        (models.iter().flat_map(|m| m.dye)).all(|part| (0.0..=1.).contains(&part)),
        "a dye takes light away"
    );
    Ok(models)
}

/// Everything of one material, with the chart that belongs to it. Without one
/// it has that of the surface before.
pub(crate) struct Surface {
    pub layer: Layer,
    pub(super) chart: Vec<u32>,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
}

fn words<const N: usize>(reader: &mut &[u8]) -> Result<[usize; N]> {
    let mut raw = [[0; 4]; N];
    reader.read_exact(raw.as_flattened_mut())?;
    Ok(raw.map(|v| u32::from_le_bytes(v) as usize))
}

/// Read one model. The swords of a fight come in the same form.
pub(crate) fn open(file: &Path) -> Result<Vec<Surface>> {
    let bytes = std::fs::read(file).with_context(|| format!("reading {}", file.display()))?;
    read(&bytes).with_context(|| format!("in {}", file.display()))
}

fn read(bytes: &[u8]) -> Result<Vec<Surface>> {
    let packed = bytes.strip_prefix(b"OB01").context("not an object")?;
    let mut raw = Vec::new();
    ZlibDecoder::new(packed)
        .take(LARGEST)
        .read_to_end(&mut raw)?;
    let mut reader = raw.as_slice();
    let [count] = words(&mut reader)?;
    ensure!(
        (1..=PIECES).contains(&count),
        "between one and {PIECES} surfaces"
    );
    let mut surfaces: Vec<Surface> = Vec::with_capacity(count);
    for _ in 0..count {
        let mut name = [0; 16];
        reader.read_exact(&mut name)?;
        let name = std::str::from_utf8(&name)?.trim_end_matches('\0');
        let layer = serde_json::from_value(name.into())?;
        let [w, h] = words(&mut reader)?;
        let mut chart = vec![];
        if [w, h] != [0, 0] || surfaces.is_empty() {
            ensure!(
                [w, h]
                    .iter()
                    .all(|n| (16..=2048).contains(n) && n.is_power_of_two()),
                "an object's chart is {w} by {h}"
            );
            chart = vec![0; 2 + w * h * 3];
            chart[..2].copy_from_slice(&[w as u32, h as u32]);
            reader.read_exact(bytemuck::cast_slice_mut(&mut chart[2..]))?;
            map_entries(&chart)?;
        }
        let [points, faces] = words(&mut reader)?;
        ensure!(
            (3..=400_000).contains(&points) && (1..=800_000).contains(&faces),
            "invalid size of an object"
        );
        let mut vertices = vec![Vertex::zeroed(); points];
        reader.read_exact(bytemuck::cast_slice_mut(&mut vertices))?;
        let mut indices = vec![0u32; 3 * faces];
        reader.read_exact(bytemuck::cast_slice_mut(&mut indices))?;
        ensure!(
            vertices.iter().all(|v| {
                let near = v.position.truncate().length() < REACH;
                near && (0. ..=1.).contains(&v.position.w) && v.uv.z == -1.
            }) && indices.iter().all(|&i| (i as usize) < points),
            "invalid surface of an object"
        );
        surfaces.push(Surface {
            layer,
            chart,
            vertices,
            indices,
        });
    }
    ensure!(reader.is_empty(), "more in the file than an object");
    Ok(surfaces)
}

/// The models that a scene will need, read and counted before it is loaded.
pub(super) struct Shelf(Vec<(Model, Vec<Surface>)>);

impl Shelf {
    pub fn open(models: &[Model], capacity: &mut Capacity) -> Result<Self> {
        let mut shelf = Vec::with_capacity(models.len());
        for model in models {
            let surfaces = open(&model.file)?;
            for it in &surfaces {
                capacity.vertices += it.vertices.len();
                capacity.indices += it.indices.len() * model.copies;
                capacity.map_words = super::next_map(capacity.map_words) + it.chart.len();
            }
            shelf.push((model.clone(), surfaces));
        }
        Ok(Self(shelf))
    }

    pub fn append(self, scene: &mut Scene) -> Result<()> {
        for (model, mut surfaces) in self.0 {
            let mut address = 0;
            for it in &mut surfaces {
                if !it.chart.is_empty() {
                    address = resident::place(&mut scene.maps, &it.chart)?;
                }
                let start = scene.vertices.len() as u32;
                for v in &mut it.vertices {
                    v.uv.z = map_address(address)?;
                    v.color *= Vec3::from(model.dye).extend(1.);
                }
                it.indices.iter_mut().for_each(|i| *i += start);
                scene.vertices.append(&mut it.vertices);
            }
            for copy in 0..model.copies {
                let first = scene.parts.len();
                for it in &surfaces {
                    let name = format!("Object | {} | {copy} | {}", model.name, it.layer.name());
                    let at = scene.indices.len() / 3;
                    let mut part = Part::new(&name, at, it.indices.len() / 3, Kind::Object);
                    part.layer = Some(it.layer);
                    if model.glows == Some(it.layer) {
                        part.thermal = Thermal::EmberCore;
                    }
                    if model.iron {
                        part.thermal = Thermal::Iron;
                    }
                    scene.parts.push(part);
                    scene.indices.extend_from_slice(&it.indices);
                }
                scene.objects.push(Object {
                    name: model.name.clone(),
                    parts: first..scene.parts.len(),
                });
            }
        }
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::motion::{AWAY, Time};
    use flate2::{Compression, write::ZlibEncoder};
    use std::io::Write;

    #[test]
    fn every_object_can_be_read_and_waits_out_of_sight() {
        let models = list().unwrap();
        let room = std::path::Path::new("fixtures/room/room.json");
        let bare = Scene::load(room).unwrap();
        let scene = Scene::load_for_view(room, None, None, &[], &[], &models).unwrap();
        let copies: usize = models.iter().map(|m| m.copies).sum();
        assert_eq!((bare.objects.len(), scene.objects.len()), (0, copies));
        let pose = scene.pose(Time::default()).unwrap();
        let mut next = bare.parts.len();
        for object in &scene.objects {
            assert!(object.parts.start == next && !object.parts.is_empty());
            next = object.parts.end;
            for part in object.parts.clone() {
                assert_eq!(scene.parts[part].kind, Kind::Object);
                assert_eq!(pose.transforms[part], AWAY);
            }
        }
        assert_eq!(next, scene.parts.len());
        scene.validate().unwrap();
    }

    #[test]
    fn a_damaged_file_is_refused() {
        let good = std::fs::read(&list().unwrap()[0].file).unwrap();
        assert!(read(&good).is_ok() && read(b"SW01").is_err());
        assert!(read(&good[..good.len() / 2]).is_err());
        let mut raw = Vec::new();
        ZlibDecoder::new(&good[4..]).read_to_end(&mut raw).unwrap();
        let pack = |raw: &[u8]| {
            let mut file = b"OB01".to_vec();
            let mut packer = ZlibEncoder::new(&mut file, Compression::fast());
            packer.write_all(raw).unwrap();
            packer.finish().unwrap();
            file
        };
        assert!(read(&pack(&raw)).is_ok());
        assert!(read(&pack(&raw[..raw.len() - 1])).is_err());
        assert!(read(&pack(&[raw.as_slice(), &[0]].concat())).is_err());
        // The first corner of the last face points outside.
        let at = raw.len() - 12;
        raw[at..at + 4].copy_from_slice(&u32::MAX.to_le_bytes());
        assert!(read(&pack(&raw)).is_err());
    }
}
